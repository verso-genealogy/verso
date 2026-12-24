"""What the core reads of a village's own data file, and the helpers a plugin reads its
corpus data with (the rest of it is the plugins').

`<village>/village.toml` holds one village's settings (`village()`), read from the village's
directory itself: the translator is handed a path, and a test's village in a temporary
directory is no village of verso.toml. The core reads `schema`, `[geni]`, the Geni
projects its models take, and `[export]`, which targets emit a fold's derived persons; every other table is an enabled plugin's, parsed by the plugin's
`village_tables` hook (ru: `[census]`, `[timeline]`, `[sheets]`, `[csv]`, `[site]`), and a table no
enabled plugin reads is an unknown key. The corpus's own files (ru: `estates.toml`,
`timeline.toml`) are the plugins' to read, through `corpus_file()`.

A file that is not there is no settings (a new user's library, a test's village);
a file that is there and says something this code does not know is an error naming
the file and the key — a default quietly taken instead would be worse than a stop.
"""
from __future__ import annotations

import tomllib
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from types import MappingProxyType
from typing import Any, Literal

from verso.core import plugins, workspace
from verso.core.workspace import WorkspaceError
from verso.core.messages import t

VILLAGE_FILE = "village.toml"
VILLAGE_SCHEMA = 1

_EMPTY: Mapping[str, str] = MappingProxyType({})

AddressMode = Literal["res_name", "r1"]
ADDRESS_MODES: tuple[AddressMode, ...] = ("res_name", "r1")


class CorpusDataError(WorkspaceError):
    """A corpus data file this code cannot read; the message starts with its path."""


@dataclass(frozen=True)
class Village:
    """A village's settings (`village.toml`); every part optional."""
    projects: tuple[str, ...] = ()                                  # [geni] projects
    project_rules: Mapping[str, str] = field(default=_EMPTY)        # [geni.project_rules]
    # [geni] addresses: what the village's Geni resources are addressed by — "res_name", the label built from names
    # (not written), or "r1", a key built from the records' ids (rule r1).
    addresses: AddressMode = "res_name"
    # [export] derived_persons: the targets that emit the folds' derived persons; None, not written: the default
    # (`verso.core.folds.identity.DERIVED_BY_DEFAULT`).
    derived_persons: tuple[str, ...] | None = None
    # [records] r1_tags: the village's repeats state their tags and its godparents are named by sex in their ids
    # (`verso.core.records.ids.RecordIds.for_village`); not written, False.
    r1_tags: bool = False
    # The enabled plugins' tables, parsed by their hooks, by name; a table not written is absent.
    tables: Mapping[str, Any] = field(default=MappingProxyType({}))

    def table(self, name: str) -> Any:
        """A plugin's table as its hook parsed it; None where the file does not write it."""
        return self.tables.get(name)


# The keys of the core's part of a village.toml, by table ("" is the top level).
VILLAGE_KEYS: dict[str, frozenset[str]] = {
    "": frozenset({"schema", "geni", "export", "records"}),
    "geni": frozenset({"projects", "project_rules", "addresses"}),
    "export": frozenset({"derived_persons"}),
    "records": frozenset({"r1_tags"}),
}


def read_toml(path: Path) -> dict[str, Any]:
    try:
        return tomllib.loads(path.read_text(encoding="utf-8"))
    except tomllib.TOMLDecodeError as e:
        raise CorpusDataError(t("corpus_data.not_toml", path=path, e=e)) from None


def check_keys(path: Path, table: str, data: Mapping[str, Any], allowed: Mapping[str, frozenset[str]]) -> None:
    unknown = sorted(set(data) - allowed[table])
    if unknown:
        raise CorpusDataError(t("corpus_data.unknown_key", path=path, table=table + '.' if table else '', unknown=unknown[0]))


def wrong(path: Path, key: str, expected: object) -> CorpusDataError:
    return CorpusDataError(t("corpus_data.wrong", path=path, key=key, expected=expected))


def table(path: Path, data: Mapping[str, Any], key: str) -> dict[str, Any]:
    value = data.get(key, {})
    if not isinstance(value, dict):
        raise wrong(path, key, t("corpus_data.expected_table"))
    return value  # pyright: ignore[reportUnknownVariableType]


def strings(path: Path, key: str, value: Any) -> tuple[str, ...]:
    if not isinstance(value, list) or not all(isinstance(v, str) for v in value):  # pyright: ignore[reportUnknownVariableType]
        raise wrong(path, key, t("corpus_data.expected_strings"))
    return tuple(value)  # pyright: ignore[reportUnknownArgumentType]


def string(path: Path, key: str, value: Any) -> str:
    if not isinstance(value, str):
        raise wrong(path, key, t("corpus_data.expected_string"))
    return value


def string_map(path: Path, key: str, value: Mapping[str, Any]) -> Mapping[str, str]:
    if not all(isinstance(v, str) for v in value.values()):
        raise wrong(path, key, t("corpus_data.expected_string_values"))
    return MappingProxyType(dict(value))


def check_schema(path: Path, data: Mapping[str, Any], newest: int) -> None:
    schema = data.get("schema")
    if not isinstance(schema, int) or isinstance(schema, bool):
        raise wrong(path, "schema", t("corpus_data.expected_integer"))
    if schema > newest:
        raise CorpusDataError(t("corpus_data.schema_newer", path=path, schema=schema, newest=newest))


def corpus_file(name: str) -> Path | None:
    """`name` in the workspace's `[corpus] dir`; None without a corpus or the file."""
    corpus = workspace.current().corpus_dir
    path = corpus / name if corpus is not None else None
    return path if path is not None and path.is_file() else None


def _plugin_tables() -> tuple[dict[str, Callable[[Path, Mapping[str, Any]], Any]], WorkspaceError | None]:
    """The village.toml tables the enabled plugins read, in the plugins' order; none without a
    workspace — a village read outside one has only the core's part —, and then why."""
    try:
        enabled = plugins.enabled()
    except WorkspaceError as error:
        return {}, error
    out: dict[str, Callable[[Path, Mapping[str, Any]], Any]] = {}
    for plugin in enabled:
        for name, parse in plugin.village_tables.items():
            out.setdefault(name, parse)
    return out, None


def village(village_dir: str | Path) -> Village:
    """The settings of the village at `village_dir` (its `village.toml`); `Village()` without one."""
    path = Path(village_dir) / VILLAGE_FILE
    if not path.is_file():
        return Village()
    data = read_toml(path)
    check_schema(path, data, VILLAGE_SCHEMA)
    hooks, nowhere = _plugin_tables()
    if nowhere is not None and (others := sorted(set(data) - VILLAGE_KEYS[""])):
        raise CorpusDataError(t("corpus_data.no_workspace", path=path, key=others[0], why=nowhere))
    check_keys(path, "", data, {"": VILLAGE_KEYS[""] | frozenset(hooks)})
    geni = table(path, data, "geni")
    check_keys(path, "geni", geni, VILLAGE_KEYS)
    rules = geni.get("project_rules", {})
    if not isinstance(rules, dict):
        raise wrong(path, "geni.project_rules", t("corpus_data.expected_table"))
    projects = strings(path, "geni.projects", geni.get("projects", []))
    project_rules = string_map(path, "geni.project_rules", rules)  # pyright: ignore[reportUnknownArgumentType]
    addresses = geni.get("addresses", "res_name")
    if addresses not in ADDRESS_MODES:
        raise wrong(path, "geni.addresses", t("corpus_data.expected_addresses"))
    export = table(path, data, "export")
    check_keys(path, "export", export, VILLAGE_KEYS)
    derived = (strings(path, "export.derived_persons", export["derived_persons"]) if "derived_persons" in export
               else None)
    records = table(path, data, "records")
    check_keys(path, "records", records, VILLAGE_KEYS)
    r1_tags = records.get("r1_tags", False)
    if not isinstance(r1_tags, bool):
        raise wrong(path, "records.r1_tags", t("corpus_data.expected_boolean"))
    tables = {name: parse(path, table(path, data, name)) for name, parse in hooks.items() if name in data}
    return Village(projects=projects, project_rules=project_rules, addresses=addresses, derived_persons=derived,
                   r1_tags=r1_tags, tables=MappingProxyType(tables))


def addresses_mode(village_dir: str | Path) -> AddressMode:
    """What the village's Geni resources are addressed by (`[geni] addresses` of its village.toml): "res_name"
    where it says nothing."""
    return village(village_dir).addresses
