"""Today's consolidation structures, rebuilt from a village's folds and its Geni layer.

A reader of `generate_config_names.py` — the translator's `make_consolidation`, the state blocks, the checks —
reads a namespace with `profiles_to_consolidate`, `unions_to_consolidate`, `profile_move_list` and
`union_move_list_v2`. Until those readers move to `Identity`, this adapter gives them that namespace, built so:

- the entries in `geni.py`'s order, one a `geni(…)` call; `profile_names` its `legacy` strings verbatim;
- `preference` from the person's `name=`; `ignore` one `GeniProfile` a `Reject(…)` group;
- `additional_info` one `GeniProfile` a `Known(…)` group, with `geni(…)`'s raw items where `KNOWN` places the groups
  (first, without it);
- `override` the person's `fixed=` facts and `geni(…)`'s raw `override` in one `GeniProfile` — their fields are
  disjoint (table A1) —, present exactly where either side gives one;
- the state options (`generate_moved_block`, `keeper`, `adopt_external`, `lifecycle_ignore_changes`) from `geni(…)`;
- `unions_to_consolidate` from `geni_union(…)`, in order; the move lists as today's configs build them;
- `__text__`, the text of `persons/*.py` and `geni.py`, where a reader looks a res_name up by its spelling —
  less the ids of persons no `geni(…)` call carries (`fold_text`).

A person with no `geni(…)` call has no entry: the res_name its mentions share already joins them (D5). A person
whose options no entry carries to Geni is refused — no target would read them.
"""
from __future__ import annotations

import ast
from collections.abc import Collection, Iterable
from pathlib import Path
from types import SimpleNamespace
from typing import Any

from verso.core import places
from verso.core.corpus_data import addresses_mode
from verso.core.folds.load import fold_files, fold_source, read_folds
from verso.core.folds.model import FoldError, FoldErrors, Folds, Implied, Mention, Person
from verso.core.targets.geni import GeniDate, GeniEvent, GeniProfile, GeniUnion
from verso.core.targets.geni.layer import GENI_FILE, KNOWN, GeniEntry, GeniLayer, UnionEntry, load_geni_layer
from verso.ru.folds.calls import options_of
from verso.ru.folds.vocabulary import (Baptism, Birth, Burial, CauseOfDeath, Date, Death, Fact, Name, Occupation,
                                       Residence, Sex)
from verso.ru.messages import t

_EVENT_FIELD = {Birth: "birth", Baptism: "baptism", Death: "death", Burial: "burial"}


def geni_date(date: Date) -> GeniDate:
    return GeniDate(day=date.day, month=date.month, year=date.year, circa=date.circa, end_day=date.end_day,
                    end_month=date.end_month, end_year=date.end_year, end_circa=date.end_circa,
                    date_range=date.range)


def _body(place: str) -> str:
    return places.current().bodies[place]


def profile_fields(facts: Iterable[Fact]) -> dict[str, Any]:
    """The `GeniProfile` keywords a group of facts sets, in the order the facts give them."""
    out: dict[str, Any] = {}
    for fact in facts:
        if isinstance(fact, Name):
            for attr, key in (("given", "first_name"), ("patronymic", "middle_name"), ("surname", "last_name"),
                              ("maiden", "birth_last_name")):
                value = getattr(fact, attr)
                if value:
                    out[key] = value
            if fact.aliases:
                out["nicknames"] = list(fact.aliases)
        elif isinstance(fact, Birth | Baptism | Death | Burial):
            out[_EVENT_FIELD[type(fact)]] = GeniEvent(
                date=geni_date(fact.date) if fact.date is not None else None,
                location=_body(fact.place) if fact.place is not None else None)
        elif isinstance(fact, Residence):
            out["current_residence"] = _body(fact.place)
        elif isinstance(fact, Occupation):
            out["occupation"] = fact.text
        elif isinstance(fact, CauseOfDeath):
            out["cause_of_death"] = fact.text
        elif isinstance(fact, Sex):  # pyright: ignore[reportUnnecessaryIsInstance] — a fact no target reads
            out["gender"] = fact.gender
    return out


def _raw_fields(profile: GeniProfile) -> dict[str, Any]:
    from verso.core.targets.geni.layer import set_fields
    return {name: getattr(profile, name) for name in set_fields(profile)}


def entry_of(person: Person | None, e: GeniEntry) -> dict[str, Any]:
    """One `profiles_to_consolidate` entry: a person's options and its Geni side."""
    entry: dict[str, Any] = {"profile_names": list(e.legacy)}
    if e.moved:
        entry["generate_moved_block"] = True
    if e.keeper is not None:
        entry["keeper"] = e.keeper
    if e.adopt_external:
        entry["adopt_external"] = True
    if e.lifecycle_ignore_changes:
        entry["lifecycle_ignore_changes"] = list(e.lifecycle_ignore_changes)
    o = options_of(person) if person is not None else None
    if o is not None and o.name is not None:
        entry["preference"] = GeniProfile(**profile_fields([o.name]))
    if o is not None and o.reject:
        entry["ignore"] = [GeniProfile(**profile_fields(group.facts)) for group in o.reject]
    known = [GeniProfile(**profile_fields(group.facts)) for group in o.known] if o is not None else []
    raw = list(e.additional_info)
    if KNOWN not in raw:
        raw.insert(0, KNOWN)
    items: list[GeniProfile] = []
    for item in raw:
        if item is KNOWN:
            items += known
        else:
            assert isinstance(item, GeniProfile)
            items.append(item)
    if items:
        entry["additional_info"] = items
    fixed = profile_fields(o.fixed) if o is not None else {}
    for event, body in e.places:
        _place_raw(e, event, body, known, fixed)
    if fixed or e.override is not None:
        entry["override"] = GeniProfile(**fixed, **(_raw_fields(e.override) if e.override is not None else {}))
    return entry


def _place_raw(e: GeniEntry, event: str, body: str, known: list[GeniProfile], fixed: dict[str, Any]) -> None:
    """`geni(places={event: body})`: the one event of that kind with no place, among the person's `known=` groups
    and `fixed=`, takes the raw body as its location."""
    held: list[tuple[GeniProfile | None, GeniEvent]] = [(g, getattr(g, event)) for g in known
                                                        if getattr(g, event) is not None]
    if event in fixed:
        held.append((None, fixed[event]))
    if len(held) != 1 or held[0][1].location is not None:
        raise FoldErrors([FoldError(e.site, t("folds.adapter.place_target", event=event, count=len(held)))])
    group, old = held[0]
    placed = GeniEvent(date=old.date, location=body)
    if group is None:
        fixed[event] = placed
    else:
        setattr(group, event, placed)


def _union_entry(u: Any) -> dict[str, Any]:
    entry: dict[str, Any] = {}
    if u.union_names:
        entry["union_names"] = list(u.union_names)
    if u.exclude_children:
        entry["exclude_children"] = list(u.exclude_children)
    if u.undocumented_children:
        entry["undocumented_children"] = list(u.undocumented_children)
    if u.undocumented_partner is not None:
        entry["undocumented_partner"] = u.undocumented_partner
    if u.override is not None:
        assert isinstance(u.override, GeniUnion)
        entry["override"] = u.override
    return entry


def mention_key(m: Mention | Implied) -> str:
    """The key a mention's profile has before any fold: its persona's id, an implied head `<record>/head`."""
    return m.id if isinstance(m, Mention) else f"{m.record}/{m.role}"


def _claimed_twice(folds: Folds) -> list[FoldError]:
    """A mention two persons claim, as the folds' check against the records says it (`check_folds`): a fold by
    mentions read without that check (a translation's) gives it to neither."""
    errors: list[FoldError] = []
    owner: dict[str, tuple[Person, Any]] = {}
    for person in folds.persons:
        for m in person.mentions:
            key = mention_key(m)
            if key in owner:
                first, where = owner[key]
                shown = m.id if isinstance(m, Mention) else f"{m.record} {m.role}"
                errors.append(FoldError(m.site, t("folds.adapter.mention_twice", id=shown, person=first.id,
                                                  site=where)))
            else:
                owner[key] = (person, m.site)
    return errors


def legacy_stands(layer: GeniLayer) -> bool:
    """Whether a `geni(…)` entry of the layer still writes a `legacy` string: a keyed village folds by them until the
    last is gone, and by its persons' mentions after."""
    return any(e.legacy for e in layer.entries)


def _refuse_mixed(folds: Folds, layer: GeniLayer) -> None:
    """A keyed village folds by `legacy` while a string stands and by the mentions once none is left — never both: an
    entry with no `legacy` whose person has mentions, beside entries with it, is refused (`FoldErrors`), naming both
    groups."""
    mentioned = {p.id for p in folds.persons if p.mentions}
    without = [e for e in layer.entries if not e.legacy and e.person in mentioned]
    if not without:
        return
    def named(ids: list[str]) -> str:
        return ", ".join(ids[:5]) + (f" (+{len(ids) - 5})" if len(ids) > 5 else "")
    raise FoldErrors([FoldError(without[0].site, t(
        "folds.adapter.mixed", without=named([e.person for e in without]),
        legacy=named([e.person for e in layer.entries if e.legacy])))])


_KEY_PREFIX = "r1:"


def _union_side(u: UnionEntry) -> tuple[list[str], list[str]]:
    """A union fold's union names, and the profiles its hints name."""
    partner = (u.undocumented_partner,) if u.undocumented_partner else ()
    return list(u.union_names), [*u.undocumented_children, *u.exclude_children, *partner]


def union_side_keyed(layer: GeniLayer) -> bool:
    """Whether the union side of a layer is written in keys: a union by its key (`<record>#<kind>`), a profile by a
    mention's id — every such name starts `r1:`."""
    return any(name.startswith(_KEY_PREFIX) for u in layer.unions for names in _union_side(u) for name in names)


def union_side_forms(layer: GeniLayer) -> tuple[list[tuple[UnionEntry, str]], list[tuple[UnionEntry, str]]]:
    """The names of a layer's union side written as keys, and those written as res_names, each with its fold, in
    order: a fold's person id and a managed source (`data.…`) are neither — of both forms."""
    persons = {e.person for e in layer.entries}
    keyed: list[tuple[UnionEntry, str]] = []
    plain: list[tuple[UnionEntry, str]] = []
    for u in layer.unions:
        unions, profiles = _union_side(u)
        for name in unions:
            (keyed if name.startswith(_KEY_PREFIX) else plain).append((u, name))
        for name in profiles:
            if name.startswith(_KEY_PREFIX):
                keyed.append((u, name))
            elif not name.startswith("data.") and name not in persons:
                plain.append((u, name))
    return keyed, plain


def _refuse_union_form(layer: GeniLayer) -> None:
    """The union side of a keyed village follows its profiles': res_names while a `legacy` string stands, keys once
    none is left — of one form, the other refused (`FoldErrors`), each name with its fold's site. A fold's person id
    and a managed source (`data.…`) are of both; a village with no `geni(…)` entry has no profiles' form to follow, and
    its union side is of one form or the other."""
    keyed, plain = union_side_forms(layer)
    errors: list[FoldError] = []
    if keyed and legacy_stands(layer):
        errors = [FoldError(u.site, t("folds.adapter.union_key_beside_legacy", fold=u.key, name=name))
                  for u, name in keyed]
    elif plain and layer.entries and not legacy_stands(layer):
        errors = [FoldError(u.site, t("folds.adapter.union_res_name_without_legacy", fold=u.key, name=name))
                  for u, name in plain]
    elif keyed and plain:
        errors = [FoldError(plain[0][0].site, t("folds.adapter.union_mixed", key=keyed[0][1], name=plain[0][1]))]
    if errors:
        raise FoldErrors(errors)


def build(folds: Folds, layer: GeniLayer, text: str = "", *, by_mentions: bool = False) -> SimpleNamespace:
    """The namespace a reader of `generate_config_names.py` reads, from the folds and the layer.

    `by_mentions` (a village addressed by its records' ids, `[geni] addresses = "r1"`) whose layer writes no `legacy`
    string any more: each entry also lists its person's mentions (`mentions`, the keys of their profiles, in the
    person's order), and `fold_mentions` maps every such key to its person — what the translator folds by
    (`Consolidation.mentions`). A mention two persons claim is refused (`FoldErrors`). While a `legacy` string stands,
    the village folds by its strings as the res_name addresses do (the translation holds them to the mentions,
    `check_geni_layer`), and `fold_mentions` is None, as without `by_mentions`.

    `by_mentions`, the union side follows the profiles' (`_refuse_union_form`): `keyed_unions` says it is written in
    keys — `union_move_list_v2` then maps a union's key to its fold, and the hints name profiles by key
    (`Consolidation.keyed_unions`)."""
    persons = {p.id: p for p in folds.persons}
    carried = {e.person for e in layer.entries}
    errors = [FoldError(p.site, t("folds.adapter.unread_options", id=p.id)) for p in folds.persons
              if p.id not in carried and any(True for _ in options_of(p).facts())]
    if errors:
        raise FoldErrors(errors)
    profiles = {e.person: entry_of(persons.get(e.person), e) for e in layer.entries}
    profile_move_list = {name: key for key, entry in profiles.items() for name in entry["profile_names"]}
    fold_mentions: dict[str, str] | None = None
    if by_mentions and legacy_stands(layer):
        _refuse_mixed(folds, layer)
    if by_mentions:
        _refuse_union_form(layer)
    if by_mentions and not legacy_stands(layer):
        errors = _claimed_twice(folds)
        if errors:
            raise FoldErrors(errors)
        fold_mentions = {}
        for key, entry in profiles.items():
            person = persons.get(key)
            entry["mentions"] = [mention_key(m) for m in person.mentions] if person is not None else []
            for m in entry["mentions"]:
                fold_mentions[m] = key
    unions = {u.key: _union_entry(u) for u in layer.unions}
    union_move_list_v2 = {name: key for key, entry in unions.items() for name in entry.get("union_names", [])}
    return SimpleNamespace(profiles_to_consolidate=profiles, unions_to_consolidate=unions,
                           profile_move_list=profile_move_list, union_move_list_v2=union_move_list_v2,
                           fold_mentions=fold_mentions,
                           keyed_unions=fold_mentions is not None and union_side_keyed(layer), __text__=text)


def fold_text(village_dir: Path, folds: Folds, layer: GeniLayer) -> str:
    """The text of a village's folds — its `persons/*.py`, in name order, then its `geni.py` — as the old config's
    text stood: a reader asks it whether the config names a res_name (`LooseIndex.is_loose`).

    A person no `geni(…)` call carries is joined by the res_name its mentions share (D5), which the old config never
    wrote; its id — the codemod writes that res_name — is the folds' own name, so where `person(…)` and
    `different(…)` say it, it is blanked here. A comment still says what it says."""
    root = Path(village_dir)
    unnamed = {p.id for p in folds.persons} - {e.person for e in layer.entries}
    paths = [*fold_files(root), *([root / GENI_FILE] if (root / GENI_FILE).is_file() else [])]
    return "".join(_without_ids(fold_source(p), unnamed) for p in paths)


def _without_ids(text: str, ids: Collection[str]) -> str:
    """`text` with each string literal of `ids` that a `person(…)` call takes as its id, or a `different(…)` call as
    a person, blanked to `""`. An id passed in a name, not a literal, stays as written."""
    if not ids:
        return text
    try:
        tree = ast.parse(text)
    except SyntaxError:
        return text
    spans: list[tuple[int, int, int, int]] = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        f = node.func
        name = f.id if isinstance(f, ast.Name) else f.attr if isinstance(f, ast.Attribute) else ""
        args = node.args[:1] if name == "person" else node.args if name == "different" else []
        spans += [(a.lineno, a.col_offset, a.end_lineno or a.lineno, a.end_col_offset or 0) for a in args
                  if isinstance(a, ast.Constant) and isinstance(a.value, str) and a.value in ids]
    # Lines as `ast` counts them — split at "\n" alone, not at the form feeds `str.splitlines` splits at too — in
    # bytes, as its columns count.
    lines = text.encode("utf-8").split(b"\n")
    for line, col, end_line, end_col in sorted(spans, reverse=True):  # from the end: earlier offsets hold
        head, tail = lines[line - 1][:col], lines[end_line - 1][end_col:]
        lines[line - 1:end_line] = [head + b'""' + tail]
    return b"\n".join(lines).decode("utf-8")


def legacy_config(village_dir: Path) -> SimpleNamespace:
    """The village's consolidation structures from its folds (`persons/*.py`, unchecked against the records:
    that is the fold check's) and its `geni.py`."""
    folds, errors = read_folds(village_dir)
    if errors:
        raise FoldErrors(errors)
    layer = load_geni_layer(village_dir, folds)
    return build(folds, layer, fold_text(village_dir, folds, layer), by_mentions=addresses_mode(village_dir) == "r1")


def structure(value: Any) -> Any:
    """A config value as plain data — the Geni models by their attributes — for comparing two configs: the old
    `generate_config_names.py` and this adapter's (the codemod's check)."""
    if isinstance(value, GeniProfile | GeniEvent | GeniDate | GeniUnion):
        return (type(value).__name__, {k: structure(v) for k, v in sorted(vars(value).items())})
    if isinstance(value, dict):
        return {k: structure(v) for k, v in value.items()}  # pyright: ignore[reportUnknownVariableType]
    if isinstance(value, list | tuple):
        return [structure(v) for v in value]  # pyright: ignore[reportUnknownVariableType]
    if isinstance(value, set | frozenset):
        return sorted(structure(v) for v in value)  # pyright: ignore[reportUnknownVariableType, reportUnknownArgumentType]
    return value


def translated_objects(gen: Any, ids: Any) -> tuple[dict[str, Any], dict[str, Any]]:
    """(persona id → DSL person, record id → record) of every record a finished translation was fed: what a fold's
    mention is matched to the translator's profiles by."""
    from verso.core.folds.index import persona_slots
    from verso.core.records.ids import records_of
    personas: dict[str, Any] = {}
    records: dict[str, Any] = {}
    for _, record_set in gen.fed_sources:
        for record in records_of(record_set):
            try:
                record_id = ids(record)
            except KeyError:
                continue
            records[record_id] = record
            for role, slot, who in persona_slots(record):
                personas[ids.persona(record, role, slot)] = who
    return personas, records


def check_geni_layer(layer: GeniLayer, folds: Folds, gen: Any, personas: dict[str, Any],
                     records: dict[str, Any], *, keyed: bool = False) -> list[FoldError]:
    """The Geni layer against a finished translation (today's CST001/CST002, and the legacy strings' agreement
    with the mentions), for the persons that have a `geni(…)` entry:

    - every legacy string folds a profile the translation produced, every union name a union;
    - every mention (implied ones too) of such a person is reached by exactly one of its legacy strings — a
      dormant mention, whose record the translation was not fed, is passed over;
    - a legacy string that reaches a persona reaches one of its own person's mentions;
    - a string that reaches no mention names a profile minted for no persona (a head-of-family stub);
    - `exclude_children`, `undocumented_children` and `undocumented_partner` name a profile of the translation,
      or a managed source (`data.…`);
    - a person with no entry is carried to Geni by its res_name alone (D5): its mentions must share one;
    - `keyed` (a village addressed by its records' ids, while its `legacy` stands): a string that folds a household's
      head stub is its person's `implied(…)` of that household — the fold its mentions keep once `legacy` is gone.

    A fold by mentions (`[geni] addresses = "r1"`, no `legacy` left) is its person's mentions by construction. There a
    person with an entry must have a mention the translation gives a profile (its options fold into nothing
    otherwise); the unions and a person with no entry are held as above."""
    cons = gen.consolidation
    if getattr(cons, "by_mentions", False):
        return _check_by_mentions(layer, folds, gen, personas, records)
    errors: list[FoldError] = []
    entries = {e.person: e for e in layer.entries}
    owner = {s: e.person for e in layer.entries for s in e.legacy}
    mentioned: dict[str, str] = {}
    reached: set[str] = set()
    for p in folds.persons:
        e = entries.get(p.id)
        if e is None:
            errors += _uncarried(p, gen, personas, records)
            continue
        for m in p.mentions:
            if isinstance(m, Mention):
                mentioned[m.id] = p.id
                who = personas.get(m.id)
                minted = gen.profile_minted_for(who) if who is not None else None
            else:
                assert isinstance(m, Implied)
                record = records.get(m.record)
                minted = gen.stub_minted_for(record) if record is not None else None
            if minted is None:
                continue
            origin = cons.config_name_for(minted)
            shown = m.id if isinstance(m, Mention) else f"{m.record} {m.role}"
            if origin is None or origin not in e.legacy:
                errors.append(FoldError(m.site, t("folds.geni_check.unreached", mention=shown, res_name=minted,
                                                  found=origin or "—")))
            else:
                reached.add(origin)
    for persona, who in personas.items():
        minted = gen.profile_minted_for(who)
        origin = cons.config_name_for(minted) if minted is not None else None
        person = owner.get(origin) if origin is not None else None
        if person is not None and mentioned.get(persona) != person:
            errors.append(FoldError(entries[person].site, t("folds.geni_check.unmentioned", legacy=origin,
                                                            persona=persona, id=person)))
    for e in layer.entries:
        for s in e.legacy:
            # A string that reaches no mention and folds a profile is a stub's (minted for no persona): one that
            # folded a persona's profile was reported above, as unmentioned.
            if s not in cons.hit_profile_keys:
                errors.append(FoldError(e.site, t("folds.geni_check.dead_legacy", legacy=s)))
    if keyed:
        errors += _stubs_unimplied(folds, entries, owner, gen, records)
    return errors + _check_unions(layer, gen)


def _stubs_unimplied(folds: Folds, entries: dict[str, GeniEntry], owner: dict[str, str], gen: Any,
                     records: dict[str, Any]) -> list[FoldError]:
    """A household's head stub a person's legacy string folds, which the person does not name by `implied(…)`."""
    from verso.core import plugins
    rules = plugins.folds()
    implies = rules.implies if rules is not None else None
    cons = gen.consolidation
    implied = {(p.id, m.record) for p in folds.persons for m in p.mentions
               if isinstance(m, Implied) and m.role == "head"}
    errors: list[FoldError] = []
    for record_id, record in records.items():
        stub = gen.stub_minted_for(record)
        origin = cons.config_name_for(stub) if stub is not None else None
        person = owner.get(origin) if origin is not None else None
        if person is None or (person, record_id) in implied:
            continue
        pin = implies(record).get("head", "") if implies is not None else ""
        errors.append(FoldError(entries[person].site, t("folds.geni_check.stub_unimplied", legacy=origin,
                                                        id=person, implied=f'implied("{record_id}", "head", "{pin}")')))
    return errors


def _produced(m: Mention | Implied, gen: Any, personas: dict[str, Any], records: dict[str, Any]) -> str | None:
    """The res_name the translation minted for a mention's profile (an implied head's: its household's stub), or
    None — a dormant mention, whose record it was not fed, or a persona it gave no profile."""
    if isinstance(m, Mention):
        who = personas.get(m.id)
        return gen.profile_minted_for(who) if who is not None else None
    record = records.get(m.record)
    return gen.stub_minted_for(record) if record is not None and m.role == "head" else None


def _check_by_mentions(layer: GeniLayer, folds: Folds, gen: Any, personas: dict[str, Any],
                       records: dict[str, Any]) -> list[FoldError]:
    """`check_geni_layer` of a fold by mentions."""
    entries = {e.person: e for e in layer.entries}
    errors: list[FoldError] = []
    for p in folds.persons:
        e = entries.get(p.id)
        if e is None:
            errors += _uncarried(p, gen, personas, records)
        else:
            produced = [m for m in p.mentions if _produced(m, gen, personas, records) is not None]
            if not produced:
                errors.append(FoldError(e.site, t("folds.geni_check.no_mention_produced", id=p.id)))
            elif e.moved and e.keeper is None and not e.adopt_external and len(produced) > 1:
                # The default keeper would be the first mention, not necessarily the one legacy's order kept: written
                # out, removing `legacy` moves no keeper.
                errors.append(FoldError(e.site, t("folds.geni_check.no_keeper", id=p.id)))
    return errors + _check_unions(layer, gen)


def _check_unions(layer: GeniLayer, gen: Any) -> list[FoldError]:
    """Every union name folds a union of the translation; a union's children and partner name a profile of it, or a
    managed source (`data.…`)."""
    cons = gen.consolidation
    errors: list[FoldError] = []
    produced = set(gen.canonical_profiles()) | gen.minted_res_names()
    # A union side written in keys: a hint's key reads as the res_name its appearance was minted as.
    minted_name = cons.minted_name if getattr(cons, "keyed_unions", False) else None
    for u in layer.unions:
        for name in u.union_names:
            if name not in cons.hit_union_keys:
                errors.append(FoldError(u.site, t("folds.geni_check.dead_union", name=name)))
        for name in (*u.exclude_children, *u.undocumented_children,
                     *((u.undocumented_partner,) if u.undocumented_partner else ())):
            read = minted_name(name) if minted_name is not None else name
            if read is None or (not read.startswith("data.") and read not in produced
                                and read not in cons.profile_move_list and not cons.is_target(read)):
                errors.append(FoldError(u.site, t("folds.geni_check.no_profile", name=name)))
    return errors


def _uncarried(p: Any, gen: Any, personas: dict[str, Any], records: dict[str, Any]) -> list[FoldError]:
    """A person with no `geni(…)` entry whose translated mentions mint more than one res_name: Geni would keep
    them apart, and the fold would do nothing there."""
    minted: set[str] = set()
    for m in p.mentions:
        if isinstance(m, Mention):
            who = personas.get(m.id)
            name = gen.profile_minted_for(who) if who is not None else None
        else:
            record = records.get(m.record)
            name = gen.stub_minted_for(record) if record is not None else None
        if name is not None:
            minted.add(name)
    if len(minted) < 2:
        return []
    return [FoldError(p.site, t("folds.geni_check.uncarried", id=p.id, names=", ".join(sorted(minted))))]


def geni_layer_findings(village_dir: Path, gen: Any, ids: Any, *, keyed: bool | None = None) -> list[FoldError]:
    """`check_geni_layer` for a village after its translation (`ids` counted the records it was fed); `keyed` as its
    addresses are (`[geni] addresses`) unless given — `verso r1-migrate` asks a village of labels what its keyed tree
    would refuse."""
    folds, errors = read_folds(village_dir)
    if errors:
        return errors
    layer = load_geni_layer(village_dir, folds)
    if keyed:
        try:
            if legacy_stands(layer):
                _refuse_mixed(folds, layer)
            _refuse_union_form(layer)
        except FoldErrors as e:
            return list(e.errors)
    personas, records = translated_objects(gen, ids)
    return check_geni_layer(layer, folds, gen, personas, records,
                            keyed=addresses_mode(village_dir) == "r1" if keyed is None else keyed)
