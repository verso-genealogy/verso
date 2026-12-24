"""The GEDCOM projection (`verso.ru.gedcom`): options, the index of the file nodes, one individual per persona,
drafts, clergy, names; events, dates and ages, families, associations, sources and places.

The input is records JSON alone: the codec's fixture (`records_fixture`) encoded as one file node, and a second
invented file — a christening that names a priest — whose nodes carry a file note and a record note written by hand
(the encoder writes none). Both are numbered by one `Ids`, as the records export numbers a village, so the second
file's christening (a repeated number of the first file's book) carries `~2` in its node. A third invented file
(`_rich_files`) holds what the first two lack: a revision двор with two wives, a brother, a grandson, a foster son,
a son gone to another village, both ages of the roll, a nephew with the previous one alone, two kin who left or
came in a year the roll does not give and a niece married off before it; a wedding with a surety of no side and a priest; a death
whose age the author withdrew; two lists with no archive.
"""
from __future__ import annotations

import json
from calendar import Month
from dataclasses import replace
from pathlib import PurePosixPath
from typing import Any, cast

import pytest

import records_fixture as fixture
from verso.core import ratchet
from verso.core.records.encode import encode_namespace
from verso.core.records.ids import Ids, RecordIds, walk
from verso.core.records.notes import record_nodes
from verso.core.records.replay import replay_file
from verso.core.places import Coordinates, Places, render_body
from verso.core.targets.gedcom import (
    Age, Association, Checked, Child, Date, Event, Family, Gedcom, Individual, Name, Note, Place, Pointers, check,
    write_7, write_551,
)
from verso.core.targets.gedcom.date import Standard
from verso.ru.domain import Gender, page, person
from verso.ru.domain.side import Side
from verso.ru.dsl.records.births import birth, birth_records, christening
from verso.ru.dsl.records.census import CONFESSION_LIST, CensusRole, census_records, household, member
from verso.ru.domain.event_date import EventDate
from verso.ru.dsl.records.deaths import death, death_records
from verso.ru.dsl.records.external_sources import WwiDocumentType, external_source_records, wwi_record
from verso.ru.dsl.records.marriages import marriage, marriage_records
from verso.ru.dsl.records.name_lists import listed_person, name_list_records
from verso.ru.facts.extract.common import SlotIndex
from verso.ru.facts.model import (
    AssertionSet, Bound, Citation as FactCitation, Derived, FactDate, NameClaim, OfficiatedAt, ParentOf, Persona,
    SpouseOf, Stated, Surety,
)
from verso.ru.gedcom import GedcomInvalid, GedcomOptions, Projected, project, projection, vocabulary, write
from verso.ru.gedcom.events import age_duration, age_text, age_word, fact_date, place_of
from verso.ru.gedcom.families import families_of
from verso.ru.gedcom.sources import citation_of, kind_of, quality_of
from verso.ru.relationship import relative
from verso.ru.gedcom.index import Index, record_id_of
from verso.ru.pipeline.facts import assertions_of

VILLAGE = "Маниловка"
EXID_TYPE = "https://github.com/verso-genealogy/verso/blob/main/docs/records-json.md#ids"
PATR_URI = "https://github.com/verso-genealogy/verso/blob/main/docs/gedcom.md#patr"
CHRISTENING = "r1:Маниловка/47-9-755/1900/birth/m1~2"
FILE_NOTE = "Лист 7 подклеен."
RECORD_NOTE = "Имя крестника читается неуверенно."


def _json(doc: dict[str, object]) -> dict[str, Any]:
    return json.loads(json.dumps(doc, ensure_ascii=False))


def _christening() -> dict[str, Any]:
    """An invented christening of the fixture's book: a father written «Іоаннъ Петровъ», a nameless mother whose
    surname the DSL inherited, a godfather and the priest who baptised."""
    return {"births": birth_records(
        "ЦГА", "47", "9", "755", VILLAGE, "Церковь", 1900,
        *page("7", christening(1, Gender.MALE, 12, Month.MARCH, age=2, child=person("Николай"),
                               father=person("Іоаннъ", "Петровъ", "Чичиковъ", name_modern_orth="Иван"),
                               mother=person(None),
                               god_parent1=person("Павелъ", "Ивановъ"),
                               priest=person("Василій", "Ивановъ"))))}


def _files(*, roles_by_sex: bool = False) -> list[tuple[str, dict[str, Any]]]:
    """The two invented files; `roles_by_sex` encodes them as a village with `[records] r1_tags` does (a godparent
    `godfather`, `godmother` in its id)."""
    ids = Ids(roles_by_sex=roles_by_sex)
    first = _json(encode_namespace(fixture.namespace(), village=VILLAGE, file="1900/f.py", sha256="0" * 64,
                                   ids=ids))
    second = _json(encode_namespace(_christening(), village=VILLAGE, file="1900/g.py", sha256="1" * 64, ids=ids))
    second["note"] = [{"text": FILE_NOTE, "anchor": {"to": "file"}}]
    record_nodes(second)[0]["note"] = [{"text": RECORD_NOTE, "anchor": {"to": "record", "record": 0}}]
    return [("1900/f.json", first), ("1900/g.json", second)]


def _project(files: list[tuple[str, dict[str, Any]]] | None = None, **options: Any) -> Projected:
    return project(_files() if files is None else files, village=VILLAGE, options=GedcomOptions(**options))


def _by_key(p: Projected) -> dict[str, Individual]:
    return {i.key: i for i in p.gedcom.individuals}


def _facts(files: list[tuple[str, dict[str, Any]]]) -> tuple[AssertionSet, list[Any]]:
    """Independently of the projection: the files replayed in order, their records counted by a `RecordIds` (the
    same count as the nodes' when every file is read in order), the believed assertions and every record."""
    ids, pairs, records = RecordIds(), [], []
    for rel, node in files:
        namespace = replay_file(node)
        ids.walk(namespace)
        seen: set[int] = set()
        for value in namespace.values():
            if id(value) not in seen:
                seen.add(id(value))
                pairs.append((rel, value))
        records += [record for _, record in walk(namespace)]
    found = assertions_of(pairs, village=VILLAGE, slots=SlotIndex(), drafts=True, ids=ids)
    return AssertionSet(found).believed(), records


# ---------------------------------------------------------------- individuals


def test_one_indi_per_persona() -> None:
    files = _files()
    believed, records = _facts(files)
    held = {r for r in records if ratchet.unreviewed(r)}
    assert held, "the fixture holds unreviewed records"
    clergy = {a.subject.id for a in believed.of(OfficiatedAt)}
    personas = {a.subject.id for a in believed}
    reviewed = [r for _, doc in files for r in record_nodes(doc) if r["review"] == "reviewed"]
    nodes = {person["id"] for r in reviewed for person in r["persons"]}
    kept = {pid for pid in personas if record_id_of(pid) in {r["id"] for r in reviewed}}
    p = _project(files)
    assert len(p.gedcom.individuals) == len(kept) - len(clergy) > 0
    assert {i.key for i in p.gedcom.individuals} == kept - clergy
    assert kept <= nodes  # every persona is a person node of its record


def test_individuals_in_record_order() -> None:
    files = _files()
    order = [pid for _, d in files for r in record_nodes(d) if r["review"] == "reviewed" for pid in
             (p["id"] for p in r["persons"])]
    keys = [i.key for i in _project(files).gedcom.individuals]
    assert keys == [pid for pid in order if pid in set(keys)]


def test_clergy_not_individuals() -> None:
    p = _project()
    assert not [i for i in p.gedcom.individuals if i.key.endswith("/priest")]
    assert p.clergy == 1


def test_draft_records_left_out_and_counted() -> None:
    files = _files()
    _, records = _facts(files)
    held = [r for r in records if ratchet.unreviewed(r)]
    p = _project(files)
    drafts = [k for k in _by_key(p) if "/birth/f2/" in k or "/birth/f3/" in k]
    assert not drafts
    assert p.left_out == len(held) == 2
    assert p.records == len(records) - len(held)

    with_drafts = _project(files, drafts=True)
    assert with_drafts.left_out == 0
    marked = [i for i in with_drafts.gedcom.individuals if "/birth/f2/" in i.key or "/birth/f3/" in i.key]
    assert marked
    for i in marked:
        assert i.citations and all(c.quality == 0 for c in i.citations)
        assert all(vocabulary.word("draft") in [n.text for n in c.notes] for c in i.citations)
    for i in with_drafts.gedcom.individuals:
        if i not in marked:
            assert all(c.quality != 0 for c in i.citations)
    assert len(with_drafts.gedcom.individuals) > len(p.gedcom.individuals)


def test_on_geni_draft_left_out() -> None:
    files = _files()
    on_geni = next(r for _, d in files for r in record_nodes(d) if r["review"] == "on_geni")
    p = _project(files)
    assert not [k for k in _by_key(p) if record_id_of(k) == on_geni["id"]]
    assert p.left_out == 2  # the held one and the one on Geni
    assert Index.of(files).unreviewed(on_geni["id"])


def test_every_individual_cites_its_record() -> None:
    p = _project()
    sources = {s.key: s for s in p.gedcom.sources}
    for i in p.gedcom.individuals:
        (c,) = i.citations
        assert c.source == record_id_of(i.key)
        assert sources[c.source].ids[0].value == record_id_of(i.key)


def test_ids_from_nodes() -> None:
    files = _files()
    second = files[1]
    alone = _project([second])
    assert alone.gedcom.individuals
    nodes = {pp["id"] for r in record_nodes(second[1]) for pp in r["persons"]}
    for i in alone.gedcom.individuals:
        assert i.key in nodes and i.ids[0].value == i.key
        assert i.key.startswith(CHRISTENING + "/")
    # the caller's order does not matter: the files are taken in their book order
    assert _project(list(reversed(files))).gedcom == _project(files).gedcom


def test_persona_id_is_exid() -> None:
    p = _project(standard="5.5.1")
    for i in p.gedcom.individuals:
        assert i.ids[0].value == i.key
        assert i.ids[0].type_uri == EXID_TYPE
    text = write(p).decode("utf-8")
    assert text.count("\n1 _UID ") == len(p.gedcom.individuals)


# ---------------------------------------------------------------- names


def test_names_modern_primary() -> None:
    father = _by_key(_project())[f"{CHRISTENING}/father"]
    modern, written = father.names
    assert modern == Name("Иван Петрович", "Чичиков", patronymic="Петрович")
    assert written == Name("Іоаннъ Петровъ", "Чичиковъ", patronymic="Петровъ", primary=False,
                           phrase=vocabulary.word("name.written"))

    swapped = _by_key(_project(names="written"))[f"{CHRISTENING}/father"]
    assert swapped.names == (
        Name("Іоаннъ Петровъ", "Чичиковъ", patronymic="Петровъ"),
        Name("Иван Петрович", "Чичиков", patronymic="Петрович", primary=False, phrase=vocabulary.word("name.modern")))


def test_birth_surname_whatever_the_primary_name() -> None:
    """A bride's maiden surname is in the file with the written form primary too."""
    bride = f"{RICH_WEDDING}/bride"
    for names in ("modern", "written"):
        p = _rich_project(names=names)
        assert any(n.birth_surname == "Ыштымова" for n in _by_key(p)[bride].names)
        standards: tuple[tuple[Standard, str], ...] = (("5.5.1", "birth"), ("7", "BIRTH"))
        for standard, word in standards:
            options = GedcomOptions(standard=standard, names=names)
            text = write(project(_rich_files(), village=VILLAGE, options=options)).decode("utf-8")
            assert f" /Ыштымова/\n2 TYPE {word}\n" in text, (names, standard)


def test_patronymic_options() -> None:
    def father(patronymic: str) -> Individual:
        return _by_key(_project(patronymic=patronymic))[f"{CHRISTENING}/father"]

    both = father("both").names[0]
    assert (both.given, both.patronymic) == ("Иван Петрович", "Петрович")
    assert father("both").names[1].given == "Іоаннъ Петровъ"
    givn = father("givn").names[0]
    assert (givn.given, givn.patronymic) == ("Иван Петрович", "")
    tag = father("tag").names[0]
    assert (tag.given, tag.patronymic) == ("Иван", "Петрович")
    assert father("tag").names[1].given == "Іоаннъ"

    assert _project(patronymic="both").gedcom.extensions == {"_PATR": PATR_URI}
    assert _project(patronymic="tag").gedcom.extensions == {"_PATR": PATR_URI}
    assert _project(patronymic="givn").gedcom.extensions == {}


def test_patronymic_default_is_the_standards() -> None:
    """A 5.5.1 file declares no extension, so a program can only report `_PATR`: left out unless asked for."""
    assert GedcomOptions(standard="7").patronymic_as == "both"
    assert GedcomOptions(standard="5.5.1").patronymic_as == "givn"
    default = write(_project(standard="5.5.1")).decode("utf-8")
    assert "_PATR" not in default and "\n2 GIVN Иван Петрович\n" in default
    asked = write(_project(standard="5.5.1", patronymic="both")).decode("utf-8")
    assert "\n2 _PATR Петрович\n" in asked and "\n2 GIVN Иван Петрович\n" in asked
    assert "\n2 _PATR Петрович\n" in write(_project(standard="7")).decode("utf-8")


def test_newborn_patronymic_not_exported() -> None:
    people = _by_key(_project())
    child = people[f"{CHRISTENING}/child"]
    for name in child.names:
        assert name.patronymic == ""
        assert name.given == "Николай"
    mother = people[f"{CHRISTENING}/mother"]
    assert all(n.surname == "" for n in mother.names)  # «Чичикова» was inherited, not written


def test_nameless_persona_is_kept() -> None:
    mother = _by_key(_project())[f"{CHRISTENING}/mother"]
    assert mother.names[0] == Name("", "")
    assert mother.sex == "F"
    for standard in ("5.5.1", "7"):
        data = write(_project(standard=standard))
        assert check(data, standard).valid


def test_sex_from_name_claim() -> None:
    people = _by_key(_project())
    assert people[f"{CHRISTENING}/father"].sex == "M"
    assert people[f"{CHRISTENING}/child"].sex == "M"


# ---------------------------------------------------------------- writing


def test_write_both_standards_valid_and_stable() -> None:
    for standard in ("5.5.1", "7"):
        options = GedcomOptions(standard=standard, drafts=True)
        a = write(project(_files(), village=VILLAGE, options=options))
        b = write(project(_files(), village=VILLAGE, options=options))
        assert a == b
        assert check(a, standard).valid, check(a, standard).problems


def test_write_refuses_an_invalid_file(monkeypatch: pytest.MonkeyPatch) -> None:
    def refuse(data: bytes, standard: str) -> Checked:
        return Checked(("bad",), ())

    monkeypatch.setattr(projection, "check", refuse)
    with pytest.raises(GedcomInvalid) as caught:
        write(_project())
    assert caught.value.problems == ("bad",)


def test_written_by_the_projections_own_options() -> None:
    """A projection is written with the options it was built by — the standard, the patronymic, every one: `write`
    takes no options, so none can differ from the projection's."""
    p = _project(standard="5.5.1", patronymic="tag")
    assert p.options == GedcomOptions(standard="5.5.1", patronymic="tag") and p.standard == "5.5.1"
    text = write(p).decode("utf-8")
    assert "\n2 VERS 5.5.1\n" in text and "\n2 _PATR Петрович\n" in text and "\n2 GIVN Иван\n" in text
    givn = write(_project(standard="7", patronymic="givn")).decode("utf-8")
    assert "\n2 VERS 7.0\n" in givn and "_PATR" not in givn
    with pytest.raises(TypeError):
        write(p, GedcomOptions(standard="5.5.1", patronymic="givn"))  # type: ignore[call-arg]


# ---------------------------------------------------------------- the index


def test_index_reads_the_nodes() -> None:
    files = _files()
    index = Index.of(list(reversed(files)))
    assert index.village == VILLAGE
    assert [rel for rel, _ in index.files] == ["1900/f.json", "1900/g.json"]
    record_set, record, sheet, node = index.record_of(CHRISTENING)
    assert node["id"] == CHRISTENING and sheet == "7"
    assert record in record_set.records
    assert index.ids(record) == CHRISTENING
    assert index.notes_of(CHRISTENING, ai=True) == (RECORD_NOTE,)
    assert index.file_notes_of("1900/g.json", ai=True) == (FILE_NOTE,)
    assert index.file_notes_of("1900/f.json", ai=True) == ()
    assert index.file_of(CHRISTENING) == "1900/g.json"
    father = index.person_node(f"{CHRISTENING}/father")
    assert father is not None and father["written"]["given"]["original"] == "Іоаннъ"
    assert index.person_node(f"{CHRISTENING}/nobody") is None
    assert not index.unreviewed(CHRISTENING)


def test_an_ai_s_notes_only_when_asked() -> None:
    """`ai_note` (the DSL's `# ai:` notes) is left out; with `ai_notes` it goes after `note`, each once opened by the
    vocabulary's mark; a file's too."""
    files = _files()
    second = files[1][1]
    second["ai_note"] = [{"text": "Шапка: прочитано целиком.", "anchor": {"to": "file"}}]
    record_nodes(second)[0]["ai_note"] = [{"text": "Отчество смазано,\nчитается по № 2.", "anchor": {"to": "record", "record": 0}},
                                          {"text": "", "anchor": {"to": "record", "record": 0}}]     # a bare `# ai:`: none
    index = Index.of(files)
    assert vocabulary.word("ai_note", text="x") == "ИИ: x"
    assert index.notes_of(CHRISTENING, ai=True) == (RECORD_NOTE, "ИИ: Отчество смазано,\nчитается по № 2.")
    assert index.file_notes_of("1900/g.json", ai=True) == (FILE_NOTE, "ИИ: Шапка: прочитано целиком.")
    assert index.notes_of(CHRISTENING, ai=False) == (RECORD_NOTE,)
    assert index.file_notes_of("1900/g.json", ai=False) == (FILE_NOTE,)
    for standard in ("5.5.1", "7"):
        plain = _project(files, standard=standard)
        assert [n.text for n in plain.gedcom.notes] == [FILE_NOTE]
        text = write(plain).decode("utf-8")
        assert "ИИ" not in text and "Отчество смазано" not in text and "прочитано целиком" not in text
    p = _project(files, ai_notes=True)
    assert [n.text for n in p.gedcom.notes] == [FILE_NOTE, "ИИ: Шапка: прочитано целиком."]
    (christening,) = [s for s in p.gedcom.sources if s.key == CHRISTENING]
    assert [n.text for n in christening.notes] == [RECORD_NOTE, "ИИ: Отчество смазано,\nчитается по № 2."]


def test_index_refuses_two_villages() -> None:
    first, second = _files()
    other = (second[0], {**second[1], "village": "Заманиловка"})
    with pytest.raises(ValueError):
        _ = Index.of([first, other]).village
    with pytest.raises(ValueError):
        project([first, other], village=VILLAGE, options=GedcomOptions())


def test_project_refuses_another_village() -> None:
    with pytest.raises(ValueError):
        project(_files(), village="Заманиловка", options=GedcomOptions())


def test_record_id_of() -> None:
    assert record_id_of(f"{CHRISTENING}/godparent1") == CHRISTENING
    assert PurePosixPath(record_id_of("r1:A/card/wwi/x/person")).name == "x"


def test_nothing_to_take() -> None:
    p = project([], village=VILLAGE, options=GedcomOptions(standard="5.5.1"))
    assert (p.gedcom.individuals, p.records, p.left_out, p.clergy) == ((), 0, 0, 0)
    assert check(write(p), "5.5.1").valid


# ---------------------------------------------------------------- options and words


def test_options_parse() -> None:
    assert GedcomOptions.parse({}) == GedcomOptions()
    assert GedcomOptions.parse({"standard": "5.5.1", "drafts": "true", "names": "written",
                                "patronymic": "tag"}) == GedcomOptions("5.5.1", True, "written", "tag")
    assert GedcomOptions.parse({"drafts": "false"}).drafts is False
    assert GedcomOptions.parse({"ai_notes": "true"}).ai_notes is True
    assert GedcomOptions().ai_notes is GedcomOptions.parse({"ai_notes": "0"}).ai_notes is False


def test_options_parse_refuses() -> None:
    with pytest.raises(ValueError, match=r"^names$"):
        GedcomOptions.parse({"names": "old"})
    with pytest.raises(ValueError, match=r"^colour$"):
        GedcomOptions.parse({"colour": "red"})
    with pytest.raises(ValueError, match=r"^drafts$"):
        GedcomOptions.parse({"drafts": "maybe"})
    with pytest.raises(ValueError, match=r"^ai_notes$"):
        GedcomOptions.parse({"ai_notes": "maybe"})
    with pytest.raises(ValueError, match=r"^standard$"):
        GedcomOptions.parse({"standard": "5.5"})


def test_vocabulary() -> None:
    for key in ("draft", "name.written", "name.modern", "kin.unnamed", "reconstructed"):
        assert vocabulary.word(key)
    assert vocabulary.word("kin.unnamed") == "родственник"
    with pytest.raises(KeyError):
        vocabulary.word("no.such.word")


# ================================================================ events, families, associations, sources (B5)

BIRTH = "r1:Маниловка/47-9-755/1900/birth/m1"
SINGLE = "r1:Маниловка/47-9-755/1900/birth/m4а"
WEDDING = "r1:Маниловка/47-9-755/1900/marriage/1"
DEATH = "r1:Хлестаковка/47-9-755/1913/death/m1"
DIVORCE = "r1:Заманиловка/1605-59-59/1923/divorce/1"
CONFESSION = "r1:Заманиловка/735-265-53;стр-80/1828/household/94"
LISTED = "r1:Горюхино/1978-5-9700/1917/listed/1"
CARD = "r1:Маниловка/card/wwi/chelovek_plen1"
ROLL = "r1:Маниловка/47-3-12/1850/household/3"
RICH_WEDDING = "r1:Маниловка/47-3-12/1850/marriage/5"
RICH_DEATH = "r1:Маниловка/47-3-12/1850/death/m2"
NO_ARCHIVE = "r1:Маниловка/--/1850/listed/1"
NO_REPOSITORY = "r1:Маниловка/12-3-45/1851/listed/1"
KEPT_CARD_URL = "https://example.org/cards/foma-ivanov/"
PERSON_COMMENT = "Фамилия не записана."
RECORD_COMMENT = "Запись приписана сбоку."


def _rich() -> dict[str, Any]:
    """The third invented file: what the codec's fixture does not hold."""
    return {
        "roll": census_records(
            "ЦГА", "47", "3", "12", VILLAGE, 1850,
            *page("15", household(
                "3",
                member(1, person("Ферапонтъ", "Мардаріевъ", "Чичиковъ"), CensusRole.HEAD, age=52, previous_age=36),
                member(2, person("Евпраксія"), CensusRole.WIFE, age=47),
                member(3, person("Мелитина"), CensusRole.WIFE, ref_member=1, departure_year=1838,
                       departure_reason="умерла"),
                member(4, person("Сосипатръ"), CensusRole.SON, ref_member=1, age=14),
                member(5, person("Агапитъ", "Мардаріевъ"), CensusRole.BROTHER, age=44),
                member(6, person("Пафнутій"), CensusRole.GRANDSON, age=3),
                member(7, person("Ипатій", "Ферапонтовъ"), CensusRole.FOSTER_SON, age=9),
                member(8, person("Варсонофій"), CensusRole.SON, ref_member=1, destination="Шпонькин Бор",
                       departure_year=1847, departure_reason="переведенъ"),
                member(9, person("Мардарій"), CensusRole.NEPHEW, previous_age=4),
                member(10, person("Евлампій"), CensusRole.NEPHEW, previous_age=6, destination="Шпонькин Бор",
                       departure_reason="переведенъ"),
                member(11, person("Акакій"), CensusRole.NEPHEW, previous_age=8, origin="Околесица",
                       arrival_reason="купленъ"),
                member(12, person("Голиндуха"), CensusRole.NIECE, age=16, departure_reason="выдана замужъ"),
                member(13, person("Синклитикія"), CensusRole.DAUGHTER, ref_member=1, age=6))),
            record_month=Month.MAY),
        "weddings": marriage_records(
            "ЦГА", "47", "3", "12", VILLAGE, "Церковь", 1850,
            *page("20", marriage(5, 14, Month.JANUARY, groom=person("Павелъ", "Ивановъ", "Чичиковъ"),
                                 bride=person("Анна", "Петрова", birth_last_name_modern_orth="Ыштымова"),
                                 groom_age=25, bride_age=19,
                                 witness1=person("Петръ", "Ивановъ", side=Side.GROOM),
                                 witness2=person("Николай", "Петровъ"), priest=person("Василій", "Ивановъ")))),
        "burials": death_records(
            "ЦГА", "47", "3", "12", VILLAGE, "Церковь", 1850,
            *page("30", death(2, Gender.MALE, 3, 5, Month.MARCH, Month.MARCH,
                              deceased=person("Иванъ", comment=PERSON_COMMENT), age=60,
                              source_age_error="так в подлиннике", relatives=[relative(person("Петръ"), None)],
                              priest=person("Василій", "Ивановъ"), comment=RECORD_COMMENT))),
        "nameless": name_list_records("", "", "", "", VILLAGE, 1850, *page("2", listed_person(1, person("Иванъ"), age=40)),
                                      document_type="Список"),
        "unhoused": name_list_records("", "12", "3", "45", VILLAGE, 1851,
                                      *page("2", listed_person(1, person("Петръ"), age=40)), document_type="Список"),
        "kept_cards": external_source_records(
            VILLAGE, wwi_record(person("Ѳома", "Ивановъ"), source_url=KEPT_CARD_URL,
                                document_type=WwiDocumentType.POW_CARD, date=EventDate(1916, Month.JUNE, 1),
                                archive="ВИА", fund="16", inventory="3", case="77",
                                archive_location="Шкаф 2, ящик 9", bibliography="Список № 5")),
    }


def _rich_files() -> list[tuple[str, dict[str, Any]]]:
    ids = Ids()
    rich = _json(encode_namespace(_rich(), village=VILLAGE, file="1850/h.py", sha256="2" * 64, ids=ids))
    return [("1850/h.json", rich), *_files()]


def _rich_project(**options: Any) -> Projected:
    return project(_rich_files(), village=VILLAGE, options=GedcomOptions(**options))


def _event(i: Individual, tag: str) -> Event:
    (e,) = [e for e in i.events if e.tag == tag]
    return e


def _ages(e: Event) -> tuple[Age, ...]:
    """An event's ages without the words 5.5.1 writes in place of one its grammar cannot state."""
    return tuple(replace(a, note="") for a in e.ages)


def _families_of(p: Projected, key: str) -> list[Family]:
    return [f for f in p.gedcom.families if key in f.partners]


def _in_families(p: Projected, key: str) -> bool:
    return any(key in f.partners or key in {c.key for c in f.children} for f in p.gedcom.families)


def _cite(locator: str = "x") -> FactCitation:
    return FactCitation(village=VILLAGE, source_file="f.py", record_kind="k", record_num="1", entry=0, locator=locator)


# ---------------------------------------------------------------- events and dates


def test_event_tags() -> None:
    p = _project()
    people = _by_key(p)
    child = people[f"{BIRTH}/child"]
    assert [e.tag for e in child.events if e.tag in ("BIRT", "CHR")] == ["BIRT", "CHR"]
    assert _event(child, "BIRT").date == Date("julian", 1900, 1, 3)
    deceased = people[f"{DEATH}/deceased"]
    assert {"DEAT", "BURI"} <= {e.tag for e in deceased.events}
    assert _event(deceased, "BURI").date == Date("julian", 1913, 3, 4)
    head = people[f"{CONFESSION}/member1"]
    census = _event(head, "CENS")
    assert census.type == vocabulary.word("event.household", number="94")
    assert census.date == Date("julian", 1828, 3)
    listed = people[f"{LISTED}/person"]
    even = _event(listed, "EVEN")
    assert even.type == "Список избирателей" and even.date == Date("julian", 1917)
    card = people[f"{CARD}/person"]
    assert _event(card, "EVEN").date == Date("julian", 1915, 5, 3)
    # a card's EVEN is the kind of card, not its catalog's (the site's) name
    assert _event(card, "EVEN").type == vocabulary.word("source.book.card.wwi") == "Карточка участника Первой мировой войны"
    criminal = Index.of(_files()).record_of("r1:Маниловка/card/criminal/rsl01001234567-page-12")
    assert kind_of(*criminal[:2], criminal[3]) == "Сведения о судимости"
    father = people[f"{BIRTH}/father"]
    resi = _event(father, "RESI")
    assert resi.place == Place("деревня Маниловка, Пустопорожский уезд, Глуповская губерния, Россия")
    assert resi.date == Date("julian", 1900)
    cast = _event(father, "CAST")
    assert (cast.value, cast.type) == ("крестьянин", vocabulary.word("event.status"))
    # every persona the record places has a RESI there
    believed, _ = _facts(_files())
    placed = {a.subject.id for a in believed if type(a).__name__ == "ResidedIn"}
    for i in p.gedcom.individuals:
        if i.key in placed:
            assert _event(i, "RESI").place is not None
        for e in i.events:
            assert e.tag != "EVEN" or e.type  # GEDCOM 7: an EVEN has a TYPE


def test_moved_and_died_in_the_roll() -> None:
    people = _by_key(_rich_project())
    gone = people[f"{ROLL}/member8"]
    moved = next(e for e in gone.events if e.tag == "EVEN")
    assert moved.type == vocabulary.word("event.moved")
    assert moved.date == Date("julian", 1847)
    assert moved.place == Place("деревня Шпонькин Бор, Ротозейский уезд, Глуповская губерния, Россия")
    assert moved.notes == (Note("переведенъ"),)
    widow = people[f"{ROLL}/member3"]
    assert _event(widow, "DEAT").date == Date("julian", 1838, about=True)
    assert [e.tag for e in gone.events].count("EVEN") == 1  # the roll's «alive at the count» is its CENS


def test_fact_dates() -> None:
    assert fact_date(FactDate(1850, circa=True)) == Date("julian", 1850, about=True)
    between = fact_date(FactDate(1848, bound=Bound.BETWEEN, end_year=1849))
    assert between is not None and between.range == "between"
    assert (between.year, between.end_year, between.end_calendar) == (1848, 1849, "julian")
    circa_range = fact_date(FactDate(1848, circa=True, bound=Bound.BETWEEN, end_year=1849))
    assert circa_range == between  # a range keeps its range; the model cannot say both
    assert fact_date(FactDate(1925, 3, 1)) == Date("gregorian", 1925, 3, 1)
    assert fact_date(FactDate(1850, bound=Bound.BEFORE)) == Date("julian", 1850, range="before")
    assert fact_date(FactDate(1850, 5, bound=Bound.AFTER)) == Date("julian", 1850, 5, range="after")
    assert fact_date(FactDate(1850, bound=Bound.BETWEEN)) == Date("julian", 1850, range="after")  # an open end
    assert fact_date(FactDate()) is None
    assert fact_date(FactDate(month=3)) is None


def test_calendar_reform() -> None:
    assert fact_date(FactDate(1918, 1, 31)) == Date("julian", 1918, 1, 31)
    assert fact_date(FactDate(1918, 2, 1)) == Date("gregorian", 1918, 2, 1)
    assert fact_date(FactDate(1917)) == Date("julian", 1917)
    assert fact_date(FactDate(1918)) == Date("gregorian", 1918)
    assert fact_date(FactDate(1918, 1)) == Date("julian", 1918, 1)
    across = fact_date(FactDate(1917, bound=Bound.BETWEEN, end_year=1919))
    assert across is not None and (across.calendar, across.end_calendar) == ("julian", "gregorian")
    assert across.render("7") == "BET JULIAN 1917 AND 1919"


def test_places() -> None:
    known = Places({"Тьмутаракань": render_body({"city": "село Тьмутаракань", "country": "Россия"})},
                   coordinates={"Тьмутаракань": Coordinates(45.2, 36.7)})
    assert place_of("Тьмутаракань", known) == Place("село Тьмутаракань, Россия", 45.2, 36.7)
    assert place_of("Нигдевка", known) == Place("Нигдевка")


# ---------------------------------------------------------------- ages


def test_age_rendering() -> None:
    assert age_text(5) == age_text(5.0) == "5y"
    assert age_text(15.5) == age_text("15.5") == "15y 6m"
    assert age_text(0.5) == "6m"
    for stated, written in (
            ("полгода", "6m"), ("полтора года", "1y 6m"), ("17 л 2 мес", "17y 2m"), ("19 лет 0 мес", "19y"),
            ("3 мес", "3m"), ("13 мес", "13m"), ("4 нед", "4w"), ("1 год 2 недели 3 дня", "1y 2w 3d"), ("5 дн", "5d"),
            ("17½", "17y 6m"), ("20¾", "20y 9m"), ("19½ лет", "19y 6m"), ("5½ мес", "5m 15d"), ("0,5", "6m"),
            ("0.5 лет", "6m"), ("0.083 лет", "1m"), ("6 мес лет", "6m"), ("полгода лет", "6m"), ("1 год лет", "1y"), ("2½ года лет", "2y 6m"),  # the import's «лет»
            (15.99, "16y"), (0.02, "7d"), (0, "0y"), ("2 года", "2y")):
        assert age_duration(stated) == age_text(stated) == written, stated
    for word in ("с годом", "по году", "12/30 лет", "½ дня", "?"):  # no duration: the writers' phrase or note
        assert age_duration(word) is None and age_text(word) == word
    assert age_duration(float("nan")) is age_duration(True) is age_duration("") is None
    people = _by_key(_project())
    ages = {n: _ages(_event(people[f"r1:Хлестаковка/47-9-755/1913/death/{n}/deceased"], "DEAT"))
            for n in ("m1", "f2", "m3", "m4")}
    assert ages == {"m1": (Age("5y"),), "f2": (Age("6m"),), "m3": (Age("15y 6m"),), "m4": (Age("5y"),)}


def test_age_in_a_note() -> None:
    for stated, written in (
            (36, "36 лет"), ("36", "36 лет"), (1, "1 год"), (0.5, "6 месяцев"), ("0.083 лет", "1 месяц"),
            ("6 мес лет", "6 месяцев"), ("3 нед", "3 недели"), ("полгода лет", "полгода"), ("17½", "17½"),
            ("с годом", "с годом"), ("12/30 лет", "12/30 лет"), (0.02, "7 дней"), ("0,02", "7 дней"), (0, "0 лет"),
            (0.375, "5 месяцев"), ("1.375", "1 год 5 месяцев"), (45.0, "45 лет"), ("1 год лет", "1 год")):  # as in AGE
        assert age_word(stated) == written, stated


def test_age_attaches_to_record_event() -> None:
    p = _rich_project()
    people = _by_key(p)
    deceased = people[f"{DEATH}/deceased"]
    assert _ages(_event(deceased, "DEAT")) == (Age("5y"),)
    assert _event(deceased, "BURI").ages == ()
    head = people[f"{ROLL}/member1"]
    census = _event(head, "CENS")
    assert _ages(census) == (Age("52y"),)
    assert Note(vocabulary.word("age.previous", year=1834, age="36 лет")) in census.notes
    assert vocabulary.word("age.previous", year=1834, age="25") == "возраст в 1834 году, по прежней записи: 25"
    nephew = _event(people[f"{ROLL}/member9"], "CENS")  # the previous revision's age alone is no AGE of this roll
    assert nephew.ages == ()
    assert nephew.notes == (Note(vocabulary.word("age.previous", year=1834, age="4 года")),)
    (family,) = [f for f in p.gedcom.families if f.partners == (f"{RICH_WEDDING}/groom", f"{RICH_WEDDING}/bride")]
    (marr,) = family.events
    assert marr.tag == "MARR" and marr.date == Date("julian", 1850, 1, 14)
    assert _ages(marr) == (Age("25y", holder="HUSB"), Age("19y", holder="WIFE"))
    christened = people[f"{BIRTH[:-2]}m4/child"]
    assert _ages(_event(christened, "CHR")) == (Age("11y"),)
    # no event of its own in the record: a note on the individual's citation
    aged = _json(encode_namespace(fixture.aged(), village=VILLAGE, file="1900/a.py", sha256="3" * 64, ids=Ids()))
    father = _by_key(_project([("1900/a.json", aged)]))["r1:Маниловка/47-9-755/1900/birth/m1/father"]
    assert not [e for e in father.events if e.ages]
    (c,) = father.citations
    assert Note(vocabulary.word("age.record", age="31 год")) in c.notes
    for i in p.gedcom.individuals:
        for e in i.events:
            assert len(e.ages) <= 1


def test_cause_of_death() -> None:
    """The death record's cause is its DEAT's CAUS, in both standards; a record that states none writes none."""
    people = _by_key(_project())
    causes = {n: _event(people[f"r1:Хлестаковка/47-9-755/1913/death/{n}/deceased"], "DEAT").cause
              for n in ("m1", "f2", "m3", "m4")}
    assert causes == {"m1": "", "f2": "натуральная", "m3": "натуральная", "m4": "горячка"}
    assert all(e.cause == "" for i in people.values() for e in i.events if e.tag != "DEAT")
    for standard in ("5.5.1", "7"):
        text = write(_project(standard=standard)).decode("utf-8")
        assert text.count("\n2 CAUS горячка\n") == 1  # the book's two names are one book, read once
        assert check(text.encode(), standard).valid


def test_previous_age_on_a_confession_list() -> None:
    """A confession list's previous figure is the previous list's, not a revision's: the note names no revision."""
    ns = {"ir": census_records(
        "ЦГА", "1", "2", "3", VILLAGE, 1850,
        *page("4", household("5", member(1, person("Иванъ", "Петровъ"), CensusRole.HEAD, age=40, previous_age=39))),
        **CONFESSION_LIST, record_month=Month.MARCH)}
    doc = _json(encode_namespace(ns, village=VILLAGE, file="1850/ir.py", sha256="4" * 64, ids=Ids()))
    (head,) = _project([("1850/ir.json", doc)]).gedcom.individuals
    census = _event(head, "CENS")
    (note,) = census.notes
    assert "ревиз" not in note.text and note.text.endswith(": 39 лет")
    assert _ages(census) == (Age("40y"),)


def test_undated_move_takes_no_age() -> None:
    """Only the EVEN of a list or a card is an age's event: a move or an arrival the roll does not date takes no
    age that is not its own — the previous revision's is a note on the CENS, as is an undated age of one gone."""
    people = _by_key(_rich_project())
    for n, word, age in ((10, "event.moved", "6 лет"), (11, "event.arrived", "8 лет")):
        member = people[f"{ROLL}/member{n}"]
        (move,) = [e for e in member.events if e.tag == "EVEN"]
        assert move.type == vocabulary.word(word) and move.date is None
        assert move.ages == ()
        assert _event(member, "CENS").notes == (Note(vocabulary.word("age.previous", year=1834, age=age)),)
    married_off = people[f"{ROLL}/member12"]
    (move,) = [e for e in married_off.events if e.tag == "EVEN"]
    assert move.date is None and move.ages == ()
    census = _event(married_off, "CENS")
    assert census.ages == ()
    assert census.notes == (Note(vocabulary.word("age.record", age="16 лет")),)


def test_retracted_not_exported() -> None:
    deceased = _by_key(_rich_project())[f"{RICH_DEATH}/deceased"]
    assert _event(deceased, "DEAT").ages == ()
    texts = [n.text for c in deceased.citations for n in c.notes] + [n.text for e in deceased.events for n in e.notes]
    assert not [t for t in texts if "60" in t]


# ---------------------------------------------------------------- families


def test_birth_family() -> None:
    p = _project()
    (family,) = [f for f in p.gedcom.families if f.children == (Child(f"{BIRTH}/child"),)]
    assert family.partners == (f"{BIRTH}/father", f"{BIRTH}/mother")
    (c,) = family.citations
    assert c.quality == 2  # the parents' marriage is inferred from the child
    # the godparent's father, named beside him, is the godparent's one-partner family
    (kin,) = [f for f in p.gedcom.families if f.partners == (f"{BIRTH}/relative1",)]
    assert kin.children == (Child(f"{BIRTH}/godparent1"),)


def test_single_parent_family() -> None:
    p = _project()
    (family,) = [f for f in p.gedcom.families if f.children == (Child(f"{SINGLE}/child"),)]
    assert family.partners == (f"{SINGLE}/father",)


def test_wedding_family() -> None:
    p = _project()
    (family,) = _families_of(p, f"{WEDDING}/groom")
    assert family.partners == (f"{WEDDING}/groom", f"{WEDDING}/bride")
    (marr,) = family.events
    assert marr.tag == "MARR" and marr.date == Date("julian", 1900, 1, 9)
    assert [(a.role, a.target, a.holders) for a in marr.associations] == [
        ("WITN", f"{WEDDING}/witness1", (f"{WEDDING}/groom",)),
        ("WITN", f"{WEDDING}/witness2", (f"{WEDDING}/bride",))]
    assert _ages(marr) == (Age("17y 2m", holder="HUSB"), Age("18y", holder="WIFE"))
    assert family.citations[0].quality == 3
    text = write(_project(standard="5.5.1")).decode("utf-8")
    assert "\n1 MARR\n2 DATE @#DJULIAN@ 9 JAN 1900\n2 HUSB\n3 AGE 17y 2m\n2 WIFE\n3 AGE 18y\n" in text


def test_partner_age_in_words() -> None:
    """A word that states no duration: a `PHRASE` under its partner in 7, in 5.5.1 a note that says whose it is."""
    ns = {"weddings": marriage_records(
        "ЦГА", "1", "2", "3", VILLAGE, "Церковь", 1850,
        *page("4", marriage(1, 14, Month.JANUARY, groom=person("Павелъ", "Ивановъ"), bride=person("Анна", "Петрова"),
                            groom_age="въ лѣтахъ", bride_age="18 лет 3 нед")))}
    files = [("1850/w.json", _json(encode_namespace(ns, village=VILLAGE, file="1850/w.py", sha256="5" * 64, ids=Ids())))]
    old = write(_project(files, standard="5.5.1")).decode("utf-8")
    assert "\n2 WIFE\n3 AGE 18y 21d\n" in old and "\n2 NOTE возраст жениха: въ лѣтахъ\n" in old
    assert "\n2 HUSB\n3 AGE\n4 PHRASE въ лѣтахъ\n2 WIFE\n3 AGE 18y 3w\n" in write(_project(files)).decode("utf-8")


def test_age_beyond_the_551_grammar() -> None:
    """5.5.1 holds two digits of months and three of days: a longer figure is a note in words, saying whose it is."""
    ns = {"weddings": marriage_records(
        "ЦГА", "1", "2", "3", VILLAGE, "Церковь", 1850,
        *page("4", marriage(1, 14, Month.JANUARY, groom=person("Павелъ", "Ивановъ"), bride=person("Анна", "Петрова"),
                            groom_age="240 мес", bride_age=18)))}
    files = [("1850/w.json", _json(encode_namespace(ns, village=VILLAGE, file="1850/w.py", sha256="6" * 64, ids=Ids())))]
    assert "\n2 NOTE возраст жениха: 240 месяцев\n" in write(_project(files, standard="5.5.1")).decode("utf-8")
    assert "\n2 HUSB\n3 AGE 240m\n" in write(_project(files)).decode("utf-8")
    for age, note in (("1000 дн", "1000 дней"), ("с годом", "с годом")):  # a person's own event
        ns = {"deaths": death_records("ЦГА", "1", "2", "3", VILLAGE, "Церковь", 1850, *page("4", death(
            1, Gender.MALE, 3, 5, Month.MARCH, Month.MARCH, deceased=person("Иванъ"), age=age)))}
        doc = _json(encode_namespace(ns, village=VILLAGE, file="1850/d.py", sha256="7" * 64, ids=Ids()))
        text = write(_project([("1850/d.json", doc)], standard="5.5.1")).decode("utf-8")
        assert f"\n2 NOTE возраст по записи: {note}\n" in text, text


def test_divorce_family() -> None:
    (family,) = _families_of(_project(), f"{DIVORCE}/husband")
    assert family.partners == (f"{DIVORCE}/husband", f"{DIVORCE}/wife")
    (div,) = family.events
    assert div.tag == "DIV" and div.date == Date("gregorian", 1923, 7, 3)
    assert _ages(div) == (Age("24y", holder="HUSB"), Age("29y", holder="WIFE"))


def test_household_pairs_only() -> None:
    p = _rich_project()
    assert not _in_families(p, f"{ROLL}/member5")  # the head's brother
    assert not _in_families(p, f"{ROLL}/member6")  # his grandson
    assert all(len(f.partners) <= 2 for f in p.gedcom.families)


def test_son_of_head_not_child_of_wife() -> None:
    p = _project()
    head, wife, son = (f"{CONFESSION}/member{n}" for n in (1, 2, 3))
    (pair,) = [f for f in p.gedcom.families if set(f.partners) == {head, wife}]
    assert pair.children == ()
    (alone,) = [f for f in p.gedcom.families if f.partners == (head,)]
    assert alone.children == (Child(son),)


def test_widower_two_wives() -> None:
    p = _rich_project()
    head = f"{ROLL}/member1"
    pairs = [f for f in _families_of(p, head) if len(f.partners) == 2]
    assert [set(f.partners) for f in pairs] == [{head, f"{ROLL}/member2"}, {head, f"{ROLL}/member3"}]
    assert all(f.children == () for f in pairs)


def test_foster_child() -> None:
    p = _rich_project()
    (alone,) = [f for f in p.gedcom.families if f.partners == (f"{ROLL}/member1",)]
    assert alone.children == (Child(f"{ROLL}/member4"), Child(f"{ROLL}/member7", pedigree="FOSTER"),
                              Child(f"{ROLL}/member8"), Child(f"{ROLL}/member13"))


def test_unknown_sex_partner_takes_free_slot() -> None:
    a, b = Persona("r1:X/1/1900/marriage/1/groom"), Persona("r1:X/1/1900/marriage/1/bride")
    found = [NameClaim(subject=a, cite=_cite(), basis=Stated(), given="Иван", patronymic=None, surname=None,
                       gender=None),
             SpouseOf(subject=a, cite=_cite(), other=b, basis=Stated()),
             SpouseOf(subject=b, cite=_cite(), other=a, basis=Stated())]
    (family,) = families_of(found, {a: a.id, b: b.id})
    assert family.partners == (a.id, b.id)
    people = (Individual(a.id, (Name("Иван", ""),), "U"), Individual(b.id, (Name("Анна", ""),), "F"))
    gedcom = Gedcom("", people, (family,), (), (), (), {})
    for data, standard in ((write_7(gedcom, patronymic_tag=False), "7"),
                           (write_551(gedcom, patronymic_tag=False), "5.5.1")):
        assert check(data, cast("Standard", standard)).valid
        assert "\n1 HUSB @I1@\n1 WIFE @I2@\n" in data.decode("utf-8")


def test_families_by_stated_parents() -> None:
    """A child of more than two stated parents is a child of each one's family: no two are made a couple."""
    a, b, c, child = (Persona(f"r1:X/1/1850/household/1/member{n}") for n in (1, 2, 3, 4))
    found = [ParentOf(subject=p, cite=_cite(), other=child, basis=Stated()) for p in (a, b, c)]
    families = families_of(found, {x: x.id for x in (a, b, c, child)})
    assert [f.partners for f in families] == [(a.id,), (b.id,), (c.id,)]
    assert all(f.children == (Child(child.id),) for f in families)
    # one left out of the file (a cleric) leaves no family behind
    assert families_of(found[:1], {child: child.id}) == ()


# ---------------------------------------------------------------- associations


def test_household_kin_is_association_not_family() -> None:
    p = _rich_project()
    people = _by_key(p)
    head = people[f"{ROLL}/member1"]
    assert Association("OTHER", f"{ROLL}/member6", role_phrase="внук") in head.associations
    assert Association("OTHER", f"{ROLL}/member5", role_phrase="брат") in head.associations
    assert not people[f"{ROLL}/member6"].associations  # the term is the member's role to the head
    deceased = people[f"{RICH_DEATH}/deceased"]
    assert deceased.associations == (
        Association("OTHER", f"{RICH_DEATH}/relative1", role_phrase=vocabulary.word("kin.unnamed")),)


def test_godparent_association() -> None:
    child = _by_key(_project())[f"{BIRTH}/child"]
    (godparent,) = _event(child, "CHR").associations
    assert (godparent.role, godparent.target) == ("GODP", f"{BIRTH}/godparent1")
    assert godparent.role_phrase == vocabulary.word("role.godparent")


def test_personas_named_as_the_records_json_names_them() -> None:
    """A village that names its godparents by sex (`[records] r1_tags`): each individual is the persona the records
    JSON names, its names, sex and events those of the same persona named by its slot — none lost to an id the
    file does not hold."""
    def persons(files: list[tuple[str, dict[str, Any]]]) -> list[str]:
        return [p["id"] for _, doc in files for r in record_nodes(doc) for p in r["persons"]]

    by_slot, by_sex = _files(), _files(roles_by_sex=True)
    renamed = dict(zip(persons(by_slot), persons(by_sex), strict=True))
    assert f"{CHRISTENING}/godfather" in renamed.values()
    slot, sex = _by_key(_project(by_slot)), _by_key(_project(by_sex))
    assert set(sex) == {renamed[key] for key in slot}
    for key, individual in slot.items():
        named = sex[renamed[key]]
        assert named.ids[0].value == renamed[key]
        assert (named.names, named.sex) == (individual.names, individual.sex)
        assert [e.tag for e in named.events] == [e.tag for e in individual.events]
    child = sex[f"{CHRISTENING}/child"]
    (godparent, _priest) = _event(child, "CHR").associations
    assert godparent.target == f"{CHRISTENING}/godfather"
    text = write(_project(by_sex, standard="5.5.1")).decode("utf-8")
    unnamed = write(_project(by_slot, standard="5.5.1")).decode("utf-8").count("\n1 NAME //\n")  # the nameless mother
    assert text.count("\n1 NAME //\n") == unnamed and f"\n1 REFN {CHRISTENING}/godfather\n" in text


def test_officiator_phrase() -> None:
    child = _by_key(_project())[f"{CHRISTENING}/child"]
    (godparent, priest) = _event(child, "CHR").associations
    assert godparent.role == "GODP"
    assert priest == Association("OFFICIATOR", None, phrase="Василій Ивановъ, священник")
    old = _by_key(_project(standard="5.5.1"))[f"{CHRISTENING}/child"]
    assert _event(old, "CHR").associations[1].phrase == "Совершал: Василій Ивановъ, священник"
    text = write(_project(standard="5.5.1")).decode("utf-8")
    assert "\n2 NOTE Совершал: Василій Ивановъ, священник\n" in text
    p = _rich_project()
    (family,) = _families_of(p, f"{RICH_WEDDING}/groom")
    assert Association("OFFICIATOR", None, phrase="Василій Ивановъ, священник") in family.events[0].associations
    deceased = _by_key(p)[f"{RICH_DEATH}/deceased"]
    assert _event(deceased, "BURI").associations == (
        Association("OFFICIATOR", None, phrase="Василій Ивановъ, священник"),)


def test_officiator_without_a_christening() -> None:
    """A birth whose christening the author withdrew (the book's dates contradict each other): the cleric is the
    child's own association (5.5.1: a note on the INDI), never the BIRT's — no priest performed the birth."""
    book = {"births": birth_records(
        "ЦГА", "47", "9", "755", VILLAGE, "Церковь", 1901,
        *page("3", birth(1, Gender.MALE, 13, 4, b_month=Month.JANUARY, child=person("Лука"),
                         father=person("Петръ"), priest=person("Василій", "Ивановъ"),
                         source_date_error="крещение записано раньше рождения — так в подлиннике")))}
    files = [("1901/b.json", _json(encode_namespace(book, village=VILLAGE, file="1901/b.py", sha256="5" * 64,
                                                    ids=Ids())))]
    phrase = "Василій Ивановъ, священник"
    for standard in ("5.5.1", "7"):
        p = _project(files, standard=standard)
        child = next(i for i in p.gedcom.individuals if i.key.endswith("/child"))
        assert [e.tag for e in child.events if e.tag in ("BIRT", "CHR")] == ["BIRT"]
        assert all(not e.associations for e in child.events)
        (cleric,) = child.associations
        assert cleric.role == "OFFICIATOR" and cleric.target is None
        text = write(p).decode("utf-8")
        assert check(text.encode(), standard).valid
        birt = text[text.index("\n1 BIRT\n"):]
        birt = birt[:birt.index("\n1 ", 1)]
        assert "Ивановъ" not in birt
        if standard == "5.5.1":
            assert f"\n1 NOTE Совершал: {phrase}\n" in text
        else:
            assert f"\n1 ASSO @VOID@\n2 PHRASE {phrase}\n2 ROLE OFFICIATOR\n" in text


def test_witness_placement() -> None:
    p = _rich_project()
    groom, bride = f"{RICH_WEDDING}/groom", f"{RICH_WEDDING}/bride"
    (family,) = _families_of(p, groom)
    witnesses = [a for a in family.events[0].associations if a.role == "WITN"]
    assert [(a.target, a.holders) for a in witnesses] == [
        (f"{RICH_WEDDING}/witness1", (groom,)), (f"{RICH_WEDDING}/witness2", ())]
    assert all(a.role_phrase == vocabulary.word("role.witness") for a in witnesses)
    for standard in ("7", "5.5.1"):
        data = write(_rich_project(standard=standard))
        assert check(data, standard).valid
    pointers = Pointers.of(p.gedcom)
    ptr = {k: pointers.individual(k) for k in (groom, bride, f"{RICH_WEDDING}/witness1", f"{RICH_WEDDING}/witness2")}
    old = write(_rich_project(standard="5.5.1")).decode("utf-8")
    seven = write(p).decode("utf-8")

    def block(text: str, key: str) -> str:
        start = text.index(f"0 {ptr[key]} INDI\n")
        return text[start:text.index("\n0 ", start)]

    rela = vocabulary.word("role.witness")
    assert f"1 ASSO {ptr[f'{RICH_WEDDING}/witness1']}\n2 RELA {rela}" in block(old, groom)
    assert f"1 ASSO {ptr[f'{RICH_WEDDING}/witness2']}\n2 RELA {rela}" in block(old, groom)
    assert f"1 ASSO {ptr[f'{RICH_WEDDING}/witness1']}" not in block(old, bride)
    assert f"1 ASSO {ptr[f'{RICH_WEDDING}/witness2']}\n2 RELA {rela}" in block(old, bride)
    assert seven.count("\n3 ROLE WITN\n") == 4  # two weddings, two sureties each, under MARR once each
    assert "\n1 ASSO " not in block(seven, groom)


# ---------------------------------------------------------------- citations


def test_quality_by_basis() -> None:
    assert quality_of(Stated()) == 3
    assert quality_of(Stated(basis_unknown=True)) == 3
    assert quality_of(Derived("x", Surety.INFERRED)) == 2
    assert quality_of(Derived("x", Surety.ASSUMED)) == 1
    p = _project()
    child = _by_key(p)[f"{BIRTH}/child"]
    assert child.citations[0].quality == 3
    assert _event(child, "BIRT").citations[0].quality == 3
    assert child.citations[0].page == "л. 1, № 1"


def test_reconstructed_member() -> None:
    hidden = _by_key(_project())[f"{CONFESSION}/member-1"]
    citations = [*hidden.citations, *(c for e in hidden.events for c in e.citations)]
    assert citations and len(citations) == 1 + len(hidden.events)
    for c in citations:
        assert c.quality == 1
        assert Note(vocabulary.word("reconstructed")) in c.notes


def test_draft_reconstructed_member_keeps_both_notes() -> None:
    draft, rebuilt = Note(vocabulary.word("draft")), Note(vocabulary.word("reconstructed"))
    c = citation_of(Stated(), source="s", page="", draft=True, reconstructed=True, notes=["x"])
    assert c.quality == 0 and c.notes == (draft, rebuilt, Note("x"))
    assert citation_of(Stated(), source="s", page="", draft=False, reconstructed=True).notes == (rebuilt,)
    assert citation_of(Stated(), source="s", page="", draft=True).notes == (draft,)


def test_person_comment_on_citation() -> None:
    deceased = _by_key(_rich_project())[f"{RICH_DEATH}/deceased"]
    (c,) = deceased.citations
    assert Note(PERSON_COMMENT) in c.notes


# ---------------------------------------------------------------- sources


def test_source_per_record() -> None:
    p = _rich_project()
    sources = {s.key: s for s in p.gedcom.sources}
    assert len(p.gedcom.sources) == p.records
    birth = sources[BIRTH]
    assert birth.ids[0].value == BIRTH
    assert birth.call_number == "Ф. 47, оп. 9, д. 755"
    (repository,) = [r for r in p.gedcom.repositories if r.key == birth.repository]
    assert repository.name == "ЦГА"
    assert birth.title == "Рождение № 1, 1900. Метрическая книга, Церковь"
    lines = birth.text.split("\n")
    assert "отец: Петръ Ивановъ Сидоровъ, крестьянин, Маниловка" in lines
    assert lines[0].startswith(vocabulary.word("role.child") + ": Иванъ")
    assert len(lines) == len(record_nodes(_files()[0][1])[0]["persons"])
    assert Note("строка с \r и «\"»") in birth.notes  # the record's comment=
    assert sources[CONFESSION].title == "Двор № 94, 1828. Исповедная роспись"
    assert sources[CONFESSION].call_number == "Ф. 735, оп. 265, д. 53, стр-80"
    assert sources[WEDDING].title == "Брак № 1, 1900. Метрическая книга, Церковь"
    assert sources[RICH_DEATH].notes == (Note(RECORD_COMMENT),)
    christening = sources[CHRISTENING]
    assert christening.notes == (Note(RECORD_NOTE),)
    assert christening.title.startswith("Крещение № 1, 1900.")
    christened = christening.text.split("\n")
    assert "священник: Василій Ивановъ, Маниловка" in christened  # the title is the role: said once
    # the text is what the record wrote: the mother's inherited surname is not her name there
    assert f"{vocabulary.word('role.mother')}: {vocabulary.word('text.nameless')}" in christened
    assert sources[CONFESSION].text.split("\n")[-1] == f"отец: Петръ, Заманиловка ({vocabulary.word('reconstructed')})"
    (shared,) = p.gedcom.notes
    assert shared.text == FILE_NOTE
    of_file = Index.of(_rich_files())
    for s in p.gedcom.sources:
        assert (shared.key in s.shared) == (of_file.file_of(s.key) == "1900/g.json")
    # the repositories are named once each, in the order first cited
    names = [r.name for r in p.gedcom.repositories]
    assert len(names) == len(set(names)) and names[0] == "ЦГА"


def test_source_without_archive() -> None:
    p = _rich_project()
    sources = {s.key: s for s in p.gedcom.sources}
    bare = sources[NO_ARCHIVE]
    assert (bare.repository, bare.call_number) == (None, "")
    assert bare.title == "Запись № 1, 1850. Список"
    unhoused = sources[NO_REPOSITORY]
    assert (unhoused.repository, unhoused.call_number) == (None, "")
    assert unhoused.title == "Запись № 1, 1851. Список. Ф. 12, оп. 3, д. 45"
    card = sources[CARD]
    assert (card.repository, card.call_number) == (None, "")
    assert Note("https://gwar.mil.ru/heroes/chelovek_plen1/") in card.notes  # the link to the original, kept
    assert "https://" not in card.title
    for standard in ("5.5.1", "7"):
        data = write(_rich_project(standard=standard, drafts=True))
        assert b"None" not in data
        assert check(data, standard).valid


def test_card_kept_by_an_archive() -> None:
    """A card an archive keeps: the archive its REPO, the shelfmark and the shelf (`archive_location`) its CALN, and
    the link to the original and its bibliography still a note."""
    p = _rich_project()
    (card,) = [s for s in p.gedcom.sources if s.repository == "ВИА"]
    assert card.call_number == "Ф. 16, оп. 3, д. 77, Шкаф 2, ящик 9"
    assert Note(f"Список № 5, {KEPT_CARD_URL}") in card.notes
    assert "Шкаф" not in card.title and "https://" not in card.title
    for standard in ("5.5.1", "7"):
        text = write(_rich_project(standard=standard)).decode("utf-8")
        assert "\n2 CALN Ф. 16, оп. 3, д. 77, Шкаф 2, ящик 9\n" in text
        assert f"\n1 NOTE Список № 5, {KEPT_CARD_URL}\n" in text


def test_rich_files_valid_and_stable() -> None:
    for standard in ("5.5.1", "7"):
        options = GedcomOptions(standard=standard, drafts=True)
        a = write(project(_rich_files(), village=VILLAGE, options=options))
        b = write(project(list(reversed(_rich_files())), village=VILLAGE, options=options))
        assert a == b
        assert check(a, standard).valid, check(a, standard).problems


def test_drafts_mark_events_and_families() -> None:
    p = _project(drafts=True)
    held = next(i for i in p.gedcom.individuals if "/birth/f2/" in i.key)
    for c in (c for e in held.events for c in e.citations):
        assert c.quality == 0 and Note(vocabulary.word("draft")) in c.notes
    (family,) = [f for f in p.gedcom.families if any("/birth/f2/" in k for k in f.partners)]
    assert family.citations[0].quality == 0


def test_the_projection_imports_no_dsl_loader(tmp_path):
    """The App's records adapter projects through `verso.ru.gedcom` and may not import the DSL's loader: nor may the
    package (its book order is `verso.core.records.order`'s), on import or on projecting and writing a file; the
    command, which reads a workspace's export, may."""
    import subprocess
    import sys

    given = tmp_path / "files.json"
    given.write_text(json.dumps(_files(), ensure_ascii=False), encoding="utf-8")
    script = ("import json, sys\n"
              "from verso.ru.gedcom import GedcomOptions, project, write\n"
              f"files = [tuple(f) for f in json.loads(open({str(given)!r}, encoding='utf-8').read())]\n"
              f"p = project(files, village={VILLAGE!r}, options=GedcomOptions())\n"
              "assert p.records and write(p)\n"
              "print(sorted(m for m in sys.modules if m.startswith('verso.core.pipeline.load')))")
    done = subprocess.run([sys.executable, "-c", script], capture_output=True, text=True, check=True)
    assert done.stdout.strip() == "[]"
