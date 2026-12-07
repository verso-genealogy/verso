"""Ages at the wedding the law or the family cannot hold — `check=wedding-ages`.

From Gramps Verify (EarlyMarriage, LargeAgeGapFamily), asked of the ages a
marriage record states for the groom and the bride (`AgedYears` dated to the
wedding), read as the interval each asserts (`verso.ru.ages.age_bounds`: «17»
is [17, 18) years).

**Under age.** The minimum is set by the DATE of the wedding: from the
Synod's decree of 17 December 1774 a groom of 15 and a bride of 13, from
the decree of 19 July 1830 18 and 16; before 1774 nothing is asked. The
books keep a half-year short of it as their own custom — the half-year a
bishop could dispense: of the 24 ages stated under the minimum (22 grooms of
17, written «17 лет 6 мес» to «17 л 10 мес» or a bare «17», and two brides
of 15), all but one lie within half a year of it. So a finding is an age
whose upper end falls more than `DISPENSATION_YEARS` short (an exact age, «17½», only below that) — measured
2026-09-30, one: a groom of «17 л 2 мес». A misread
age, or a marriage the book records against the rule; either is worth the
re-crop.

**Spouses far apart.** Measured on the 351 weddings that state both ages:
302 within five years, 38 within ten, 10 within fifteen, one at fifteen, no
bride ten or more years older. A gap past `GAP_YEARS` is a LOW finding,
standing guard: a widower may marry young, and the books hold none today.

A civil act that registers an earlier wedding (`marriage(marriage_date=)`)
states the ages of its own day: they are measured back to the wedding before
the minimum of the wedding's day is asked. An act that writes a spouse's
birth and no age (`groom_birth_date=`) is asked by the age the birth makes.

Ages the scan confirms carry `marriage(age_note=)`: the entry's findings are
counted (`WeddingAges.noted`), not reported again; both ages stay believed.
"""
from __future__ import annotations

from dataclasses import dataclass

from verso.ru.ages import DAYS_PER_YEAR, age_bounds
from verso.ru.church_calendar.julian import jdn
from verso.ru.facts.model import AgedYears, AssertionSet, BornOn, Citation, FactDate, MarriedOn

#: (from this date, groom, bride) — the minimum age of marriage in force.
MINIMUM_AGES: tuple[tuple[tuple[int, int, int], int, int], ...] = (
    ((1830, 7, 19), 18, 16),
    ((1774, 12, 17), 15, 13),
)
#: How far short of the minimum the books go by custom.
DISPENSATION_YEARS = 0.5
#: Spouses further apart than this are a finding.
GAP_YEARS = 20.0


def minimum_age(married: FactDate, role: str) -> int | None:
    """The minimum age for `role` on the wedding's day, or None before 1774 or
    when the date is too vague to place against a decree."""
    if married.year is None:
        return None
    day = (married.year, married.month or 12, married.day or 31)
    for since, groom, bride in MINIMUM_AGES:
        if day >= since:
            return groom if role == "groom" else bride
    return None


@dataclass(frozen=True)
class WeddingAgeFinding:
    """`kind` "under_age": `role`'s stated `age` ends `short_years` before the
    minimum. `kind` "age_gap": the two stated ages are `gap_years` apart."""
    cite: Citation
    kind: str
    married: FactDate
    role: str | None = None
    age: object = None
    minimum: int | None = None
    ages: tuple[object, object] | None = None
    gap_years: float = 0.0
    #: The day the stated `age` is of, where it is not the wedding's — a late registration's.
    as_of: FactDate | None = None

    @property
    def confidence(self) -> str:
        return "HIGH" if self.kind == "under_age" else "LOW"


@dataclass(frozen=True)
class WeddingAges:
    findings: list[WeddingAgeFinding]
    #: Findings the author stood down with `age_note=`.
    noted: int


def _short(low: float, high: float, limit: float) -> bool:
    """Whether a stated age falls short of `limit`. An interval («17»: [17, 18)) ends before its upper end, so
    one ending at the limit is short; an exact age (a fraction, «17½»: low = high) is short only below it — at
    the limit it is the half-year the books allowed."""
    return high < limit if low == high else high <= limit


def _day(point: tuple[int, int, int] | None) -> int | None:
    return jdn(*point) if point is not None else None


def _years_between(earlier: FactDate, later: FactDate) -> tuple[float, float] | None:
    """How many years lie from `earlier` to `later`: the fewest and the most the two dates allow (a range, a
    month, a year each read whole); None where an end is open."""
    first, last = _day(earlier.earliest), _day(earlier.latest)
    then_first, then_last = _day(later.earliest), _day(later.latest)
    if first is None or last is None or then_first is None or then_last is None:
        return None
    return (then_first - last) / DAYS_PER_YEAR, (then_last - first) / DAYS_PER_YEAR


def _age_at(born: FactDate, married: FactDate) -> tuple[float, float] | None:
    """The age, in years, a birth makes on the wedding: the youngest and the oldest it can be (equal where both
    dates are days — an exact age, as a fraction is). None where an end is open."""
    first, last = _day(married.earliest), _day(married.latest)
    born_first, born_last = _day(born.earliest), _day(born.latest)
    if None in (first, last, born_first, born_last):
        return None
    assert first is not None and last is not None and born_first is not None and born_last is not None
    return (first - born_last) / DAYS_PER_YEAR, (last - born_first) / DAYS_PER_YEAR


def wedding_age_findings(facts: AssertionSet) -> WeddingAges:
    kept: list[WeddingAgeFinding] = []
    noted = 0
    for record in facts.records():
        found: list[WeddingAgeFinding] = []
        wed = record.of(MarriedOn)
        if not wed:
            continue
        married = wed[0].date
        stated: dict[str, tuple[float, float, object, Citation]] = {}
        registered: dict[str, FactDate] = {}
        for claim in record.of(AgedYears):
            role = claim.cite.locator
            bounds = age_bounds(claim.age)
            if role not in ("groom", "bride") or bounds is None:
                continue
            low, high = bounds[0] / DAYS_PER_YEAR, bounds[1] / DAYS_PER_YEAR
            if claim.as_of != married:
                # A late registration's ages are of the registration (`marriage(marriage_date=)`): measured back to
                # the wedding they are the ages the law asked of it — as charitably as the two dates allow.
                back = _years_between(married, claim.as_of)
                if back is None:
                    continue
                low, high = low - back[1], high - back[0]
                registered[role] = claim.as_of
            stated[role] = (low, high, claim.age, claim.cite)
        for born in record.of(BornOn):
            # The birth the act writes, where it states no age (`marriage(groom_birth_date=)`): the age it makes.
            role = born.cite.locator
            if role in ("groom", "bride") and role not in stated and (span := _age_at(born.date, married)):
                stated[role] = (*span, str(born.date), born.cite)
        for role, (low, high, age, cite) in stated.items():
            minimum = minimum_age(married, role)
            if minimum is not None and _short(low, high, minimum - DISPENSATION_YEARS):
                found.append(WeddingAgeFinding(
                    cite=cite, kind="under_age", married=married, role=role,
                    age=age, minimum=minimum, as_of=registered.get(role)))
        if "groom" in stated and "bride" in stated:
            groom = (stated["groom"][0] + stated["groom"][1]) / 2
            bride = (stated["bride"][0] + stated["bride"][1]) / 2
            if abs(groom - bride) > GAP_YEARS:
                found.append(WeddingAgeFinding(
                    cite=wed[0].cite, kind="age_gap", married=married,
                    ages=(stated["groom"][2], stated["bride"][2]),
                    gap_years=round(abs(groom - bride), 1)))
        # One note speaks for the entry: it stands down every finding its ages make.
        if any(claim.age_note for claim in record.of(AgedYears)):
            noted += len(found)
        else:
            kept += found
    kept.sort(key=lambda f: (f.confidence != "HIGH", f.cite.sort_key))
    return WeddingAges(findings=kept, noted=noted)
