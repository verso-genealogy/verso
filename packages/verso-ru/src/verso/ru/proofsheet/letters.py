"""The pre-reform letters a proofsheet offers under a free answer, and the sheets that offer them.

The letters and their keys are the review page's (verso-app `static/letters.js`): Alt (Option on a Mac) with the key
whose Russian letter the old one is read as; ѵ has no key there, and is a click's alone.
"""
from __future__ import annotations

from collections.abc import Sequence

from verso.core.proofsheet.page import Letter
from verso.core.proofsheet.spec import Spec
from verso.ru.proofsheet.plan import CropPlan
from verso.ru.proofsheet.records import RecordIndex

LETTERS: tuple[Letter, ...] = (
    Letter("ѣ", "KeyT", "е"),  # i18n: content — the letters themselves
    Letter("і", "KeyB", "и"),  # i18n: content — the letters themselves
    Letter("ѳ", "KeyA", "ф"),  # i18n: content — the letters themselves
    Letter("ѯ", "KeyR", "к"),  # i18n: content — the letters themselves
    Letter("ѵ"),  # i18n: content — the letters themselves
)

#: The first year whose books are taken to have no old spelling. Not 1918, the reform's own: parish clerks, and the
#: volost's after them, wrote the old letters for some years more.
NEW_SPELLING_YEAR = 1922


def letters_for(spec: Spec, plans: Sequence[CropPlan], records: RecordIndex | None) -> tuple[Letter, ...]:
    """`LETTERS`, or none where every record the sheet quotes, cuts or marks on a leaf is of `NEW_SPELLING_YEAR` or
    later. The year decides, not the village: a village written in the modern spelling is reread by the scan in the
    old one. A crop that names no record says no year, and the letters are offered."""
    years = [_year(rid, records) for q in spec.questions for fact in q.facts for rid in fact.quote]
    for p in plans:
        if p.ref is not None:
            years.append(p.ref.year)
        else:
            years += [_year(rid, records) for rid in _marked(p)] or [None]
    if years and all(year is not None and year >= NEW_SPELLING_YEAR for year in years):
        return ()
    return LETTERS


def _year(rid: object, records: RecordIndex | None) -> int | None:
    ref = records.get(rid) if records is not None and isinstance(rid, str) else None
    return ref.year if ref is not None else None


def _marked(p: CropPlan) -> list[object]:
    """The record of each of a whole leaf's marks, None for a mark that names none."""
    marks = p.crop.params.get("marks")
    if not isinstance(marks, list):
        return []
    return [mark.get("record") for mark in marks if isinstance(mark, dict)]  # pyright: ignore[reportUnknownVariableType, reportUnknownMemberType]


__all__ = ["LETTERS", "NEW_SPELLING_YEAR", "letters_for"]
