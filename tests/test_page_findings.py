"""A finding as the review page says it: `ui.finding.<KEY>` of the catalogs, in place of <KEY> — the text `dsllint` prints
to the one who writes the DSL, which may name a parameter, a constant or a module. A person who reads the page writes no
DSL: what the page can show them names the page's fields, and says what can be done there."""
from __future__ import annotations

import re
import string

import pytest

from verso.core import i18n
from verso.ru.linters.on_json import SUPPORTED

PAGE = "ui.finding."
_EN = i18n.catalog("verso.ru", "en")
_RU = i18n.catalog("verso.ru", "ru")
CATALOGS = {"en": _EN, "ru": _RU}

#: The params of a finding that are ids of the DSL — a parameter's name, a constant's, a verb's — by its code: the page
#: would print them as they are, so no text of the page takes one. (A role or a month said in words is `words.Said`.)
IDS = {
    "AGE001": {"kwarg"}, "AGE002": {"kwarg"}, "CPL001": {"role"}, "CPL002": {"role"}, "CPL004": {"role"},
    "CPL008": {"axis"}, "CPL009": {"kw"}, "CPL012": {"kw"}, "CSR001": {"status", "field"},
    "DBD001": {"month", "death_month", "burial_month"}, "DRL001": {"relative", "kept"}, "DVC001": {"date"},
    "ESC001": {"func"}, "ESC003": {"member"}, "ESC004": {"member"}, "GND001": {"expected", "actual"},
    "MIL001": {"kwarg", "name", "constant"}, "NAM005": {"field"}, "PM002": {"role"}, "PSA003": {"base"},
    "RLA001": {"kwarg", "verb"}, "RLA004": {"relationship"}, "RVR001": {"value", "records", "level_set", "func", "effective"},
    "SLC003": {"value"}, "SLC005": {"value"}, "SOR001": {"kwarg", "name", "constant"}, "VSR001": {"status", "field"},
    "WSD002": {"side"}, "WSD004": {"missing"}, "ZGS001": {"slot"}, "ZGS009": {"field"}, "words": {"constant"},
}
#: The messages that are a part of a finding's text, beside the codes' own (`CODE.*`).
PARTS = ("words.", "parent_status.", "census.", "birth.", "residence.", "facts.date_order.hint.")
#: The names a Russian text writes in Latin letters.
NAMES = {"Geni", "Familio"}

#: What a text of the page never says: a constant, a name with an underscore, a parameter, code in backticks.
_CODE = re.compile(r"\b[A-Z]{3,}|[A-Za-z]_[A-Za-z]|\w=|`|\w\(\)|\bTF\b|\bDSL\b|\bcorpus\b|корпус")
_LATIN = re.compile(r"[A-Za-z]+")


def _forms(template: object) -> list[str]:
    return [template] if isinstance(template, str) else [str(v) for v in template.values()]  # pyright: ignore[reportAttributeAccessIssue,reportUnknownMemberType,reportUnknownVariableType,reportUnknownArgumentType]


def _fields(template: object) -> set[str]:
    return {name for form in _forms(template) for _, name, _, _ in string.Formatter().parse(form) if name}


def _words(template: object) -> str:
    """The text without its params."""
    return " ".join(part for form in _forms(template) for part, _, _, _ in string.Formatter().parse(form))


SHOWN = sorted(k for k in _EN if k.split(".")[0] in SUPPORTED or k.startswith(PARTS))


@pytest.mark.parametrize("key", sorted(k for k in _EN if k.startswith(PAGE)))
def test_a_page_text_stands_for_a_findings_and_takes_its_params(key: str):
    said = key.removeprefix(PAGE)
    assert said in _EN, f"{said}: no such message"
    for catalog in CATALOGS.values():
        assert _fields(catalog[key]) <= _fields(_EN[said])


@pytest.mark.parametrize("lang", sorted(CATALOGS))
@pytest.mark.parametrize("key", SHOWN)
def test_the_page_says_no_word_of_the_code(key: str, lang: str):
    """Every finding the page can show (`on_json.SUPPORTED`) and its parts: by its page text, else by its own."""
    catalog = CATALOGS[lang]
    template = catalog.get(PAGE + key, catalog.get(key, _EN[key]))
    assert _fields(template) & IDS.get(key.split(".")[0], set()) == set(), f"an id for the page: write {PAGE}{key}"
    words = _words(template)
    assert _CODE.search(words) is None, f"a word of the code: write {PAGE}{key}"
    if lang == "ru":
        latin = set(_LATIN.findall(words)) - NAMES
        assert latin == set(), f"Latin words in Russian: write {PAGE}{key}"
