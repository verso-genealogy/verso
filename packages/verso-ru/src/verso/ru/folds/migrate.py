"""folds-migrate: a village's `generate_config_names.py` written as person folds — `persons/*.py` and `geni.py`.

    verso folds-migrate --village Горюхино [--report PATH] [--apart RES_NAME …]
    verso folds-migrate --village Горюхино --check

The village is translated once with its old config, every record admitted, and each `profile_names` string is
resolved through the translator's own matcher (aliases and the stripped-surname fallback included) to the personas
whose profiles it folds — a mention each, with the slug its record gives — or to the household whose unrecorded head
the translator minted it for (an implied mention, `implied(record, "head", pin)`). Then:

- each entry becomes a `person(…)` in `persons/<surname>.py` (`_bez_familii.py` without one) and a `geni(…)` in
  `geni.py`, in the config's order: the strings verbatim as `legacy`, the state options, the raw profiles of what only
  Geni reads (`projects`, `about`); `preference`, `ignore`, `additional_info` and `override`'s other fields become the
  person's `name=`, `reject=`, `known=` and `fixed=` (table A1), the groups kept;
- the union folds become `geni_union(…)`;
- a res_name two personas share and no entry folds (D5) becomes an explicit `person(…)` — or `different(…)` for a
  res_name the owner ruled two people (`--apart`);
- a comment goes with its entry: a block about Geni alone (every line names a Geni profile, union, project, state
  block or Terraform) to `geni.py`, any other to `persons/` — a block that mixes both is listed for review;
- a string that folds nothing is dropped and listed (dead), and so is a union name that folds nothing — unless its
  entry writes state blocks (`generate_moved_block`), whose `moved`/`removed` it would take along; a string that folds
  something no mention can name, an ignored event with a place, a value
  the vocabulary cannot hold (a place not of the corpus) or an `additional_info` that interleaves the two layers stops
  the codemod with exit 2 and nothing written: it never guesses.

The old file is renamed `generate_config_names.py.legacy`, which only `--check` reads. `--check` rebuilds today's
structures from the new files (`verso.ru.targets.geni.legacy_config`) and holds them to the old: every entry and union
fold, their order, `additional_info`'s order, the move lists, the state blocks (`moved`/`removed`), the answers of `is_loose` (which res_names the folds'
text names) and the partition of the admitted personas into persons — the dead strings excepted. Exit 1 on the first
difference, naming where.
"""
from __future__ import annotations

import argparse
import ast
import io
import json
import re
import sys
import tokenize
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from types import SimpleNamespace
from typing import Any

from verso.core import places
from verso.core.folds.index import persona_slots
from verso.core.pipeline.config import run_config
from verso.core.records.ids import RecordIds, persona_id, records_of
from verso.core.targets.geni import GeniDate, GeniEvent, GeniProfile, GeniUnion
from verso.core.targets.geni.layer import GENI_FILE, GENI_ONLY, set_fields
from verso.ru.folds.rules import implies, slug_of
from verso.ru.messages import t

CONFIG = "generate_config_names.py"
LEGACY = CONFIG + ".legacy"
NO_SURNAME = "_bez_familii"
# A comment line about Geni alone: a profile, union or project id, a state block, Terraform, a merge on Geni.
_GENI_LINE = re.compile(r"profile-\d|union-\d|project-\d|terraform|moved|removed\{|destroy|keeper|adopt_external|"
                        r"lifecycle|import geni|data\.geni|tf-plan|\bapply\b|merge center|tree.?conflict|\bgeni\b|"
                        r"проект", re.I)  # i18n: content — a word of the comments it sorts
_NAME_FIELDS = (("first_name", "given"), ("middle_name", "patronymic"), ("last_name", "surname"),
                ("birth_last_name", "maiden"))
_EVENTS = (("birth", "Birth"), ("baptism", "Baptism"), ("death", "Death"), ("burial", "Burial"))


class Unresolved(Exception):
    """What the codemod cannot write without a guess."""


# --- the old config: values and their place in the source

def load_old(path: Path) -> Any:
    """The old config, run as `load_config` runs it — read directly, whatever the village holds beside it."""
    return run_config(path, f"generate_config_names__{path.parent.name}_old")


@dataclass
class Spans:
    """Where each profile entry and union entry lies in the old file (first and last line), in source order."""
    profiles: dict[str, tuple[int, int]] = field(default_factory=dict[str, tuple[int, int]])
    unions: dict[str, tuple[int, int]] = field(default_factory=dict[str, tuple[int, int]])
    dicts: list[tuple[int, int]] = field(default_factory=list[tuple[int, int]])  # the two dicts' own lines


def spans_of(text: str) -> Spans:
    spans = Spans()
    for node in ast.walk(ast.parse(text)):
        target: str | None = None
        dicts: list[ast.Dict] = []
        if isinstance(node, ast.Assign | ast.AnnAssign):
            name = node.targets[0] if isinstance(node, ast.Assign) else node.target
            if isinstance(name, ast.Name) and isinstance(node.value, ast.Dict):
                target, dicts = name.id, [node.value]
        elif (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "update"
              and isinstance(node.func.value, ast.Name)):
            target, dicts = node.func.value.id, [a for a in node.args if isinstance(a, ast.Dict)]
        if target not in ("profiles_to_consolidate", "unions_to_consolidate"):
            continue
        out = spans.profiles if target == "profiles_to_consolidate" else spans.unions
        for d in dicts:
            spans.dicts.append((d.lineno, d.end_lineno or d.lineno))
            for key, value in zip(d.keys, d.values, strict=True):
                if isinstance(key, ast.Constant) and isinstance(key.value, str):
                    out[key.value] = (key.lineno, value.end_lineno or value.lineno)
    return spans


def comments_by_anchor(text: str, spans: Spans) -> dict[tuple[str, str], list[list[str]]]:
    """The old file's comments, in blocks, by the entry they lie in or precede: ("person"|"union", key). A comment
    inside one of the two dicts after its last entry is that entry's; a comment outside both is the file's
    (`("file", "")`)."""
    anchors = sorted([(first, last, ("person", k)) for k, (first, last) in spans.profiles.items()] +
                     [(first, last, ("union", k)) for k, (first, last) in spans.unions.items()])
    out: dict[tuple[str, str], list[list[str]]] = {}
    previous_line, previous_anchor = -2, None
    for token in tokenize.generate_tokens(io.StringIO(text).readline):
        if token.type != tokenize.COMMENT:
            continue
        line = token.start[0]
        anchor: tuple[str, str] = ("file", "")
        inside = next(((a, b) for a, b in spans.dicts if a <= line <= b), None)
        if inside is not None:
            mine = [(first, last, a) for first, last, a in anchors if inside[0] <= first <= inside[1]]
            found = next((a for first, last, a in mine if first <= line <= last or first > line), None)
            if found is None and mine:
                found = mine[-1][2]
            anchor = found or anchor
        body = token.string[1:]
        body = body[1:] if body.startswith(" ") else body
        blocks = out.setdefault(anchor, [])
        if blocks and previous_anchor == anchor and line == previous_line + 1:
            blocks[-1].append(body)
        else:
            blocks.append([body])
        previous_line, previous_anchor = line, anchor
    return out


def about_geni(block: Sequence[str]) -> bool:
    """Whether a comment block is about Geni alone: every line of it names something of Geni's."""
    lines = [line for line in block if line.strip()]
    return bool(lines) and all(_GENI_LINE.search(line) for line in lines)


def mentions_geni(block: Sequence[str]) -> bool:
    return any(_GENI_LINE.search(line) for line in block)


# --- the translation: which personas each string folds

@dataclass
class Map:
    """The village translated with its old config: each persona's res_name, slug and the string folding it."""
    order: list[str] = field(default_factory=list[str])                 # personas, in the records' order
    minted: dict[str, str] = field(default_factory=dict[str, str])
    slug: dict[str, str] = field(default_factory=dict[str, str])
    surname: dict[str, str] = field(default_factory=dict[str, str])
    origin: dict[str, str] = field(default_factory=dict[str, str])       # persona → the string folding it
    stubs: dict[str, str] = field(default_factory=dict[str, str])        # household record id → its stub's string
    pins: dict[str, str] = field(default_factory=dict[str, str])         # household record id → its pin
    hit: set[str] = field(default_factory=set[str])
    hit_unions: set[str] = field(default_factory=set[str])
    gen: Any = None
    ids: Any = None


def build_map(village: Path, path: Path) -> Map:
    """Which personas each string of the old config at `path` folds: the village translated with it. The translator
    gets a copy of the config of its own — it writes into the objects it is given (an override's place into the very
    event an `additional_info` item gave the profile) — so the codemod writes, and `--check` holds, what the file says."""
    from verso.ru.pipeline.translate import translate_village
    ids = RecordIds()
    gen, _ = translate_village(village, admit_all_unreviewed=True, ids=ids, config=load_old(path))
    cons = gen.consolidation
    out = Map(gen=gen, ids=ids, hit=set(cons.hit_profile_keys), hit_unions=set(cons.hit_union_keys))
    for _, record_set in gen.fed_sources:
        for record in records_of(record_set):
            try:
                record_id = ids(record)
            except KeyError:
                continue
            stub = gen.stub_minted_for(record)
            if stub is not None:
                found = cons.config_name_for(stub)
                if found is not None:
                    out.stubs[record_id] = found
                out.pins[record_id] = implies(record).get("head", "")
            for role, slot, who in persona_slots(record):
                pid = persona_id(record_id, role, slot)
                minted = gen.profile_minted_for(who)
                if minted is None:
                    continue
                out.order.append(pid)
                out.minted[pid] = minted
                out.slug[pid] = slug_of(record, role, slot, who)
                out.surname[pid] = who.last_name_modern or getattr(who, "birth_last_name_modern", None) or ""
                found = cons.config_name_for(minted)
                if found is not None:
                    out.origin[pid] = found
    return out


# --- values: the old config's Geni models as the fold's vocabulary, written as source

def q(text: str) -> str:
    """A Python string literal of `text`, double-quoted (triple where it spans lines)."""
    if "\n" in text and "'''" not in text and "\\" not in text and not text.endswith("'"):
        return "'''" + text + "'''"
    return json.dumps(text, ensure_ascii=False)


def _place(body: str | None, where: str) -> str | None:
    if body is None:
        return None
    key = places.current().key_for_body(body)
    if key is None:
        raise Unresolved(t("folds.migrate.place", where=where, body=body.strip().splitlines()[0] if body.strip() else ""))
    return key


def date_src(d: GeniDate) -> str:
    parts = [repr(v) for v in (d.year, d.month, d.day)]
    while parts and parts[-1] == "None":
        parts.pop()
    keywords = [f"{k}={v!r}" for k, v in (("circa", d.circa), ("range", d.date_range), ("end_year", d.end_year),
                                         ("end_month", d.end_month), ("end_day", d.end_day),
                                         ("end_circa", d.end_circa)) if v]
    return f"Date({', '.join(parts + keywords)})"


def event_src(kind: str, event: GeniEvent, where: str, *, date_only: bool = False) -> str:
    date = event.date
    place = None if date_only else _place(event.location, where)
    if date is not None and place is None and date.year and date.date_range in ("after", "before") and not any(
            (date.month, date.day, date.circa, date.end_year, date.end_month, date.end_day, date.end_circa)):
        return f"{kind}({date.date_range}={date.year})"
    args = [date_src(date)] if date is not None else []
    if place is not None:
        args.append(f"place={q(place)}")
    if not args:
        raise Unresolved(t("folds.migrate.empty_event", where=where, kind=kind))
    return f"{kind}({', '.join(args)})"


def name_src(profile: GeniProfile, *, aliases: bool = True) -> str | None:
    parts = [f"{key}={q(getattr(profile, attr))}" for attr, key in _NAME_FIELDS if getattr(profile, attr)]
    if aliases and profile.nicknames:
        parts.append("aliases=[" + ", ".join(q(n) for n in profile.nicknames) + "]")
    return f"Name({', '.join(parts)})" if parts else None


def facts_src(profile: GeniProfile, where: str, *, allowed: Iterable[str], reject: bool = False,
              raw_places: dict[str, str] | None = None) -> list[str]:
    """A raw profile's neutral fields as the vocabulary's facts; a field outside `allowed` stops the codemod. An
    event placed where no place of the corpus is goes without its place, which `raw_places` takes for `geni.py`
    (`geni(places=…)`); without `raw_places` it stops the codemod."""
    fields = set_fields(profile)
    extra = [f for f in fields if f not in set(allowed)]
    if extra:
        raise Unresolved(t("folds.migrate.field", where=where, field=", ".join(extra)))
    out: list[str] = []
    name = name_src(profile, aliases=not reject)
    if name is not None:
        out.append(name)
    for attr, kind in _EVENTS:
        event = getattr(profile, attr)
        if event is not None:
            if reject and event.location:
                raise Unresolved(t("folds.migrate.reject_place", where=where, kind=kind))
            if raw_places is not None and event.location and places.current().key_for_body(event.location) is None:
                if attr in raw_places:
                    raise Unresolved(t("folds.migrate.raw_place_twice", where=where, event=attr))
                raw_places[attr] = event.location
                event = GeniEvent(date=event.date)
            out.append(event_src(kind, event, where, date_only=reject))
    if profile.current_residence:
        out.append(f"Residence({q(_place(profile.current_residence, where) or '')})")
    if profile.occupation:
        out.append(f"Occupation({q(profile.occupation)})")
    if profile.cause_of_death:
        out.append(f"CauseOfDeath({q(profile.cause_of_death)})")
    return out


_NAMES = {"first_name", "middle_name", "last_name", "birth_last_name", "nicknames"}
_NEUTRAL = _NAMES | {"birth", "baptism", "death", "burial", "current_residence", "occupation", "cause_of_death"}


def raw_src(profile: GeniProfile) -> str:
    parts = []
    if profile.projects:
        parts.append("projects=[" + ", ".join(q(p) for p in profile.projects) + "]")
    if profile.about:
        parts.append(f"about={q(profile.about)}")
    return f"GeniProfile({', '.join(parts)})"


# --- one entry

@dataclass
class Person:
    key: str
    mentions: list[str]                      # source lines: mention(…) / implied(…)
    options: list[str]                       # source: name=…, reject=…, known=…, fixed=…
    comments: list[list[str]]
    surname: str = ""


@dataclass
class Geni:
    key: str
    legacy: list[str]
    options: list[str]
    comments: list[list[str]]


@dataclass
class Result:
    persons: list[Person] = field(default_factory=list[Person])
    geni: list[Geni] = field(default_factory=list[Geni])
    unions: list[Geni] = field(default_factory=list[Geni])
    different: list[tuple[str, list[str]]] = field(default_factory=list[tuple[str, list[str]]])
    dead: list[tuple[str, str]] = field(default_factory=list[tuple[str, str]])
    unresolved: list[str] = field(default_factory=list[str])
    mixed: list[tuple[str, str]] = field(default_factory=list[tuple[str, str]])
    explicit: list[str] = field(default_factory=list[str])
    comments: Counter[str] = field(default_factory=Counter[str])
    file_notes: list[list[str]] = field(default_factory=list[list[str]])
    dead_unions: list[tuple[str, str]] = field(default_factory=list[tuple[str, str]])


def _mention(m: Map, pid: str) -> str:
    return f"mention({q(pid)}, {q(m.slug[pid])})"


def convert_entry(key: str, entry: Mapping[str, Any], m: Map, result: Result,
                  comments: list[list[str]]) -> None:
    where = f"profiles_to_consolidate[{key!r}]"
    names = list(entry.get("profile_names") or [])
    reached: dict[str, list[str]] = {}
    for pid in m.order:
        s = m.origin.get(pid)
        if s is not None:
            reached.setdefault(s, []).append(pid)
    stubs: dict[str, list[str]] = {}
    for record_id, s in m.stubs.items():
        stubs.setdefault(s, []).append(record_id)
    mentions: list[str] = []
    legacy: list[str] = []
    surnames: Counter[str] = Counter()
    for s in names:
        personas, households = reached.get(s, []), stubs.get(s, [])
        if not personas and not households:
            if s in m.hit:
                raise Unresolved(t("folds.migrate.unreached", where=where, legacy=s))
            if entry.get("generate_moved_block"):
                # Its `moved`/`removed{destroy=false}` block goes with it: for an address still in state, a destroy.
                raise Unresolved(t("folds.migrate.dead_in_state", where=where, legacy=s))
            result.dead.append((key, s))
            continue
        legacy.append(s)
        for pid in personas:
            mentions.append(_mention(m, pid))
            if m.surname.get(pid):
                surnames[m.surname[pid]] += 1
        for record_id in households:
            mentions.append(f"implied({q(record_id)}, \"head\", {q(m.pins[record_id])})")
    if not mentions:
        raise Unresolved(t("folds.migrate.no_mention", where=where))
    options: list[str] = []
    pref = entry.get("preference")
    if pref is not None and set_fields(pref):  # an empty `GeniProfile()` pins nothing: the translator reads it as none
        options.append(f"name={facts_src(pref, where + '.preference', allowed=_NAMES)[0]}")
    ignores = entry.get("ignore") or []
    if ignores:
        groups = [f"Reject({', '.join(facts_src(i, where + '.ignore', allowed=_NAMES - {'nicknames'} | {'birth', 'baptism', 'death', 'burial'}, reject=True))})"
                  for i in ignores]
        options.append(f"reject=[{', '.join(groups)}]")
    known: list[str] = []
    raw_places: dict[str, str] = {}
    raw: list[str] = []
    kinds: list[str] = []
    for item in entry.get("additional_info") or []:
        fields = set(set_fields(item))
        geni_only = fields & GENI_ONLY["additional_info"]
        if geni_only and fields - geni_only:
            raise Unresolved(t("folds.migrate.mixed", where=where))
        if geni_only:
            raw.append(raw_src(item))
            kinds.append("g")
        else:
            known.append(f"Known({', '.join(facts_src(item, where + '.additional_info', allowed=_NEUTRAL, raw_places=raw_places))})")
            kinds.append("n")
    if known:
        options.append(f"known=[{', '.join(known)}]")
    fixed_src: list[str] = []
    override = entry.get("override")
    about = None
    if override is not None:
        about = override.about or None
        fixed_src = facts_src(override, where + ".override", allowed=_NEUTRAL - {"cause_of_death"} | {"about"},
                              raw_places=raw_places)
        if not fixed_src and about is None:
            raise Unresolved(t("folds.migrate.field", where=where + ".override", field="—"))
    if fixed_src:
        options.append(f"fixed=[{', '.join(fixed_src)}]")
    geni_options: list[str] = []
    if entry.get("keeper"):
        geni_options.append(f"keeper={q(entry['keeper'])}")
    if entry.get("generate_moved_block"):
        geni_options.append("moved=True")
    if entry.get("adopt_external"):
        geni_options.append("adopt_external=True")
    if entry.get("lifecycle_ignore_changes"):
        geni_options.append("lifecycle_ignore_changes=[" + ", ".join(q(x) for x in entry["lifecycle_ignore_changes"]) + "]")
    if raw:
        pattern = "".join(kinds)
        if re.fullmatch(r"n*g+", pattern):
            items = list(raw)
        elif re.fullmatch(r"g+n+", pattern):
            items = [*raw, "KNOWN"]
        else:
            raise Unresolved(t("folds.migrate.interleaved", where=where))
        geni_options.append(f"additional_info=[{', '.join(items)}]")
    if about is not None:
        geni_options.append(f"override=GeniProfile(about={q(about)})")
    if raw_places:
        # The adapter gives the body to the one event of its kind among known=/fixed=: the others must not exist.
        for attr in raw_places:
            held = [i for i in [*(entry.get("additional_info") or []), override] if i is not None
                    and not (set(set_fields(i)) & GENI_ONLY["additional_info"]) and getattr(i, attr, None) is not None]
            if len(held) != 1:
                raise Unresolved(t("folds.migrate.raw_place_twice", where=where, event=attr))
        geni_options.append("places={" + ", ".join(f"{q(k)}: {q(v)}" for k, v in raw_places.items()) + "}")
    unknown = set(entry) - {"profile_names", "preference", "ignore", "additional_info", "override", "keeper",
                            "generate_moved_block", "adopt_external", "lifecycle_ignore_changes"}
    if unknown:
        raise Unresolved(t("folds.migrate.field", where=where, field=", ".join(sorted(unknown))))
    to_persons: list[list[str]] = []
    to_geni: list[list[str]] = []
    for block in comments:
        if about_geni(block):
            to_geni.append(block)
            result.comments["geni"] += 1
        else:
            to_persons.append(block)
            result.comments["persons"] += 1
            if mentions_geni(block):
                result.mixed.append((key, "\n".join(block)))
    surname = (getattr(pref, "last_name", "") or getattr(pref, "birth_last_name", "")) if pref is not None else ""
    surname = surname or (surnames.most_common(1)[0][0] if surnames else "")
    result.persons.append(Person(key, mentions, options, to_persons, surname))
    result.geni.append(Geni(key, legacy, geni_options, to_geni))


def convert_union(key: str, entry: Mapping[str, Any], m: Map, result: Result, comments: list[list[str]]) -> None:
    where = f"unions_to_consolidate[{key!r}]"
    options: list[str] = []
    live = [n for n in entry.get("union_names") or [] if n in m.hit_unions]
    result.dead_unions += [(key, n) for n in entry.get("union_names") or [] if n not in m.hit_unions]
    if live:
        options.append("union_names=" + _list(live))
    for name in ("exclude_children", "undocumented_children"):
        if entry.get(name):
            options.append(f"{name}=" + _list(entry[name]))
    if entry.get("undocumented_partner"):
        options.append(f"undocumented_partner={q(entry['undocumented_partner'])}")
    override = entry.get("override")
    if override is not None:
        if not isinstance(override, GeniUnion) or override.marriage is None or any(
                getattr(override, f) for f in ("partner_1", "partner_2", "children", "foster_children")):
            raise Unresolved(t("folds.migrate.field", where=where, field="override"))
        event = override.marriage
        args = [f"date=GeniDate({_geni_date_args(event.date)})"] if event.date is not None else []
        if event.location is not None:
            args.append(f"location=location({q(_place(event.location, where) or '')})")
        options.append(f"override=GeniUnion(marriage=GeniEvent({', '.join(args)}))")
    unknown = set(entry) - {"union_names", "exclude_children", "undocumented_children", "undocumented_partner",
                            "override"}
    if unknown:
        raise Unresolved(t("folds.migrate.field", where=where, field=", ".join(sorted(unknown))))
    result.comments["geni"] += len(comments)
    result.unions.append(Geni(key, [], options, comments))


def _geni_date_args(d: GeniDate) -> str:
    return ", ".join(f"{k}={v!r}" for k, v in (("day", d.day), ("month", d.month), ("year", d.year),
                                              ("circa", d.circa), ("end_day", d.end_day), ("end_month", d.end_month),
                                              ("end_year", d.end_year), ("end_circa", d.end_circa),
                                              ("date_range", d.date_range)) if v)


def implicit_folds(m: Map, result: Result, apart: set[str]) -> None:
    """D5: a res_name two personas or more share, folded by no entry — one person, or `different` when ruled so."""
    taken = {p.key for p in result.persons}
    shared: dict[str, list[str]] = {}
    for pid in m.order:
        shared.setdefault(m.minted[pid], []).append(pid)
    for res_name, personas in shared.items():
        if len(personas) < 2 or any(p in m.origin for p in personas):
            continue
        mentions = [_mention(m, p) for p in personas]
        if res_name in apart:
            result.different.append((res_name, mentions))
            continue
        if res_name in taken:
            result.unresolved.append(str(t("folds.migrate.taken", res_name=res_name)))
            continue
        surnames = Counter(m.surname[p] for p in personas if m.surname.get(p))
        result.persons.append(Person(res_name, mentions, [], [], surnames.most_common(1)[0][0] if surnames else ""))
        result.explicit.append(res_name)


def convert(old: Any, text: str, m: Map, apart: Iterable[str] = ()) -> Result:
    result = Result()
    spans = spans_of(text)
    comments = comments_by_anchor(text, spans)
    for key, entry in getattr(old, "profiles_to_consolidate", {}).items():
        try:
            convert_entry(key, entry, m, result, comments.get(("person", key), []))
        except Unresolved as error:
            result.unresolved.append(str(error))
    for key, entry in getattr(old, "unions_to_consolidate", {}).items():
        try:
            convert_union(key, entry, m, result, comments.get(("union", key), []))
        except Unresolved as error:
            result.unresolved.append(str(error))
    implicit_folds(m, result, set(apart))
    result.file_notes = comments.get(("file", ""), [])
    return result


# --- writing

def file_of(surname: str) -> str:
    """A persons file's name by surname: its res_name spelling, the feminine ending folded to the masculine."""
    from verso.ru.naming.transliteration import generate_res_name
    if not surname:
        return NO_SURNAME
    stem = generate_res_name(surname).strip("_")
    for fem, masc in (("ova", "ov"), ("eva", "ev"), ("ina", "in"), ("yna", "yn"), ("aja", "ij")):
        if stem.endswith(fem):
            return stem[: -len(fem)] + masc
    return stem or NO_SURNAME


def _comment_lines(blocks: Sequence[Sequence[str]]) -> list[str]:
    return [("# " + line).rstrip() for block in blocks for line in block]


_VOCABULARY = ("Baptism", "Birth", "Burial", "CauseOfDeath", "Date", "Death", "Known", "Name", "Occupation", "Reject",
               "Residence", "different", "implied", "mention", "person")


def _imports(module: str, names: Iterable[str], body: str) -> str:
    used = sorted(n for n in names if re.search(rf"\b{n}\(", body) or (n == "KNOWN" and "KNOWN" in body))
    return f"from {module} import {', '.join(used)}\n" if used else ""


def person_src(p: Person) -> str:
    args = [*p.mentions, *p.options]
    lines = _comment_lines(p.comments) + [f"person({q(p.key)},"]
    lines += [f"       {a}," for a in args[:-1]] + [f"       {args[-1]})"]
    return "\n".join(lines)


def _list(items: Sequence[str]) -> str:
    """A list of strings: inline when short, else one to a line (the caller's indent is fixed up by `_indent`)."""
    inline = "[" + ", ".join(q(x) for x in items) + "]"
    if len(inline) <= 80:
        return inline
    return "[" + _BREAK + "".join(f"    {q(x)},{_BREAK}" for x in items) + "]"


# A line break of the codemod's own layout, re-indented by `_indent`; a break inside a string literal is the
# string's and is never touched.
_BREAK = "\x00"


def _indent(text: str, pad: str) -> str:
    return text.replace(_BREAK, "\n" + pad)


def geni_src(g: Geni, call: str = "geni") -> str:
    head = f"{call}({q(g.key)}"
    lines = _comment_lines(g.comments)
    args: list[str] = []
    if g.legacy:
        args.append("legacy=" + _list(g.legacy))
    args += g.options
    if not args:
        return "\n".join([*lines, head + ")"])
    pad = " " * (len(call) + 1)
    args = [_indent(a, pad) for a in args]
    if len(args) == 1 and "\n" not in args[0] and len(head) + len(args[0]) < 110:
        return "\n".join([*lines, f"{head}, {args[0]})"])
    return "\n".join([*lines, head + ",", *(f"{pad}{a}," for a in args[:-1]), f"{pad}{args[-1]})"])


def render(result: Result, village: str) -> dict[str, str]:
    """The files the folds are written in: `persons/<file>.py` by surname, and `geni.py`."""
    by_file: dict[str, list[str]] = {}
    for p in result.persons:
        by_file.setdefault(file_of(p.surname), []).append(person_src(p))
    # The comment names no res_name: the old config never wrote it, and a reader of the folds' text asks it whether
    # the config names one (`LooseIndex.is_loose`). The report lists them.
    for _, mentions in result.different:
        by_file.setdefault(NO_SURNAME, []).append(
            "# two people under one res_name (D5)\ndifferent(" + ",\n          ".join(mentions) + ")")
    out: dict[str, str] = {}
    header = f"# {village}: person folds, written by verso folds-migrate.\n"
    for name, chunks in sorted(by_file.items()):
        body = "\n\n".join(chunks) + "\n"
        out[f"persons/{name}.py"] = header + _imports("verso.ru.dsl.persons", _VOCABULARY, body) + "\n" + body
    chunks = [geni_src(g) for g in result.geni] + [geni_src(u, "geni_union") for u in result.unions]
    body = "\n\n".join(chunks) + "\n"
    imports = _imports("verso.core.targets.geni", ("GeniDate", "GeniEvent", "GeniProfile", "GeniUnion"), body)
    imports += _imports("verso.core.targets.geni.layer", ("KNOWN", "geni", "geni_union", "location"), body)
    notes = ""
    if result.file_notes:
        notes = "# The old config's own notes (generate_config_names.py):\n" + "\n".join(
            _comment_lines(result.file_notes)) + "\n"
    out[GENI_FILE] = f"# {village}: the Geni side of the folds — never published.\n" + notes + imports + "\n" + body
    return out


def report_text(result: Result, village: str) -> str:
    lines = [f"# {village}: the folds' codemod", "",
             f"- persons: {len(result.persons)}, of them explicit (D5): {len(result.explicit)}",
             f"- geni entries: {len(result.geni)}, union folds: {len(result.unions)}",
             f"- different (D5, ruled two people): {len(result.different)}",
             f"- comment blocks: to persons/ {result.comments['persons']}, to geni.py {result.comments['geni']}, "
             f"mixed (in persons/, listed) {len(result.mixed)}",
             f"- dead strings dropped: {len(result.dead)}, dead union names dropped: {len(result.dead_unions)}", f"- unresolved: {len(result.unresolved)}", ""]
    for title, rows in (("Dead strings", [f"- `{k}`: `{s}`" for k, s in result.dead]),
                        ("Dead union names", [f"- `{k}`: `{s}`" for k, s in result.dead_unions]),
                        ("Explicit persons (D5)", [f"- `{k}`" for k in result.explicit]),
                        ("Different (D5)", [f"- `{k}`" for k, _ in result.different]),
                        ("Unresolved", [f"- {u}" for u in result.unresolved]),
                        ("Mixed comment blocks", [f"- `{k}`: {b.splitlines()[0]}" for k, b in result.mixed])):
        if rows:
            lines += [f"## {title}", "", *rows, ""]
    return "\n".join(lines)


# --- the check

def _empty(value: Any) -> bool:
    """A config value that says nothing: none, an empty list, or a `GeniProfile()` with no field set."""
    return not value or (isinstance(value, GeniProfile) and not set_fields(value))


def _folded_by(config: Any) -> tuple[dict[str, str], dict[str, str | None]]:
    """What the translator folds a res_name by, of a config: its merged move list with the spelling aliases, and the
    index of names with the surname stripped — both as mappings, their order aside."""
    from verso.ru.pipeline.translate import make_consolidation
    consolidation = make_consolidation(config)
    return dict(consolidation.profile_move_list), dict(consolidation._stripped_index)  # pyright: ignore[reportPrivateUsage]


def check(village: Path, old: Any, old_text: str, m: Map, dead: Iterable[tuple[str, str]],
          apart: Iterable[str] = (), dead_unions: Iterable[tuple[str, str]] = ()) -> str | None:
    """None when the new files rebuild the old structures; else where they first differ."""
    from verso.core.folds.identity import Identity
    from verso.core.folds.load import read_folds
    from verso.ru.targets.geni.legacy_config import build, fold_text, structure
    from verso.core.targets.geni.layer import load_geni_layer
    from verso.core.folds.index import Entry, IdIndex
    from verso.core.pipeline.config import consolidation_state_blocks
    dropped = {s for _, s in dead}
    dropped_unions = {s for _, s in dead_unions}
    folds, errors = read_folds(village)
    if errors:
        return str(errors[0])
    layer = load_geni_layer(village, folds)
    new = build(folds, layer, fold_text(village, folds, layer))
    old_profiles = {k: {**e, "profile_names": [s for s in e["profile_names"] if s not in dropped]}
                    for k, e in getattr(old, "profiles_to_consolidate", {}).items()}
    if list(new.profiles_to_consolidate) != list(old_profiles):
        return "profiles_to_consolidate: the order of the entries"
    for key, entry in old_profiles.items():
        ours = new.profiles_to_consolidate[key]
        for name in sorted(set(entry) | set(ours)):
            if structure(entry.get(name)) != structure(ours.get(name)) and not (
                    _empty(entry.get(name)) and _empty(ours.get(name))):
                return f"profiles_to_consolidate[{key!r}][{name!r}]"
    old_unions = {k: ({**e, "union_names": [n for n in e["union_names"] if n not in dropped_unions]}
                      if "union_names" in e else e) for k, e in getattr(old, "unions_to_consolidate", {}).items()}
    # An option that says nothing — `undocumented_children: []`, a `union_names` all dead — the codemod does not
    # write, and the translator reads it as none: held alike on both sides, as a profile's are.
    old_unions = {k: {x: y for x, y in e.items() if not _empty(y)} for k, e in old_unions.items()}
    if list(new.unions_to_consolidate) != list(old_unions):
        return "unions_to_consolidate: the order of the entries"
    for key, entry in old_unions.items():
        ours = {x: y for x, y in new.unions_to_consolidate[key].items() if not _empty(y)}
        if structure(entry) != structure(ours):
            return f"unions_to_consolidate[{key!r}]"
    old_moves = {k: v for k, v in getattr(old, "profile_move_list", {}).items() if k not in dropped}
    old_union_moves = {k: v for k, v in getattr(old, "union_move_list_v2", {}).items() if k not in dropped_unions}
    # A config writes `profile_move_list` by hand, or part of it (or none), and the translator adds each
    # `profile_names` string to it (`make_consolidation`); the adapter writes them all. What is held is what the
    # translator folds by: the merged list, its spelling aliases and its index of stripped names — not its order.
    merged_old = _folded_by(SimpleNamespace(profiles_to_consolidate=old_profiles, profile_move_list=old_moves,
                                            union_move_list_v2=old_union_moves, unions_to_consolidate=old_unions))
    if merged_old != _folded_by(new):
        return "profile_move_list"
    if consolidation_state_blocks(old) != consolidation_state_blocks(new):
        return "the state blocks (moved / removed)"
    if structure(old_union_moves) != structure(new.union_move_list_v2):
        return "union_move_list_v2"
    new_text = new.__text__
    for name in sorted(set(m.minted.values())):
        if name not in dropped and (name in old_text) != (name in new_text):
            return f"is_loose({name})"
    # The partition of the translated personas: the old config's folds (a shared res_name joins too) against Identity.
    cons = m.gen.consolidation
    index = IdIndex({pid: Entry(m.slug[pid], True, True) for pid in m.order})
    identity = Identity(folds, index)
    apart_set = set(apart)
    old_groups: dict[str, set[str]] = {}
    new_groups: dict[str, set[str]] = {}
    for pid in m.order:
        if m.minted[pid] in apart_set:
            continue
        old_groups.setdefault(cons.move_to_new_name(m.minted[pid]), set()).add(pid)
        new_groups.setdefault(identity.of(pid) or pid, set()).add(pid)
    if {frozenset(g) for g in old_groups.values()} != {frozenset(g) for g in new_groups.values()}:
        diff = {frozenset(g) for g in old_groups.values()} ^ {frozenset(g) for g in new_groups.values()}
        return f"the partition of the personas: {sorted(sorted(g) for g in diff)[0]}"
    return None


# --- the command

def old_path(village: Path) -> Path | None:
    for name in (CONFIG, LEGACY):
        if (village / name).is_file():
            return village / name
    return None


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="verso folds-migrate", description=str(t("folds.migrate.description")))
    ap.add_argument("--village", required=True, help=str(t("folds.cli.help_village")))
    ap.add_argument("--check", action="store_true", help=str(t("folds.migrate.help_check")))
    ap.add_argument("--report", help=str(t("folds.migrate.help_report")))
    ap.add_argument("--apart", action="append", default=[], help=str(t("folds.migrate.help_apart")))
    args = ap.parse_args(argv)
    village = Path(args.village)
    path = old_path(village)
    if path is None:
        print(t("folds.migrate.no_config", village=village.name), file=sys.stderr)
        return 2
    if not args.check and (path.name != CONFIG or (village / "persons").exists() or (village / GENI_FILE).exists()):
        print(t("folds.migrate.already", village=village.name), file=sys.stderr)
        return 2
    text = path.read_text(encoding="utf-8")
    old = load_old(path)
    m = build_map(village, path)
    result = convert(old, text, m, args.apart)
    if args.report:
        Path(args.report).write_text(report_text(result, village.name), encoding="utf-8")
    if args.check:
        where = check(village, old, text, m, result.dead, args.apart, result.dead_unions)
        if where is not None:
            print(t("folds.migrate.differs", where=where), file=sys.stderr)
            return 1
        print(t("folds.migrate.equal", village=village.name))
        return 0
    if result.unresolved:
        for line in result.unresolved:
            print(line, file=sys.stderr)
        print(t("folds.migrate.stopped", count=len(result.unresolved)), file=sys.stderr)
        return 2
    for rel, body in render(result, village.name).items():
        target = village / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(body, encoding="utf-8")
    path.rename(village / LEGACY)
    print(t("folds.migrate.written", village=village.name, persons=len(result.persons), dead=len(result.dead),
            mixed=len(result.mixed)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
