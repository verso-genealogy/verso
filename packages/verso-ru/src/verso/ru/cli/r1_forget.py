"""r1-forget: a key gone from the translation let go of, its live Geni resource kept — in a village keyed by its
records' ids (`[geni] addresses = "r1"`).

    verso r1-forget --village DIR KEY… [--write]

A key leaves the translation when its record leaves the DSL, or when two unions fold into one; without a recipe the
plan would destroy its resource on Geni. For each KEY this writes the pair the folds' state blocks write for an
absorbed profile: `moved { from = <type>.<l>["KEY"] to = <type>.absorbed_<12 hex> }` and `removed { from =
<type>.absorbed_<12 hex> lifecycle { destroy = false } }` (`address.absorbed`) — Terraform takes no `removed` of an
instance key, so the instance is moved out to a label of its own first. The type follows from the key: one with `#` is
a union's (`<record>#<kind>`; a card's `#scan-<n>` is a document's), a record's id or a record set's a document's, a
mention's id (a household's `…/head`) or a person's a profile's.

Without `--write` it prints the blocks and writes nothing. With it, they join `terraform/geni/_moved_r1_fix.tf`, as
`verso r1-move` writes it (sorted, chained after every other `_moved_*.tf` and the keyed tree's state blocks); a key
forgotten there already is left as it is, and a run again writes the same bytes.

Refused, exit 1, nothing written: a village not keyed; the migration's batch pending (`_moved_r1.tf`); a village whose
keyed tree cannot be built; a KEY of no form above; a KEY still in the translation (a resource it declares, or a
persona a fold absorbs); a `moved` that cannot be chained (a KEY another `moved` takes elsewhere).

Exit codes: 0 — done (or nothing to do), 1 — refused.
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

from verso.core.corpus_data import addresses_mode
from verso.core.targets.geni import address
from verso.ru.cli.r1_move import FIX_FILE, Fix, Refused, chained, keyed, level, read_fix, show, write
from verso.ru.messages import t

__all__ = ["main", "plan_forget", "resource_type"]

_SCAN = re.compile(r"scan-[0-9]+")


def resource_type(key: str) -> str | None:
    """The type of the resource a key names (the module's docstring); None for a key of no form."""
    head, hash_, kind = key.partition("#")
    if hash_:
        if level(head) != "record" or not kind or any(c in kind for c in "/# \t"):
            return None
        return "geni_document" if _SCAN.fullmatch(kind) else "geni_union"
    found = level(key)
    if found in ("book", "record"):
        return "geni_document"
    if found == "mention" or (not key.startswith("r1:") and key and not any(c.isspace() or c in '/#"' for c in key)):
        return "geni_profile"
    return None


def plan_forget(village: Path, keys: list[str]) -> Fix:
    """What `r1-forget KEY…` would do (the module's docstring); `Refused` with why it would not."""
    if addresses_mode(village) != "r1":
        raise Refused(t("cli.r1_move.res_name", village=village.name))
    typed: list[tuple[str, str]] = []
    for key in dict.fromkeys(keys):
        rtype = resource_type(key)
        if rtype is None:
            raise Refused(t("cli.r1_forget.form", key=key))
        typed.append((rtype, key))
    built = keyed(village)
    declared = {(rtype, key) for _, rtype, _, key in built.keys.declared()}
    for rtype, key in typed:
        if (rtype, key) in declared or (rtype == "geni_profile" and built.keys.produced(key)):
            raise Refused(t("cli.r1_forget.present", key=key, address=address.render(rtype, key)))
    geni_dir = village / "terraform" / "geni"
    held, removed = read_fix(geni_dir)
    pairs = [(address.render(rtype, key), address.absorbed(rtype, key)) for rtype, key in typed]
    fix = Fix(added=sorted(set(pairs) - set(held)))
    fix.moves = chained(village, built, fix.added) if fix.added else held
    fix.removed = sorted({*removed, *(to for _, to in pairs)})
    return fix


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="verso r1-forget", description=str(t("cli.r1_forget.description")))
    ap.add_argument("--village", required=True, type=Path, help=str(t("cli.r1_forget.help_village")))
    ap.add_argument("keys", metavar="KEY", nargs="+", help=str(t("cli.r1_forget.help_key")))
    ap.add_argument("--write", action="store_true", help=str(t("cli.r1_forget.help_write")))
    args = ap.parse_args(argv)
    village: Path = args.village
    try:
        fix = plan_forget(village, args.keys)
    except Refused as why:
        print(t("cli.r1_forget.refused", village=village, why=str(why)), file=sys.stderr)
        return 1
    show(fix, "")
    for _, to in fix.added:
        print(f"removed {{\n  from = {to}\n  lifecycle {{\n    destroy = false\n  }}\n}}")
    print(t("cli.r1_forget.planned", keys=len(fix.added), already=len(set(args.keys)) - len(fix.added)),
          file=sys.stderr)
    if not fix.added:
        return 0
    if not args.write:
        print(t("cli.r1_forget.ask"), file=sys.stderr)
        return 0
    write(village, fix)
    print(t("cli.r1_forget.written", path=village / "terraform" / "geni" / FIX_FILE), file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
