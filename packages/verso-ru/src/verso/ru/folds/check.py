"""folds-check: a village's folds loaded and checked — what a corpus's CI runs.

    verso folds-check --village Горюхино [--translate]

Loads `persons/*.py` against the village's records (every mention resolves, its slug is the record's, no mention
in two persons, `different` names no one person twice) and, where the village has one, its Geni layer
(`geni.py`: each entry a person of the folds, a keeper among its legacy strings) and the consolidation structures
the adapter rebuilds from them. `--translate` also translates the village and holds the Geni layer to it: every
legacy string and union name folds something, and the strings reach exactly the persons' mentions (today's
CST001/CST002); in a village addressed by its records' ids, a string that folds a household's head stub is its
person's `implied(…)` of it, and once no string is left (the village folds by the mentions) a person with an entry
has a mention the translation gives a profile. A public repository of a village, which holds no `geni.py`, runs it
without `--translate`.
Exit 0 when clean, 1 with a finding.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from verso.core.folds.model import FoldError, FoldErrors
from verso.core.pipeline.folds import village_identity
from verso.core import ratchet
from verso.core.records.ids import RecordIds
from verso.core.targets.geni.layer import GENI_FILE, load_geni_layer
from verso.ru.messages import t


def findings(village: Path, *, translate: bool = False) -> tuple[list[FoldError], list[str]]:
    """Every error of a village's folds and Geni layer, and the layer's warnings."""
    try:
        identity = village_identity(village)
    except FoldErrors as error:
        return list(error.errors), []
    if not (village / GENI_FILE).is_file():
        return [], []
    try:
        layer = load_geni_layer(village, identity.folds)
        from verso.core.corpus_data import addresses_mode
        from verso.ru.targets.geni.legacy_config import build, fold_text
        build(identity.folds, layer, fold_text(village, identity.folds, layer),
              by_mentions=addresses_mode(village) == "r1")    # as every producer reads it
    except FoldErrors as error:
        return list(error.errors), []
    if not translate:
        return [], list(layer.warnings)
    from verso.ru.pipeline.translate import translate_village
    from verso.ru.targets.geni.legacy_config import geni_layer_findings
    ids = RecordIds.for_village(village)
    try:
        gen, _ = translate_village(village, ids=ids, lists=ratchet.village_lists(village))
    except FoldError as error:                  # a fold by mentions the translation cannot make (`FoldRefused`)
        return [error], list(layer.warnings)
    return geni_layer_findings(village, gen, ids), list(layer.warnings)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="verso folds-check", description=str(t("folds.cli.check_description")))
    ap.add_argument("--village", required=True, help=str(t("folds.cli.help_village")))
    ap.add_argument("--translate", action="store_true", help=str(t("folds.cli.help_translate")))
    args = ap.parse_args(argv)
    village = Path(args.village)
    errors, warnings = findings(village, translate=args.translate)
    for warning in warnings:
        print(t("folds.cli.warning", village=village.name, text=warning), file=sys.stderr)
    for error in errors:
        print(f"{village.name}/{error}" if error.site is not None else f"{village.name}: {error}", file=sys.stderr)
    if errors:
        print(t("folds.cli.found", count=len(errors)), file=sys.stderr)
        return 1
    print(t("folds.cli.clean", village=village.name))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
