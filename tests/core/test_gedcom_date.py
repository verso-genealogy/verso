"""The GEDCOM date in the two syntaxes."""
from __future__ import annotations

import pytest

from verso.core.targets.gedcom import Date

J = "julian"


@pytest.mark.parametrize("date, s551, s7", [
    (Date(J, 1850, 5, 12), "@#DJULIAN@ 12 MAY 1850", "JULIAN 12 MAY 1850"),
    (Date(J, 1850, 5), "@#DJULIAN@ MAY 1850", "JULIAN MAY 1850"),
    (Date(J, 1850), "@#DJULIAN@ 1850", "JULIAN 1850"),
    (Date(J, 1850, about=True), "ABT @#DJULIAN@ 1850", "ABT JULIAN 1850"),
    (Date(J, 1850, range="before"), "BEF @#DJULIAN@ 1850", "BEF JULIAN 1850"),
    (Date(J, 1850, range="after"), "AFT @#DJULIAN@ 1850", "AFT JULIAN 1850"),
    (Date(J, 1848, range="between", end_year=1849),
     "BET @#DJULIAN@ 1848 AND @#DJULIAN@ 1849", "BET JULIAN 1848 AND JULIAN 1849"),
    (Date(J, 1800, 2, 29), "@#DJULIAN@ 29 FEB 1800", "JULIAN 29 FEB 1800"),
    (Date("gregorian", 1925, 5, 30), "30 MAY 1925", "30 MAY 1925"),
    (Date(J, 1850, range="between"), "@#DJULIAN@ 1850", "JULIAN 1850"),
])
def test_render(date, s551, s7):
    assert date.render("5.5.1") == s551 and date.render("7") == s7


def test_range_across_calendars():
    d = Date(J, 1917, range="between", end_year=1919, end_calendar="gregorian")
    assert d.render("7") == "BET JULIAN 1917 AND 1919"
    assert d.render("5.5.1") == "BET @#DJULIAN@ 1917 AND 1919"


def test_no_year_refused():
    with pytest.raises(ValueError):
        Date(J, None, 5, 12).render("7")
