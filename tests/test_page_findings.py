"""A finding as the review page says it: `ui.finding.<KEY>` of the catalogs, in place of <KEY> — the text `dsllint` prints
to the one who writes the DSL, which may name a parameter, a constant or a module. A person who reads the page writes no
DSL: what the page can show them names the page's fields. That text is one sentence, what is wrong; what can be done on the
page, and why, is `ui.advice.<KEY>`, a line each, which the page folds under «подробнее»."""
from __future__ import annotations

import re
import string

import pytest

from verso.core import i18n
from verso.ru.linters.on_json import SUPPORTED

PAGE = "ui.finding."
ADVICE = "ui.advice."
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

#: What the page's server adds to a message's params: a household's members as its table names them, «№ 1545 (Стефанъ)» — the number that
#: stands by the name, where a finding has the record's own. A page that adds none says the message's own text.
ADDED = {"CPL012.patronymic": {"who"}, "facts.signal.household_ages.too_young": {"who", "whom"},
         "facts.signal.household_ages.child_older": {"who", "whom"}}

#: What a text of the page never says: a constant, a name with an underscore, a parameter, code in backticks.
_CODE = re.compile(r"\b[A-Z]{3,}|[A-Za-z]_[A-Za-z]|\w=|`|\w\(\)|\bTF\b|\bDSL\b|\bcorpus\b|корпус")
_LATIN = re.compile(r"[A-Za-z]+")


#: Where one sentence ends and another begins («no. {number}» is one).
_NEXT = re.compile(r"(?<!\b[Nn]o)[.!?]\s+(?=[«{A-ZА-ЯЁ])|\n|;")


def _forms(template: object) -> list[str]:
    return [template] if isinstance(template, str) else [str(v) for v in template.values()]  # pyright: ignore[reportAttributeAccessIssue,reportUnknownMemberType,reportUnknownVariableType,reportUnknownArgumentType]


def _fields(template: object) -> set[str]:
    return {name for form in _forms(template) for _, name, _, _ in string.Formatter().parse(form) if name}


def _words(template: object) -> str:
    """The text without its params."""
    return " ".join(part for form in _forms(template) for part, _, _, _ in string.Formatter().parse(form))


SHOWN = sorted(k for k in _EN if k.split(".")[0] in SUPPORTED or k.startswith(PARTS))


@pytest.mark.parametrize("key", sorted(k for k in _EN if k.startswith((PAGE, ADVICE))))
def test_a_page_text_stands_for_a_findings_and_takes_its_params(key: str):
    said = key.removeprefix(PAGE).removeprefix(ADVICE)
    assert said in _EN, f"{said}: no such message"
    for catalog in CATALOGS.values():
        assert _fields(catalog[key]) <= _fields(_EN[said]) | ADDED.get(said, set())


@pytest.mark.parametrize("lang", sorted(CATALOGS))
@pytest.mark.parametrize("key", SHOWN)
def test_the_page_says_no_word_of_the_code(key: str, lang: str):
    """Every finding the page can show (`on_json.SUPPORTED`) and its parts: by its page text, else by its own."""
    catalog = CATALOGS[lang]
    template = catalog.get(PAGE + key, catalog.get(key, _EN[key]))
    assert _fields(template) & IDS.get(key.split(".")[0], set()) == set(), f"an id for the page: write {PAGE}{key}"
    words = _words(template)
    assert _CODE.search(words) is None, f"a word of the code: write {PAGE}{key}"
    advice = catalog.get(ADVICE + key, "")
    assert _fields(advice) & IDS.get(key.split(".")[0], set()) == set(), f"an id for the page: {ADVICE}{key}"
    assert _CODE.search(_words(advice)) is None, f"a word of the code: {ADVICE}{key}"
    if lang == "ru":
        words += _words(advice)
        latin = set(_LATIN.findall(words)) - NAMES
        assert latin == set(), f"Latin words in Russian: write {PAGE}{key}"


#: Parts of a finding's text, said in it or in its advice: no sentence stands alone.
_HINTS = "DBD001.hint_"


@pytest.mark.parametrize("lang", sorted(CATALOGS))
@pytest.mark.parametrize("key", [k for k in SHOWN if k.split(".")[0] in SUPPORTED and not k.startswith(_HINTS)])
def test_a_finding_is_one_sentence_on_the_page(key: str, lang: str):
    """What is wrong, alone; the rest is its advice."""
    catalog = CATALOGS[lang]
    for form in _forms(catalog.get(PAGE + key, catalog.get(key, _EN[key]))):
        assert _NEXT.search(form) is None, f"more than a sentence: write the rest in {ADVICE}{key}"


def test_an_advice_goes_with_a_page_text():
    """In both languages, and to a finding whose page text left it out: over the finding's own text it would be said twice."""
    for catalog in CATALOGS.values():
        advised = {k.removeprefix(ADVICE) for k in catalog if k.startswith(ADVICE)}
        assert advised
        assert advised <= {k.removeprefix(PAGE) for k in catalog if k.startswith(PAGE)}
    assert {k for k in _RU if k.startswith(ADVICE)} == {k for k in _EN if k.startswith(ADVICE)}
