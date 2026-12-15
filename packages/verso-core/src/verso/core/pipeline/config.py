"""A village's consolidation config — `generate_config_names.py` — read once, by one loader.

Until 0.1.0 seven places imported it, five of them by putting the village on `sys.path`
and importing `generate_config_names`: the module cache then answered every later
village of the process with the first one's config. `load_config` gives each file a
module of its own name, registers it nowhere and compiles it from the source, as
`verso.core.pipeline.load.load_module` does a DSL file.

`consolidation_state_blocks` and `ConsolidationBlock` moved here verbatim from
`verso.ru.cli.generate_tf`: the state-continuity blocks the config generates are read
by the generator and by the consolidation checks alike. What the config folds —
`make_consolidation`, the translator's `Consolidation` — is the plugin's since 0.1.0
(`verso.ru.pipeline.translate`).
"""

from __future__ import annotations

import importlib.machinery
import importlib.util
from pathlib import Path
from typing import Any, NamedTuple

from verso.core import plugins
from verso.core.folds.load import fold_files
from verso.core.folds.model import FoldError
from verso.core.messages import t
from verso.core.targets.geni.layer import GENI_FILE

CONFIG_FILE = "generate_config_names.py"


LEGACY_SUFFIX = ".legacy"


def has_folds(village_dir: str | Path) -> bool:
    """Whether a village writes its folds in the new form: `persons/*.py` or `geni.py`."""
    root = Path(village_dir)
    return bool(fold_files(root)) or (root / GENI_FILE).is_file()


def folds_config(village_dir: str | Path) -> Any:
    """Today's consolidation structures rebuilt from a village's folds and its Geni layer, by the plugin's
    adapter (`FoldRules.legacy_config`): a namespace a reader of `generate_config_names.py` reads as before."""
    rules = plugins.folds()
    if rules is None or rules.legacy_config is None:
        raise plugins.PluginError(plugins.no_folds_message())
    return rules.legacy_config(Path(village_dir))


def load_config(path: Path) -> Any:
    """The config at `path` as a module named after its village's directory, compiled
    from the source and registered nowhere: `sys.modules` and `sys.path` stay as they were.

    A village that writes its folds in the new form (`persons/`, `geni.py`) has no such file, or keeps it as
    `generate_config_names.py.legacy` for the codemod alone: a path of either kind names its village, and its
    folds answer (`folds_config`)."""
    given = Path(path)
    if folds_stand_in(given) is not None:
        return village_config(given.parent)
    resolved = given.resolve()
    if not resolved.is_file():
        raise FileNotFoundError(str(t("consolidation_config.missing", path=path)))
    name = f"generate_config_names__{resolved.parent.name}"
    if importlib.util.spec_from_file_location(name, str(resolved)) is None:
        raise ImportError(str(t("consolidation_config.not_py", path=path)))
    return run_config(resolved, name)


def folds_stand_in(path: str | Path) -> Path | None:
    """The village whose folds answer for a config path — a `generate_config_names.py` that does not exist, or a
    `generate_config_names.py.legacy` — when the village writes its folds (`persons/`, `geni.py`); None when the
    path is the config itself. `load_config` reads by it and the plugin's writers write by it, so a tool reads and
    writes the same place."""
    given = Path(path)
    if not (given.name.endswith(LEGACY_SUFFIX) or (not given.is_file() and given.name == CONFIG_FILE)):
        return None
    return given.parent.resolve() if has_folds(given.parent) else None


def run_config(path: Path, name: str) -> Any:
    """The config file at `path` run as a module named `name`, whatever its suffix: compiled from the source,
    registered nowhere, its `__file__` the file's. `load_config` runs a village's so, and the fold codemod
    (`verso.ru.folds.migrate`) a `generate_config_names.py.legacy` directly, whatever the village holds beside it."""
    spec = importlib.util.spec_from_file_location(
        name, str(path), loader=importlib.machinery.SourceFileLoader(name, str(path)))
    assert spec is not None  # a location and a loader given: always a spec
    module = importlib.util.module_from_spec(spec)
    exec(compile(path.read_bytes(), str(path), "exec"), vars(module))
    return module


def village_config(village_dir: str | Path) -> Any:
    """The village's config: its folds (`folds_config`) where it writes them in the new form, else its
    `generate_config_names.py` (`load_config`), None when it has neither. Both forms at once are refused."""
    path = Path(village_dir) / CONFIG_FILE
    if has_folds(village_dir):
        if path.is_file():
            raise FoldError(None, t("geni_layer.both_forms", village=Path(village_dir).name))
        return folds_config(village_dir)
    return load_config(path) if path.is_file() else None


def config_text(village_dir: str | Path) -> str:
    """The text a village's folds are written in — `persons/*.py` and `geni.py`, or `generate_config_names.py` —
    where a reader looks a res_name up by its spelling (`LooseIndex.is_loose`); empty without any."""
    if has_folds(village_dir):
        return str(getattr(folds_config(village_dir), "__text__", ""))
    path = Path(village_dir) / CONFIG_FILE
    return path.read_text(encoding="utf-8") if path.is_file() else ""


class ConsolidationBlock(NamedTuple):
    """One state-continuity block `profiles_to_consolidate` generates.

    `frm` is the address the block acts on; `canonical` is the entry that
    emitted it. Both matter to `verso.ru.consolidation.stale_moved`, which asks
    whether any address an entry still names survives in terraform state.
    """

    kind: str        # "moved" | "removed"
    frm: str
    canonical: str


def consolidation_state_blocks(gcn) -> list[ConsolidationBlock]:
    """Every `moved` / `removed{destroy=false}` block the config generates, in
    emission order (per entry: the `moved` first, then its `removed`s).

    Split out of `build_moved_consolidated_profiles` so the staleness check
    reads the SAME derivation the generator does rather than re-deriving it —
    the `keeper` fallback and the `adopt_external` removed-only branch are
    exactly the parts that would drift.
    """
    blocks: list[ConsolidationBlock] = []
    for key, entry in getattr(gcn, "profiles_to_consolidate", {}).items():
        if not isinstance(entry, dict) or not entry.get("generate_moved_block"):
            continue
        names = entry.get("profile_names") or []
        if not names:
            continue
        if entry.get("adopt_external"):
            blocks.extend(ConsolidationBlock("removed", n, key) for n in names)
            continue
        keeper = entry.get("keeper") or names[0]
        blocks.append(ConsolidationBlock("moved", keeper, key))
        blocks.extend(ConsolidationBlock("removed", n, key) for n in names if n != keeper)
    return blocks
