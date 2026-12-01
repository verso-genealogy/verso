"""A finding's param said as a word (`verso.ru.linters.words`): the id stays the param — the JSON of
`dsllint --json`, the baseline's key — and the text says the catalog's word, Russian in Russian and English in
English, where the Russian texts printed `son`, `member`, `or`."""
from __future__ import annotations

import json
import pickle
import re

import pytest

from verso.core import i18n
from verso.ru.linters import baseline
from verso.ru.linters.issue import Issue, neutral
from verso.ru.linters.words import Said, book, census_role, either, expected, month, role, slot
from verso.ru.messages import t

_LATIN = re.compile(r"[A-Za-z]")
_CYRILLIC = re.compile(r"[А-Яа-яЁё]")


def _in(lang: str, value: object) -> str:
    with i18n.use(lang):
        return f"{value}"


def test_a_said_param_is_its_id_to_everything_but_the_text():
    said = census_role("daughter_in_law")
    assert said == "daughter_in_law" and str(said) == "daughter_in_law" and hash(said) == hash("daughter_in_law")
    assert json.dumps({"role": said}) == '{"role": "daughter_in_law"}'
    assert _in("ru", said) == "невестка" and _in("en", said) == "daughter-in-law"
    again = pickle.loads(pickle.dumps(said))
    assert again == "daughter_in_law" and _in("ru", again) == "невестка"


def test_the_baseline_key_does_not_move():
    """The key is the params as JSON: a word in place of the id would re-key every baselined finding."""
    def key(role_param: str) -> str | None:
        params = neutral(Issue("CSR001", "redundant", "error", 3, {"status": "KAZ_MALE", "role": role_param,
                                                                   "field": "status_male"}).params)
        found = baseline.Finding(file="a.py", code="CSR001", message="")
        return baseline.structured(found, code="CSR001", params=params).key()
    assert key(census_role("son")) == key("son")
    assert key(census_role("member")) == key("member")


@pytest.mark.parametrize(("value", "ru", "en"), [
    ("son", "сын", "son"),
    ("head", "хозяин", "head"),
    ("member", "член двора", "household member"),
    ("", "член двора", "household member"),
])
def test_a_census_role(value: str, ru: str, en: str):
    assert _in("ru", census_role(value)) == ru and _in("en", census_role(value)) == en


def test_a_census_role_no_role_has_stays_as_written():
    assert type(census_role("bailiff")) is str and census_role("bailiff") == "bailiff"
    assert census_role("SON") == "SON" and _in("ru", census_role("SON")) == "сын"


def test_a_role_the_catalog_has_no_form_of_stays_as_written():
    assert type(role("god_parent1")) is str and role("god_parent1") == "god_parent1"
    assert type(expected("witness1", "MALE")) is str


@pytest.mark.parametrize(("said", "kept", "ru", "en"), [
    (month("MAY", "in", day=8), "8 MAY", "8 мая", "8 May"),
    (month("AUGUST", "in"), "AUGUST", "в августе", "in August"),
    (month("FEBRUARY", "prep", year=1801), "FEBRUARY 1801", "феврале 1801", "February 1801"),
    (month("JUNE", "prep"), "JUNE", "июне", "June"),
])
def test_a_month(said: str, kept: str, ru: str, en: str):
    """DBD001/DBD002 printed the DSL's `Month` names in the Russian text: «погребение 8 MAY»."""
    assert said == kept and _in("ru", said) == ru and _in("en", said) == en


def test_a_relative_of_a_woman_is_said_in_her_sex():
    assert _in("ru", expected("relative", "FEMALE")) == "родственницы"
    assert _in("ru", slot("relative", "death", "status_female")) == "родственницы"
    assert _in("ru", slot("relative", "death", "status_male")) == "родственника"
    assert _in("en", expected("relative", "FEMALE")) == "relative"


def test_hosts_join_with_the_languages_or():
    hosts = either(["'one.example'", "'two.example'", "'three.example'"])
    assert hosts == "'one.example' or 'two.example' or 'three.example'"            # the JSON's, as before
    assert _in("ru", hosts) == "'one.example', 'two.example' или 'three.example'"
    assert _in("en", hosts) == "'one.example', 'two.example' or 'three.example'"
    assert _in("en", either(["'one.example'", "'two.example'"])) == "'one.example' or 'two.example'"
    assert either(["'one.example'"]) == "'one.example'"


@pytest.mark.parametrize(("kwarg", "verb", "field", "ru", "en"), [
    ("father", "birth", "status_male", "отца", "father"),
    ("bride", "marriage", "status_bride", "невесты", "bride"),
    ("witness3", "marriage", "status_male", "поручителя 3", "surety 3"),
    ("witness1", "death", "status_male", "свидетеля 1", "witness 1"),
    ("relative", "birth", "status_male", "родственника", "relative"),
    ("god_parent1", "birth", "status_male", "восприемника 1", "godfather 1"),
    ("god_parent3", "birth", "status_female", "восприемницы 3", "godmother 3"),
])
def test_a_slot_of_a_vital_record(kwarg: str, verb: str, field: str, ru: str, en: str):
    said = slot(kwarg, verb, field)
    assert said == kwarg and _in("ru", said) == ru and _in("en", said) == en


def test_a_book_and_an_expected_role():
    assert _in("ru", book("death")) == "книги умерших" and _in("en", book("death")) == "death"
    assert _in("ru", expected("deceased", "FEMALE")) == "умершей"
    assert _in("ru", expected("deceased", "MALE")) == "умершего"
    assert _in("en", expected("deceased", "FEMALE")) == "the deceased"
    assert _in("ru", role("son")) == "сын" and _in("ru", expected("child", "MALE")) == "ребёнка"


def test_the_three_findings_of_the_review_read_whole_in_each_language():
    """ESC001's «or», CPL011's role and CSR001's «member» — what the review of the Russian texts found."""
    esc = t("ESC001.host", expected=either(["'one.example'", "'two.example'"]), func="wwii_record",
            url="'https://three.example/x'")
    assert _in("ru", esc) == ("в source_url для wwii_record() должен быть хост 'one.example' или 'two.example', "
                              "а здесь 'https://three.example/x'")
    assert _in("en", esc) == ("source_url host should contain 'one.example' or 'two.example' for wwii_record(); "
                              "got 'https://three.example/x'")
    why = t("CPL011.head_blood", role=census_role("brother"))
    assert _in("ru", why) == "а по роли (брат) этот член — кровный родственник главы, а не супруг"
    assert _in("en", why) == "and the role makes this member the head's brother, not the head's spouse"
    csr = t("CSR001.redundant", status="KAZ_FEMALE", role=census_role("member"), field="status_female")
    assert _in("ru", csr) == "лишний status=KAZ_FEMALE (член двора: статус совпадает с умолчанием переписи, status_female)"
    assert _in("en", csr) == "redundant status=KAZ_FEMALE (household member status matches census default status_female)"


def _said_params(params: object):
    """The `Said` params of a finding's params, a nested message's (`{key, params}`) among them."""
    for value in params.values() if isinstance(params, dict) else ():
        if isinstance(value, Said):
            yield value
        yield from _said_params(value)


def test_every_said_param_of_the_samples_speaks_its_language():
    """Each word a sample's finding says through a param: no Latin in Russian (ESC001's hosts aside: no «or»),
    no Cyrillic in English."""
    from tests.test_linter_issue import _before, _issues
    found = [(getattr(issue["message"], "code", ""), said) for rel in sorted(_before()) for issue in _issues(rel)
             for said in _said_params(getattr(issue["message"], "params", {}))]
    assert {code for code, _ in found} >= {"ESC001", "CSR001", "CRD003", "CRD006", "BRD003", "GND001", "VSR001",
                                           "DBD001", "DBD002"}
    for code, said in found:
        russian = _in("ru", said)
        assert (" or " not in russian) if code == "ESC001" else not _LATIN.search(russian), (code, russian)
        assert not _CYRILLIC.search(_in("en", said)), (code, said)
