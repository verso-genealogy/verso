"""Every pair of people the discovery channels think may be one person, in ONE form.

Five channels look for one person written more than once — the relative-aware sweep with its infants
(`candidates`), two namesakes of one union (`union_duplicates`), a couple spread over several unions
(`split_couples`), a loose record of a known name (`name_variants`), a list entry, a card or a civil parent
(`reconcile`) — and each reports in its own words. This module gathers what they propose, one row a pair, and says
of every pair the same two things: what AGREES in the records of the two, and what DIFFERS, each a code with its
parameters (`AGREES`, `DIFFERS`), so that a page can say them in its reader's language.

The reasons are computed here, from the facts of both people, and are not the channel's phrases: a channel stops at
the first thing that tells two people apart, a reader wants all of them. A pair with nothing in `differ` stands
before every pair with something: it is what a reader answers first. Two people counted into one roll, or named by
one record, are two by the scribe's word, so such a pair always differs.

A channel may stand on less than it seems: a sweep that meets two men through a child of one name, whom the days
of birth then set apart. A pair in whose records nothing agrees is left out, and counted (`Alike.bare`).

A person is named by a mention — the persona's id in the records JSON (rule `r1`) and its slug — and, once folded,
by the fold's id: the mention a channel found is an unfolded person's own, and a fold's is the one whose Geni
profile it keeps, else its first. A pair the folds keep apart (`different(…)`) is in no list.

Read-only and network-free. A candidate is a SIGNAL, not a verdict.

Run:
    verso alike --village Степанчиково
    verso alike --village Степанчиково --json
"""
from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Callable, Iterable, Iterator, Mapping
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any

from verso.core.folds.model import Mention
from verso.core.targets.geni.layer import read_geni_layer
from verso.ru.church_calendar.julian import day_number, from_jdn
from verso.ru.consolidation.age_conflicts import (
    FATHER_MAX_DEFAULT, FATHER_MIN_DEFAULT, MOTHER_MAX_DEFAULT, MOTHER_MIN_DEFAULT)
from verso.ru.consolidation.apart import Apart, apart_keys, canonical_personas, said_apart, village_folds
from verso.ru.facts.checks.births import BirthSpan, birth_gap, birth_slack_years, birth_span, years_apart
from verso.ru.facts.checks.dates import as_read
from verso.ru.facts.checks.deaths import gap_days
from verso.ru.facts.checks.fathers import FatherClaim, agree, father_claims
from verso.ru.facts.checks.lives import Lives, lives_of_canonicals
from verso.ru.facts.checks.neighbours import CHILD, PARENT, SPOUSE, kin_of_canonicals
from verso.ru.facts.checks.parenthood import FATHER_DAYS, MOTHER_SPAN_YEARS
from verso.ru.facts.checks.reconcile import PARENTS, NameKeys, Side, match, reconcile, stated_fathers
from verso.ru.facts.identity import Identity, conclusions, display_name
from verso.ru.facts.model import (
    AssertionSet, BaptizedOn, BornOn, BuriedOn, DiedOn, EnumeratedIn, FactDate, NameClaim, ParentOf)
from verso.ru.facts.projection import canonical_name
from verso.ru.gender import Gender
from verso.ru.messages import t
from verso.ru.naming.surnames import within_one_letter

#: The form of `--json`: raised when a key goes or changes its meaning, not when one is added.
FORM = 1

#: What can agree, in the order a reader is told it.
AGREES = ("spouse", "father", "patronymic", "mother", "child", "surname", "born")
#: What can differ. `father`, `born`, `died`, `order` and `posthumous` are what `verso facts` calls the same
#: disagreement inside one person: joined, the two would be such a person.
DIFFERS = ("sex", "record", "roll", "list", "given", "father", "mother", "born", "baptisms", "died", "order",
           "posthumous", "parent_age", "children_span")

#: How much each agreement weighs in the order of the pairs. No reader is shown the number.
_WEIGHT = {"spouse": 100, "child": 50, "father": 40, "mother": 40, "patronymic": 25, "surname": 20, "born": 15}

_DAYS_PER_YEAR = 365.25


@dataclass(frozen=True)
class Reason:
    """One thing that agrees or differs: its code and what a sentence about it needs."""
    code: str
    params: Mapping[str, Any]

    def as_json(self) -> dict[str, Any]:
        return {"code": self.code, **self.params}


@dataclass(frozen=True)
class Mentioned:
    """One person of a pair: the mention that stands for them, the fold they are, and how a report calls them."""
    mention: str
    slug: str
    person: str | None
    mentions: int
    name: str

    def as_json(self) -> dict[str, Any]:
        return {"mention": self.mention, "slug": self.slug, "person": self.person, "mentions": self.mentions,
                "name": self.name}


@dataclass(frozen=True)
class AlikePair:
    a: Mentioned
    b: Mentioned
    channels: tuple[str, ...]
    agree: tuple[Reason, ...]
    differ: tuple[Reason, ...]

    def as_json(self) -> dict[str, Any]:
        return {"a": self.a.as_json(), "b": self.b.as_json(), "channels": list(self.channels),
                "agree": [r.as_json() for r in self.agree], "differ": [r.as_json() for r in self.differ]}


@dataclass(frozen=True)
class Alike:
    """A village's pairs, and how many more the channels proposed in whose records nothing agrees."""
    pairs: tuple[AlikePair, ...]
    bare: int = 0


# ── one person, as a comparison reads them ───────────────────────────────────────────────────────────────────────

@dataclass(frozen=True)
class _Birth:
    """The birth of a child: whose, and the days its record allows."""
    record: str
    name: str
    first: int
    last: int
    span: BirthSpan


@dataclass
class _Someone:
    name: str                                   # the canonical res_name
    side: Side
    lives: Lives
    fathers: tuple[FatherClaim, ...] = ()
    kin: dict[str, str] = field(default_factory=dict[str, str])         # res_name → what they are to this person
    births: tuple[_Birth, ...] = ()             # of their children
    male: bool = False
    female: bool = False

    def named(self) -> str:
        """The fullest name their records give, without the surname."""
        claims = [c for c in self.side.claims if isinstance(c, NameClaim) and c.given]
        if not claims:
            return ""
        best = max(claims, key=lambda c: (bool(c.patronymic), c.cite.record_kind != "census", -(c.cite.year or 0)))
        return display_name(replace(best, surname=None))


def _date(date: FactDate) -> str:
    """A date as a page reads it: `1850-03-12`, `1850-03`, `1850`, a told year with `~` before it."""
    parts = [f"{date.year or 0:04d}"]
    if date.month:
        parts.append(f"{date.month:02d}")
        if date.day:
            parts.append(f"{date.day:02d}")
    return ("~" if date.circa else "") + "-".join(parts)


def _iso(day: tuple[int, int, int]) -> str:
    return "{:04d}-{:02d}-{:02d}".format(*day)


def _years(span: BirthSpan) -> list[int]:
    return [span.first_year, span.last_year]


def _named_alike(a: NameKeys, b: NameKeys) -> bool:
    """One given name, and one father where both records name one."""
    if not a.given & b.given:
        return False
    return not (a.fathers and b.fathers) or bool(a.fathers & b.fathers)


class People:
    """Everyone the facts place on a canonical, ready to be compared two by two."""

    def __init__(self, facts: AssertionSet, identity: Identity, apart: Apart) -> None:
        self._apart = apart
        fathers = stated_fathers(facts)
        lives = lives_of_canonicals(facts, identity)
        said = father_claims(facts, identity)
        kin = kin_of_canonicals(facts, identity)
        births = self._births(facts, identity)
        self._people: dict[str, _Someone] = {}
        for key, person in conclusions(facts, identity).items():
            name = canonical_name(key)
            if name is None:
                continue
            genders = {c.gender for c in person.claims if isinstance(c, NameClaim)}
            self._people[name] = _Someone(
                name=name, side=Side.of(key, person.claims, fathers), lives=lives.get(name, Lives()),
                fathers=tuple(said.get(name, ())),
                kin={n: what for other, what in kin.get(key, {}).items() if (n := canonical_name(other)) is not None},
                births=tuple(births.get(name, {}).values()),
                male=Gender.MALE in genders, female=Gender.FEMALE in genders)

    @staticmethod
    def _births(facts: AssertionSet, identity: Identity) -> dict[str, dict[str, _Birth]]:
        """Each parent's children by their birth records, the birth's day else the christening's."""
        out: dict[str, dict[str, _Birth]] = {}
        for record in facts.records():
            dated = (*record.of(BornOn), *record.of(BaptizedOn))
            if not dated or dated[0].cite.record_kind != "birth":
                continue
            who = identity(record)
            for edge in record.of(ParentOf):
                claim = next((d for d in dated if d.subject == edge.other), None)
                parent = canonical_name(who(edge.subject))
                if claim is None or parent is None:
                    continue
                first, last = day_number(claim.date.earliest), day_number(claim.date.latest)
                span = birth_span(claim)
                if first is None or last is None or span is None:
                    continue
                named = next((c for c in record.about(edge.other) if isinstance(c, NameClaim) and c.given), None)
                out.setdefault(parent, {})[edge.other.id] = _Birth(
                    edge.other.id, display_name(replace(named, surname=None, patronymic=None)) if named else "",
                    first, last, span)
        return out

    def __contains__(self, name: str) -> bool:
        return name in self._people

    # ── what agrees ──────────────────────────────────────────────────────────────────────────────────────────────

    def _kin(self, who: _Someone, what: str, *, male: bool | None = None) -> list[_Someone]:
        return [other for n, relation in who.kin.items()
                if relation == what and (other := self._people.get(n)) is not None
                and (male is None or (other.male if male else other.female))]

    def _shared(self, a: _Someone, b: _Someone, what: str, *,
                male: bool | None = None) -> Iterator[tuple[_Someone, _Someone]]:
        """The kin the two have in common: one person already, or two of one name whom nothing sets apart."""
        for x in self._kin(a, what, male=male):
            for y in self._kin(b, what, male=male):
                if x.name == y.name:
                    yield x, y
                elif (_named_alike(x.side.names, y.side.names) and not self._apart(x.name, y.name)
                      and (what != CHILD or not self._born_apart(x, y))):
                    yield x, y

    @staticmethod
    def _born_apart(x: _Someone, y: _Someone) -> bool:
        return any(birth_gap(p, q) is not None for p in x.side.births for q in y.side.births)

    def _agree(self, a: _Someone, b: _Someone) -> Iterator[tuple[Reason, tuple[str, str] | None]]:
        spouses = sorted(self._shared(a, b, SPOUSE), key=lambda p: (p[0].name != p[1].name, p[0].name, p[1].name))
        if spouses:
            x, y = spouses[0]
            yield Reason("spouse", {"name": x.named() or y.named()}), (x.name, y.name) if x.name != y.name else None
        father = next(iter(self._shared(a, b, PARENT, male=True)), None)
        if father is not None:
            yield Reason("father", {"name": father[0].named() or father[1].named()}), None
        elif not self._fathers_differ(a, b) and any(agree(p, q) for p in a.fathers for q in b.fathers):
            # One of the two is known by a patronymic alone: it is no word of WHICH Иван the father was.
            yield Reason("patronymic", {"name": self._patronymic(a) or self._patronymic(b)
                                        or self._father_said(a)}), None
        mother = next(iter(self._shared(a, b, PARENT, male=False)), None)
        if mother is not None:
            yield Reason("mother", {"name": mother[0].named() or mother[1].named()}), None
        children = dict.fromkeys(x.named() or y.named() for x, y in self._shared(a, b, CHILD))
        if children:
            yield Reason("child", {"names": sorted(children)}), None
        surname = self._surname(a, b)
        if surname is not None:
            yield Reason("surname", {"name": surname}), None

    @staticmethod
    def _surname(a: _Someone, b: _Someone) -> str | None:
        """The surname both bear, as the first of them writes it."""
        if not any(within_one_letter(x, y) for x in a.side.names.roots for y in b.side.names.roots):
            return None
        return next((s for c in a.side.claims if isinstance(c, NameClaim)
                     for s in (c.surname, c.birth_surname) if s and "?" not in s), None)

    @staticmethod
    def _patronymic(who: _Someone) -> str:
        return next((c.patronymic for c in who.side.claims
                     if isinstance(c, NameClaim) and c.patronymic and "?" not in c.patronymic), "")

    def _father_said(self, who: _Someone) -> str:
        """Who the records call the person's father: the father named, else the patronymic."""
        return next((x.named() for x in self._kin(who, PARENT, male=True) if x.named()), "") or self._patronymic(who)

    def _fathers_differ(self, a: _Someone, b: _Someone) -> bool:
        """No claim of one agrees with one of the other — or both fathers are named, and are two men of one given
        name: Иван Петров and Иван Кузьмин give their sons one patronymic."""
        if a.fathers and b.fathers and not any(agree(p, q) for p in a.fathers for q in b.fathers):
            return True
        named = [[x for x in self._kin(who, PARENT, male=True) if x.side.names.given] for who in (a, b)]
        return bool(named[0] and named[1]) and not any(
            x.name == y.name or _named_alike(x.side.names, y.side.names) for x in named[0] for y in named[1])

    # ── what differs ─────────────────────────────────────────────────────────────────────────────────────────────

    def _differ(self, a: _Someone, b: _Someone) -> Iterator[Reason]:
        if (a.male and b.female and not a.female) or (a.female and b.male and not a.male):
            yield Reason("sex", {})
        yield from self._counted_apart(a, b)
        if a.side.names.given and b.side.names.given and not a.side.names.given & b.side.names.given:
            yield Reason("given", {"a": a.named(), "b": b.named()})
        if self._fathers_differ(a, b):
            yield Reason("father", {"a": self._father_said(a), "b": self._father_said(b)})
        mothers = [[x for x in self._kin(who, PARENT, male=False) if x.side.names.given] for who in (a, b)]
        if all(mothers) and not any(x.name == y.name or _named_alike(x.side.names, y.side.names)
                                    for x in mothers[0] for y in mothers[1]):
            yield Reason("mother", {"a": mothers[0][0].named(), "b": mothers[1][0].named()})
        yield from self._days_apart(a, b)
        yield from self._parenthood(a, b)

    @staticmethod
    def _counted_apart(a: _Someone, b: _Someone) -> Iterator[Reason]:
        """Two of one roll, of one list or of one record: the scribe wrote them apart."""
        rolls = [{(str(c.as_of), c.within): c for c in who.side.claims if isinstance(c, EnumeratedIn)}
                 for who in (a, b)]
        roll = min(rolls[0].keys() & rolls[1].keys(), default=None)
        if roll is not None:
            x, y = rolls[0][roll], rolls[1][roll]
            yield Reason("roll", {"year": x.as_of.year, "a": x.group, "b": y.group})
            return
        entries = [{c.cite.source_file: c.cite for c in who.side.claims if c.cite.record_kind == "list"}
                   for who in (a, b)]
        named = min(entries[0].keys() & entries[1].keys(), default=None)
        if named is not None:
            yield Reason("list", {"a": entries[0][named].record_num, "b": entries[1][named].record_num})
            return
        records = [{c.subject.id.rsplit("/", 1)[0] for c in who.side.claims} for who in (a, b)]
        both = min(records[0] & records[1], default=None)
        if both is not None:
            yield Reason("record", {"record": both})

    @staticmethod
    def _days_apart(a: _Someone, b: _Someone) -> Iterator[Reason]:
        """Births, christenings, deaths and signs of life that one person cannot have."""
        christened = next(((x, y) for x in sorted(a.lives.baptisms) for y in sorted(b.lives.baptisms)
                           if x[0] != y[0] and (x[2] < y[1] or y[2] < x[1])), None)
        if christened is not None:
            yield Reason("baptisms", {"a": _iso(christened[0][1]), "b": _iso(christened[1][1])})
        else:
            gaps = [(gap.years, x, y) for x in a.side.births for y in b.side.births
                    if (gap := birth_gap(x, y)) is not None]
            if gaps:
                years, x, y = max(gaps, key=lambda g: g[0])
                one, other = birth_span(x), birth_span(y)
                assert one is not None and other is not None
                yield Reason("born", {"a": _years(one), "b": _years(other), "years": round(years, 1)})
        deaths = [(days, x, y) for kind in (DiedOn, BuriedOn)
                  for x in a.side.claims if isinstance(x, kind)
                  for y in b.side.claims if isinstance(y, kind)
                  if x.cite.record_id != y.cite.record_id and (days := gap_days(x.date, y.date))]
        if deaths:
            _, x, y = max(deaths, key=lambda d: d[0])
            yield Reason("died", {"a": _date(x.date), "b": _date(y.date)})
            return
        for who, dead, alive in (("a", a, b), ("b", b, a)):
            died = min(dead.lives.died_by, default=None)
            seen = min((mark for mark in alive.lives.alive_at if died is not None and died[0] < mark[0]), default=None)
            if died is not None and seen is not None:
                yield Reason("order", {"dead": who, "died": _iso(died[0]), "alive": _iso(seen[0])})
                return

    @staticmethod
    def _parenthood(a: _Someone, b: _Someone) -> Iterator[Reason]:
        """Children one person cannot have had: after their death, too young, too old, over too many years."""
        for who, parent, other in (("a", a, b), ("b", b, a)):
            # The burial only where no death is dated, as `checks.parenthood` reads it.
            ends = next((days for kind in (DiedOn, BuriedOn)
                         if (days := [n for c in parent.side.claims if isinstance(c, kind)
                                      and (n := day_number(as_read(c.date).latest)) is not None])), [])
            allowed = FATHER_DAYS if parent.male else 0
            late = max((c for c in other.births if ends and c.first - max(ends) > allowed),
                       key=lambda c: c.first, default=None)
            if late is not None:
                yield Reason("posthumous", {"dead": who, "died": _iso(from_jdn(max(ends))),
                                            "born": _iso(from_jdn(late.first)), "child": late.name})
                break
        youngest, oldest = ((FATHER_MIN_DEFAULT, FATHER_MAX_DEFAULT) if a.male or b.male
                            else (MOTHER_MIN_DEFAULT, MOTHER_MAX_DEFAULT))
        wrong: list[tuple[float, str, int, _Birth]] = []
        for who, parent, other in (("a", a, b), ("b", b, a)):
            for claim in parent.side.births:
                born = birth_span(claim)
                if born is None:
                    continue
                slack = birth_slack_years(born.stated_years) if born.stated_years else 0.0
                for child in other.births:
                    most = (child.span.last - born.first) / _DAYS_PER_YEAR + slack
                    least = (child.span.first - born.last) / _DAYS_PER_YEAR - slack
                    beyond = max(youngest - most, least - oldest - 1)
                    if beyond > 0:
                        wrong.append((beyond, who, round((most + least) / 2), child))
        if wrong:
            _, who, age, child = max(wrong, key=lambda w: w[0])
            yield Reason("parent_age", {"parent": who, "age": age, "child": child.name})
        if a.female and b.female and a.births and b.births:
            def years(births: Iterable[_Birth]) -> float:
                held = list(births)
                return (max(c.first for c in held) - min(c.first for c in held)) / _DAYS_PER_YEAR
            both = (*a.births, *b.births)
            if years(both) > MOTHER_SPAN_YEARS >= max(years(a.births), years(b.births)):
                yield Reason("children_span", {"years": round(years(both)),
                                               "since": from_jdn(min(c.first for c in both))[0],
                                               "until": from_jdn(max(c.first for c in both))[0]})

    # ── the pair ─────────────────────────────────────────────────────────────────────────────────────────────────

    def compare(self, a: str, b: str) -> tuple[list[tuple[Reason, tuple[str, str] | None]], list[Reason]]:
        """What agrees — with it, for a spouse, the two unfolded halves of theirs — and what differs."""
        one, other = self._people[a], self._people[b]
        differs = list(self._differ(one, other))
        agrees = list(self._agree(one, other))
        if not {"born", "baptisms"} & {r.code for r in differs}:
            near = [(years_apart(x, y), x.last - x.first + y.last - y.first, x.first, y.first, x, y)
                    for p in one.side.births for q in other.side.births
                    if p.cite.record_id != q.cite.record_id
                    and (x := birth_span(p)) is not None and (y := birth_span(q)) is not None]
            if near:
                *_, x, y = min(near, key=lambda n: n[:4])
                agrees.append((Reason("born", {"a": _years(x), "b": _years(y)}), None))
        return agrees, differs


# ── the channels ─────────────────────────────────────────────────────────────────────────────────────────────────

def proposed(village: Path, facts: AssertionSet, gen: Any, slots: Any, apart: Apart
             ) -> dict[tuple[str, str], list[str]]:
    """Every pair of canonicals a channel proposes, with the channels that do."""
    from verso.core.pipeline.config import config_text
    from verso.ru.consolidation import candidates as sweep
    from verso.ru.consolidation.name_variants import loose_keys, name_variants_channel
    from verso.ru.consolidation.reconcile import household_ordered_lists
    from verso.ru.consolidation.split_couples import find_split_couples
    from verso.ru.consolidation.union_duplicates import find_union_duplicates
    from verso.ru.facts.checks.lives import households_of_canonicals
    from verso.ru.facts.projection import LooseIndex, consolidated_identity

    out: dict[tuple[str, str], list[str]] = {}

    def add(channel: str, a: str | None, b: str | None) -> None:
        if a is None or b is None or a == b or apart(a, b):
            return
        held = out.setdefault((min(a, b), max(a, b)), [])
        if channel not in held:
            held.append(channel)

    canon = gen.resolve_canonical
    occs = sweep.load_occurrences(gen)
    clusters = sweep.load_consolidated_clusters(village, gen.consolidation)
    matcher = sweep.Matcher.of(gen, occs, clusters, sweep.by_stub(occs, gen.consolidation), whole=True, apart=apart)
    for o in occs:
        if o.stub is None or matcher.folded(o):
            continue
        for s in matcher.matches(o):
            if s.cand.stub is not None and s.confidence != "low":
                infants = {o.role, s.cand.role} == {"child", "deceased"}
                add("infants" if infants else "relatives", canon(o.stub), canon(s.cand.stub))

    believed = facts.believed()
    identity = consolidated_identity(gen, slots.object_of)
    profiles, unions = gen.canonical_profiles(), gen.canonical_unions()
    households = households_of_canonicals(believed, identity)
    lives = lives_of_canonicals(believed, identity)
    for d in find_union_duplicates(profiles, unions, canon, apart=apart,
                                   households_of=lambda c: households.get(c, frozenset()),
                                   lives_of=lambda c: lives.get(c, Lives())):
        if d.is_candidate:
            for i, m in enumerate(d.members):
                for n in d.members[i + 1:]:
                    add("union", m.res_name, n.res_name)
    for c in find_split_couples(profiles, unions, canon, apart=apart):
        if c.is_candidate:
            for i, h in enumerate(c.halves):
                for k in c.halves[i + 1:]:
                    for p, q in zip(h.partners, k.partners, strict=True):
                        add("couple", p, q)
    keyed = apart_keys(apart)
    loose = loose_keys(believed, identity, LooseIndex(gen, slots, config_text(village)))
    for channel, found in (
            ("names", match(believed, identity, name_variants_channel(lambda key: key in loose), apart=keyed)),
            ("lists", reconcile(believed, identity, household_ordered_lists(gen), keyed)),
            ("parents", match(believed, identity, PARENTS, household_ordered_lists(gen), keyed))):
        for r in found:
            for m in r.proposed if r.is_candidate else ():
                add(channel, canonical_name(r.target.key), canonical_name(m.person.key))
    return out


def alike(village: Path) -> Alike:
    """The village's pairs, those nothing sets apart first, and in each half the best grounded first."""
    from verso.ru.consolidation.fold_writer import minted_map
    from verso.ru.consolidation.profile_reading import display_name as profile_name
    from verso.ru.facts.projection import consolidated_identity
    from verso.ru.pipeline.facts import identified_facts

    facts, gen, slots, ids = identified_facts(village)
    identity = consolidated_identity(gen, slots.object_of)
    personas = canonical_personas(facts, identity)
    apart = said_apart(village, lambda: personas)
    pairs = proposed(village, facts, gen, slots, apart)
    people = People(facts.believed(), identity, apart)
    slugs = minted_map(gen, ids).slug
    folds = {p.id: [m.id for m in p.mentions if isinstance(m, Mention)] for p in village_folds(village).persons}
    owner = {mention: person for person, held in folds.items() for mention in held}
    keepers = {e.person: e.keeper for e in read_geni_layer(village)[0].entries if e.keeper}
    profiles = gen.canonical_profiles()

    def mentioned(name: str) -> Mentioned | None:
        own = [p for p in personas.get(name, ()) if p in slugs]
        if not own:
            return None
        keeper = keepers.get(name)
        mention = keeper if keeper in own else own[0]
        assert mention is not None
        person = owner.get(mention)
        return Mentioned(mention, slugs[mention], person, len(folds[person]) if person is not None else len(own),
                         profile_name(profiles[name]) if name in profiles else name)

    out: list[AlikePair] = []
    bare = 0
    for (x, y), channels in pairs.items():
        a, b = mentioned(x), mentioned(y)
        if a is None or b is None or x not in people or y not in people:
            continue
        if a.person is not None and a.person == b.person:       # folded already, and not yet on the target's side
            continue
        # The fold stands second: the page asks of a record «is this the person we know?».
        if (a.person is not None, a.mention) > (b.person is not None, b.mention):
            x, y, a, b = y, x, b, a
        agrees, differs = people.compare(x, y)
        if not agrees:
            bare += 1
            continue
        said: list[Reason] = []
        for reason, halves in agrees:
            pair = [m.as_json() for n in halves if (m := mentioned(n)) is not None] if halves is not None else []
            said.append(Reason(reason.code, {**reason.params, "pair": pair}) if len(pair) == 2 else reason)
        out.append(AlikePair(a, b, tuple(channels), tuple(said), tuple(differs)))
    out.sort(key=lambda p: (len(p.differ), max((r.params["years"] for r in p.differ if r.code == "born"), default=0),
                            -sum(_WEIGHT[r.code] for r in p.agree), p.a.mention, p.b.mention))
    return Alike(tuple(out), bare)


# ── the report ───────────────────────────────────────────────────────────────────────────────────────────────────

# Each code's sentence: the catalog's keys are written out, as every key the code says is.
_SENTENCES: dict[tuple[str, str], Callable[[Mapping[str, str]], object]] = {
    ("agree", "spouse"): lambda p: t("consolidation.alike.agree.spouse", name=p["name"]),
    ("agree", "father"): lambda p: t("consolidation.alike.agree.father", name=p["name"]),
    ("agree", "patronymic"): lambda p: t("consolidation.alike.agree.patronymic", name=p["name"]),
    ("agree", "mother"): lambda p: t("consolidation.alike.agree.mother", name=p["name"]),
    ("agree", "child"): lambda p: t("consolidation.alike.agree.child", names=p["names"]),
    ("agree", "surname"): lambda p: t("consolidation.alike.agree.surname", name=p["name"]),
    ("agree", "born"): lambda p: t("consolidation.alike.agree.born", a=p["a"], b=p["b"]),
    ("differ", "sex"): lambda _: t("consolidation.alike.differ.sex"),
    ("differ", "record"): lambda p: t("consolidation.alike.differ.record", record=p["record"]),
    ("differ", "roll"): lambda p: t("consolidation.alike.differ.roll", year=p["year"], a=p["a"], b=p["b"]),
    ("differ", "list"): lambda p: t("consolidation.alike.differ.list", a=p["a"], b=p["b"]),
    ("differ", "given"): lambda p: t("consolidation.alike.differ.given", a=p["a"], b=p["b"]),
    ("differ", "father"): lambda p: t("consolidation.alike.differ.father", a=p["a"], b=p["b"]),
    ("differ", "mother"): lambda p: t("consolidation.alike.differ.mother", a=p["a"], b=p["b"]),
    ("differ", "born"): lambda p: t("consolidation.alike.differ.born", years=p["years"], a=p["a"], b=p["b"]),
    ("differ", "baptisms"): lambda p: t("consolidation.alike.differ.baptisms", a=p["a"], b=p["b"]),
    ("differ", "died"): lambda p: t("consolidation.alike.differ.died", a=p["a"], b=p["b"]),
    ("differ", "order"): lambda p: t("consolidation.alike.differ.order", died=p["died"], alive=p["alive"]),
    ("differ", "posthumous"): lambda p:
        t("consolidation.alike.differ.posthumous", child=p["child"], born=p["born"], died=p["died"]),
    ("differ", "parent_age"): lambda p: t("consolidation.alike.differ.parent_age", age=p["age"], child=p["child"]),
    ("differ", "children_span"): lambda p:
        t("consolidation.alike.differ.children_span", years=p["years"], since=p["since"], until=p["until"]),
}


def _said(kind: str, reason: Reason) -> str:
    params: dict[str, str] = {}
    for key, value in reason.params.items():
        if isinstance(value, list):         # a day's or a year's range, or names
            parts = [str(x) for x in value]
            params[key] = (", " if all(isinstance(x, str) for x in value) else "–").join(dict.fromkeys(parts))
        else:
            params[key] = str(value)
    return str(_SENTENCES[kind, reason.code](params))


def format_report(found: Alike) -> str:
    pairs = found.pairs
    clear = [p for p in pairs if not p.differ]
    lines = [str(t("consolidation.alike.head", count=len(pairs), clear=len(clear), differ=len(pairs) - len(clear)))]
    if found.bare:
        lines.append(str(t("consolidation.alike.bare", count=found.bare)))
    if pairs:
        lines += ["", str(t("consolidation.alike.signal"))]
    for title, group in ((t("consolidation.alike.clear"), clear),
                         (t("consolidation.alike.differing"), [p for p in pairs if p.differ])):
        if not group:
            continue
        lines += ["", str(title)]
        for p in group:
            lines += ["", f"■ {p.a.name} — {p.b.name}"]
            for who in (p.a, p.b):
                lines.append(f"    {who.mention}" if who.person is None
                             else f"    {who.person} ({who.mentions}): {who.mention}")
            lines += [f"    + {_said('agree', r)}" for r in p.agree]
            lines += [f"    − {_said('differ', r)}" for r in p.differ]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="List every pair of people the discovery channels think may be one person, with what agrees "
                    "in their records and what differs.")
    ap.add_argument("--village", default=".", help="village dir (default: cwd)")
    ap.add_argument("--json", action="store_true", help="machine-readable output")
    ap.add_argument("--out", help="write to this file instead of the standard output")
    args = ap.parse_args(argv)
    village = Path(args.village).resolve()
    found = alike(village)
    text = (json.dumps({"form": FORM, "village": village.name, "pairs": [p.as_json() for p in found.pairs],
                        "bare": found.bare},
                       ensure_ascii=False, indent=1) if args.json else format_report(found))
    if args.out:
        Path(args.out).write_text(text + "\n", encoding="utf-8")
    else:
        print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
