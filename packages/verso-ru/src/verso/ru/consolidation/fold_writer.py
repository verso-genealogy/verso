"""Writing a consolidation into a village's person folds: `persons/*.py` and `geni.py`.

The writers of the consolidation tools — `verso detector --write`, `tree-conflicts --write`,
`conflict-capture --write` and `stale-moved --prune` — wrote their decision into `generate_config_names.py`. A village
that writes its folds has no such file: there the same decision goes into the folds, the way a fold is written by
hand —

- res_names folded into a person (`write_folds`): a `mention` for each persona that mints one of them (an `implied`
  for a household's unrecorded head) in the person's `person(…)` call, in `persons/<surname>.py`, and the res_names
  at the end of its `geni(…)` entry's `legacy`, with `moved=True`;
- an external contributor's value kept (`add_additional_info`): a `GeniProfile(about=…)` at the end of the person's
  `geni(…)` `additional_info`;
- an applied fold's state blocks retired (`prune_moved`): `moved=` and `keeper=` taken off its `geni(…)` entry.

A village addressed by its records' ids (`[geni] addresses = "r1"`) folds by its `legacy` strings while one stands, and
the writer writes them there as above. A fold is named there as a plan of the village names its profiles, by their
keys — a mention's id (`r1:…`), a household's implied head `<household>/head`, a person's id — or by res_names, and a
key is read as the res_name its profile is minted with. Once no `legacy` string stands the village folds by its
persons' mentions (`legacy_config.legacy_stands`), and the writer writes no `legacy`:

- a new fold is its mentions and a `geni(…)` entry with `keeper=` and `moved=True`: the keeper is the id of the
  survivor's mention — the profile the state holds that the fold keeps: the fold's key where it names one, else the
  one profile of the person carried or of the fold; a new person's id is its survivor's name as the folds' ids are made
  (`verso.ru.folds.rules.slug_of`, the slug of its mention), numbered where it is taken — by a person, as the key a
  pending `moved` of `terraform/geni/_moved_*.tf` leads out of (a rename not applied), or as a profile's key the state
  holds (a person struck while its profile lives: `write_folds(held=)`, which `tree-conflicts --write` reads from
  `terraform state pull`; a caller with no state: the keys the tree on disk declares, `foreach.keys_declared`, which
  miss a person struck after the tree was last generated) —, never a res_name stripped;
- a fold extended gets the mentions, `moved=True` where it is not pending, and keeps its keeper; where it has none and
  is of two profiles or more after (a fold that `verso generate-tf` refuses without one), the keeper written is the
  survivor the fold's key names, else of a pending fold its one profile, else (a fold applied: its profile is the
  person's key) the first of its own mentions, whose profile the state no longer holds — its `moved` does nothing;
- a person with no `geni(…)` entry keeps its id, which is no key of its profile there;
- what cannot be decided — two profiles and no survivor named, none at all, a survivor with no name to make an id of
  (a household's implied head), a person with a `geni(…)` entry absorbed (its profile is keyed by its id) — is a
  note, never a guess.

The edits are made in the files' text where `ast` finds the call, so every comment stays. Afterwards the folds are
loaded again (what `verso folds-check` checks without `--translate`); if they do not load, the files are restored and
the load errors returned. `verso folds-check --village <v> --translate` is still the check before a commit.

A fold is never written in a shape Terraform refuses or that would lose data:

- the person a res_name already belongs to joins the fold whole when it carries nothing of its own — a person with
  no `geni(…)` entry, or one the caller names in `absorb` (the canonical a Geni merge folded into another) — and the
  fold is refused when that person has options (`name=`, `known=`, `fixed=`, `reject=`, or Geni-side ones);
- a person whose own res_name is its resource (a person keyed by a record's res_name) cannot keep that id under
  `moved=True`: `moved { from = X  to = X }` is an error ("Redundant move statement"). Such a fold is written under
  a new id with the old res_name first in `legacy`, so it is the keeper; for a person that already has a `geni(…)`
  entry the fold is refused instead, since other files may name that id.
"""
from __future__ import annotations

import ast
import re
from collections import Counter
from collections.abc import Callable, Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from functools import cached_property
from pathlib import Path
from typing import Any

from verso.core.corpus_data import addresses_mode
from verso.core.folds.index import IdIndex
from verso.core.folds.model import FoldError, FoldErrors, Folds, Implied, Mention
from verso.core import ratchet
from verso.core.records.ids import ID_SCHEME, RecordIds
from verso.core.targets.geni.layer import GENI_FILE
from verso.ru.folds.text import file_of, q
from verso.ru.targets.geni.batches import UnreadBlock, left_keys
from verso.ru.targets.geni.translator.foreach import keys_declared
from verso.ru.messages import t

PERSONS_DIR = "persons"
PERSONS_MODULE = "verso.ru.dsl.persons"
GENI_MODULE = "verso.core.targets.geni"
LAYER_MODULE = "verso.core.targets.geni.layer"


class Refused(Exception):
    """A fold the writer will not write; its message says why, for a human."""


# ── text: a fold file's calls, found by `ast`, edited in place ─────────────────────────────────────────────────

def _lines(text: str) -> list[str]:
    """The lines of a source as `ast` counts them — split at "\\n" alone, each with its end."""
    parts = text.split("\n")
    return [p + "\n" for p in parts[:-1]] + ([parts[-1]] if parts[-1] else [])


def _offset(text: str, line: int, col: int) -> int:
    """The character offset of `ast`'s position (line, UTF-8 byte column) in `text`."""
    lines = _lines(text)
    start = sum(len(x) for x in lines[:line - 1])
    here = lines[line - 1] if line - 1 < len(lines) else ""
    return start + len(here.encode("utf-8")[:col].decode("utf-8"))


def _start(text: str, node: ast.AST) -> int:
    return _offset(text, node.lineno, node.col_offset)  # pyright: ignore[reportAttributeAccessIssue]


def _end(text: str, node: ast.AST) -> int:
    return _offset(text, node.end_lineno, node.end_col_offset)  # pyright: ignore[reportAttributeAccessIssue]


def _column(text: str, node: ast.AST) -> int:
    at = _start(text, node)
    return at - (text.rfind("\n", 0, at) + 1)


def _splice(text: str, start: int, end: int, new: str) -> str:
    return text[:start] + new + text[end:]


def calls(text: str, func: str) -> dict[str, tuple[ast.stmt, ast.Call]]:
    """The top-level calls `func("key", …)` of a source, by key (the first where a key is written twice)."""
    out: dict[str, tuple[ast.stmt, ast.Call]] = {}
    for stmt in ast.parse(text).body:
        call = stmt.value if isinstance(stmt, ast.Expr) else None
        if (isinstance(call, ast.Call) and isinstance(call.func, ast.Name) and call.func.id == func and call.args
                and isinstance(call.args[0], ast.Constant) and isinstance(call.args[0].value, str)):
            out.setdefault(call.args[0].value, (stmt, call))
    return out


def _keyword(call: ast.Call, name: str) -> ast.keyword | None:
    return next((k for k in call.keywords if k.arg == name), None)


def _items(call: ast.Call) -> list[ast.expr | ast.keyword]:
    """A call's arguments and keywords, in the order written."""
    items: list[ast.expr | ast.keyword] = [*call.args, *call.keywords]
    return sorted(items, key=lambda n: (n.lineno, n.col_offset))


def _insert_after(text: str, node: ast.AST, pad: str, items: Sequence[str]) -> str:
    """`items` (source), one to a line at `pad`, after `node` in an argument list. A comment after `node` on its line
    is the node's: the items go on the lines after it."""
    at = _end(text, node)
    eol = text.find("\n", at)
    eol = len(text) if eol < 0 else eol
    trailing = re.fullmatch(r"\s*(,?)\s*#.*", text[at:eol])
    if trailing is None:
        return _splice(text, at, at, "".join(f",\n{pad}{i}" for i in items))
    if not trailing.group(1):
        text = _splice(text, at, at, ",")
        eol += 1
    return _splice(text, eol, eol, "".join(f"\n{pad}{i}," for i in items))


def append_args(text: str, call: ast.Call, args: Sequence[str]) -> str:
    """`args` (source) after a call's last positional argument, one to a line, under its second argument."""
    if not args:
        return text
    pad = " " * _column(text, call.args[1] if len(call.args) > 1 else call.args[0])
    return _insert_after(text, call.args[-1], pad, args)


def extend_list(text: str, call: ast.Call, name: str, items: Sequence[str]) -> str:
    """`items` (source) at the end of the call's list keyword `name`; the keyword is added if the call lacks it."""
    if not items:
        return text
    kw = _keyword(call, name)
    if kw is None:
        at = _end(text, _items(call)[-1])
        return _splice(text, at, at, f", {name}=[{', '.join(items)}]")
    if not isinstance(kw.value, ast.List):
        raise Refused(f"`{name}=` is not a list written out")
    if not kw.value.elts:
        at = _start(text, kw.value) + 1
        return _splice(text, at, at, ", ".join(items))
    return _insert_after(text, kw.value.elts[-1], " " * _column(text, kw.value.elts[0]), items)


def set_keyword(text: str, call: ast.Call, name: str, value: str) -> str:
    """The call's keyword `name` set to `value` (source): its value replaced, or the keyword added at the end."""
    kw = _keyword(call, name)
    if kw is not None:
        return _splice(text, _start(text, kw.value), _end(text, kw.value), value)
    at = _end(text, _items(call)[-1])
    return _splice(text, at, at, f", {name}={value}")


def replace_node(text: str, node: ast.AST, new: str) -> str:
    """The source with one node written as `new`, where it stands."""
    return _splice(text, _start(text, node), _end(text, node), new)


def append_keyword(text: str, call: ast.Call, name: str, value: str) -> str:
    """A keyword the call lacks, on a line of its own after its last argument, under its second."""
    pad = " " * _column(text, call.args[1] if len(call.args) > 1 else call.args[0])
    return _insert_after(text, _items(call)[-1], pad, [f"{name}={value}"])


def drop_keyword(text: str, call: ast.Call, name: str) -> str:
    """The call without its keyword `name`. A comment after the argument before it stays."""
    kw = _keyword(call, name)
    return text if kw is None else drop_item(text, call, kw)


def drop_item(text: str, call: ast.Call, kw: ast.expr | ast.keyword) -> str:
    """The call without one of its arguments, not the first. A comment after the argument before it stays."""
    items = _items(call)
    i = next(n for n, item in enumerate(items) if item is kw)
    start, end = _start(text, kw), _end(text, kw)
    line = text.rfind("\n", 0, start) + 1
    eol = text.find("\n", end)
    eol = len(text) if eol < 0 else eol
    if not text[line:start].strip() and re.fullmatch(r"\s*,?\s*", text[end:eol]):
        return _splice(text, line, min(eol + 1, len(text)), "")   # alone on its line: the line goes
    if i + 1 < len(items):
        if text.find("\n", end, _start(text, items[i + 1])) < 0:
            return _splice(text, start, _start(text, items[i + 1]), "")   # the next on its line
        return _splice(text, _end(text, items[i - 1]), end, "")  # after the previous, on its line
    before = _end(text, items[i - 1])
    if "#" in text[before:_start(text, kw)]:
        line = text.rfind("\n", 0, _start(text, kw)) + 1
        return _splice(text, line, _end(text, kw), "")
    return _splice(text, before, _end(text, kw), "")


def remove_statement(text: str, stmt: ast.stmt) -> str:
    """The source without one statement's lines; the comments above it stay, a blank line is not doubled."""
    lines = _lines(text)
    a, b = stmt.lineno - 1, stmt.end_lineno or stmt.lineno
    del lines[a:b]
    if 0 < a < len(lines) and not lines[a].strip() and not lines[a - 1].strip():
        del lines[a]
    return "".join(lines)


def trim_import(text: str, module: str, before: str) -> str:
    """The source without the names of its one-line `from module import …` that `before`, the same file before an edit,
    called and `text` calls no more; without the statement where none is left."""
    for stmt in ast.parse(text).body:
        if not (isinstance(stmt, ast.ImportFrom) and stmt.module == module and not stmt.level
                and stmt.end_lineno == stmt.lineno):
            continue
        gone = {a.name for a in stmt.names if a.asname is None and _used(before, [a.name]) and not _used(text, [a.name])}
        kept = [f"{a.name} as {a.asname}" if a.asname else a.name for a in stmt.names if a.name not in gone]
        if not gone:
            return text
        if not kept:
            return remove_statement(text, stmt)
        return _splice(text, _start(text, stmt), _end(text, stmt), f"from {module} import {', '.join(kept)}")
    return text


def append_statement(text: str, src: str) -> str:
    return (text.rstrip("\n") + "\n\n" + src + "\n") if text.strip() else src + "\n"


def ensure_import(text: str, module: str, names: Iterable[str]) -> str:
    """`from module import …` holding `names`: the statement extended, or added after the last import (after the
    leading comments where there is none)."""
    wanted = set(names)
    if not wanted:
        return text
    tree = ast.parse(text)
    for stmt in tree.body:
        if isinstance(stmt, ast.ImportFrom) and stmt.module == module and not stmt.level:
            have = {a.name for a in stmt.names}
            if wanted <= have:
                return text
            if stmt.end_lineno != stmt.lineno:   # written over lines, maybe with comments: a line of its own after it
                at = _end(text, stmt)
                return _splice(text, at, at, f"\nfrom {module} import {', '.join(sorted(wanted - have))}")
            parts = {a.name: f"{a.name} as {a.asname}" if a.asname else a.name for a in stmt.names}
            parts.update({n: n for n in wanted - have})
            line = f"from {module} import {', '.join(parts[n] for n in sorted(parts))}"
            return _splice(text, _start(text, stmt), _end(text, stmt), line)
    line = f"from {module} import {', '.join(sorted(wanted))}"
    imports = [s for s in tree.body if isinstance(s, ast.Import | ast.ImportFrom)]
    if imports:
        at = _end(text, imports[-1])
        return _splice(text, at, at, "\n" + line)
    lines = _lines(text)
    i = 0
    while i < len(lines) and lines[i].lstrip().startswith("#"):
        i += 1
    return "".join(lines[:i]) + line + "\n" + "".join(lines[i:])


def _used(text: str, names: Iterable[str]) -> list[str]:
    return [n for n in names if re.search(rf"\b{n}\(", text)]


# ── the village as translated: which personas mint each res_name ───────────────────────────────────────────────

@dataclass
class VillageMap:
    """What a translation of the village mints: the personas of each res_name, a household head's stub."""
    personas: dict[str, list[str]] = field(default_factory=dict[str, list[str]])   # res_name → persona ids
    heads: dict[str, list[tuple[str, str]]] = field(default_factory=dict[str, list[tuple[str, str]]])  # → (record, pin)
    minted: dict[str, str] = field(default_factory=dict[str, str])                 # persona id → res_name
    stub: dict[str, str] = field(default_factory=dict[str, str])                   # record id → its head's res_name
    slug: dict[str, str] = field(default_factory=dict[str, str])
    surname: dict[str, str] = field(default_factory=dict[str, str])

    def mints(self, res_name: str) -> bool:
        return res_name in self.personas or res_name in self.heads


def village_map(village: Path) -> VillageMap:
    """The village translated as `verso folds-check --translate` translates it, read for its res_names."""
    from verso.ru.pipeline.translate import translate_village

    ids = RecordIds.for_village(village)
    gen, _ = translate_village(village, ids=ids, lists=ratchet.village_lists(village))
    return minted_map(gen, ids)


def minted_map(gen: Any, ids: RecordIds) -> VillageMap:
    """What `gen`, a village's finished translation, minted, by the ids of its records."""
    from verso.core.folds.index import persona_slots
    from verso.core.records.ids import records_of
    from verso.ru.folds.rules import implies, slug_of

    out = VillageMap()
    for _, record_set in gen.fed_sources:
        for record in records_of(record_set):
            try:
                record_id = ids(record)
            except KeyError:
                continue
            stub = gen.stub_minted_for(record)
            if stub is not None:
                out.heads.setdefault(stub, []).append((record_id, implies(record).get("head", "")))
                out.stub[record_id] = stub
            for role, slot, who in persona_slots(record):
                minted = gen.profile_minted_for(who)
                if minted is None:
                    continue
                pid = ids.persona(record, role, slot)
                out.personas.setdefault(minted, []).append(pid)
                out.minted[pid] = minted
                out.slug[pid] = slug_of(record, role, slot, who)
                out.surname[pid] = who.last_name_modern or getattr(who, "birth_last_name_modern", None) or ""
    return out


# ── the folds as read, kept current while a write edits them ───────────────────────────────────────────────────

def _head(record: str) -> str:
    return f"{record}#head"


@dataclass
class _Person:
    file: str
    mentions: list[Mention | Implied]
    options: bool


@dataclass
class _Entry:
    legacy: list[str]
    keeper: str | None
    moved: bool
    options: bool          # anything a fold would lose: additional_info, override, places, adopt_external, lifecycle
    adopt_external: bool = False


@dataclass
class _State:
    persons: dict[str, _Person]
    entries: dict[str, _Entry]
    owner: dict[str, str]  # persona id, or `<record>#head`, → the person that mentions it
    folds: Folds           # as read, before any edit


def read_state(village: Path) -> _State:
    """The village's persons and Geni entries, as loaded (a write starts from folds that load)."""
    from verso.core.folds.load import read_folds
    from verso.core.targets.geni.layer import read_geni_layer
    folds, errors = read_folds(village)
    if errors:
        raise FoldErrors(errors)
    persons: dict[str, _Person] = {}
    owner: dict[str, str] = {}
    for p in folds.persons:
        persons[p.id] = _Person(p.site.path if p.site is not None else f"{PERSONS_DIR}/?.py", list(p.mentions),
                                any(bool(value) for value in p.options.values()))  # the call passes every option
        for m in p.mentions:
            owner[m.id if isinstance(m, Mention) else _head(m.record)] = p.id
    entries: dict[str, _Entry] = {}
    if (village / GENI_FILE).is_file():
        layer, errors = read_geni_layer(village)
        if errors:
            raise FoldErrors(errors)
        for e in layer.entries:
            entries[e.person] = _Entry(list(e.legacy), e.keeper, e.moved, bool(
                e.additional_info or e.override is not None or e.places or e.adopt_external
                or e.lifecycle_ignore_changes), e.adopt_external)
    return _State(persons, entries, owner, folds)


def persons_header(village: Path) -> str:
    """The first line of a persons file the writer makes."""
    return f"# {village.name}: person folds.\n"


def geni_header(village: Path) -> str:
    """The first line of a `geni.py` the writer makes."""
    return f"# {village.name}: the Geni side of the folds — never published.\n"


def mention_src(m: Mention | Implied) -> str:
    if isinstance(m, Mention):
        return f"mention({q(m.id)}, {q(m.slug)})"
    return f"implied({q(m.record)}, {q(m.role)}, {q(m.pin)})"


def _list_src(items: Sequence[str], pad: str) -> str:
    inline = "[" + ", ".join(q(x) for x in items) + "]"
    if len(inline) <= 80:
        return inline
    return "[" + f",\n{pad} ".join(q(x) for x in items) + "]"


def person_src(key: str, mentions: Sequence[Mention | Implied]) -> str:
    pad = " " * len("person(")
    return f"person({q(key)},\n" + ",\n".join(pad + mention_src(m) for m in mentions) + ")"


def geni_src(key: str, legacy: Sequence[str] | None, options: Sequence[str] = ("moved=True",)) -> str:
    """A `geni(…)` entry: its `legacy` (None: none, a fold by mentions), then `options`."""
    pad = " " * len("geni(")
    args = [*([] if legacy is None else [f"legacy={_list_src(legacy, pad + ' ' * len('legacy='))}"]), *options]
    return f"geni({q(key)}" + "".join(f",\n{pad}{a}" for a in args) + ")"


# ── the files, edited in memory, written all at once or not at all ─────────────────────────────────────────────

class _Files:
    def __init__(self, village: Path) -> None:
        self.village = village
        self.text: dict[str, str] = {}
        self.original: dict[str, str | None] = {}

    def get(self, rel: str) -> str:
        if rel not in self.text:
            path = self.village / rel
            self.original[rel] = path.read_text(encoding="utf-8") if path.is_file() else None
            self.text[rel] = self.original[rel] or ""
        return self.text[rel]

    def set(self, rel: str, text: str) -> None:
        self.get(rel)
        self.text[rel] = text

    def changed(self) -> list[str]:
        return sorted(r for r, t in self.text.items() if t != (self.original[r] or ""))

    def write(self) -> None:
        for rel in self.changed():
            path = self.village / rel
            if not self.text[rel]:          # nothing left of it (`fold_decisions`)
                path.unlink(missing_ok=True)
                continue
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(self.text[rel], encoding="utf-8")

    def undo(self) -> None:
        for rel in self.changed():
            path = self.village / rel
            original = self.original[rel]
            if original is None:
                path.unlink(missing_ok=True)
            else:
                path.write_text(original, encoding="utf-8")


def load_errors(village: Path, index: IdIndex | None = None) -> list[str]:
    """The folds and the Geni layer loaded as `verso folds-check` loads them without `--translate` (a keyed village's
    as its translation reads them: neither by `legacy` and by mentions at once, no mention claimed twice). `index`: the village's, where the caller has it."""
    from verso.core.pipeline.folds import village_identity
    from verso.core.targets.geni.layer import load_geni_layer
    from verso.ru.targets.geni.legacy_config import build, fold_text
    try:
        identity = village_identity(village, index=index)
        if (village / GENI_FILE).is_file():
            layer = load_geni_layer(village, identity.folds)
            build(identity.folds, layer, fold_text(village, identity.folds, layer),
                  by_mentions=addresses_mode(village) == "r1")
    except FoldErrors as error:
        return [str(e) for e in error.errors]
    except FoldError as error:
        return [str(error)]
    return []


@dataclass
class Written:
    """What a write did: the source of each person it wrote, the files it changed, what it would not write (for a
    human), and the load errors that undid it."""
    persons: dict[str, str] = field(default_factory=dict[str, str])
    files: list[str] = field(default_factory=list[str])
    notes: list[str] = field(default_factory=list[str])
    errors: list[str] = field(default_factory=list[str])
    status: dict[str, str] = field(default_factory=dict[str, str])


def _finish(village: Path, files: _Files, out: Written, index: IdIndex | None = None) -> Written:
    if not files.changed():
        return out
    files.write()
    errors = load_errors(village, index)
    if errors:
        files.undo()
        out.errors = errors
        out.persons.clear()
        return out
    out.files = files.changed()
    return out


# ── folds ──────────────────────────────────────────────────────────────────────────────────────────────────────

# A record's res_name: its date (`_1850_03_04_`, or a list's year `_1917_`) before the name, the record after it —
# a metric book's (`_mk_births_7_father`), a census's (`_rs_4_1_…`, `_ir_51_3_…`), an external source's
# (`_ext_gwar_1_external`), a name list's (`_list_1_listed`).
_DATE = re.compile(r"^_\d{4}(?:_\d{2}_\d{2})?_")
_RECORD = re.compile(r"_(?:mk_[a-z]+|rs|ir|ext_[a-z]+|list)_\d.*$")


class _Writer:
    def __init__(self, village: Path, vmap: VillageMap, absorb: Collection[str], reserved: Collection[str] = (),
                 held: Collection[str] | None = None) -> None:
        self.reserved = set(reserved)   # the batch's keys: another fold of the batch may take any of them
        self.village = village
        self.vm = vmap
        self.absorb = set(absorb)
        self.tree = True                # whether a profile on Geni is to be kept (`fold_drafts`)
        self.state = read_state(village)
        self.files = _Files(village)
        # A keyed village reads a fold's keys as res_names; once no `legacy` stands it folds by the mentions.
        self.keyed = addresses_mode(village) == "r1"
        self.by_mentions = self.keyed and not any(e.legacy for e in self.state.entries.values())
        self.live = set[str]()
        # The profiles' keys the state holds (`held`, its caller's), else those the tree on disk declares: a person
        # struck whose profile is live — declared again by a new person of its id, it would take that one's data.
        if self.keyed:
            self.live |= set(held) if held is not None else keys_declared(village / "terraform" / "geni")

    @cached_property
    def left(self) -> set[str]:
        """The keys a pending `moved` leads out of: a person's id declared again there, Terraform refuses the plan.
        `Refused` for a block of a hand batch that cannot be read: it may lead out of the id chosen."""
        try:
            return left_keys(self.village / "terraform" / "geni") if self.keyed else set[str]()
        except UnreadBlock as error:
            raise Refused(str(error)) from None

    # a keyed village's names
    def res_of(self, name: str) -> str | None:
        """The res_name a key's profile is minted with: a mention's id, a household's implied head (`<household>/head`);
        None for what is no such key (a res_name, a person's id)."""
        if not self.keyed or not name.startswith(f"{ID_SCHEME}:"):
            return None
        if name in self.vm.minted:
            return self.vm.minted[name]
        record, _, role = name.rpartition("/")
        return self.vm.stub.get(record) if role == "head" else None

    def profile_key(self, res_name: str) -> str:
        """The key of the profile a res_name is minted as (`GeniKeys.minted_key`): its first persona's id, a household
        head's `<household>/head`."""
        personas = self.vm.personas.get(res_name)
        return personas[0] if personas else f"{self.vm.heads[res_name][0][0]}/head"

    def profiles(self, mentions: Iterable[Mention | Implied]) -> list[str]:
        """The res_names of the profiles `mentions` are minted as, each once, in their order (dormant ones aside)."""
        out: list[str] = []
        for m in mentions:
            name = self.vm.minted.get(m.id) if isinstance(m, Mention) else self.vm.stub.get(m.record)
            if name is not None and name not in out:
                out.append(name)
        return out

    def keeper(self, person: str, candidates: Sequence[str]) -> str:
        """The keeper of a fold by mentions: the key of its one candidate profile (res_names); refused for none or two."""
        if not candidates:
            raise Refused(str(t("folds.writer.no_survivor", person=person)))
        if len(candidates) > 1:
            raise Refused(str(t("folds.writer.two_survivors", person=person,
                                keys=", ".join(self.profile_key(c) for c in candidates))))
        return self.profile_key(candidates[0])

    # what a res_name is
    def found(self, res_name: str) -> list[Mention | Implied]:
        """The mentions of every persona that mints `res_name`, and of every household head it is the stub of."""
        nameless = [pid for pid in self.vm.personas.get(res_name, []) if not self.vm.slug.get(pid)]
        if nameless:   # a mention's slug guards its id: a persona the record does not name has none
            raise Refused(f"{res_name}: {nameless[0]} has no name for a mention to carry — fold it by hand")
        out: list[Mention | Implied] = [Mention(pid, self.vm.slug[pid]) for pid in self.vm.personas.get(res_name, [])]
        out += [Implied(record, "head", pin) for record, pin in self.vm.heads.get(res_name, [])]
        return out

    def owner(self, m: Mention | Implied) -> str | None:
        return self.state.owner.get(m.id if isinstance(m, Mention) else _head(m.record))

    def resources(self, key: str) -> list[str]:
        """The res_names a person's mentions mint now (its resource, for a person with no `geni(…)` entry)."""
        out: set[str] = set()
        for m in self.state.persons[key].mentions:
            name = self.vm.minted.get(m.id) if isinstance(m, Mention) else self.vm.stub.get(m.record)
            if name is not None:
                out.add(name)
        return sorted(out)

    def fresh(self, res_name: str) -> str:
        """A new person id for a fold keyed by a record's res_name: the name without its date and record parts — in a
        village folding by its mentions, the slug of the survivor's mention (`slug_of`: the folds' ids' rule)."""
        if self.by_mentions:
            personas = self.vm.personas.get(res_name) or []
            base = self.vm.slug.get(personas[0], "") if personas else ""
            if not base:                     # a household head's stub names no one
                raise Refused(str(t("folds.writer.nameless", key=self.profile_key(res_name))))
        else:
            base = _RECORD.sub("", _DATE.sub("", res_name)).strip("_")
        if not self.by_mentions and base in ("", "unknown"):   # a household head's stub names no one: its record part
            base = _DATE.sub("", res_name).strip("_") or res_name.strip("_")
        taken = (set(self.state.persons) | set(self.state.entries) | set(self.vm.personas) | set(self.vm.heads)
                 | self.reserved | self.left | self.live)
        key, n = base, 2
        while key in taken:
            key, n = f"{base}_{n}", n + 1
        return key

    # one fold
    def fold(self, key: str, names: Iterable[str]) -> tuple[str, str]:
        key = self.res_of(key) or key
        names = {self.res_of(n) or n for n in names}
        st = self.state
        target = key
        survivor: str | None = None          # the res_name of the profile the fold keeps, where its key names one
        if key not in st.persons and self.vm.mints(key):
            # A record's res_name as the key — a survivor no fold names yet: its personas are the fold's, and a
            # person that holds them already is the one the fold extends.
            survivor = key
            names.add(key)
            owners = {o for m in self.found(key) if (o := self.owner(m)) is not None}
            if len(owners) > 1:
                raise Refused(f"{key}: its personas belong to {', '.join(sorted(owners))}")
            if owners:
                target = owners.pop()
        legacy: list[str] = []
        new: list[Mention | Implied] = []
        take: set[str] = set()
        for s in sorted(names):
            found = self.found(s)
            if not found:
                if s in st.persons and s != target and (s not in st.entries or s in self.absorb):
                    take.add(s)
                    continue
                raise Refused(f"{s}: no record mints it")
            for m in found:
                o = self.owner(m)
                if o is None:
                    new.append(m)
                elif o != target:
                    if o in st.entries and o not in self.absorb:
                        raise Refused(f"{s}: already folded into {o}")
                    take.add(o)
            legacy.append(s)
        for o in sorted(take):
            if st.persons[o].options or (o in st.entries and st.entries[o].options):
                raise Refused(f"{o}: it has options a fold would lose — merge it by hand")
            if self.by_mentions and o in st.entries:
                raise Refused(str(t("folds.writer.absorbed_entry", person=o)))
            if o in st.entries:
                legacy += st.entries[o].legacy
            else:
                legacy += self.resources(o)
        legacy = list(dict.fromkeys(legacy))

        own: list[str] = []
        if target in st.entries:
            e = st.entries[target]
            if not self.by_mentions and (target in e.legacy or target in legacy):
                # Under moved=True its own name is the `moved` from itself (an error) or a `removed` of a resource
                # still in the configuration (an error too).
                raise Refused(f"{target} keeps its own res_name in its legacy, and Terraform refuses the state "
                              f"blocks moved=True gives it — fold it by hand under a new id")
            keeper = self._extended_keeper(target, survivor, new, take) if self.by_mentions else None
            return self._extend(target, legacy, new, take, keeper)
        if target in st.persons:
            own = self.resources(target)
            if target in own and not self.by_mentions:   # by mentions a person's id is no key of a record's profile
                take.add(target)
                target = self.fresh(target)
        elif target in names:
            own = [target]
            target = self.fresh(target)
        rest = sorted(s for s in legacy if s not in own)
        moved = [m for o in sorted(take) for m in st.persons[o].mentions]
        keeper: str | None = None
        if self.by_mentions and self.tree:              # with no Geni tree there is no profile to keep
            if survivor is not None:
                candidates = [survivor]
            elif target in st.persons:
                candidates = self.profiles(st.persons[target].mentions)     # the person carried keeps its profile
            else:
                candidates = self.profiles(new + moved)
            keeper = self.keeper(target, candidates)
        if target in st.persons:
            return self._carry(target, own + rest, new + moved, take, keeper)
        return self._create(target, own + rest, new + moved, take, keeper)

    def _extended_keeper(self, target: str, survivor: str | None, new: list[Mention | Implied], take: set[str]
                         ) -> str | None:
        """The keeper a fold by mentions extended writes: none where it keeps one, or needs none (adopted, of one
        profile after); else the survivor its key names, of a pending fold its one profile, of an applied fold (its
        profile is the person's key) its first."""
        st = self.state
        e = st.entries[target]
        old = self.profiles(st.persons[target].mentions)
        after = self.profiles([*st.persons[target].mentions, *new, *(m for o in sorted(take)
                                                                     for m in st.persons[o].mentions)])
        if not self.tree or e.keeper is not None or e.adopt_external or len(after) < 2:
            return None
        if survivor is not None and survivor in old:
            return self.profile_key(survivor)
        return self.keeper(target, old if e.moved else old[:1])

    def _drop(self, take: set[str]) -> None:
        st = self.state
        for o in sorted(take):
            rel = st.persons[o].file
            text = self.files.get(rel)
            stmt, _ = calls(text, "person")[o]
            self.files.set(rel, remove_statement(text, stmt))
            if o in st.entries:
                text = self.files.get(GENI_FILE)
                stmt, _ = calls(text, "geni")[o]
                self.files.set(GENI_FILE, remove_statement(text, stmt))
                del st.entries[o]
            for m in st.persons.pop(o).mentions:
                st.owner.pop(m.id if isinstance(m, Mention) else _head(m.record), None)

    def _mention_in(self, rel: str, key: str, mentions: Sequence[Mention | Implied]) -> None:
        text = self.files.get(rel)
        _, call = calls(text, "person")[key]
        text = append_args(text, call, [mention_src(m) for m in mentions])
        self.files.set(rel, ensure_import(text, PERSONS_MODULE, _used(text, ("implied", "mention"))))
        person = self.state.persons[key]
        person.mentions += mentions
        for m in mentions:
            self.state.owner[m.id if isinstance(m, Mention) else _head(m.record)] = key

    def _extend(self, key: str, legacy: list[str], new: list[Mention | Implied], take: set[str],
                keeper: str | None = None) -> tuple[str, str]:
        """A person with a `geni(…)` entry: the mentions after its own, the res_names at the end of its legacy (by
        mentions: none, and `keeper` where one is to be written)."""
        e = self.state.entries[key]
        added = [] if self.by_mentions else [s for s in legacy if s not in e.legacy]
        moved = [m for o in sorted(take) for m in self.state.persons[o].mentions]
        self._drop(take)
        self._mention_in(self.state.persons[key].file, key, new + moved)
        text = self.files.get(GENI_FILE)
        _, call = calls(text, "geni")[key]
        text = extend_list(text, call, "legacy", [q(s) for s in added])
        if not e.moved and self.tree:
            _, call = calls(text, "geni")[key]
            text = set_keyword(text, call, "moved", "True")
        if keeper is not None and self.tree:
            _, call = calls(text, "geni")[key]
            text = set_keyword(text, call, "keeper", q(keeper))
            e.keeper = keeper
        self.files.set(GENI_FILE, text)
        e.legacy += added
        e.moved = True
        return key, "extended"

    def _carry(self, key: str, legacy: list[str], mentions: list[Mention | Implied], take: set[str],
               keeper: str | None = None) -> tuple[str, str]:
        """A person with no `geni(…)` entry: the mentions after its own, and an entry naming its res_names (by
        mentions: its keeper)."""
        self._drop(take)
        self._mention_in(self.state.persons[key].file, key, mentions)
        self._geni(key, legacy, keeper)
        return key, "carried"

    def _create(self, key: str, legacy: list[str], mentions: list[Mention | Implied], take: set[str],
                keeper: str | None = None) -> tuple[str, str]:
        self._drop(take)
        surnames = Counter(self.vm.surname.get(m.id, "") for m in mentions if isinstance(m, Mention))
        surnames.pop("", None)
        rel = f"{PERSONS_DIR}/{file_of(surnames.most_common(1)[0][0] if surnames else '')}.py"
        text = self.files.get(rel)
        if not text.strip():
            text = persons_header(self.village)
        text = append_statement(text, person_src(key, mentions))
        self.files.set(rel, ensure_import(text, PERSONS_MODULE, _used(text, ("implied", "mention", "person"))))
        self.state.persons[key] = _Person(rel, list(mentions), False)
        for m in mentions:
            self.state.owner[m.id if isinstance(m, Mention) else _head(m.record)] = key
        self._geni(key, legacy, keeper)
        return key, "created"

    def _geni(self, key: str, legacy: list[str], keeper: str | None = None) -> None:
        """A new `geni(…)` entry, `moved=True`: its `legacy`, or by mentions none and its `keeper`."""
        text = self.files.get(GENI_FILE)
        if not text.strip():
            text = geni_header(self.village)
        if self.by_mentions:
            options = (f"keeper={q(keeper or '')}", "moved=True") if self.tree else ()
            text = append_statement(text, geni_src(key, None, options))
            legacy = []
        else:
            text = append_statement(text, geni_src(key, legacy))
        self.files.set(GENI_FILE, ensure_import(text, LAYER_MODULE, ["geni"]))
        self.state.entries[key] = _Entry(list(legacy), keeper, True, False)

    def source(self, key: str) -> str:
        """The person's `person(…)` and `geni(…)` as they now read."""
        out = []
        p = self.state.persons.get(key)
        if p is not None:
            text = self.files.get(p.file)
            stmt, _ = calls(text, "person")[key]
            out.append(f"# {p.file}\n" + (ast.get_source_segment(text, stmt) or ""))
        text = self.files.get(GENI_FILE)
        found = calls(text, "geni").get(key)
        if found is not None:
            out.append(f"# {GENI_FILE}\n" + (ast.get_source_segment(text, found[0]) or ""))
        return "\n".join(out)


def write_folds(village: Path, entries: Mapping[str, Iterable[str]], *, absorb: Collection[str] = (),
                vmap: VillageMap | None = None, held: Collection[str] | None = None) -> Written:
    """Each entry's res_names (in a keyed village: keys too) folded into the person it names (see the module's text).
    `absorb` names persons with a `geni(…)` entry whose mentions and legacy join the fold whole — the canonicals a Geni
    merge folded into another. `held`: the profiles' keys the state holds (`tree-conflicts` reads them from `terraform
    state pull`), which a keyed village's new person id never takes; None: those the tree on disk declares stand for
    them. A fold the writer will not write is a note; the others are written all at once, or not at all when they do
    not load."""
    writer = _Writer(village, vmap if vmap is not None else village_map(village), absorb, entries.keys(), held)
    out = Written()
    for key, names in sorted(entries.items()):
        try:
            written, how = writer.fold(key, names)
        except Refused as error:
            out.notes.append(f"{key}: not written — {error}")
            continue
        out.status[key] = how if written == key else f"{how} as {written}"
        out.persons[written] = writer.source(written)
    return _finish(village, writer.files, out)


def fold_drafts(village: Path, vmap: VillageMap, *, tree: bool = True) -> Callable[[str, Iterable[str]], str]:
    """A function that says how a fold would read: the calls `write_folds` would write for a key and its res_names, or
    why it would write none. The folds drafted before count as written; nothing on disk changes. Without a Geni `tree`
    a fold by mentions keeps no profile: no `keeper=`, no `moved=True`."""
    writer = _Writer(village, vmap, ())
    writer.tree = tree

    def draft(key: str, names: Iterable[str]) -> str:
        before = {k: p.file for k, p in writer.state.persons.items()}
        try:
            person, _ = writer.fold(key, names)
        except Refused as error:
            return f"# {t('folds.writer.not_drafted', key=key, why=error)}"
        struck = [f"# {t('folds.writer.struck', person=k, file=file)}\n" for k, file in before.items()
                  if k not in writer.state.persons]
        return "".join(struck) + writer.source(person)
    return draft


def bare_persons(village: Path, vmap: VillageMap) -> dict[str, list[str]]:
    """The persons with no `geni(…)` entry, each with the res_names its mentions mint — what a tool that names new
    folds must see beside the entries (the adapter's `profiles_to_consolidate`) so as not to reuse an id."""
    writer = _Writer(village, vmap, ())
    st = writer.state
    return {key: writer.resources(key) for key in st.persons if key not in st.entries}


# ── conflict-capture: a note in a person's additional_info ─────────────────────────────────────────────────────

def add_additional_info(village: Path, notes: Mapping[str, str]) -> Written:
    """Each note (a `GeniProfile(…)` source) at the end of its person's `geni(…)` `additional_info`. The status of a
    person is `appended`, `created` (the keyword added), `duplicate`, or `no-entry` (no `geni(…)` entry)."""
    files = _Files(village)
    out = Written()
    for key, note in sorted(notes.items()):
        text = files.get(GENI_FILE)
        found = calls(text, "geni").get(key) if text.strip() else None
        if found is None:
            out.status[key] = "no-entry"
            continue
        stmt, call = found
        if note in (ast.get_source_segment(text, stmt) or ""):
            out.status[key] = "duplicate"
            continue
        out.status[key] = "appended" if _keyword(call, "additional_info") is not None else "created"
        try:
            text = extend_list(text, call, "additional_info", [note])
        except Refused as error:
            out.status[key] = "no-entry"
            out.notes.append(f"{key}: not written — {error}")
            continue
        files.set(GENI_FILE, ensure_import(text, GENI_MODULE, ["GeniProfile"]))
    return _finish(village, files, out)


# ── stale-moved --prune: an applied fold's state blocks retired ────────────────────────────────────────────────

def prune_moved(village: Path, keys: Iterable[str]) -> Written:
    """`moved=` and `keeper=` taken off each person's `geni(…)` entry; its legacy still folds the res_names."""
    files = _Files(village)
    out = Written()
    for key in sorted(set(keys)):
        text = files.get(GENI_FILE)
        if calls(text, "geni").get(key) is None:
            out.notes.append(f"{key}: no geni(…) entry")
            continue
        for name in ("moved", "keeper"):
            _, call = calls(text, "geni")[key]
            text = drop_keyword(text, call, name)
        files.set(GENI_FILE, text)
        out.status[key] = "pruned"
    return _finish(village, files, out)


# ── for the tools ──────────────────────────────────────────────────────────────────────────────────────────────

def folds_village(config: str | Path) -> Path | None:
    """The village a tool's `--config` path stands in when the village writes its folds instead (`persons/`,
    `geni.py`): the writers write there. The path is a missing `generate_config_names.py` or a `.legacy` one, by the
    rule the config is read by (`verso.core.pipeline.config.folds_stand_in`), so a tool writes where it read. None
    where the path is the config itself."""
    from verso.core.pipeline.config import folds_stand_in
    return folds_stand_in(config)


def report(written: Written, *, what: str = "fold") -> str:
    """What a write did, for the terminal: each person's source as it now reads, the notes, the errors."""
    lines: list[str] = []
    for key, how in sorted(written.status.items()):
        lines.append(f"  {key}: {how}")
    for key, src in sorted(written.persons.items()):
        lines += ["", f"── {key}", src]
    if written.files:
        lines += ["", "Written: " + ", ".join(written.files),
                  "Now: `verso folds-check --village <village> --translate`, then `verso generate-tf --village <village>`."]
    if written.notes:
        lines += ["", f"Not written ({len(written.notes)}) — for a human:", *(f"  {n}" for n in written.notes)]
    if written.errors:
        lines += ["", f"The {what}s did not load; nothing was written:", *(f"  {e}" for e in written.errors)]
    if not lines:
        lines.append(f"No {what} to write.")
    return "\n".join(lines)
