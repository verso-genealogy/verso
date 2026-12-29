"""What a refusal of the DSL is, for a reader that does not read its text. A constructor raises a `ValueError` whose
English text is for the one who writes the DSL; the review page says the same in its own words and at the field. So the
error carries a code (`verso_code`) and what the page's text needs (`verso_params`: words and numbers alone, which cross
a process as JSON — `verso.core.pipeline.load.import_problem`), and the text is the catalogs' `ui.refusal.<code>`."""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from verso.core import i18n
from verso.core.i18n import Message
from verso.ru.messages import PACKAGE

#: Where the page's texts of the refusals stand in the catalogs.
PREFIX = "ui.refusal."


def coded[E: Exception](error: E, code: str, **params: str | int | None) -> E:
    """`error` with what it is and what it is about; its text and its type stay. A param nothing was written for is left
    out."""
    error.verso_code = code  # pyright: ignore[reportAttributeAccessIssue]
    error.verso_params = {name: value for name, value in params.items() if value is not None}  # pyright: ignore[reportAttributeAccessIssue]
    return error


def called(person: Any) -> str:
    """What the page calls a person a refusal is about: the given name, or whatever else of the name is written — a patronymic
    derived from the father is not."""
    held = (getattr(person, name, None) for name in ("name_orig", "name_modern", "patr_orig", "last_name"))
    return next((name for name in held if name), "?")


def message(code: str | None, params: Mapping[str, object]) -> Message | None:
    """The page's text of the refusal `code`; None for a code the catalogs have no text of."""
    key = f"{PREFIX}{code}"
    return Message(PACKAGE, key, dict(params)) if code and key in i18n.catalog(PACKAGE, "en") else None


def cause(error: BaseException | None) -> BaseException | None:
    """The coded refusal behind `error`: itself, or what it was raised over (a book's replay wraps the constructor's
    error in its own)."""
    while error is not None and getattr(error, "verso_code", None) is None:
        error = error.__cause__ or error.__context__
    return error


def said(error: BaseException) -> Message | None:
    """The page's text of the refusal behind `error`; None where nothing behind it carries a code."""
    found = cause(error)
    return None if found is None else message(getattr(found, "verso_code", None), getattr(found, "verso_params", {}))
