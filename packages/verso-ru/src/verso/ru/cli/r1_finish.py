"""r1-finish: a keyed village's folds taken off its res_names — every `legacy=[…]` of `geni.py` dropped, its keepers and
its union side written in keys — with its tree the same, byte for byte.

    verso r1-finish --village DIR [--write]

A village keyed by its records' ids (`[geni] addresses = "r1"`) folds by its `legacy` strings while one stands, and by
its persons' mentions once none is left. This takes the last step: every `legacy=[…]` dropped; a keeper written as a
res_name becomes its mention's id; a pending fold (`moved=True`) of two profiles or more with no keeper (the first
`legacy` string's) gets that one written out, so its `moved` starts where it did; a fold of unions names its unions by
their keys (`<record>#<kind>`) and its hints their profiles by a mention's id (a household's head `…/head`). A fold's
person id, a managed source (`data.…`) and the fold's own name (`geni_union`'s first argument) stay as written. `#`
notes are kept (libcst): one inside a dropped list stands before the argument that follows it.

The map from a res_name to its key is the village's translation as it stands — the label each appearance was minted
as, the unions each union res_name of a fold gathered — the source of truth; `terraform/geni/r1-map.tsv`, the
migration's map, where it stands, is held to it: a row that takes a res_name the translation keys elsewhere (not to
its key, nor to its fold's, a pinned profile's `geni_profile.pinned_<hash>` read as the key it is the hash of) is
refused. A union res_name two unions of the translation were minted as gives both keys;
a fold's res_name (a `legacy` string, a keeper) two appearances were minted as — twins' parents, one res_name for the
two births — is one profile, its first key, as the tree takes it (each a mention of the fold's person: generate-tf
refuses a `legacy` string folding one that is not).

A village without a Geni tree is translated as `folds-check` translates it, with every list it has
(`ratchet.village_lists`): its folds serve Familio alone, and may rest on records Familio's list alone admits. Its keys
address no resource, so its unions need no pin (`union_keys.tsv`).

The edited `geni.py` is translated (as `reading` gives it: nothing written yet) and its keyed tree held to the
tree's bytes before — the generated files, the folds' state blocks, the raw translation; a byte that moves refuses it.
Without `--write` it prints the edit (a unified diff) and the file it would delete, and writes nothing. With it, it
writes `geni.py` and deletes `r1-map.tsv`; nothing else — not `_moved_r1_reverse.tf.off`, not the state. A village with
no `legacy` and no res_name of the union side left is finished: it says so and writes nothing, so a run again changes
nothing. One whose `legacy` was removed by hand, its union side left in res_names (read as before), is not.

Refused, exit 1, nothing written: a village not keyed (with a tree: `verso r1-migrate` first; without one: the switch
first, since only a keyed village folds by mentions); the migration's batch pending (`_moved_r1.tf` with a block); a
village whose keyed tree cannot be built; a res_name of `legacy`, a keeper or the union side that no key answers, a
hint's that two do; a union the keys would fold elsewhere than its res_name does; a pending fold whose `legacy` stands in
another order than its mentions (its state blocks would change order); a keyed tree that warns — a keeper written out
would silence a «keeper-pin» for good, so the keeper the committed `_moved_consolidated_profiles.tf` keeps is named, for
the owner to write once the state is checked; a row of `r1-map.tsv` that disagrees; a res_name the rewrite cannot reach
(no string literal of the call); an edit whose tree moves a byte. Without libcst (the extra `[dsl-tools]`) it says so.

Exit codes: 0 — done (or nothing to do), 1 — refused.
"""
from __future__ import annotations

import argparse
import difflib
import sys
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, Any

from verso.core import ratchet
from verso.core.corpus_data import addresses_mode
from verso.core.targets.geni import address
from verso.ru.cli.r1_move import Refused, without_libcst
from verso.ru.messages import t

if TYPE_CHECKING:
    import libcst as cst

    from verso.core.targets.geni.layer import GeniLayer
    from verso.ru.cli.r1_migrate import KeyedTree

__all__ = ["Finish", "legacy_keys", "main", "plan_finish", "profile_key", "rewrite"]

_KEY_PREFIX = "r1:"


@dataclass
class Finish:
    """What the rewrite of `geni.py` writes in keys: a person's keeper (`keepers`: the person's id → its mention's id,
    in place of the keeper written or of the `legacy` dropped), a hint's profile (`profiles`: res_name → key) and a
    union of a fold (`union_names`: res_name → its keys). Every `legacy=[…]` is dropped."""
    keepers: dict[str, str] = field(default_factory=dict)
    profiles: dict[str, str] = field(default_factory=dict)
    union_names: dict[str, list[str]] = field(default_factory=dict)
    legacy: int = 0


@dataclass
class Plan:
    """A finish planned: `geni.py`'s path, its text and the text it is rewritten to, the map file it deletes (None:
    there is none), and what was rewritten."""
    path: Path
    before: str
    after: str
    map_file: Path | None
    finish: Finish


def profile_key(name: str, labels: Mapping[str, Sequence[str]], persons: frozenset[str], what: str,
                problems: list[str]) -> str | None:
    """The key a profile named `name` takes in the keyed union side: a key, a managed source (`data.…`) or a person's
    id as written; a res_name the key it was minted under (`labels`: label → its keys). None, the problem noted, for a
    res_name no key answers, or two."""
    if name.startswith(_KEY_PREFIX) or name.startswith("data.") or name in persons:
        return name
    held = list(dict.fromkeys(labels.get(name, ())))
    if not held:
        problems.append(str(t("cli.r1_finish.no_key", what=what, name=name)))
        return None
    if len(held) > 1:
        problems.append(str(t("cli.r1_finish.two_keys", what=what, name=name, first=held[0], second=held[1])))
        return None
    return held[0]


def legacy_keys(name: str, labels: Mapping[str, Sequence[str]], what: str, problems: list[str]) -> list[str]:
    """The keys a res_name of a fold (a `legacy` string, a keeper) answers: a key or a managed source as written; a
    res_name every key it was minted under (`labels`), in order — the twins' parents', one res_name for the two
    births, answer both. The first is its profile, as the tree takes it (`GeniKeys.minted_key`: a fold's source, its
    keeper, the key a row of `r1-map.tsv` takes it to); the others fold into it, a profile of no key of their own.
    Empty, the problem noted, for a res_name no key answers."""
    if name.startswith(_KEY_PREFIX) or name.startswith("data."):
        return [name]
    held = list(dict.fromkeys(labels.get(name, ())))
    if not held:
        problems.append(str(t("cli.r1_finish.no_key", what=what, name=name)))
    return held


# --- the rewrite ---------------------------------------------------------------------------------------------------

def _string(value: str, like: cst.SimpleString | None = None) -> cst.SimpleString:
    import libcst as cst
    quote = like.quote if like is not None and like.quote in ('"', "'") else '"'
    body = value.replace("\\", "\\\\").replace(quote, f"\\{quote}")
    prefix = like.prefix if like is not None else ""
    return cst.SimpleString(f"{prefix}{quote}{body}{quote}")


def _comments(node: cst.CSTNode | cst.MaybeSentinel) -> list[str]:
    """The `#` notes of a node, in order."""
    import libcst as cst
    if not isinstance(node, cst.CSTNode):
        return []
    found: list[str] = []

    class Notes(cst.CSTVisitor):
        def visit_Comment(self, node: cst.Comment) -> None:
            found.append(node.value)
    node.visit(Notes())
    return found


def _with_notes(ws: cst.BaseParenthesizableWhitespace, notes: list[str], indent: str, *,
                closing: bool = False) -> cst.BaseParenthesizableWhitespace:
    """Whitespace `ws` with `notes` as lines of their own at its end, at `indent`, before what follows — a `)` at the
    line's start where it closes the call (`closing`)."""
    import libcst as cst
    if not notes and not (closing and isinstance(ws, cst.ParenthesizedWhitespace)):
        return ws
    lines = [cst.EmptyLine(indent=True, whitespace=cst.SimpleWhitespace(indent), comment=cst.Comment(n)) for n in notes]
    last = cst.SimpleWhitespace("" if closing else indent)
    if isinstance(ws, cst.ParenthesizedWhitespace):
        return ws.with_changes(empty_lines=[*ws.empty_lines, *lines], last_line=last if closing else ws.last_line)
    return cst.ParenthesizedWhitespace(first_line=cst.TrailingWhitespace(), empty_lines=lines, indent=True,
                                       last_line=last)


def _keyword(arg: cst.Arg) -> str | None:
    return arg.keyword.value if arg.keyword is not None else None


def _literal(node: cst.BaseExpression) -> str | None:
    import libcst as cst
    if isinstance(node, cst.SimpleString):
        value = node.evaluated_value
        return value if isinstance(value, str) else None
    return None


def _person(call: cst.Call) -> str | None:
    """The person a `geni(…)` call is of: its `person_id`, by keyword or first."""
    for a in call.args:
        if _keyword(a) == "person_id":
            return _literal(a.value)
    first = call.args[0] if call.args else None
    return _literal(first.value) if first is not None and first.keyword is None else None


def rewrite(text: str, plan: Finish) -> str:
    """`geni.py`'s text with every `legacy=[…]` dropped and the keys of `plan` written (the module's docstring); the
    rest as it is, `#` notes kept."""
    import libcst as cst
    from libcst.metadata import MetadataWrapper, PositionProvider

    wrapper = MetadataWrapper(cst.parse_module(text))
    positions = wrapper.resolve(PositionProvider)
    plan.legacy = 0

    def names(node: cst.BaseExpression, rename: Any) -> cst.BaseExpression:
        """A string, or a list or tuple of strings, with each `rename` answers (a list: one name becomes those)."""
        if isinstance(node, cst.SimpleString):
            now = rename(_literal(node))
            return _string(now[0], node) if now else node
        if not isinstance(node, cst.List | cst.Tuple):
            return node
        elements: list[cst.BaseElement] = []
        for e in node.elements:
            value = e.value
            now = rename(_literal(value)) if isinstance(e, cst.Element) and isinstance(value, cst.SimpleString) else None
            if not now or not isinstance(value, cst.SimpleString):
                elements.append(e)
                continue
            for i, key in enumerate(now):
                last = i == len(now) - 1
                elements.append(e.with_changes(value=_string(key, value), comma=e.comma if last else cst.Comma(
                    whitespace_after=cst.SimpleWhitespace(" "))))
        return node.with_changes(elements=elements)

    def profile(name: str | None) -> list[str] | None:
        key = plan.profiles.get(name) if name is not None else None
        return [key] if key is not None else None

    def union(name: str | None) -> list[str] | None:
        return plan.union_names.get(name) if name is not None else None

    def keeper_arg(arg: cst.Arg, keeper: str) -> cst.Arg:
        return arg.with_changes(keyword=cst.Name("keeper"), value=_string(keeper), equal=cst.AssignEqual(
            whitespace_before=cst.SimpleWhitespace(""), whitespace_after=cst.SimpleWhitespace("")))

    class Rewrite(cst.CSTTransformer):
        def leave_Call(self, original_node: cst.Call, updated_node: cst.Call) -> cst.Call:
            func = original_node.func
            if not isinstance(func, cst.Name) or func.value not in ("geni", "geni_union"):
                return updated_node
            if func.value == "geni_union":
                rewritten = []
                for a in updated_node.args:
                    kw = _keyword(a)
                    if kw == "union_names":
                        a = a.with_changes(value=names(a.value, union))
                    elif kw in ("exclude_children", "undocumented_children", "undocumented_partner"):
                        a = a.with_changes(value=names(a.value, profile))
                    rewritten.append(a)
                return updated_node.with_changes(args=rewritten)
            person = _person(original_node)
            keeper = plan.keepers.get(person) if person is not None else None
            has_keeper = any(_keyword(a) == "keeper" for a in original_node.args)
            args: list[cst.Arg | None] = list(updated_node.args)
            call = updated_node
            for i, (a, orig) in enumerate(zip(updated_node.args, original_node.args, strict=True)):
                kw = _keyword(a)
                if kw == "keeper" and keeper is not None and isinstance(a.value, cst.SimpleString):
                    args[i] = a.with_changes(value=_string(keeper, a.value))
                    continue
                if kw != "legacy":
                    continue
                plan.legacy += 1
                indent = " " * positions[orig].start.column
                inserted = keeper is not None and not has_keeper
                notes = _comments(a.with_changes(comma=cst.MaybeSentinel.DEFAULT) if inserted else a)
                args[i] = keeper_arg(a, keeper) if inserted and keeper is not None else None
                closing = args[i] is None and all(x is None for x in args[i + 1:])
                j = next((k for k in range(i - 1, -1, -1) if args[k] is not None), None)
                before = args[j] if j is not None else None
                if j is None or before is None:      # the first argument: its notes before the next one
                    call = call.with_changes(whitespace_before_args=_with_notes(call.whitespace_before_args, notes,
                                                                                indent))
                elif closing and not notes and not _comments(before.comma):
                    args[j] = before.with_changes(comma=a.comma)    # the call closes after the argument before
                elif isinstance(before.comma, cst.Comma):
                    args[j] = before.with_changes(comma=before.comma.with_changes(whitespace_after=_with_notes(
                        before.comma.whitespace_after, notes, indent, closing=closing)))
            return call.with_changes(args=[a for a in args if a is not None])

    return wrapper.module.visit(Rewrite()).code


# --- the plan ------------------------------------------------------------------------------------------------------

def _translated(village: Path) -> tuple[Any, Any, KeyedTree]:
    """The village translated with the lists its folds are read by (`ratchet.village_lists`: with a Geni tree, as
    `verso generate-tf` translates it), with its keyed tree; `Refused` where it cannot."""
    from verso.core.folds.model import FoldError
    from verso.core.records.ids import RecordIds
    from verso.ru.cli.r1_migrate import keyed_tree
    from verso.ru.pipeline.translate import translate_village
    from verso.ru.targets.geni.translator.keys import GenerationError
    ids = RecordIds.for_village(village)
    try:
        gen, _ = translate_village(village, strict=True, ids=ids, lists=ratchet.village_lists(village))
    except (RuntimeError, GenerationError, FoldError) as e:
        raise Refused(t("cli.r1_finish.translate", why=str(e))) from None
    built, refused = keyed_tree(village, translated=(gen, ids), addressed=(village / "terraform" / "geni").is_dir())
    if built is None:
        raise Refused("\n".join(r.text for r in refused))
    return gen, ids, built


def _outputs(gen: Any, built: KeyedTree) -> dict[str, str]:
    """Every byte the check holds: the raw translation's files, the keyed tree's, its state blocks."""
    return {**{f"raw/{name}": text for name, text in gen.iter_outputs()},
            **{f"tree/{name}": text for name, text in built.tree.files.items()},
            **{f"tree/{name}": text for name, text in built.state_files.items()}}


def _unions(gen: Any, ids: Any) -> tuple[dict[str, list[str]], list[tuple[object, str | None, list[str]]]]:
    """The keys each union res_name a fold names gathered in the translation (the res_name as the fold writes it),
    and every union the translation routed: (the union, the fold it went to, the keys its sources take)."""
    from verso.ru.targets.geni.translator.keys import GenerationError, personas_of, union_source_keys
    cons = gen.consolidation
    personas = personas_of(gen, ids)
    by_name: dict[str, list[str]] = {}
    routed: list[tuple[object, str | None, list[str]]] = []
    for union, target in cons.redirected.values():
        try:
            keys = union_source_keys(union, ids, personas)
        except (GenerationError, KeyError):
            keys = []
        routed.append((union, target, keys))
        if target is None:
            continue
        held = by_name.setdefault(cons.union_name_written(getattr(union, "res_name", "")), [])
        held += [k for k in keys if k not in held]
    return by_name, routed


def _map_rows(path: Path) -> dict[str, str]:
    rows: dict[str, str] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        old, tab, new = line.partition("\t")
        if tab:
            rows[old] = new
    return rows


def _plan(layer: GeniLayer, folds: Any, gen: Any, ids: Any, built: KeyedTree,
          problems: list[str]) -> tuple[Finish, list[tuple[str, str, set[str]]]]:
    """What the rewrite writes, the problems noted; and every profile res_name it maps, with its key and the keys a row
    of `r1-map.tsv` may take it to (its own, its fold's)."""
    from verso.ru.targets.geni.legacy_config import mention_key
    keys = built.keys
    labels = keys.minted_labels()
    persons = frozenset({p.id for p in folds.persons} | {e.person for e in layer.entries})
    by_person = {p.id: p for p in folds.persons}
    finish = Finish()
    mapped: list[tuple[str, str, set[str]]] = []

    def fold_key(person: str) -> set[str]:
        try:
            return {keys.ref("geni_profile", person)}
        except KeyError:
            return set()

    for e in layer.entries:
        what = f'geni("{e.person}")'
        legacy = [legacy_keys(s, labels, f"{what} legacy", problems) for s in e.legacy]
        mapped += [(s, held[0], {held[0], *fold_key(e.person)}) for s, held in zip(e.legacy, legacy, strict=True)
                   if held]
        if not all(legacy):
            continue
        sources = [held[0] for held in legacy]
        keeper = None
        if e.keeper is not None:
            kept = legacy_keys(e.keeper, labels, f"{what} keeper", problems)
            if not kept:
                continue
            keeper = kept[0]
            if keeper != e.keeper:
                finish.keepers[e.person] = keeper
                mapped.append((e.keeper, keeper, {keeper, *fold_key(e.person)}))
        elif e.moved and not e.adopt_external and sum(map(len, legacy)) > 1:   # as `no_keeper` counts its mentions
            keeper = sources[0]
            finish.keepers[e.person] = keeper
        if not e.moved or not e.legacy:
            continue
        person = by_person.get(e.person)
        mentions = [k for k in (mention_key(m) for m in person.mentions) if keys.produced(k)] if person else []
        held = sources if e.adopt_external else [k for k in sources if k != keeper]
        now = mentions if e.adopt_external else [k for k in mentions if k != keeper]
        if held != now:
            problems.append(str(t("cli.r1_finish.order", person=e.person, mentions=", ".join(mentions))))

    folds_of = {s: e.person for e in layer.entries for s in e.legacy}
    union_keys, routed = _unions(gen, ids)
    folded: dict[str, str] = {}
    for u in layer.unions:
        what = f'geni_union("{u.key}")'
        for name in u.union_names:
            if name.startswith(_KEY_PREFIX):
                continue
            found = union_keys.get(name)
            if not found:
                problems.append(str(t("cli.r1_finish.no_union", what=what, name=name)))
                continue
            finish.union_names[name] = found
            for k in found:
                folded[k] = u.key
        hints = [*u.undocumented_children, *u.exclude_children,
                 *([u.undocumented_partner] if u.undocumented_partner else [])]
        for name in hints:          # a profile a fold gathers: the fold's person id, as its res_name resolved to
            key = folds_of.get(name) or profile_key(name, labels, persons, what, problems)
            if key is not None and key != name:
                finish.profiles[name] = key
                mapped.append((name, key, {key}))
    for union, target, union_source in routed:
        now = next((folded[k] for k in union_source if k in folded), None)
        if now != target:
            problems.append(str(t("cli.r1_finish.union_moves", name=getattr(union, "res_name", "?"),
                                  was=target or "—", now=now or "—")))
    return finish, mapped


def _held_to_map(path: Path, mapped: list[tuple[str, str, set[str]]], problems: list[str]) -> None:
    """Each res_name the plan maps held to its row of `r1-map.tsv`, where one stands. A profile held under its old
    address ends at a resource of its own, `geni_profile.pinned_<hash>`, whose hash alone says the key."""
    rows = _map_rows(path)
    for label, key, accepted in mapped:
        row = rows.get(f"geni_profile.{label}")
        if row is None:
            continue
        try:
            held = address.parse(row).key
        except ValueError:
            held = None
        if held not in accepted and row not in {address.pinned(k) for k in accepted}:
            problems.append(str(t("cli.r1_finish.map_disagrees", label=label, map=path.name, held=row,
                                  key=address.render("geni_profile", key))))


def _left(layer: GeniLayer) -> list[str]:
    """What of a layer is still of res_names: its `legacy` strings, and the union side's res_names, each with where it
    stands (`geni("…") legacy`, `geni_union("…") union_names`, `geni_union("…")` for a hint)."""
    from verso.ru.targets.geni.legacy_config import union_side_forms
    left = [f'geni("{e.person}") legacy: {s}' for e in layer.entries for s in e.legacy]
    for u, name in union_side_forms(layer)[1]:
        where = " union_names" if name in u.union_names else ""
        left.append(f'geni_union("{u.key}"){where}: {name}')
    return left


def _warned(village: Path, layer: GeniLayer, folds: Any, built: KeyedTree) -> list[str]:
    """Why the keyed tree's warnings refuse a finish: they said, and for each fold the committed
    `_moved_consolidated_profiles.tf` applied with another keeper than its default, that keeper named."""
    from verso.ru.cli.generate_tf import _previous_keepers
    from verso.ru.targets.geni.legacy_config import mention_key
    name = "_moved_consolidated_profiles.tf"
    committed = village / "terraform" / "geni" / name
    previous = _previous_keepers(committed.read_text(encoding="utf-8") if committed.is_file() else "")
    keys = built.keys
    by_person = {p.id: p for p in folds.persons}
    out = [str(t("cli.r1_finish.warned", warnings="\n".join(built.warnings)))]
    for e in layer.entries:
        if not e.moved or e.keeper is not None or e.adopt_external:
            continue
        try:
            old = previous.get(keys.ref("geni_profile", e.person))
            if e.legacy:
                default = keys.minted_key(e.legacy[0])
            else:
                person = by_person.get(e.person)
                mentions = [mention_key(m) for m in person.mentions] if person is not None else []
                default = next(k for k in mentions if keys.produced(k))
        except (KeyError, StopIteration):
            continue
        if old is not None and old != default:
            out.append(str(t("cli.r1_finish.keeper_pinned", person=e.person, file=name, keeper=old, default=default)))
    return out


def plan_finish(village: Path) -> Plan | None:
    """What `r1-finish` would write (the module's docstring), held to the tree's bytes; None for a village finished
    already; `Refused` with why it would not."""
    from verso.core.folds.load import read_folds, reading
    from verso.core.targets.geni.layer import GENI_FILE, load_geni_layer
    from verso.ru.cli.r1_migrate import MAP_FILE, MOVED_FILE, _blocks

    geni_dir = village / "terraform" / "geni"
    if addresses_mode(village) != "r1":
        if geni_dir.is_dir():
            raise Refused(t("cli.r1_finish.unmigrated", village=village.name))
        raise Refused(t("cli.r1_finish.not_keyed", village=village.name))
    batch = geni_dir / MOVED_FILE
    if batch.is_file():
        moved, removed, refused = _blocks(batch.read_text(encoding="utf-8"), str(batch.relative_to(village)))
        if refused:
            raise Refused(refused[0].text)
        if moved or removed:
            raise Refused(t("cli.r1_finish.migration", path=batch.relative_to(village)))
    path = village / GENI_FILE
    folds, errors = read_folds(village)
    if errors:
        raise Refused("\n".join(str(e) for e in errors))
    layer = load_geni_layer(village, folds) if path.is_file() else None
    if layer is None or not _left(layer):
        return None
    gen, ids, built = _translated(village)
    if built.warnings:
        raise Refused("\n".join(_warned(village, layer, folds, built)))
    problems: list[str] = []
    finish, mapped = _plan(layer, folds, gen, ids, built, problems)
    map_file = geni_dir / MAP_FILE
    if map_file.is_file():
        _held_to_map(map_file, mapped, problems)
    if problems:
        raise Refused("\n".join(problems))
    before = path.read_text(encoding="utf-8")
    after = rewrite(before, finish)
    with reading({path: after}):
        left = _left(load_geni_layer(village, folds))
        if left:
            raise Refused(t("cli.r1_finish.left", path=GENI_FILE, names="\n".join(left)))
        gen2, _, built2 = _translated(village)
    was, now = _outputs(gen, built), _outputs(gen2, built2)
    moved_files = sorted({name.split("/", 1)[1] for name in {*was, *now} if was.get(name) != now.get(name)})
    if moved_files:
        raise Refused(t("cli.r1_finish.moved", files=", ".join(moved_files)))
    return Plan(path, before, after, map_file if map_file.is_file() else None, finish)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="verso r1-finish", description=str(t("cli.r1_finish.description")))
    ap.add_argument("--village", required=True, type=Path, help=str(t("cli.r1_finish.help_village")))
    ap.add_argument("--write", action="store_true", help=str(t("cli.r1_finish.help_write")))
    args = ap.parse_args(argv)
    village: Path = args.village
    if without_libcst("verso r1-finish"):
        return 1
    try:
        plan = plan_finish(village)
    except Refused as why:
        print(t("cli.r1_finish.refused", village=village, why=str(why)), file=sys.stderr)
        return 1
    if plan is None:
        print(t("cli.r1_finish.finished", village=village.name), file=sys.stderr)
        from verso.ru.cli.r1_migrate import MAP_FILE
        left = village / "terraform" / "geni" / MAP_FILE
        if left.is_file():
            print(t("cli.r1_finish.map_left", path=left), file=sys.stderr)
        return 0
    name = plan.path.name
    sys.stdout.writelines(difflib.unified_diff(plan.before.splitlines(keepends=True),
                                               plan.after.splitlines(keepends=True), fromfile=name, tofile=name))
    f = plan.finish
    print(t("cli.r1_finish.planned", legacy=f.legacy, keepers=len(f.keepers),
            names=len(f.union_names) + len(f.profiles)), file=sys.stderr)
    if plan.map_file is not None:
        print(t("cli.r1_finish.delete", path=plan.map_file), file=sys.stderr)
    if not args.write:
        print(t("cli.r1_finish.ask"), file=sys.stderr)
        return 0
    plan.path.write_text(plan.after, encoding="utf-8")
    if plan.map_file is not None:
        plan.map_file.unlink()
    if (village / "terraform" / "geni").is_dir():
        print(t("cli.r1_finish.written", path=plan.path), file=sys.stderr)
    else:                       # no tree to generate: `generate-tf` would begin one
        print(t("cli.r1_finish.written_no_tree", path=plan.path), file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
