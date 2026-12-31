"""The pages of persons: an invented family of Маниловка, 1870–1918, joined by folds as `persons/*.py` join them.

Иванъ Сидоровъ weds Анна in 1870 and, widowed, Марья in 1880; Петръ is the first wife's son, Анна the second's. Of
Петръ's children one is born in 1912, one in 1917 who dies the next year, and two in 1917 and 1918 of whom no more is
heard.
"""
from __future__ import annotations

import hashlib
import html
import json
import re
from calendar import Month
from collections.abc import Mapping
from pathlib import Path
from typing import Any

import pytest

from tests.ru.site.conftest import VILLAGE
from verso.core.folds import codec
from verso.core.folds.model import Folds, Implied, Mention, Person
from verso.core.folds.model import Site as Written
from verso.core.records.encode import encode_namespace
from verso.core.records.ids import Ids
from verso.ru import site as site_package
from verso.ru.domain import Gender, page, person
from verso.ru.domain.event_date import EventDate
from verso.ru.dsl.records.births import birth, birth_records, christening
from verso.ru.dsl.records.census import CensusRole, census_records, household, member
from verso.ru.dsl.records.deaths import death, death_records
from verso.ru.dsl.records.external_sources import (
    WwiDocumentType, WwiiDocumentType, external_source_records, wwi_record, wwii_record)
from verso.ru.dsl.records.marriages import marriage, marriage_records
from verso.ru.folds.vocabulary import (
    Baptism, Birth, Burial, CauseOfDeath, Date, Death, Known, Name, Occupation, Reject, Residence)
from verso.ru.relationship import Relationship, relative
from verso.ru.site import Settings, model, people
from verso.ru.site.errors import SiteError

REPO = "https://example.org/repo"
YEAR = Settings(2026)
BOOK = f"r1:{VILLAGE}/47-9"


def _births(case: str, year: int, *records: Any) -> Any:
    return birth_records("ЦГА", "47", "9", case, VILLAGE, "Церковь", year, *page("1", *records))


def _born(number: int, gender: Gender, day: int, month: Month, child: str, father: Any, mother: Any, **more: Any) -> Any:
    return birth(number, gender, day, day + 1, b_month=month, k_month=month, child=person(child), father=father,
                 mother=mother, **more)


def _namespace() -> dict[str, Any]:
    ivan, petr = person("Иванъ", "Петровъ", "Сидоровъ"), person("Петръ", "Ивановъ", "Сидоровъ")
    anna, marja, olga = person("Анна", "Иванова"), person("Марья", "Петрова"), person("Ольга", "Васильева")
    late = [_born(1, Gender.FEMALE, 5, Month.MARCH, "Анна", petr, olga),
            _born(2, Gender.MALE, 7, Month.JUNE, "Василій", petr, olga, god_parent1=person("Анна", "Иванова", "Сидорова"))]
    return {
        "weddings_1870": marriage_records(
            "ЦГА", "47", "9", "1", VILLAGE, "Церковь", 1870, *page("1", marriage(
                1, 9, Month.JANUARY, groom=ivan, bride=anna, groom_age=20, bride_age=18,
                witness1=person("Василій", "Петровъ")))),
        "births_1871": _births("2", 1871, _born(
            1, Gender.MALE, 3, Month.MAY, "Петръ", ivan, anna, god_parent1=person("Василій", "Петровъ"),
            reviewed=False)),
        "deaths_1879": death_records(
            "ЦГА", "47", "9", "3", VILLAGE, "Церковь", 1879, *page("1", death(
                1, Gender.FEMALE, 2, 4, Month.MARCH, Month.MARCH, deceased=anna, age=27,
                relatives=[relative(ivan, Relationship.HUSBAND)]))),
        "weddings_1880": marriage_records(
            "ЦГА", "47", "9", "4", VILLAGE, "Церковь", 1880, *page("1", marriage(
                1, 9, Month.JANUARY, groom=ivan, bride=marja, groom_age=30, bride_age=25))),
        "births_1881": _births("5", 1881, _born(1, Gender.FEMALE, 3, Month.MAY, "Анна", ivan, marja)),
        "roll_1885": census_records(
            "ГАРО", "735", "265", "53", VILLAGE, 1885, *page("80", household(
                "94", member(1, person("Иванъ", "Петровъ"), CensusRole.HEAD, age=36)))),
        "births_1912": _births("6", 1912, _born(1, Gender.FEMALE, 3, Month.MAY, "Марья", petr, olga)),
        "births_1917": _births("7", 1917, *late),
        "births_1918": _births("8", 1918, _born(1, Gender.MALE, 3, Month.MAY, "Иванъ", petr, olga)),
        "deaths_1918": death_records(
            "ЦГА", "47", "9", "9", VILLAGE, "Церковь", 1918, *page("1", death(
                1, Gender.FEMALE, 2, 4, Month.MARCH, Month.MARCH, deceased=person("Анна"), age=1,
                relatives=[relative(petr, Relationship.FATHER)]))),
        "cards": external_source_records(VILLAGE, wwi_record(
            petr, source_url="https://gwar.mil.ru/heroes/chelovek_plen1/", rank="рядовой",
            document_type=WwiDocumentType.POW_CARD, date=EventDate(1915, Month.MAY, 3))),
    }


@pytest.fixture(scope="module")
def node() -> dict[str, Any]:
    return encode_namespace(_namespace(), village=VILLAGE, file="1870/all.py", sha256="", ids=Ids())


IVAN = ("1/1870/marriage/1/groom", "2/1871/birth/m1/father", "3/1879/death/f1/relative1", "4/1880/marriage/1/groom",
        "5/1881/birth/f1/father")
CARD = f"r1:{VILLAGE}/card/wwi/chelovek_plen1/person"
FOLDS: Mapping[str, tuple[str, ...]] = {
    "ivan_sidorov": IVAN,
    "anna_ivanova": ("1/1870/marriage/1/bride", "2/1871/birth/m1/mother", "3/1879/death/f1/deceased"),
    "marja_petrova": ("4/1880/marriage/1/bride", "5/1881/birth/f1/mother"),
    "petr_sidorov": ("2/1871/birth/m1/child", "6/1912/birth/f1/father", "7/1917/birth/f1/father",
                     "7/1917/birth/m2/father", "8/1918/birth/m1/father", "9/1918/death/f1/relative1", CARD),
    "olga_vasiljevna": ("6/1912/birth/f1/mother", "7/1917/birth/f1/mother", "7/1917/birth/m2/mother",
                        "8/1918/birth/m1/mother"),
    "anna_petrovna": ("7/1917/birth/f1/child", "9/1918/death/f1/deceased"),
    "anna_ivanovna": ("5/1881/birth/f1/child", "7/1917/birth/m2/godparent1"),
}


def _folds(options: Mapping[str, Mapping[str, object]] | None = None, *, village: str = VILLAGE,
           mentions: Mapping[str, tuple[str, ...]] | None = None) -> dict[str, Any]:
    """The folds as `persons.json` holds them; `options` what a fold says, `mentions` a fold more or another."""
    said = options or {}
    persons = tuple(Person(key, tuple(Mention(each if each == CARD else f"{BOOK}-{each}", "slug") for each in each_),
                           said.get(key, {}), Written("persons/sidorov.py", 3 + n))
                    for n, (key, each_) in enumerate({**FOLDS, **(mentions or {})}.items()))
    return codec.encode(Folds(village, persons, ()), Path("no-such-village"), {})


def _build(node: dict[str, Any], out: Path, folds: dict[str, Any] | None, settings: Settings | None = YEAR,
           **more: Any) -> site_package.Built:
    return site_package.build([node], out=out, village=VILLAGE, lang="ru", persons=folds, settings=settings, **more)


def _page(out: Path, path: str) -> str:
    return (out / path / "index.html").read_text(encoding="utf-8")


def _text(page_: str) -> str:
    """The page's own text: its blocks a line each, its tags gone."""
    body = re.search(r"<main>\n(.*)\n</main>", page_, re.S)
    assert body is not None
    lines = re.sub(r"</(?:h1|h2|li|tr|p|div)>|<br>|<ul[^>]*>", "\n", body.group(1))
    found = (re.sub(r"[ \u00a0]+", " ", html.unescape(re.sub(r"<[^>]+>", " ", line))).strip() for line in lines.split("\n"))
    return "\n".join(line for line in found if line)


@pytest.fixture(scope="module")
def built(node: dict[str, Any], tmp_path_factory: pytest.TempPathFactory) -> Path:
    out = tmp_path_factory.mktemp("persons") / "site"
    result = _build(node, out, _folds(), repo_url=REPO, site_url="https://example.org/site/")
    assert result.problems == ()
    assert (result.persons, result.hidden) == (7, 0)
    return out


def test_a_page_tells_a_life_by_its_records(built: Path) -> None:
    text = _text(_page(built, "persons/ivan_sidorov"))
    head, rest = text.split("Жизнь\n")
    life, _ = rest.split("Семья\n")
    assert head.splitlines() == ["Люди", "Иван Петрович Сидоров", "род. ок. 1850", "5 упоминаний, 1870–1881",
                                 "не вычитано: 1", "В книгах: Иванъ Петровъ Сидоровъ"]
    rows = re.sub(r"\n(?!рождение|брак)", " ", life).strip().splitlines()
    assert rows == [
        "рождение около 1850 Брак № 1 — по возрасту: 20 лет в 1870 году",
        "брак 9 января 1870 Анна Ивановна Сидорова · Брак № 1",
        "брак 9 января 1880 Марья Петровна Сидорова · Брак № 1"]


def test_each_marriage_has_its_own_children(built: Path) -> None:
    text = _text(_page(built, "persons/ivan_sidorov"))
    family = text.split("Семья\n")[1].split("Все упоминания")[0].splitlines()
    assert family == ["жена", "Анна Ивановна Сидорова ок. 1852 — 1879", "дети", "Петр Иванович Сидоров род. 1871",
                      "жена", "Марья Петровна Сидорова род. ок. 1855", "дети", "Анна Ивановна Сидорова род. 1881"]


def test_children_of_no_known_mother_stand_apart_from_a_marriages(tmp_path: Path) -> None:
    births = _couple_of(IVAN_SIDOROV, (1861, "Петръ", KSENIJA), (1863, "Лука", None))
    family = _family(tmp_path / "beside", births, "ivan", ivan="Иванъ")
    assert family == ["жена", "Ксения Лукинична Сидорова упом. 1861", "дети", "Петр Иванович Сидоров род. 1861",
                      "другие дети", "Лука Иванович Сидоров род. 1863"]
    alone = _couple_of(IVAN_SIDOROV, (1861, "Петръ", None), (1863, "Лука", None))
    assert _family(tmp_path / "alone", alone, "ivan", ivan="Иванъ")[0] == "дети"


def test_a_marriage_all_of_whose_children_may_live_counts_them(tmp_path: Path) -> None:
    births = _couple_of(IVAN_SIDOROV, (1920, "Петръ", KSENIJA), (1923, "Лука", KSENIJA))
    family = _family(tmp_path, births, "ivan", ivan="Иванъ")
    assert family[0] == "жена" and family[2] == "дети" and len(family) == 4
    assert family[3].startswith("2 ребёнка, без имени") and not any("Петр" in line or "Лука" in line for line in family)


def test_a_half_sister_is_said_to_be_one(built: Path) -> None:
    family = _text(_page(built, "persons/petr_sidorov")).split("Семья\n")[1].splitlines()
    assert family[:6] == ["отец", "Иван Петрович Сидоров род. ок. 1850", "мать", "Анна Ивановна Сидорова ок. 1852 — 1879",
                          "сестра по отцу", "Анна Ивановна Сидорова род. 1881"]


def test_a_relative_leads_to_their_page_else_to_the_record_that_names_them(built: Path) -> None:
    page_ = _page(built, "persons/petr_sidorov")
    assert '<a class="person-link" href="../../persons/ivan_sidorov/">Иван Петрович Сидоров</a>' in page_
    assert ('<a class="person-link one" href="../../books/manilovka/47-9-2/1871/birth/#m1">Василий Петрович</a>'
            in page_), "the godfather, of one mention"


def test_every_mention_is_a_row_with_whose_record_it_is(built: Path) -> None:
    page_ = _page(built, "persons/ivan_sidorov")
    rows = [re.sub(r"<br>", " | ", row) for row in re.findall(r"<tr>(<td>.*?)</tr>", page_)]
    said = [[re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", cell))).strip() for cell in re.findall(
        r"<td[^>]*>(.*?)</td>", row)] for row in rows]
    assert said == [
        ["1870", "жених | невеста: Анна Иванова", "Иванъ Петровъ Сидоровъ", "20 лет", "Брак № 1"],
        ["1871", "отец | ребёнок: Петръ", "Иванъ Петровъ Сидоровъ", "", "Рождение № 1 (м) не вычитано"],
        ["1879", "муж умершей | умерла: Анна Иванова", "Иванъ Петровъ Сидоровъ", "", "Смерть № 1 (ж)"],
        ["1880", "жених | невеста: Марья Петрова", "Иванъ Петровъ Сидоровъ", "30 лет", "Брак № 1"],
        ["1881", "отец | ребёнок: Анна", "Иванъ Петровъ Сидоровъ", "", "Рождение № 1 (ж)"]]


def test_the_search_the_surnames_and_the_persons_say_a_mention_in_the_same_words(built: Path) -> None:
    """A mention is one line wherever it is listed: the role and the record of a person's page are the search's and the
    surname's."""
    def cells(row: str) -> list[str]:
        return [html.unescape(re.sub(r"<[^>]+>", "", cell)) for cell in re.findall(r"<td[^>]*>(.*?)</td>", row, re.S)]

    def rows(page_: str) -> list[str]:
        return re.findall(r"<tr>(<td.*?)</tr>", page_.split('<table class="ment">')[1])
    index = json.loads((built / "search" / "index.json").read_text(encoding="utf-8"))
    said = {(str(index["books"][book][2] or ""), written, role, name)
            for _, written, _, record, role in index["rows"] for book, _, name, _ in [index["records"][record]]}
    persons = [cells(re.sub(r"<br>.*?</td>", "</td>", row, count=1)) for key in ("ivan_sidorov", "anna_ivanova", "anna_ivanovna")
               for row in rows(_page(built, f"persons/{key}"))]
    assert len(persons) > 6
    for year, role, written, _, record in persons:
        assert (year, written, role, record.removesuffix(" не вычитано")) in said
    surname = [cells(re.sub(r' <span class="modern d">.*?</span>', "", row)) for row in rows(_page(built, "names/Сидоров"))]
    for year, role, written, record in surname:
        assert (year, written, role, record.removesuffix(" не вычитано")) in said


def test_a_womans_part_is_a_womans_word(built: Path) -> None:
    assert "<td>умершая</td>" in _page(built, "persons/anna_ivanova")
    assert "<td>восприемница<br>" in _page(built, "persons/anna_ivanovna")


def test_who_stood_godparent_and_for_whom(node: dict[str, Any], tmp_path: Path) -> None:
    folds = _folds(mentions={"vasilij": ("1/1870/marriage/1/witness1", "2/1871/birth/m1/godparent1")})
    _build(node, tmp_path / "site", folds)
    godfather = _text(_page(tmp_path / "site", "persons/vasilij")).split("Крёстные и поручители\n")[1]
    assert godfather.split("Все упоминания")[0].splitlines() == [
        "крестники", "Петр Иванович Сидоров 1871",
        "поручитель у", "Иван Петрович Сидоров и Анна Ивановна Сидорова 1870"]
    assert "Жизнь" not in _text(_page(tmp_path / "site", "persons/vasilij")), "no heading over nothing"
    child = _text(_page(tmp_path / "site", "persons/petr_sidorov")).split("Крёстные и поручители\n")[1]
    assert child.splitlines()[:2] == ["восприемники", "Василий Петрович 1871"]


# ---------------------------------------------------------------- the possibly living

def test_the_possibly_living_are_counted_not_named(built: Path) -> None:
    """Of Петръ's four children born in 1912–1918 the eldest is before the boundary, one has a death on record; the
    other two are counted on his page, on their sister's and on their godmother's, and named on none."""
    text = _text(_page(built, "persons/petr_sidorov"))
    children = text.split("жена\n")[1].split("Крёстные")[0].splitlines()
    assert children == ["Ольга Васильевна Сидорова упом. 1912–1918", "дети", "Марья Петровна Сидорова род. 1912",
                        "Анна Петровна Сидорова 1917 — 1918",
                        "ещё 2 ребёнка, без имени: родились в 1916 году или позже, смерть не записана"]
    table = text.split("Все упоминания\n")[1]
    assert table.count("ребёнок: без имени, 1916 года рождения или позже") == 2
    assert "ребёнок: Анна" in table and "ребёнок: Василій" not in table and "ребёнок: Иванъ" not in table
    sister = _text(_page(built, "persons/anna_petrovna"))
    assert "ещё 2 человека, без имени: родились в 1916 году или позже, смерть не записана" in sister
    godmother = _text(_page(built, "persons/anna_ivanovna"))
    assert "1 человек, без имени: 1916 года рождения или позже, смерть не записана" in godmother
    for path in (built / "persons").rglob("index.html"):
        assert "Васили" not in _text(path.read_text(encoding="utf-8")).replace("Василий Петрович", ""), path


# Анна of 1917 with no death on record, and no one else's mention taken for her.
ALIVE = {"anna_petrovna": ("7/1917/birth/f1/child", "7/1917/birth/m2/godparent1"),
         "anna_ivanovna": ("5/1881/birth/f1/child",)}


def test_one_possibly_living_has_no_page(node: dict[str, Any], tmp_path: Path) -> None:
    result = _build(node, tmp_path / "site", _folds(mentions=ALIVE))
    assert result.hidden == 1 and result.problems == ()
    assert not (tmp_path / "site" / "persons" / "anna_petrovna").exists()
    births = _page(tmp_path / "site", "books/manilovka/47-9-7/1917/birth")
    assert "persons/anna_petrovna" not in births and "persons/petr_sidorov/" in births


@pytest.mark.parametrize("said, page_", [
    (Death(Date(1942)), True), (Death(before=1990), True), (Burial(Date(1980)), True), (Death(place="Маниловка"), True),
    (Death(after=1940), False)])
def test_a_death_the_researcher_knows_of_opens_the_page(node: dict[str, Any], tmp_path: Path, said: Any,
                                                        page_: bool) -> None:
    folds = _folds({"anna_petrovna": {"known": (Known(said),)}}, mentions=ALIVE)
    _build(node, tmp_path / "site", folds)
    assert (tmp_path / "site" / "persons" / "anna_petrovna").exists() is page_


def test_the_boundary_moves_with_the_year_of_the_publication(node: dict[str, Any], tmp_path: Path) -> None:
    assert Settings(2026).boundary == 1916
    _build(node, tmp_path / "site", _folds(), Settings(2021))
    text = _text(_page(tmp_path / "site", "persons/petr_sidorov"))
    assert "ещё 3 ребёнка, без имени: родились в 1911 году или позже, смерть не записана" in text
    assert "ребёнок: без имени, 1911 года рождения или позже" in text      # Марья of 1912 is behind it now
    _build(node, tmp_path / "later", _folds(), Settings(2030))
    assert "без имени" not in _text(_page(tmp_path / "later", "persons/petr_sidorov"))


# ---------------------------------------------------------------- what the fold says

def test_the_name_is_the_folds_else_the_records(node: dict[str, Any], tmp_path: Path) -> None:
    folds = _folds({"anna_ivanova": {"name": Name(surname="Сидорова", maiden="Петрова")},
                    "ivan_sidorov": {"reject": (Reject(Name(patronymic="Петрович")),),
                                     "known": (Known(Name(patronymic="Васильевич")),)}})
    _build(node, tmp_path / "site", folds)
    assert '<h1 class="who">Анна Ивановна Сидорова (урожд. Петрова)</h1>' in _page(tmp_path / "site", "persons/anna_ivanova")
    assert '<h1 class="who">Иван Васильевич Сидоров</h1>' in _page(tmp_path / "site", "persons/ivan_sidorov")


@pytest.mark.parametrize("fold, heading", [
    ({"name": Name(surname="Сидорова", maiden="Сидорова")}, "Анна Петровна Сидорова"),
    ({"name": Name(surname="Сидорова", maiden="Сидорова"), "known": (Known(Name(surname="Иванова")),)},
     "Анна Петровна Сидорова"),
    ({"known": (Known(Name(maiden="Сидорова")),)}, "Анна Петровна Сидорова"),
    ({"known": (Known(Name(surname="Иванова", maiden="Сидорова")),)}, "Анна Петровна Иванова (урожд. Сидорова)")])
def test_a_birth_surname_that_is_the_records_surname_is_said_once(
        node: dict[str, Any], tmp_path: Path, fold: dict[str, Any], heading: str) -> None:
    _build(node, tmp_path / "site", _folds({"anna_petrovna": fold}))
    assert f'<h1 class="who">{heading}</h1>' in _page(tmp_path / "site", "persons/anna_petrovna")


def test_what_the_researcher_adds_is_marked_as_no_records(node: dict[str, Any], tmp_path: Path) -> None:
    folds = _folds({"petr_sidorov": {
        "known": (Known(Death(Date(1942, 3, 4), "Маниловка"), CauseOfDeath("от ран")), Known(Occupation("плотник"))),
        "fixed": (Residence("Маниловка"),)}})
    _build(node, tmp_path / "site", folds)
    life = _text(_page(tmp_path / "site", "persons/petr_sidorov")).split("Жизнь\n")[1].split("Семья")[0]
    added = "не из записей села: дополнил исследователь"
    assert f"4 марта 1942 Маниловка · {added} · от ран" in life
    assert f"Маниловка {added}" in life and f"плотник {added}" in life
    assert "3 мая 1915 Карточки: военная служба — рядовой" in life


def test_a_fixed_date_stands_above_the_records_and_a_rejected_one_is_not_there(node: dict[str, Any],
                                                                               tmp_path: Path) -> None:
    folds = _folds({"petr_sidorov": {"fixed": (Birth(Date(1870, 5, 3)),)},
                    "anna_ivanova": {"reject": (Reject(Death(Date(1879, 3, 2))),)}})
    _build(node, tmp_path / "site", folds)
    assert "3 мая 1870 не из записей села" in _text(_page(tmp_path / "site", "persons/petr_sidorov"))
    assert "погребение\n4 марта 1879" in _text(_page(tmp_path / "site", "persons/anna_ivanova"))


def test_the_comments_of_a_fold_are_never_drawn(node: dict[str, Any], tmp_path: Path) -> None:
    folds = _folds()
    for each in folds["persons"]:
        each["note"] = "комментарий-своду"
    folds["notes"] = [{"file": "persons/sidorov.py", "note": "комментарий-файлу"}]
    _build(node, tmp_path / "site", folds)
    for path in (tmp_path / "site").rglob("*.html"):
        assert "комментарий-" not in path.read_text(encoding="utf-8")


def test_the_fold_is_a_link_to_its_line(built: Path) -> None:
    assert (f'<a href="{REPO}/blob/main/%D0%9C%D0%B0%D0%BD%D0%B8%D0%BB%D0%BE%D0%B2%D0%BA%D0%B0/persons/sidorov.py#L3"'
            in _page(built, "persons/ivan_sidorov"))


# ---------------------------------------------------------------- the rest of the site

def test_the_index_stands_by_surname_and_year_of_birth(built: Path) -> None:
    lines = _text(_page(built, "persons")).splitlines()
    assert lines[0] == "Люди" and "соединил исследователь: 7." in lines[1]
    at = lines.index("С Сидоров")       # the letter to go to, and the surname
    assert lines[at + 1:] == [
        "Иван Петрович Сидоров род. ок. 1850 5 упоминаний", "Анна Ивановна Сидорова ок. 1852 — 1879 3 упоминания",
        "Марья Петровна Сидорова род. ок. 1855 2 упоминания", "Петр Иванович Сидоров род. 1871 7 упоминаний",
        "Анна Ивановна Сидорова род. 1881 2 упоминания", "Ольга Васильевна Сидорова упом. 1912–1918 4 упоминания",
        "Анна Петровна Сидорова 1917 — 1918 2 упоминания"]


def test_a_card_links_a_name_to_the_persons_page(built: Path) -> None:
    births = _page(built, "books/manilovka/47-9-2/1871/birth")
    assert re.search(r'<a class="person" href="\.\./\.\./\.\./\.\./\.\./persons/ivan_sidorov/" '
                     r'title="Иван Петрович Сидоров: 5 упоминаний">5 упом\.</a>', births)
    godfather = births.split("Восприемник")[1].split("</div></div>")[0]
    assert 'class="person"' not in godfather


def test_the_menu_and_the_front_page_lead_to_the_people(built: Path) -> None:
    front = _page(built, "")
    assert '<a href="persons/">Люди</a>' in front and "люди, чьи записи соединены" in front
    assert '<link rel="stylesheet" href="assets/persons.css">' in front and (built / "assets" / "persons.css").is_file()


@pytest.mark.parametrize("folds, settings", [(None, Settings(2026)), ("folds", None), ("single", Settings(2026))])
def test_a_site_with_no_page_of_a_person_is_as_it_was(node: dict[str, Any], tmp_path: Path, folds: str | None,
                                                      settings: Settings | None) -> None:
    """No folds, no year of the publication, no fold of two mentions: the bytes of a site that never knew of them."""
    given = None if folds is None else _folds() if folds == "folds" else _folds(
        mentions={key: each[:1] for key, each in FOLDS.items()})
    site_package.build([node], out=tmp_path / "before", village=VILLAGE, lang="ru")
    result = _build(node, tmp_path / "after", given, settings)
    assert result.persons == 0 and _digest(tmp_path / "before") == _digest(tmp_path / "after")
    assert not (tmp_path / "after" / "assets" / "persons.css").exists()


def _digest(out: Path) -> dict[str, str]:
    return {path.relative_to(out).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
            for path in sorted(out.rglob("*")) if path.is_file()}


def test_the_same_folds_make_the_same_bytes(node: dict[str, Any], tmp_path: Path) -> None:
    _build(node, tmp_path / "one", _folds())
    _build(node, tmp_path / "two", _folds())
    assert _digest(tmp_path / "one") == _digest(tmp_path / "two")


def test_a_mention_of_a_record_not_on_the_site_is_passed_by(node: dict[str, Any], tmp_path: Path) -> None:
    """A public slice holds fewer records than the folds name; an implied mention is no persona of any."""
    folds = _folds(mentions={"ivan_sidorov": (*IVAN, "99/1899/birth/m1/father")})
    folds["persons"][0]["mentions"].append({"record": f"{BOOK}-1/1870/marriage/1", "role": "head", "pin": "slug"})
    assert Implied(f"{BOOK}-1/1870/marriage/1", "head", "slug")
    assert _build(node, tmp_path / "site", folds).problems == ()
    assert "5 упоминаний" in _page(tmp_path / "site", "persons/ivan_sidorov")


# ---------------------------------------------------------------- addresses

def test_a_cyrillic_letter_in_an_id_is_spelt_in_latin(node: dict[str, Any], tmp_path: Path) -> None:
    _build(node, tmp_path / "site", _folds(mentions={
        "аnna_ivanova": FOLDS["anna_ivanova"], "anna_ivanova": ("1/1870/x/1/y",)}))
    assert (tmp_path / "site" / "persons" / "anna_ivanova" / "index.html").is_file()


def test_two_persons_of_one_address_stop_the_build(node: dict[str, Any], tmp_path: Path) -> None:
    folds = _folds(mentions={"petr_sidorоv": FOLDS["petr_sidorov"][3:], "petr_sidorov": FOLDS["petr_sidorov"][:3]})
    with pytest.raises(SiteError, match="persons/petr_sidorov/"):
        _build(node, tmp_path / "site", folds)


def test_a_moved_page_leaves_a_link_at_its_old_address(node: dict[str, Any], tmp_path: Path) -> None:
    settings = Settings(2026, {"ivan_s": "ivan", "ivan": "ivan_sidorov", "nobody": ""})
    result = _build(node, tmp_path / "site", _folds(), settings, site_url="https://example.org/site/")
    assert result.problems == ()
    for old in ("ivan_s", "ivan"):
        assert 'href="../../persons/ivan_sidorov/"' in _page(tmp_path / "site", f"persons/{old}")
    assert "Этой страницы больше нет" in _page(tmp_path / "site", "persons/nobody")
    sitemap = (tmp_path / "site" / "sitemap.xml").read_text(encoding="utf-8")
    assert "persons/ivan_sidorov/" in sitemap and "persons/ivan/" not in sitemap


@pytest.mark.parametrize("moved, said", [({"ivan": "no_one"}, "no_one"), ({"petr_sidorov": "ivan_sidorov"}, "petr_sidorov"),
                                         ({"a": "b", "b": "a"}, "нет страницы")])
def test_a_move_that_leads_nowhere_is_refused(node: dict[str, Any], tmp_path: Path, moved: dict[str, str],
                                              said: str) -> None:
    with pytest.raises(SiteError, match=said):
        _build(node, tmp_path / "site", _folds(), Settings(2026, moved))
    assert not (tmp_path / "site").exists()


def test_folds_of_another_village_are_refused(node: dict[str, Any], tmp_path: Path) -> None:
    with pytest.raises(people.FoldsRefused, match="Горюхино"):
        _build(node, tmp_path / "site", _folds(village="Горюхино"))


def test_an_age_in_months_dates_the_birth_by_them() -> None:
    """«5 мес.» in January is a birth of the year before."""
    namespace = {"deaths": death_records("ЦГА", "47", "9", "3", VILLAGE, "Церковь", 1879, *page("1", death(
        1, Gender.FEMALE, 2, 4, Month.JANUARY, Month.JANUARY, deceased=person("Анна"), age="5 мес")))}
    own = encode_namespace(namespace, village=VILLAGE, file="1879/d.py", sha256="", ids=Ids())
    found = people.load(model.load([own], village=VILLAGE), [own], codec.encode(Folds(VILLAGE, (), ()), Path("no"), {}),
                        Settings(2026))
    assert found.birth_year(f"{BOOK}-3/1879/death/f1/deceased") == 1878


# ---------------------------------------------------------------- loose and conflicting evidence

def _personas(node: Any) -> list[Any]:
    """Every persona of a file's node, at any depth."""
    if isinstance(node, dict):
        found = [node] if "role" in node and "id" in node else []
        return found + [each for value in node.values() for each in _personas(value)]
    return [each for value in node for each in _personas(value)] if isinstance(node, list) else []


def _ids(namespace: dict[str, Any], given: str) -> tuple[str, ...]:
    """The personas of a namespace written by a given name."""
    own = encode_namespace(namespace, village=VILLAGE, file="1900/own.py", sha256="", ids=Ids())
    return tuple(each["id"] for each in _personas(own) if each["written"].get("given", {}).get("original") == given)


def _people(namespace: dict[str, Any], options: Mapping[str, Mapping[str, object]] | None = None,
            **folds: tuple[str, ...]) -> people.People:
    """The people of an invented village of its own: `folds` name the personas whole."""
    own = encode_namespace(namespace, village=VILLAGE, file="1900/own.py", sha256="", ids=Ids())
    said = options or {}
    persons = tuple(Person(key, tuple(Mention(each, "slug") for each in each_), said.get(key, {}),
                           Written("persons/own.py", 1 + n)) for n, (key, each_) in enumerate(folds.items()))
    return people.load(model.load([own], village=VILLAGE), [own],
                       codec.encode(Folds(VILLAGE, persons, ()), Path("no-such-village"), {}), YEAR)


BORN_1920 = f"{BOOK}-1/1920/birth/m1/child"


@pytest.mark.parametrize("said, living", [
    (Birth(after=1916), True), (Birth(Date(1919, range="between", end_year=1920)), True), (Birth(before=1922), True),
    (Birth(Date(None, 6, 7)), True), (Birth(Date(1915)), False), (Birth(before=1910), False),
    (Baptism(Date(1912)), True)])
def test_a_loose_date_of_the_fold_does_not_open_a_page(said: Any, living: bool) -> None:
    """A birth on record in 1920: only a fixed year before the boundary says otherwise."""
    found = _people({"births": _births("1", 1920, _born(
        1, Gender.MALE, 3, Month.MAY, "Петръ", person("Иванъ", "Петровъ", "Сидоровъ"), person("Анна", "Иванова")))},
        {"petr": {"fixed": (said,)}}, petr=(BORN_1920,))
    assert found.living("petr") is living


@pytest.mark.parametrize("written, living", [
    (EventDate(1916, date_range="after"), True), (EventDate(1922, date_range="before"), True),
    (EventDate(1918, date_range="between", year_end=1920), True), (EventDate(1910, date_range="before"), False),
    (EventDate(1890, Month.JANUARY, 2), False)])
def test_a_cards_bounded_birth_is_taken_at_its_latest(written: EventDate, living: bool) -> None:
    cards = {"cards": external_source_records(VILLAGE, wwii_record(
        person("Петръ", "Ивановъ"), source_url="https://pamyat-naroda.ru/heroes/memorial-chelovek_plen1/",
        document_type=WwiiDocumentType.POW_CARD, birth_date=written))}
    found = _people(cards, petr=_ids(cards, "Петръ"))
    assert found.living("petr") is living


def _roll(year: int, *members: Any) -> Any:
    return census_records("ГАРО", "735", "265", str(year), VILLAGE, year, *page("80", household("94", *members)))


def _rolls(first: Any, second: Any) -> people.People:
    head = member(1, person("Иванъ", "Петровъ"), CensusRole.HEAD, age=50)
    son = person("Петръ", "Ивановъ")
    rolls = {f"roll_{year}": _roll(year, head, member(2, son, CensusRole.SON, 1, age=age))
             for year, age in ((1922, first), (1935, second))}
    return _people(rolls, petr=_ids(rolls, "Петръ"))


@pytest.mark.parametrize("first, second, living", [
    (7, 17, True), (7, 20, False), (12, 25, False), ("около 5", None, True), ("9?", None, False), (None, None, True),
    ("60 лет 3 мес?", None, False), ("на 20-м году", None, False), ("15-ти лет?", None, False), ("9-10 мес?", None, True), ("5 лет 11 мес", None, True)])
def test_ages_that_disagree_are_taken_at_the_latest_birth(first: Any, second: Any, living: bool) -> None:
    """An age no parser reads counts by its number; a son of no age, by the year he is first written."""
    found = _rolls(first, second)
    assert len(found.mentions("petr")) == 2
    assert found.living("petr") is living


def test_the_age_of_a_christening_dates_the_birth() -> None:
    namespace = {"births": birth_records("ЦГА", "47", "9", "1", VILLAGE, "Церковь", 1861, *page("1", christening(
        1, Gender.MALE, 3, Month.MAY, child=person("Петръ"), age=11, father=person("Иванъ", "Петровъ", "Сидоровъ"))))}
    found = _people(namespace, petr=_ids(namespace, "Петръ"))
    assert found.birth_year("petr") == 1850


# ---------------------------------------------------------------- kin the folds do not join

def _couple_of(ivan: Any, *births: tuple[int, str, Any]) -> dict[str, Any]:
    return {f"births_{year}": _births(str(year), year, _born(1, Gender.MALE, 3, Month.MAY, child, ivan, mother))
            for year, child, mother in births}


IVAN_SIDOROV = person("Иванъ", "Петровъ", "Сидоровъ")
KSENIJA = person("Ксенія", "Лукина")


def _family(tmp_path: Path, namespace: dict[str, Any], page_: str, **folds: str) -> list[str]:
    """The family of a person's page, the folds each of every mention by a name."""
    own = encode_namespace(namespace, village=VILLAGE, file="1900/own.py", sha256="", ids=Ids())
    persons = tuple(Person(key, tuple(Mention(each, "slug") for each in _ids(namespace, given)), {},
                           Written("persons/own.py", 1 + n)) for n, (key, given) in enumerate(folds.items()))
    result = _build(own, tmp_path / "site", codec.encode(Folds(VILLAGE, persons, ()), Path("no-such-village"), {}))
    assert result.problems == ()
    family = _text(_page(tmp_path / "site", f"persons/{page_}")).split("Семья\n")[1]
    return re.split(r"\n(?:Крёстные и поручители|Все упоминания)", family)[0].splitlines()


def test_a_wife_of_records_nobody_joined_is_one_row(tmp_path: Path) -> None:
    namespace = _couple_of(IVAN_SIDOROV, (1861, "Петръ", KSENIJA), (1863, "Лука", KSENIJA), (1865, "Ѳома", person("Анна", "Ильина")))
    family = _family(tmp_path, namespace, "ivan", ivan="Иванъ")
    assert family == ["жена", "Ксения Лукинична Сидорова упом. 1861 (2 упоминания, не сведены)",
                      "дети", "Петр Иванович Сидоров род. 1861", "Лука Иванович Сидоров род. 1863",
                      "жена", "Анна Ильинична Сидорова упом. 1865", "дети", "Фома Иванович Сидоров род. 1865"]


def _with_a_godson(namespace: dict[str, Any]) -> dict[str, Any]:
    """And a birth where Петръ stands godfather: his second mention."""
    return {**namespace, "births_1885": _births("1885", 1885, birth(
        1, Gender.MALE, 3, 4, b_month=Month.MAY, k_month=Month.MAY, child=person("Нилъ"), father=person("Карпъ", "Ильинъ"),
        mother=person("Дарья", "Ильина"), god_parent1=person("Петръ", "Ивановъ", "Сидоровъ")))}


def test_a_brother_is_half_only_where_the_folds_say_two_mothers(tmp_path: Path) -> None:
    anna = person("Анна", "Ильина")
    one = _with_a_godson(_couple_of(IVAN_SIDOROV, (1861, "Петръ", KSENIJA), (1863, "Лука", KSENIJA), (1865, "Ѳома", anna)))
    loose = _family(tmp_path / "loose", one, "petr", ivan="Иванъ", petr="Петръ")
    assert loose[loose.index("брат"):] == [
        "брат", "Лука Иванович Сидоров род. 1863",
        "брат", "Фома Иванович Сидоров род. 1865", "общий отец; одна ли мать, неизвестно"]
    joined = _family(tmp_path / "joined", one, "petr", ivan="Иванъ", petr="Петръ", ksenija="Ксенія", anna="Анна")
    assert joined[joined.index("брат"):] == ["брат", "Лука Иванович Сидоров род. 1863",
                                             "брат по отцу", "Фома Иванович Сидоров род. 1865"]


def test_a_brother_of_no_father_on_record_is_not_called_full(tmp_path: Path) -> None:
    namespace = _with_a_godson(_couple_of(IVAN_SIDOROV, (1861, "Петръ", KSENIJA)))
    namespace["births_1859"] = _births("1859", 1859, _born(1, Gender.MALE, 3, Month.MAY, "Ѳома", None, KSENIJA))
    family = _family(tmp_path, namespace, "petr", ksenija="Ксенія", petr="Петръ")
    assert family[-1] == "общая мать; один ли отец, неизвестно"


# ---------------------------------------------------------------- what the researcher adds, all of it

def test_every_word_of_the_researcher_is_marked(node: dict[str, Any], tmp_path: Path) -> None:
    added = "не из записей села: дополнил исследователь"
    folds = _folds({
        "anna_ivanova": {"name": Name(maiden="Петрова"), "known": (Known(CauseOfDeath("чахотка"), Death(place="Маниловка")),)},
        "ivan_sidorov": {"fixed": (Birth(before=1849),), "known": (Known(CauseOfDeath("от ран")),)},
        "marja_petrova": {"known": (Known(Birth(after=1850, place="Маниловка")),)}})
    _build(node, tmp_path / "site", folds)
    anna, ivan, marja = (_text(_page(tmp_path / "site", f"persons/{key}")) for key in (
        "anna_ivanova", "ivan_sidorov", "marja_petrova"))
    assert "Имя дополнил исследователь: Петрова" in anna
    assert f"— 27 лет · чахотка · {added}" in anna and f"смерть\nМаниловка · {added}" in anna
    assert "род. до 1849" in ivan and f"рождение\nдо 1849 {added}" in ivan and f"смерть\nот ран · {added}" in ivan
    assert "около 1855" in marja and f"после 1850 Маниловка · {added}" in marja


def test_a_roll_tells_who_died_before_it_and_its_own_age(tmp_path: Path) -> None:
    son = person("Петръ", "Ивановъ")
    head = member(1, person("Иванъ", "Петровъ"), CensusRole.HEAD, age=50)
    namespace = {
        "roll_1816": _roll(1816, head, member(2, son, CensusRole.SON, 1, age=4)),
        "roll_1834": _roll(1834, head, member(2, son, CensusRole.SON, 1, previous_age=4, departure_year=1820,
                                              departure_reason="умер"))}
    own = encode_namespace(namespace, village=VILLAGE, file="1834/own.py", sha256="", ids=Ids())
    persons = (Person("petr", tuple(Mention(each, "slug") for each in _ids(namespace, "Петръ")), {},
                      Written("persons/own.py", 1)),)
    _build(own, tmp_path / "site", codec.encode(Folds(VILLAGE, persons, ()), Path("no-such-village"), {}))
    text = _text(_page(tmp_path / "site", "persons/petr"))
    assert "ок. 1812 — ок. 1820" in text
    assert text.count("4 года") == 3, "the head's age: by the roll of 1816 alone, in the life and in the table"
    assert re.search(r"ок(?:оло|\.) 1820 \S+ № 94, 1834", text), "what another year's roll tells names its year"
    assert "1834 Семья № 94 — сын" in text, "a line of the roll's own year does not"


def test_two_moved_pages_of_one_address_are_refused(node: dict[str, Any], tmp_path: Path) -> None:
    with pytest.raises(SiteError, match="a-b"):
        _build(node, tmp_path / "site", _folds(), Settings(2026, {"a b": "ivan_sidorov", "a-b": "petr_sidorov"}))


def test_a_date_of_no_calendar_is_refused(node: dict[str, Any], tmp_path: Path) -> None:
    with pytest.raises(people.FoldsRefused, match="ivan_sidorov"):
        _build(node, tmp_path / "site", _folds({"ivan_sidorov": {"known": (Known(Birth(Date(1850, 13, 2))),)}}))


def test_those_hidden_are_counted_where_nobody_has_a_page(tmp_path: Path) -> None:
    rolls = {f"roll_{y}": _roll(y, member(1, person("Петръ", "Ивановъ"), CensusRole.HEAD, age=y - 1918)) for y in (1937, 1939)}
    own = encode_namespace(rolls, village=VILLAGE, file="1937/own.py", sha256="", ids=Ids())
    persons = (Person("petr", tuple(Mention(each, "slug") for each in _ids(rolls, "Петръ")), {}, Written("persons/own.py", 1)),)
    result = _build(own, tmp_path / "site", codec.encode(Folds(VILLAGE, persons, ()), Path("no-such-village"), {}))
    assert (result.persons, result.hidden) == (0, 1)
    assert not (tmp_path / "site" / "persons").exists()


def test_an_undated_son_of_a_late_record_is_not_named(tmp_path: Path) -> None:
    """The father's death of 1941 names a son of no age: he may be the one born in 1917."""
    father = person("Петръ", "Ивановъ", "Сидоровъ")
    namespace = {
        "births_1912": _births("6", 1912, _born(1, Gender.MALE, 3, Month.MAY, "Лука", father, KSENIJA)),
        "deaths_1941": death_records("ЦГА", "47", "9", "9", VILLAGE, "Церковь", 1941, *page("1", death(
            1, Gender.MALE, 2, 4, Month.MARCH, Month.MARCH, deceased=father, age=60,
            relatives=[relative(person("Василій", "Петровъ"), Relationship.SON)])))}
    family = _family(tmp_path, namespace, "petr", petr="Петръ")
    assert "Васил" not in " ".join(family)
    assert "1 ребёнок, без имени: 1916 года рождения или позже, смерть не записана" in " ".join(family)


def _son(year: int, age: Any, options: Mapping[str, object] | None = None, *more: tuple[int, dict[str, Any]]) -> people.People:
    """Петръ, son of a head, by his age in a roll of a year, and in `more`."""
    head = member(1, person("Иванъ", "Петровъ"), CensusRole.HEAD, age=90)
    rolls = {f"roll_{y}": _roll(y, head, member(2, person("Петръ", "Ивановъ"), CensusRole.SON, 1, **said))
             for y, said in ((year, {"age": age}), *more)}
    return _people(rolls, {"petr": options or {}}, petr=_ids(rolls, "Петръ"))


def test_an_age_in_months_of_a_year_alone_may_be_of_its_end() -> None:
    assert _son(1916, "8 мес").living("petr")
    assert _son(1917, "1 г. 8 мес").living("petr")


def test_a_withdrawn_age_never_shows_a_person() -> None:
    withdrawn = (1937, {"age": 50, "source_age_error": "возраст отца"})
    assert _son(1935, None, None, withdrawn).living("petr")


def test_the_folds_later_birth_counts_beside_the_records() -> None:
    cards = {"cards": external_source_records(VILLAGE, wwii_record(
        person("Петръ", "Ивановъ"), source_url="https://pamyat-naroda.ru/heroes/memorial-chelovek_plen1/",
        document_type=WwiiDocumentType.POW_CARD, birth_date=EventDate(1915)))}
    for options, living in (({}, False), ({"known": (Known(Birth(Date(1918))),)}, True),
                            ({"fixed": (Birth(Date(1915)),), "known": (Known(Birth(Date(1918))),)}, False),
                            ({"known": (Known(Baptism(Date(1925))),)}, False),
                            ({"known": (Known(Birth(Date(1918)), CauseOfDeath("от ран")),)}, False)):
        assert _people(cards, {"petr": options}, petr=_ids(cards, "Петръ")).living("petr") is living, options


def test_a_fixed_bound_holds_the_ages_within_it() -> None:
    assert not _son(1917, 70, {"fixed": (Birth(after=1840),)}).living("petr")
    assert _son(1917, 70, {"fixed": (Birth(after=1916),)}).living("petr")


def test_a_rejected_year_of_an_age_is_not_reckoned_again() -> None:
    found = _son(1880, 20, {"reject": (Reject(Birth(Date(1860, circa=True))),)}, (1870, {"age": 40}))
    assert found.birth_year("petr") == 1830


def test_an_undated_mother_may_be_young() -> None:
    """A daughter of no age in a record of 1941 is a mother of 1938: she may be of 1918; of 1920, she is not."""
    father = person("Петръ", "Ивановъ", "Сидоровъ")
    for year, living in ((1938, True), (1920, False)):
        namespace = {
            "births": _births("6", year, _born(1, Gender.MALE, 3, Month.MAY, "Лука", father, person("Ѳекла", "Петрова"))),
            "deaths_1941": death_records("ЦГА", "47", "9", "9", VILLAGE, "Церковь", 1941, *page("1", death(
                1, Gender.MALE, 2, 4, Month.MARCH, Month.MARCH, deceased=person("Карпъ", "Ивановъ"), age=60,
                relatives=[relative(person("Ѳекла", "Петрова"), Relationship.DAUGHTER)])))}
        assert _people(namespace, fjokla=_ids(namespace, "Ѳекла")).living("fjokla") is living


def test_the_folds_christening_leaves_the_recorded_birth() -> None:
    namespace = _with_a_godson(_couple_of(IVAN_SIDOROV, (1861, "Петръ", KSENIJA)))
    found = _people(namespace, {"petr": {"fixed": (Baptism(Date(1861, 5, 10)),)}}, petr=_ids(namespace, "Петръ"))
    birth = found.birth("petr")
    assert isinstance(birth, people.Event) and birth.mention is not None and birth.date.day == 3


def test_a_fixed_date_the_record_gives_is_the_records(node: dict[str, Any], tmp_path: Path) -> None:
    _build(node, tmp_path / "site", _folds({"petr_sidorov": {"fixed": (Birth(Date(1871, 5, 3), "Маниловка"),)}}))
    life = _text(_page(tmp_path / "site", "persons/petr_sidorov")).split("Жизнь\n")[1]
    assert life.startswith("рождение\n3 мая 1871 Рождение № 1 (м) не вычитано\nрождение\n3 мая 1871 Маниловка · не из записей")


def test_one_mother_of_no_patronymic_is_one_mother(tmp_path: Path) -> None:
    sons = [member(n, person(name, "Ивановъ"), CensusRole.SON, 1, age=30 - n, parent_member=2)
            for n, name in ((3, "Петръ"), (4, "Лука"))]
    head, wife = member(1, person("Иванъ", "Петровъ"), CensusRole.HEAD, age=50), member(
        2, person("Дарья"), CensusRole.WIFE, 1, age=48)
    family = _family(tmp_path, {"roll_1834": _roll(1834, head, wife, *sons), **_with_a_godson({})}, "petr", petr="Петръ")
    assert "брат" in family and not any("одна ли мать" in line for line in family)


def test_a_loose_wife_of_two_namesakes_is_neithers() -> None:
    namespace = _couple_of(IVAN_SIDOROV, *((year, name, KSENIJA) for year, name in (
        (1861, "Петръ"), (1862, "Лука"), (1871, "Ѳома"), (1872, "Нилъ"), (1873, "Карпъ"))))
    wives = _ids(namespace, "Ксенія")
    found = _people(namespace, ivan=_ids(namespace, "Иванъ"), first=wives[:2], second=wives[2:4], petr=_ids(namespace, "Петръ"))
    assert found.grouped(found.spouses("ivan")) == [["first"], ["second"], [wives[4]]]
    ties = {tie.full: list(tie.keys) for tie in found.siblings("petr")}
    assert ties[True] == [_ids(namespace, "Лука")[0]] and _ids(namespace, "Карпъ")[0] in ties[False]


def test_a_bounded_birth_of_a_record_is_told_beside_an_age(tmp_path: Path) -> None:
    head = member(1, person("Петръ", "Ивановъ"), CensusRole.HEAD, age=20)
    card = external_source_records(VILLAGE, wwii_record(
        person("Петръ", "Ивановъ"), source_url="https://pamyat-naroda.ru/heroes/memorial-chelovek_plen1/",
        document_type=WwiiDocumentType.POW_CARD, birth_date=EventDate(1870, date_range="before")))
    namespace = {"roll": _roll(1885, head), "cards": card}
    own = encode_namespace(namespace, village=VILLAGE, file="1885/own.py", sha256="", ids=Ids())
    persons = (Person("petr", tuple(Mention(each, "slug") for each in _ids(namespace, "Петръ")), {},
                      Written("persons/own.py", 1)),)
    _build(own, tmp_path / "site", codec.encode(Folds(VILLAGE, persons, ()), Path("no-such-village"), {}))
    life = _text(_page(tmp_path / "site", "persons/petr")).split("Жизнь\n")[1]
    assert "около 1865" in life and "до 1870 Карточки" in life


@pytest.mark.parametrize("age", ["9/10 мес", "9, 10 мес", "5,5 мес?", "5 с половиной мес", "5 м?", "5 н.?", "3 д.?", "5 Мес?",
                                 "мес. 9?", "около 9 м.", "6 нед.?", "11 мес 3 нед", "9мес?", "9-10мес", "6мес. (?)", "3нед.?", "около 9мес", "3 сут.?",
                                 "9 мцев?"])
def test_an_age_under_a_year_is_never_read_as_years(age: str) -> None:
    assert _son(1916, age).living("petr")


def test_one_written_before_the_boundary_is_not_hidden_by_an_age() -> None:
    assert not _son(1915, None, None, (1935, {"age": 17})).living("petr")
    assert not _son(1885, None, None, (1922, {"age": 5, "source_age_error": "возраст брата"})).living("petr")


@pytest.mark.parametrize("said", [
    {"known": (Known(Birth(after=1880)),)}, {"fixed": (Birth(after=1880),)}, {"known": (Known(Birth(before=1920)),)}])
def test_a_bound_does_not_hide_a_father(said: Mapping[str, object]) -> None:
    namespace = _couple_of(IVAN_SIDOROV, (1918, "Петръ", KSENIJA), (1920, "Лука", KSENIJA))
    assert not _people(namespace, {"ivan": said}, ivan=_ids(namespace, "Иванъ")).living("ivan")


def _life(tmp_path: Path, namespace: dict[str, Any], options: Mapping[str, object]) -> str:
    """The life of Петръ, joined of every mention of the name."""
    own = encode_namespace(namespace, village=VILLAGE, file="1885/own.py", sha256="", ids=Ids())
    persons = (Person("petr", tuple(Mention(each, "slug") for each in _ids(namespace, "Петръ")), options,
                      Written("persons/own.py", 1)),)
    _build(own, tmp_path / "site", codec.encode(Folds(VILLAGE, persons, ()), Path("no-such-village"), {}))
    return _text(_page(tmp_path / "site", "persons/petr")).split("Жизнь\n")[1].split("Все упоминания")[0]


ADDED = "не из записей села: дополнил исследователь"


def test_a_records_bound_stands_before_the_folds(tmp_path: Path) -> None:
    petr = person("Петръ", "Ивановъ")
    namespace = {
        "cards": external_source_records(VILLAGE, wwii_record(
            petr, source_url="https://pamyat-naroda.ru/heroes/memorial-chelovek_plen1/",
            document_type=WwiiDocumentType.POW_CARD, birth_date=EventDate(1870, date_range="before"))),
        **_with_a_godson({})}
    beside = _life(tmp_path / "a", namespace, {"known": (Known(Birth(after=1850)),)})
    assert "до 1870 Карточки" in beside and f"после 1850 {ADDED}" in beside
    same = _life(tmp_path / "b", namespace, {"known": (Known(Birth(before=1870)),)})
    assert "до 1870 Карточки" in same and ADDED not in same
    christened = _life(tmp_path / "c", namespace, {"known": (Known(Baptism(Date(1860))),)})
    assert "до 1870 Карточки" in christened and f"крещение\n1860 {ADDED}" in christened


def test_a_burial_is_told_as_a_christening_is(tmp_path: Path) -> None:
    """Beside a death of its own record it goes unsaid, the fold's word of the same day too; beside the fold's it is told."""
    namespace = {"deaths": death_records("ЦГА", "47", "9", "3", VILLAGE, "Церковь", 1879, *page("1", death(
        1, Gender.MALE, 2, 4, Month.MARCH, Month.MARCH, deceased=person("Петръ", "Ивановъ"), age=27))), **_with_a_godson({})}
    same = _life(tmp_path / "a", namespace, {"known": (Known(Burial(Date(1879, 3, 4))),)})
    assert "погребение" not in same and "2 марта 1879 Смерть № 1 (м)" in same
    other = _life(tmp_path / "b", namespace, {"fixed": (Death(Date(1879, 3, 1)),)})
    assert f"1 марта 1879 {ADDED}" in other and "погребение\n4 марта 1879 Смерть № 1 (м)" in other
    yearless = _life(tmp_path / "c", namespace, {"fixed": (Death(Date(None, 3)),)})
    assert "2 марта 1879 Смерть № 1 (м)" in yearless and f"март {ADDED}" in yearless


def test_a_bound_of_two_cards_is_told_once_and_a_place_after_its_death(tmp_path: Path) -> None:
    cards = {"cards": external_source_records(VILLAGE, *(wwii_record(
        person("Петръ", "Ивановъ"), source_url=f"https://pamyat-naroda.ru/heroes/memorial-chelovek_plen{n}/",
        document_type=WwiiDocumentType.POW_CARD, birth_date=EventDate(1870, date_range="before")) for n in (1, 2)))}
    assert _life(tmp_path / "a", cards, {}).count("до 1870") == 1
    deaths = {"deaths": death_records("ЦГА", "47", "9", "3", VILLAGE, "Церковь", 1879, *page("1", death(
        1, Gender.MALE, 2, 4, Month.MARCH, Month.MARCH, deceased=person("Петръ", "Ивановъ"), age=27))), **_with_a_godson({})}
    placed = _life(tmp_path / "b", deaths, {"known": (Known(Burial(None, "Маниловка")),)})
    assert placed.index("2 марта 1879") < placed.index("погребение\nМаниловка")
