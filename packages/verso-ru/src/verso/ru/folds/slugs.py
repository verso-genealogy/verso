"""folds-repin: a slug the records no longer give, rewritten — a reading correction a person has confirmed; and a
person's id renamed.

    verso folds-repin --village Горюхино          # list «было → стало», change nothing
    verso folds-repin --village Горюхино --yes    # rewrite exactly the listed slugs
    verso folds-repin --village Горюхино --person OLD=NEW [--state STATE.json] [--yes]

A slug guards its mention's id: when a corrected reading renames a folded persona, the load refuses the fold with
«метка устарела». This lists each such slug — the file and line, the id, the slug written and the slug the record
gives — and with `--yes` rewrites those literals in place, nothing else of the file (libcst). A mention whose id
names no persona is never touched: that is a mistyped id, for its author to correct. An id that a shift made name
another persona looks the same as a corrected reading: check each listed pair against its record before `--yes`.
`dsl-fix` never rewrites a slug. A slug is no Terraform key (a profile is keyed by its persona's id, or by its
person's), so this rewrite moves no resource in either addressing.

`--person OLD=NEW` renames a person's id, in a village keyed by its records' ids (`[geni] addresses = "r1"`) alone:
there the id of a person with a `geni(…)` entry is its profile's key, frozen once applied, and this is the one way to
change it. Every string literal that is the id in `persons/*.py` and `geni.py` — `person(…)`, `different(…)`,
`geni(…)`, any list that names the profile — is listed and, with `--yes`, rewritten; a mention's slug and an implied
pin, which guard the records' reading, are not. NEW is checked as the folds' loader checks an id (a word, no person
holding it) before anything is written. A person with a `geni(…)` entry (not `adopt_external`) moves its key, and the
rename writes `moved { from = geni_profile.p["OLD"] to = geni_profile.p["NEW"] }` into
`terraform/geni/_moved_person_ids.tf`, sorted, chained after the other `_moved_*.tf` (`foreach.chain_after`), written
again the same; a person keyed by a persona (no entry) moves no key and gets no `moved`. `--yes` needs `--state
STATE.json` (`terraform state pull`'s JSON): a NEW whose key the state holds — a person struck from the folds whose
profile is still live, never forgotten — is refused, for the rename would give that live profile OLD's data. Refused,
exit 1, nothing written: `--yes` with no `--state`, or one that cannot be read, a NEW whose key the state holds, a res_name village (the id is a label there, its unions' too), OLD no person or NEW taken or no id, a fold
pending (`moved=True`), a pinned profile (`lifecycle_ignore_changes`), the migration's batch pending (`_moved_r1.tf`),
`familio_kin.py` or `terraform/familio/` naming OLD, NEW's key the `from` of a pending `moved` of a `_moved_*.tf` (a
rename or a forget not yet applied: declared again, Terraform refuses the plan — apply it and prune it, `verso
stale-moved --prune`, first), a `moved` that cannot be chained.
"""
from __future__ import annotations

import argparse
import dataclasses
import re
import sys
from collections.abc import Collection
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

from verso.core.corpus_data import addresses_mode
from verso.core.folds.index import IdIndex
from verso.core.folds.load import fold_files, read_folds
from verso.core.folds.model import FoldError, Implied, Mention, Site
from verso.core.pipeline.folds import village_index
from verso.core.targets.geni import address
from verso.core.targets.geni.layer import GENI_FILE, read_geni_layer
from verso.ru.targets.geni import batches
from verso.ru.targets.geni.person_ids import PERSON_IDS_FILE
from verso.ru.targets.geni.person_ids import render as render_person_ids
from verso.ru.messages import t

if TYPE_CHECKING:
    import libcst as cst


@dataclass(frozen=True)
class Stale:
    site: Site | None
    id: str          # the persona's id, or the record's for an implied mention
    role: str | None  # an implied mention's role
    written: str
    found: str


def stale_slugs(village: Path, index: IdIndex | None = None) -> list[Stale]:
    """The slugs of a village's folds that the records no longer give, for ids that still name something."""
    folds, _ = read_folds(village)
    index = index if index is not None else village_index(village)
    mentions = [m for p in folds.persons for m in p.mentions]
    mentions += [m for d in folds.different for m in d.items if isinstance(m, Mention)]
    out: list[Stale] = []
    for m in mentions:
        if isinstance(m, Mention):
            entry = index.get(m.id)
            if entry is not None and entry.slug and entry.slug != m.slug:
                out.append(Stale(m.site, m.id, None, m.slug, entry.slug))
        elif isinstance(m, Implied):  # pyright: ignore[reportUnnecessaryIsInstance]
            record = index.records.get(m.record)
            found = record.implies.get(m.role) if record is not None else None
            if found and found != m.pin:
                out.append(Stale(m.site, m.record, m.role, m.pin, found))
    return out


def rewrite(path: Path, stale: list[Stale]) -> int:
    """Rewrite the listed slugs of one fold file in place; how many literals changed."""
    import libcst as cst

    wanted = {(s.id, s.role, s.written): s.found for s in stale}
    changed = 0

    class Rewrite(cst.CSTTransformer):
        def leave_Call(self, original_node: cst.Call, updated_node: cst.Call) -> cst.Call:  # noqa: ARG002 — libcst's hook
            nonlocal changed
            func = updated_node.func
            if not isinstance(func, cst.Name) or func.value not in ("mention", "implied"):
                return updated_node
            values = [a.value.evaluated_value if isinstance(a.value, cst.SimpleString) else None
                      for a in updated_node.args]
            if func.value == "mention" and len(values) >= 2:
                key, at = (values[0], None, values[1]), 1
            elif func.value == "implied" and len(values) >= 3:
                key, at = (values[0], values[1], values[2]), 2
            else:
                return updated_node
            found = wanted.get(key)  # type: ignore[arg-type]
            if found is None:
                return updated_node
            changed += 1
            args = list(updated_node.args)
            args[at] = args[at].with_changes(value=cst.SimpleString(_quoted(found)))
            return updated_node.with_changes(args=args)

    module = cst.parse_module(path.read_text(encoding="utf-8"))
    path.write_text(module.visit(Rewrite()).code, encoding="utf-8")
    return changed


def _quoted(text: str) -> str:
    return '"' + text.replace("\\", "\\\\").replace('"', '\\"') + '"'


class Refused(Exception):
    """Why a rename is refused: the catalog's text."""


@dataclass(frozen=True)
class Rename:
    """A person's id renamed: the literals that name it (file, line), and its profile's `moved` (None: no key
    moves)."""
    old: str
    new: str
    sites: tuple[Site, ...]
    moved: tuple[str, str] | None
    held: tuple[tuple[str, str], ...]    # the moves of `_moved_person_ids.tf`, the rename's among them, chained


def _guards(module: cst.Module) -> set[int]:
    """The ids (`id()`) of the literals a call guards the records' reading with: a mention's slug, an implied pin."""
    import libcst as cst
    out: set[int] = set()

    class Find(cst.CSTVisitor):
        def visit_Call(self, node: cst.Call) -> None:
            func = node.func
            if isinstance(func, cst.Name) and func.value in ("mention", "implied"):
                at = 1 if func.value == "mention" else 2
                positional = [a for a in node.args if a.keyword is None]
                if len(positional) > at:
                    out.add(id(positional[at].value))

    module.visit(Find())
    return out


def _person_literals(path: Path, old: str, new: str | None) -> tuple[list[int], str]:
    """The lines of the literals of `path` that are `old` (a guard aside), and the text with them `new` (None: as
    it is)."""
    import libcst as cst
    from libcst.metadata import MetadataWrapper, PositionProvider
    wrapper = MetadataWrapper(cst.parse_module(path.read_text(encoding="utf-8")))
    guards = _guards(wrapper.module)
    positions = wrapper.resolve(PositionProvider)
    lines: list[int] = []

    class Rewrite(cst.CSTTransformer):
        def leave_SimpleString(self, original_node: cst.SimpleString,
                               updated_node: cst.SimpleString) -> cst.SimpleString:
            if id(original_node) in guards or original_node.evaluated_value != old:
                return updated_node
            lines.append(positions[original_node].start.line)
            return updated_node if new is None else updated_node.with_changes(value=_quoted(new))

    text = wrapper.module.visit(Rewrite()).code
    return lines, text


def _moves(path: Path) -> list[tuple[str, str]]:
    """The `moved` of a hand batch, none without the file; `Refused` for a block that cannot be read."""
    if not path.is_file():
        return []
    try:
        return [(_written(address.parse(frm)), _written(address.parse(to))) for frm, to in batches.read_file(path).moved]
    except batches.UnreadBlock as error:
        raise Refused(str(error)) from None


def _written(a: address.Address) -> str:
    return f"{a.rtype}.{a.label}" if a.key is None else f"{a.rtype}.{a.label}[{address.hcl_string(a.key)}]"


def _files(village: Path) -> list[Path]:
    geni = village / GENI_FILE
    return [*fold_files(village), *([geni] if geni.is_file() else [])]


def _familio(village: Path, old: str) -> Path | None:
    word = re.compile(rf"(?<![\w]){re.escape(old)}(?![\w])")
    familio = village / "terraform" / "familio"
    for path in [village / "familio_kin.py", *(sorted(familio.rglob("*.tf")) if familio.is_dir() else [])]:
        if path.is_file() and word.search(path.read_text(encoding="utf-8")):
            return path
    return None


def plan_rename(village: Path, old: str, new: str, state: Collection[str] | None = None) -> Rename:
    """What `--person OLD=NEW` would do (the module's docstring) over a state holding `state` (its addresses as
    written; None: not read, no such check); `Refused` with why it would not."""
    from verso.ru.targets.geni.translator import foreach
    from verso.ru.targets.geni.translator.keys import GenerationError
    if addresses_mode(village) != "r1":
        raise Refused(t("folds.cli.person_res_name", village=village.name))
    folds, _ = read_folds(village)
    persons = {p.id: p for p in folds.persons}
    geni_dir = village / "terraform" / "geni"
    held_file = geni_dir / PERSON_IDS_FILE
    held = _moves(held_file)
    if held_file.is_file() and batches.read(held_file.read_text(encoding="utf-8")).removed:   # `render` writes none
        raise Refused(t("stale_moved.foreign_removed", path=held_file.relative_to(village).as_posix()))
    move = (address.render("geni_profile", old), address.render("geni_profile", new))
    if old not in persons:
        if new in persons and move in held:
            return Rename(old, new, (), None, tuple(held))
        raise Refused(t("folds.cli.person_unknown", old=old))
    if new in persons:
        raise Refused(t("folds.cli.person_taken", new=new))
    try:
        dataclasses.replace(persons[old], id=new)
    except FoldError as error:
        raise Refused(str(error.message)) from None
    if (path := _familio(village, old)) is not None:
        raise Refused(t("folds.cli.person_familio", path=path.relative_to(village), old=old))
    batch = geni_dir / "_moved_r1.tf"
    if _moves(batch) or (batch.is_file() and batches.read(batch.read_text(encoding="utf-8")).removed):
        raise Refused(t("folds.cli.person_migration", path=batch.relative_to(village)))
    layer, _ = read_geni_layer(village)
    entry = next((e for e in layer.entries if e.person == old), None)
    keyed = entry is not None and not entry.adopt_external
    if entry is not None and entry.moved:
        raise Refused(t("folds.cli.person_pending_fold", old=old))
    if entry is not None and entry.lifecycle_ignore_changes:
        raise Refused(t("folds.cli.person_pinned", old=old))
    sites: list[Site] = []
    for path in _files(village):
        lines, _ = _person_literals(path, old, None)
        sites += [Site(str(path.relative_to(village)), line) for line in lines]
    chained = held
    if keyed and state is not None and move[1] in state:     # a live profile there: renamed into, it is rebranded
        raise Refused(t("folds.cli.person_held", address=move[1], new=new))
    if keyed:
        pending = [(path, m) for path in sorted(geni_dir.glob("_moved_*.tf")) for m in _moves(path)]
        for path, (frm, to) in pending:                 # NEW declared where a pending moved leaves: Terraform refuses
            if frm == move[1]:
                raise Refused(t("folds.cli.person_left", address=frm, to=to, path=path.relative_to(village).as_posix()))
        fixed = [m for path, m in pending if path.name != PERSON_IDS_FILE]
        try:
            chained = sorted(foreach.chain_after(fixed, [*held, *([] if move in held else [move])]))
        except GenerationError as error:
            raise Refused(t("folds.cli.person_conflict", why=str(error))) from None
    return Rename(old, new, tuple(sites), move if keyed else None, tuple(chained))


def write_rename(village: Path, rename: Rename) -> int:
    """Write a rename `plan_rename` gave: the literals, and `_moved_person_ids.tf` where a key moves. How many literals
    changed."""
    changed = 0
    for path in _files(village):
        lines, text = _person_literals(path, rename.old, rename.new)
        if lines:
            path.write_text(text, encoding="utf-8")
            changed += len(lines)
    if rename.moved is not None:
        geni_dir = village / "terraform" / "geni"
        geni_dir.mkdir(parents=True, exist_ok=True)
        (geni_dir / PERSON_IDS_FILE).write_text(render_person_ids(rename.held), encoding="utf-8")
    return changed


def _person(village: Path, value: str, yes: bool, state_file: Path | None) -> int:
    from verso.ru.targets.geni import state
    old, sep, new = value.partition("=")
    if not sep or not old or not new:
        print(t("folds.cli.person_form", value=value), file=sys.stderr)
        return 1
    try:
        if state_file is None and yes:
            raise Refused(t("folds.cli.person_state_needed"))
        try:
            held = None if state_file is None else state.read(state_file)
        except (OSError, ValueError) as e:
            raise Refused(t("folds.cli.person_no_state", path=state_file, why=str(e))) from None
        rename = plan_rename(village, old, new, held)
    except Refused as why:
        print(why, file=sys.stderr)
        return 1
    if not rename.sites:
        print(t("folds.cli.person_already", old=old, new=new))
        return 0
    for site in rename.sites:
        print(t("folds.cli.person_line", site=site, old=old, new=new))
    if rename.moved is not None:
        print(t("folds.cli.person_moved", frm=rename.moved[0], to=rename.moved[1],
                path=Path("terraform") / "geni" / PERSON_IDS_FILE))
    else:
        print(t("folds.cli.person_unkeyed", old=old))
    if not yes:
        print(t("folds.cli.person_ask", count=len(rename.sites)), file=sys.stderr)
        return 0
    print(t("folds.cli.person_done", count=write_rename(village, rename)))
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="verso folds-repin", description=str(t("folds.cli.slugs_description")))
    ap.add_argument("--village", required=True, help=str(t("folds.cli.help_village")))
    ap.add_argument("--yes", action="store_true", help=str(t("folds.cli.help_yes")))
    ap.add_argument("--person", metavar="OLD=NEW", help=str(t("folds.cli.help_person")))
    ap.add_argument("--state", type=Path, metavar="STATE.json", help=str(t("folds.cli.help_state")))
    args = ap.parse_args(argv)
    village = Path(args.village)
    if args.person is not None:
        return _person(village, args.person, args.yes, args.state)
    found = stale_slugs(village)
    for s in found:
        shown = s.id if s.role is None else f"{s.id} {s.role}"
        print(t("folds.cli.slugs_line", site=s.site or village.name, id=shown, written=s.written, found=s.found))
    if not found:
        print(t("folds.cli.slugs_none", village=village.name))
        return 0
    if not args.yes:
        print(t("folds.cli.slugs_ask", count=len(found)), file=sys.stderr)
        return 0
    by_file: dict[str, list[Stale]] = {}
    for s in found:
        if s.site is not None:
            by_file.setdefault(s.site.path, []).append(s)
    total = sum(rewrite(village / file, items) for file, items in sorted(by_file.items()))
    print(t("folds.cli.slugs_done", count=total))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
