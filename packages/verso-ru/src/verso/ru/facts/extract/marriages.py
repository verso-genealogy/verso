"""Marriage record → assertions. The second data point, and the whole point is
this:

    the RULE does not change. Not one line.

`verso.ru.facts.rules.cooccurrence` is handed `WitnessedAt` where it was handed
`GodparentOf`, and that is the entire difference. If the marriage case had
needed a new branch in the rule, a new field on an assertion, or a predicate
that cannot be named in Russian as a relation, the idea would not generalise.

⚠ One genuine data loss surfaced here, and the fact model is what surfaced it.
The books list поручители «по женихѣ» and «по невѣстѣ» separately, but the DSL
flattened them into `witness1..6` and recorded the side nowhere. Since
2026-10-01 the DSL can say it — `witness3=person(…, side=Side.BRIDE)` — and a
witness who says it is attached to that party alone, as the record states. A
witness without `side=` is still attached to BOTH parties, and the basis says
exactly why rather than pretending the record said so.

A civil act (`civil=True`) may register a wedding of years before — a church
wedding of 1902–1918 registered in 1919–1921 — and name its day
(`marriage(marriage_date=)`): `MarriedOn` is dated by that day, the act's own
date being the registration, and the ages the act states stay dated to the
act's day; both spouses are `SurvivedUntil` that day (they came to register
it — derived). A civil act may write each spouse's birth
(`groom_birth_date=`, `bride_birth_date=`, the form of 1926): `BornOn`, the
act's statement, cited to the spouse.
"""
from __future__ import annotations

import re
from collections.abc import Iterable, Iterator
from typing import Any

from verso.ru.ages import age_recorded
from verso.ru.domain import Side

from verso.ru.facts.extract.common import (
    Entry, RecordId, SlotIndex, claim_clergy, fact_date, kinship, named_fact_date, reviewed)
from verso.ru.facts.model import (
    AgedYears, Assertion, BornOn, Derived, MarriedOn, Persona, SpouseOf, Stated, Surety, SurvivedUntil,
    WitnessedAt)

__all__ = ["RECORD_KIND", "facts_from_marriages"]

RECORD_KIND = "marriage"

_WITNESS_SLOTS = tuple(f"witness{i}" for i in range(1, 7))

# «поручитель №6» → witness slot 6, the marriage counterpart of the births'
# «восприемника №N». Same treatment: parsed here, once.
_WITNESS_REF = re.compile(r"поручител\w*\s*№\s*(\d+)")  # i18n: content — the reference and role words the DSL writes


def facts_from_marriages(items: Iterable[tuple[Any, str]], *, village: str,
                         slots: SlotIndex | None = None, drafts: bool = False,
                         ids: RecordId | None = None) -> Iterator[Assertion]:
    for entry, (rec, source_file) in enumerate(items):
        if not (drafts or reviewed(rec)):
            continue
        yield from _facts_from_marriage(rec, village, source_file, entry, slots, ids)


def _facts_from_marriage(rec: Any, village: str, source_file: str, entry: int,
                         slots: SlotIndex | None = None,
                         ids: RecordId | None = None) -> list[Assertion]:
    e = Entry(rec, village=village, source_file=source_file,
              record_kind=RECORD_KIND, entry=entry, slots=slots, ids=ids)
    own = fact_date(rec.w_day, rec.w_month, rec.year)
    # A civil act that registers an earlier wedding names its day (`marriage(marriage_date=)`): the marriage is
    # dated by it, the act's own date being the registration. The ages are the act's, of its own day, so they
    # stay dated to it — `wedding-ages` measures them back to the wedding.
    named = named_fact_date(getattr(rec, "marriage_date", None))
    wed = named or own

    groom_ref = e.claim(rec.groom, "groom") if rec.groom is not None else None
    # A bride takes the groom's surname by default (`bride_takes_groom_surname`),
    # derived in place — same unknowable basis as the mother's in a birth.
    bride_ref = (e.claim(rec.bride, "bride",
                         residence_basis=Stated(basis_unknown=True))
                 if rec.bride is not None else None)

    # The record IS the marriage: unlike a birth's co-parents, this is not an
    # inference. Both spouse facts are stated outright.
    spouse_facts: list[SpouseOf] = []
    if groom_ref is not None and bride_ref is not None:
        for subject, other, locator in ((groom_ref, bride_ref, "groom"),
                                        (bride_ref, groom_ref, "bride")):
            f = SpouseOf(subject=subject, cite=e.cite(locator), other=other, basis=Stated())
            e.facts.append(f)
            spouse_facts.append(f)
    for ref, locator, age, born in ((groom_ref, "groom", getattr(rec, "groom_age", None),
                                     getattr(rec, "groom_birth_date", None)),
                                    (bride_ref, "bride", getattr(rec, "bride_age", None),
                                     getattr(rec, "bride_birth_date", None))):
        if ref is None:
            continue
        # The birth a civil act writes of a spouse («1907 г. 4/VII», the form of 1926): the act's statement,
        # as an age is — `birth-claims` weighs the two alike.
        if (birth := named_fact_date(born)) is not None:
            e.facts.append(BornOn(subject=ref, cite=e.cite(locator), date=birth, basis=Stated(), named=True))
        if named and own and spouse_facts:
            # The act of a late registration is of its own day, which the wedding it names no longer dates: both
            # came to register it (the registry married or registered no one in their absence) — alive that day.
            e.facts.append(SurvivedUntil(
                subject=ref, cite=e.cite(locator), date=own,
                basis=Derived("marriage.registered-in-person", Surety.INFERRED, tuple(spouse_facts))))
        if not wed:
            continue
        e.facts.append(MarriedOn(subject=ref, cite=e.cite(locator),
                                 date=wed, basis=Stated(), named=named is not None,
                                 calendar_note=getattr(rec, "calendar_note", None) or None))
        # The age the book gives at the wedding, verbatim and dated to it — one
        # more statement of when this person was born, which until 2026-09-28
        # reached no check (~700 entries across the five villages). A late
        # registration's ages are of the registration: dated to the act's day.
        as_of = own if named else wed
        if age_recorded(age) and as_of:
            e.facts.append(AgedYears(subject=ref, cite=e.cite(locator), age=age,
                                     as_of=as_of, basis=Stated(),
                                     age_note=getattr(rec, "age_note", None) or None))

    # The поручители. One whose side the record states (`side=`) vouched for
    # that party, and the book's word for it rides on the citation. One whose
    # side it does not state is attached to BOTH parties — see the module
    # docstring — and the basis carries that reason instead of the record being
    # made to say something it doesn't.
    side_unknown = Derived("marriage.witness-side-not-recorded",
                           Surety.ASSUMED, tuple(spouse_facts))
    for locator in _WITNESS_SLOTS:
        witness = getattr(rec, locator, None)
        if witness is None:
            continue
        ref = e.claim(witness, locator)
        side = getattr(witness, "side", None)
        if side is not None:
            party = groom_ref if side is Side.GROOM else bride_ref
            if party is not None:
                e.facts.append(WitnessedAt(
                    subject=ref, cite=e.cite(locator, stated_role=f"поручитель {side}"),  # i18n: content — the reference and role words the DSL writes
                    other=party, basis=Stated()))
            continue
        for party in (groom_ref, bride_ref):
            if party is not None:
                e.facts.append(WitnessedAt(subject=ref, cite=e.cite(locator),
                                           other=party, basis=side_unknown))

    for i, rel in enumerate(getattr(rec, "relatives", None) or []):
        locator = f"relative{i + 1}"
        ref = e.claim(rel.person, locator)
        anchor = _anchor_ref(e, rel.relationship_ref, groom_ref, bride_ref)
        if anchor is not None:
            e.facts.extend(kinship(ref, anchor, rel.relationship, e.cite(locator)))

    claim_clergy(e, rec, groom_ref)
    return e.facts


def _anchor_ref(e: Entry, ref_text: str | None, groom: Persona | None,
                bride: Persona | None) -> Persona | None:
    if not ref_text:
        return None
    m = _WITNESS_REF.search(ref_text)
    if m:
        return e.refs.get(f"witness{m.group(1)}")
    text = ref_text.strip().lower()
    if text.startswith("жених"):  # i18n: content — the reference and role words the DSL writes
        return groom
    if text.startswith("невест"):  # i18n: content — the reference and role words the DSL writes
        return bride
    return None
