"""Which paths of a record a proposal may name, and what a value must be there, by the interface's schema (ui-v1).

Left out, each for what it is: the parts of a record's id and of its place (a number, a sex, a shelfmark, a year, a
leaf) — correcting one moves the id, `verso r1-move`'s work; how a household hangs together (a member's role and
whose they are); what is no reading at all — a flag, a reference to another person. An external card has no proposals.
"""
from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any

from verso.core.i18n import Message
from verso.core.proposals.spec import Place, place
from verso.core.records.ui import load_ui
from verso.ru.ages import whole_years
from verso.ru.dsl.describe import catalogs
from verso.ru.linters.checks.ages import is_valid_age_string
from verso.ru.messages import t

#: A record's kind as its id names it → the schema's kinds of such a record.
KINDS: Mapping[str, tuple[str, ...]] = {
    "birth": ("birth", "christening"), "marriage": ("marriage",), "death": ("death",), "divorce": ("divorce",),
    "household": ("household",), "listed": ("listed_person",)}
_OF_RECORD = frozenset({"number", "family_id", "gender", "page", "case", "inventory", "book", "year", "tag"})
_OF_PERSON = frozenset({"gender"})
_OF_ITEM = frozenset({"number", "role", "secondary_role", "ref_member", "secondary_ref_member", "parent_member",
                      "spouse_member", "father_ref", "relationship", "relationship_ref"})
_NO_READING = frozenset({"boolean", "date", "ref", "texts"})
_PERSON = "person/"
_INTEGER = re.compile(r"0|[1-9][0-9]{0,5}")


def _named(fields: list[dict[str, Any]], path: str) -> Mapping[str, Any] | None:
    return next((f for f in fields if f["path"] == path and not f.get("hidden")), None)


def _field(kind: Mapping[str, Any], at: Place) -> tuple[Mapping[str, Any] | None, frozenset[str], str]:
    """The schema's field at a place of a kind, the fields a proposal may not name there, and its path among them."""
    if at.role is None:
        return _named(kind["fields"], at.field), _OF_RECORD, at.field
    persona = load_ui()["persona"]["fields"]
    slot = next((s for s in kind["slots"] if s["role"] == at.role), None)
    if slot is not None:
        low, high = slot.get("slots", (None, None))
        there = at.slot is None if low is None else at.slot is not None and low <= at.slot <= high
        return _named(persona, at.field) if there else None, _OF_PERSON, at.field
    group = next((g for g in kind["groups"] if g["name"] == at.role), None)
    if group is None or not at.slot:
        return None, _OF_ITEM, at.field
    if at.field.startswith(_PERSON):
        field = at.field.removeprefix(_PERSON)
        return _named(persona, field), _OF_PERSON, field
    return _named(group["item"]["fields"], at.field), _OF_ITEM, at.field


def field_of(kind: str, path: str) -> Mapping[str, Any] | None:
    """The schema's field at `path` of a record whose id names `kind`; None where it has none a page shows."""
    ui = load_ui()["kinds"]
    for name in KINDS.get(kind, ()):
        field, _, _ = _field(ui[name], place(path))
        if field is not None:
            return field
    return None


def refusal(kind: str, path: str) -> Message | None:
    """Why no proposal may name `path` of a record of `kind`; None where it may."""
    ui = load_ui()["kinds"]
    for name in KINDS.get(kind, ()):
        field, never, own = _field(ui[name], place(path))
        if field is not None:
            return t("proposals.check.forbidden", path=path) \
                if own in never or field.get("type") in _NO_READING else None
    return t("proposals.check.no_path", path=path, kind=kind)


def bad_value(field: Mapping[str, Any], value: str) -> Message | None:
    """Why `value` cannot stand in `field`: no number, no age, no code of its enumeration."""
    kind = field.get("type")
    own = field["path"].rpartition(".")[2]
    if ("\n" in value or "\r" in value) and own != "comment":
        return t("proposals.check.one_line", value=value)
    if kind == "integer" and not _INTEGER.fullmatch(value):
        return t("proposals.check.integer", value=value)
    if kind == "integer" and own == "day" and not 1 <= int(value) <= 31:
        return t("proposals.check.day", value=value)
    if kind == "enum":
        codes = [e["code"] for e in load_ui()["enums"].get(field.get("enum", ""), ())]
        if value not in codes:
            return t("proposals.check.enum", value=value, codes=", ".join(codes))
    if kind == "age" and field["path"].endswith("age") and not is_valid_age_string(value):
        return t("proposals.check.age", value=value)
    return None


def unlisted(field: Mapping[str, Any], value: str) -> Message | None:
    """That `value` is none of its field's catalog (a status, a cause of death)."""
    catalog = field.get("catalog")
    if field.get("type") != "catalog" or value in {c.text for c in catalogs().get(str(catalog), ())}:
        return None
    return t("proposals.check.catalog", value=value)


def plain(path: str, text: str) -> str:
    """`text` as it is compared at `path`: an age written as a whole number of years is the number («5 лет» is 5), and
    a number has no zeros before it («07» is 7)."""
    if place(path).field.rpartition("/")[2].endswith("age"):
        text = whole_years(text) or text
    return text.lstrip("0") or "0" if text.isascii() and text.isdecimal() else text


__all__ = ["KINDS", "bad_value", "field_of", "plain", "refusal", "unlisted"]
