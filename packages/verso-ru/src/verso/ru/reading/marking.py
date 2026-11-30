"""The task of marking a leaf: where each record lies, not what it says.

The answer is the frame of every record (`box_2d`, `[ymin, xmin, ymax, xmax]` in thousandths of
the leaf), its number, its kind and whether it runs over a leaf's edge.

The prompt is chosen by the book: a metric book's leaf (`book="metric"`, the default) is marked
by its records — births, marriages, deaths; a roll's leaf (`book="roll"`: a revision or a
confession list) by its households. The metric prompt and schema are pinned by hash in
`tests/ru/reading`; the roll's are their own and move none of the metric bytes.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Literal

from verso.ru.reading.task import closed, prompt_text

MARK_LINE = "Найди на листе все записи и верни их рамки в JSON по схеме."
#: The kinds a metric book's marking answers: the enum of its schema.
METRIC_KINDS = ("birth", "marriage", "death")
#: The kinds a roll's marking answers: a revision or confession list is marked by household.
ROLL_KINDS = ("household",)
#: Every kind a marked box may carry, whatever the book.
KINDS = (*METRIC_KINDS, *ROLL_KINDS)
Book = Literal["metric", "roll"]
#: The prompt file of each book a leaf is marked for.
_PROMPTS: Mapping[Book, str] = {"metric": "marking.md", "roll": "marking_census.md"}
#: The books a leaf is marked for; any other `book` is a `ValueError`.
BOOKS: tuple[Book, ...] = tuple(_PROMPTS)


def _book(book: Book) -> Book:
    if book not in BOOKS:
        raise ValueError(f"unknown book {book!r}: one of {', '.join(BOOKS)}")
    return book


def output_schema(book: Book = "metric") -> dict[str, Any]:
    """The answer's closed schema. A roll's box has no `gender`: a household holds both sexes."""
    box = {"type": "array", "items": {"type": "integer"}, "minItems": 4, "maxItems": 4}
    number = {"anyOf": [{"type": "string"}, {"type": "null"}]}
    if _book(book) == "metric":
        record = closed({
            "number": number,
            "kind": {"type": "string", "enum": list(METRIC_KINDS)},
            "gender": {"anyOf": [{"type": "string", "enum": ["male", "female"]}, {"type": "null"}]},
            "box_2d": box,
            "continues": {"type": "boolean"},
            "continued": {"type": "boolean"},
        })
    else:
        record = closed({
            "number": number,
            "kind": {"type": "string", "enum": list(ROLL_KINDS)},
            "box_2d": box,
            "continues": {"type": "boolean"},
            "continued": {"type": "boolean"},
        })
    return closed({"records": {"type": "array", "items": record},
                   "doubtful": {"type": "array", "items": {"type": "string"}}})


def system_prompt(book: Book = "metric") -> str:
    return prompt_text(_PROMPTS[_book(book)]).strip() + "\n"
