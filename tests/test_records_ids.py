"""Records v1 ids: a record named as it is cited (`verso.core.records.ids`, rule r1)."""
from __future__ import annotations

from typing import Any

import pytest

from verso.ru.domain import Gender, page, person
from verso.ru.dsl.records.births import birth, birth_records
from verso.ru.dsl.records.census import CensusRole, census_records, household, member
from verso.ru.dsl.records.external_sources import external_source_records, wwi_record
from verso.ru.dsl.records.marriages import marriage, marriage_records
from verso.core.records import FormatError
from verso.core.records.ids import (
    ID_SCHEME, BookKey, Ids, book_key, entry_token, escape, parse, person_label, persona_id, record_label)
from verso.ru.records.cite import url_key


def _births(*records, **kwargs):
    return birth_records("ЦГА", "47", "9", "755", "Маниловка", "Церковь", 1842, *records, **kwargs)


def _ids(records) -> list[str]:
    ids = Ids()
    return [ids.record_id(book_key(records, r), entry_token(r)) for r in records.records]


def test_a_record_is_named_as_it_is_cited():
    rs = _births(birth(1, Gender.MALE, 3, 4, child=person("Иванъ")))
    assert ID_SCHEME == "r1"
    assert _ids(rs) == ["r1:Маниловка/47-9-755/1842/birth/m1"]
    assert persona_id("r1:Маниловка/47-9-755/1842/birth/m1", "godparent", 2) == \
        "r1:Маниловка/47-9-755/1842/birth/m1/godparent2"
    assert persona_id("r1:Маниловка/47-9-755/1842/birth/m1", "child", None) == \
        "r1:Маниловка/47-9-755/1842/birth/m1/child"


def test_a_marriage_has_no_sex_in_its_number():
    rs = marriage_records("ЦГА", "47", "9", "755", "Маниловка", "Церковь", 1842,
                          marriage(12, 3, groom=person("Иванъ"), bride=person("Марья")))
    ids = Ids()
    assert ids.record_id(book_key(rs, rs.records[0]), entry_token(rs.records[0])) == \
        "r1:Маниловка/47-9-755/1842/marriage/12"


def test_an_id_does_not_move_when_a_name_is_corrected():
    before = _ids(_births(birth(1, Gender.MALE, 3, 4, child=person("Иванъ"))))
    assert _ids(_births(birth(1, Gender.MALE, 3, 4, child=person("Петръ")))) == before


def test_an_id_does_not_move_when_a_record_is_inserted_above():
    alone = _ids(_births(birth(1, Gender.MALE, 3, 4, child=person("Иванъ"))))
    below = _ids(_births(birth(1, Gender.FEMALE, 1, 2, child=person("Марья")),
                         birth(1, Gender.MALE, 3, 4, child=person("Иванъ"))))
    assert below[-1] == alone[-1] == "r1:Маниловка/47-9-755/1842/birth/m1"


def test_a_repeated_number_takes_a_tilde_in_order():
    ids, k = Ids(), BookKey("Маниловка", "47-9-755", None, 1842, "birth")
    assert [ids.record_id(k, ("m", "1")), ids.record_id(k, ("m", "1"))] == [f"{k}/m1", f"{k}/m1~2"]
    assert [ids.record_id(k, ("m", "")), ids.record_id(k, ("m", ""))] == [f"{k}/m_1", f"{k}/m_2"]
    assert [ids.document_id(k), ids.document_id(k)] == [str(k), f"{k}~2"]


CARDS = BookKey("Маниловка", "card", None, None, "cards")


def test_a_set_of_cards_is_counted_among_the_sets_of_its_year():
    """A village's sets of cards state no year: each takes its file's, so an export of some of the years (a tree
    that leaves the young ones out) numbers a set as the export of the whole village does."""
    whole, some = Ids(), Ids()
    assert [whole.document_id(CARDS, "1932/a.py"), whole.document_id(CARDS, "1941/b.py"),
            whole.document_id(CARDS, "1941/c.py")] == [
        "r1:Маниловка/card/1932/cards", "r1:Маниловка/card/1941/cards", "r1:Маниловка/card/1941/cards~2"]
    assert [some.document_id(CARDS, "1941/b.py"), some.document_id(CARDS, "1941/c.py")] == [
        "r1:Маниловка/card/1941/cards", "r1:Маниловка/card/1941/cards~2"]


def test_a_book_keeps_its_own_year_and_a_file_out_of_a_year_gives_none():
    k = BookKey("Маниловка", "47-9-755", None, 1842, "birth")
    assert Ids().document_id(k, "1900/fixture.py") == str(k)            # the book's year, not the file's
    assert Ids().document_id(CARDS, "cards.py") == "r1:Маниловка/card/cards"
    assert Ids().document_id(CARDS) == "r1:Маниловка/card/cards"        # a caller that names no file


class _Named:
    """A book a caller knows only by its id (verso-app's `_BookOf`): `document_id` asks it nothing but its text."""

    def __init__(self, text: str) -> None:
        self.text = text

    def __str__(self) -> str:
        return self.text


def test_a_caller_that_names_no_file_counts_by_the_text_alone():
    ids = Ids()
    book: Any = _Named("r1:Маниловка/card/1941/cards")
    assert [ids.document_id(book), ids.document_id(book)] == [
        "r1:Маниловка/card/1941/cards", "r1:Маниловка/card/1941/cards~2"]


@pytest.mark.parametrize("file", ["0042/x.py", "１９４１/x.py", "194/x.py", "1941\\x.py"])
def test_a_directory_is_a_year_only_as_four_digits(file: str):
    assert Ids().document_id(CARDS, file) == "r1:Маниловка/card/cards"


def test_the_id_of_a_set_of_cards_parses_with_its_year():
    p = parse("r1:Маниловка/card/1941/cards")
    assert (p.shelfmark, p.year, p.kind) == ("card", 1941, "cards")


def test_a_numberless_record_inserted_above_shifts_the_ones_below():
    # What r1 does not promise: a record without a number is counted, not cited.
    alone = _ids(_births(birth(None, Gender.MALE, 3, 4, child=person("Иванъ"))))
    below = _ids(_births(birth(None, Gender.MALE, 1, 2, child=person("Петръ")),
                         birth(None, Gender.MALE, 3, 4, child=person("Иванъ"))))
    assert alone == ["r1:Маниловка/47-9-755/1842/birth/m_1"]
    assert below[-1] == "r1:Маниловка/47-9-755/1842/birth/m_2"


def test_a_repeat_moved_inside_its_file_swaps_its_tilde():
    # Nor this: `~k` follows the export's order, and a move inside the file is a new order.
    ivan = birth(1, Gender.MALE, 3, 4, child=person("Иванъ"))
    petr = birth(1, Gender.MALE, 5, 6, child=person("Петръ"))
    assert _ids(_births(ivan, petr)) == ["r1:Маниловка/47-9-755/1842/birth/m1", "r1:Маниловка/47-9-755/1842/birth/m1~2"]
    ivan = birth(1, Gender.MALE, 3, 4, child=person("Иванъ"))
    petr = birth(1, Gender.MALE, 5, 6, child=person("Петръ"))
    assert _ids(_births(petr, ivan))[1] == "r1:Маниловка/47-9-755/1842/birth/m1~2"


def test_a_household_numbered_by_an_int_is_cited_by_it():
    rs = census_records("ГА", "43", "6", "587", "Собакевичево", 1816,
                        household(3, member(1, person("Иванъ"), CensusRole.HEAD)))  # type: ignore[arg-type]
    h = rs.households[0]
    assert Ids().record_id(book_key(rs, h), entry_token(h)) == "r1:Собакевичево/43-6-587/1816/household/3"


def test_a_birth_without_a_sex_is_refused_by_its_number():
    rs = _births(*page("5", birth(7, None, 3, 4)))  # type: ignore[arg-type]
    with pytest.raises(FormatError, match=r"Birth № 7, л\. 5: пол не указан"):
        entry_token(rs.records[0])


def test_parts_of_one_case_are_told_apart():
    def roll(suffix):
        return census_records("ГА", "43", "6", "587", "Собакевичево", 1816,
                              household("3", member(1, person("Иванъ"), CensusRole.HEAD)),
                              archive_suffix=suffix)
    assert str(book_key(roll("43-6-587-part-2"))) == "r1:Собакевичево/43-6-587;part-2/1816/household"
    assert str(book_key(roll("стр-34-35"))) == "r1:Собакевичево/43-6-587;стр-34-35/1816/household"
    assert str(book_key(roll(None))) == "r1:Собакевичево/43-6-587/1816/household"
    rs = roll(None)
    assert Ids().record_id(book_key(rs, rs.households[0]), entry_token(rs.households[0])) == \
        "r1:Собакевичево/43-6-587/1816/household/3"


def test_a_record_keeps_its_own_case_and_takes_the_books_year():
    rs = _births(*page("5", birth(2, Gender.FEMALE, 1, 2, child=person("Марья"), year=1843), case="410"))
    assert _ids(rs) == ["r1:Маниловка/47-9-410/1842/birth/f2"]


def test_a_card_is_named_by_its_catalog_address():
    assert url_key("https://gwar.mil.ru/heroes/chelovek_plen10000001/") == "chelovek_plen10000001"
    assert url_key("https://viewer.rsl.ru/ru/rsl01000000001?page=1") == "rsl01000000001-page-1"
    assert url_key("https://pamyat-naroda.ru/heroes/memorial-chelovek_dopolnitelnoe_donesenie10000002/") == \
        "memorial-chelovek_dopolnitelnoe_donesenie10000002"
    cards = external_source_records(
        "Маниловка", wwi_record(person("Иванъ"), source_url="https://gwar.mil.ru/heroes/chelovek_plen10000001/"))
    card = cards.records[0]
    assert Ids().record_id(book_key(cards, card), entry_token(card)) == \
        "r1:Маниловка/card/wwi/chelovek_plen10000001"


def test_ids_round_trip_through_parse():
    p = parse("r1:Маниловка/12%2F3;part-2/1900/household/1а~2/member-1")
    assert (p.scheme, p.village, p.shelfmark, p.part, p.year, p.kind) == \
        ("r1", "Маниловка", "12/3", "part-2", 1900, "household")
    assert (p.token, p.repeat, p.persona) == ("1а", "2", "member-1")
    card = parse("r1:Маниловка/card/wwi/chelovek_plen10000001")
    assert (card.shelfmark, card.year, card.kind, card.token) == ("card", None, "wwi", "chelovek_plen10000001")
    assert escape("12/3;a~b%") == "12%2F3%3Ba%7Eb%25"


def test_an_id_without_a_year_parses():
    key = BookKey("Маниловка", "47-9-755", None, None, "household")
    assert str(key) == "r1:Маниловка/47-9-755/household"
    p = parse(f"{key}/3~2/member1")
    assert (p.shelfmark, p.part, p.year, p.kind, p.token, p.repeat, p.persona) == \
        ("47-9-755", None, None, "household", "3", "2", "member1")
    assert parse(str(key)).kind == "household"


def test_another_scheme_is_refused():
    with pytest.raises(ValueError, match="понимаю только r1"):
        parse("r2:Маниловка/47-9-755/1842/birth/m1")


def test_labels():
    assert person_label(person("Иванъ", "Петровъ")) == "Иванъ Петровъ"
    m = marriage(12, 3, groom=person("Иванъ"), bride=person("Марья", "Петрова"))
    assert record_label(m) == "Иванъ + Марья Петрова"
    assert record_label(birth(1, Gender.MALE, 3, 4, child=person("Иванъ"))) == "Иванъ"


def test_the_citation_takes_its_kinds_from_the_dsls_kinds():
    """A record's kind in its id is its RecordKind's code (verso.ru.dsl.kinds), spelled once."""
    import ast
    from pathlib import Path

    from verso.ru.dsl.kinds import KINDS
    from verso.ru.records import cite
    codes = {kind.code for kind in KINDS} - {"card"}
    tree = ast.parse(Path(cite.__file__).read_text(encoding="utf-8"))
    assert not {n.value for n in ast.walk(tree) if isinstance(n, ast.Constant)} & codes


# A repeat's tag (В3): a record of a repeated number states its own mark, and the first of the group none.

def _record_ids(*records) -> list[str]:
    from verso.core.records.ids import RecordIds
    rs = _births(*records)
    ids = RecordIds()
    ids.walk({"births": rs})
    return [ids(r) for r in rs.records]


def test_tag_replaces_repeat_count():
    jan = birth(1, Gender.MALE, 3, 4, child=person("Иванъ"))
    feb = birth(1, Gender.MALE, 5, 6, child=person("Петръ"), tag="февр")
    assert _record_ids(jan, feb) == ["r1:Маниловка/47-9-755/1842/birth/m1", "r1:Маниловка/47-9-755/1842/birth/m1~февр"]
    dec = birth(1, Gender.MALE, 7, 8, child=person("Савва"), tag="дек")
    assert _record_ids(dec, jan, feb) == ["r1:Маниловка/47-9-755/1842/birth/m1~дек",
                                          "r1:Маниловка/47-9-755/1842/birth/m1",
                                          "r1:Маниловка/47-9-755/1842/birth/m1~февр"]


def test_first_untagged_stays():
    first = birth(1, Gender.MALE, 3, 4, child=person("Иванъ"))
    assert _record_ids(first) == ["r1:Маниловка/47-9-755/1842/birth/m1"]
    assert _record_ids(first, birth(1, Gender.MALE, 5, 6, child=person("Петръ"), tag="b"))[0] == \
        "r1:Маниловка/47-9-755/1842/birth/m1"


def test_untagged_unchanged():
    """A book without tags counts its repeats as before: `m1`, `m1~2`."""
    assert _record_ids(birth(1, Gender.MALE, 3, 4, child=person("Иванъ")),
                       birth(1, Gender.MALE, 5, 6, child=person("Петръ"))) == [
        "r1:Маниловка/47-9-755/1842/birth/m1", "r1:Маниловка/47-9-755/1842/birth/m1~2"]


def test_numberless_tag():
    assert _record_ids(birth(None, Gender.MALE, 3, 4, child=person("Иванъ"), tag="a"),
                       birth(None, Gender.MALE, 5, 6, child=person("Петръ"))) == [
        "r1:Маниловка/47-9-755/1842/birth/m_a", "r1:Маниловка/47-9-755/1842/birth/m_1"]


@pytest.mark.parametrize("tag", ["2", "a/b", "a;b", "a%b", "a~b", "a b", "", "й"])
def test_tag_rejects_reserved(tag: str):
    with pytest.raises(FormatError, match="метка"):
        birth(1, Gender.MALE, 3, 4, child=person("Иванъ"), tag=tag)


def test_tag_all_digits_rejected():
    with pytest.raises(FormatError):
        marriage(5, 3, groom=person("Иванъ"), bride=person("Марья"), tag="12")


def test_parse_text_repeat():
    assert parse("r1:Село/1-2-3/1915/birth/m1~февр/child").repeat == "февр"
    assert parse("r1:Село/1-2-3/1915/birth/m1~2/child").repeat == "2"
    assert parse("r1:Село/1-2-3/1915/birth/m1/child").repeat is None


def test_a_tag_on_every_kind_of_record():
    from verso.ru.dsl.records.deaths import death, death_records
    from verso.ru.dsl.records.name_lists import listed_person, name_list_records
    deaths = death_records("ЦГА", "47", "9", "755", "Маниловка", "Церковь", 1842,
                           death(4, Gender.MALE, 3, 4, deceased=person("Иванъ")),
                           death(4, Gender.MALE, 5, 6, deceased=person("Петръ"), tag="b"))
    roll = census_records("ГА", "43", "6", "587", "Собакевичево", 1816,
                          household("3", member(1, person("Иванъ"), CensusRole.HEAD)),
                          household("3", member(1, person("Петръ"), CensusRole.HEAD), tag="b"))
    names = name_list_records("ГА", "43", "6", "588", "Собакевичево", 1917,
                              listed_person(1, person("Иванъ")), listed_person(1, person("Петръ"), tag="b"),
                              document_type="Список")
    cards = external_source_records(
        "Маниловка", wwi_record(person("Иванъ"), source_url="https://gwar.mil.ru/heroes/chelovek_plen10000001/"),
        wwi_record(person("Петръ"), source_url="https://gwar.mil.ru/heroes/chelovek_plen10000001/", tag="b"))
    from verso.core.records.ids import records_of
    for rs in (deaths, roll, names, cards):
        ids = Ids()
        got = [ids.of(rs, r) for r in records_of(rs)]
        assert not got[0].endswith("~b") and got[1] == got[0] + "~b", got


def test_a_set_tag_names_the_document():
    ids, k = Ids(), BookKey("Маниловка", "47-9-755", None, 1842, "birth")
    assert [ids.document_id(k, tag="b"), ids.document_id(k), ids.document_id(k)] == [
        f"{k}~b", str(k), f"{k}~2"]
    from verso.core.records.ids import document_tag
    assert document_tag(_births(tag="b")) == "b"
    assert document_tag(_births()) is None


def test_a_tag_is_written_in_the_records_json_and_replays():
    import json

    from jsonschema import Draft202012Validator

    from verso.core.records.decode import decode_file
    from verso.core.records.encode import encode_namespace
    from verso.core.records.graph import first_difference
    from verso.core.records.replay import replay_file
    from verso.core.records.schema import build_schema
    ns = {"births": _births(birth(1, Gender.MALE, 3, 4, child=person("Иванъ")),
                            birth(1, Gender.MALE, 5, 6, child=person("Петръ"), tag="февр"), tag="b")}
    doc = encode_namespace(ns, village="Маниловка", file="1842/f.py", sha256="0" * 64, ids=Ids())
    data = json.loads(json.dumps(doc, ensure_ascii=False))
    assert not list(Draft202012Validator(build_schema()).iter_errors(data))
    document = data["documents"][0]
    assert document["id"] == "r1:Маниловка/47-9-755/1842/birth~b" and document["written"]["tag"] == "b"
    first, second = document["pages"][0]["records"]
    assert "tag" not in first["written"] and second["written"]["tag"] == "февр"
    assert second["id"] == "r1:Маниловка/47-9-755/1842/birth/m1~февр"
    assert first_difference(ns, decode_file(data)) is None
    assert first_difference(ns, replay_file(data)) is None


# A godparent's role by sex (В10): a village that writes `[records] r1_tags = true` names a godparent `godfather`,
# `godmother`, the second of one sex `godfather2`; by the sex `gender=` states, else by the slot's (1 and 3 a man,
# 2 and 4 a woman) — never by the names' dictionary. A village that does not names them by the slot, as before.

def _godparent_ids(*godparents, by_sex: bool = True) -> list[str]:
    from verso.core.records.ids import RecordIds
    slots = {f"god_parent{i}": gp for i, gp in enumerate(godparents, start=1) if gp is not None}
    rs = _births(birth(3, Gender.MALE, 3, 4, child=person("Иванъ"), **slots))
    ids = RecordIds(roles_by_sex=by_sex)
    ids.walk({"births": rs})
    record = rs.records[0]
    return [ids.persona(record, "godparent", int(attr[-1])) for attr in slots]


def test_godparent_roles_by_sex():
    k = "r1:Маниловка/47-9-755/1842/birth/m3"
    assert _godparent_ids(person("Марья", gender=Gender.FEMALE)) == [f"{k}/godmother"]
    assert _godparent_ids(person("Марья")) == [f"{k}/godfather"]          # the slot's sex, not the name's
    assert _godparent_ids(person("Петръ"), person("Марья")) == [f"{k}/godfather", f"{k}/godmother"]
    assert _godparent_ids(person("Анна", gender=Gender.FEMALE), person("Марья")) == [
        f"{k}/godmother", f"{k}/godmother2"]
    assert _godparent_ids(person("Петръ"), None, person("Савва")) == [f"{k}/godfather", f"{k}/godfather2"]


def test_godparent_role_ignores_lexicon(monkeypatch: pytest.MonkeyPatch):
    before = _godparent_ids(person("Марья"), person("Петръ"))
    import verso.ru.dsl.records.births as births
    def female(_name: object) -> Gender:
        return Gender.FEMALE
    monkeypatch.setattr(births, "get_gender_from_name", female)
    assert _godparent_ids(person("Марья"), person("Петръ")) == before


def test_godparent_roles_by_slot_where_the_village_does_not_say():
    k = "r1:Маниловка/47-9-755/1842/birth/m3"
    assert _godparent_ids(person("Анна", gender=Gender.FEMALE), person("Марья"), by_sex=False) == [
        f"{k}/godparent1", f"{k}/godparent2"]


def test_the_village_switch_names_the_roles(tmp_path):
    from verso.core.records.ids import RecordIds
    (tmp_path / "village.toml").write_text("schema = 1\n\n[records]\nr1_tags = true\n", encoding="utf-8")
    assert RecordIds.for_village(tmp_path).roles_by_sex is True
    assert RecordIds.for_village(tmp_path / "nowhere").roles_by_sex is False


def test_the_records_json_names_a_godmother_by_her_sex_and_keeps_her_slot():
    from verso.core.records.encode import encode_namespace
    rs = _births(birth(3, Gender.MALE, 3, 4, child=person("Иванъ"), god_parent1=person("Петръ"),
                       god_parent2=person("Марья")))
    doc: Any = encode_namespace({"births": rs}, village="Маниловка", file="1842/f.py", sha256="0" * 64,
                                ids=Ids(roles_by_sex=True))
    personas = {p["id"].rsplit("/", 1)[1]: p for p in doc["documents"][0]["pages"][0]["records"][0]["persons"]}
    assert (personas["godmother"]["role"], personas["godmother"]["slot"]) == ("godparent", 2)
    assert set(personas) == {"child", "godfather", "godmother"}


def test_without_the_switch_every_reader_names_the_godparents_by_the_slot():
    # A woman in a godfather's slot, a man in a godmother's: where the village does not say `[records] r1_tags`,
    # the records JSON, the folds' index, the facts (and the people index read off them) and `RecordIds` name both
    # by the slot, as before; with it, by sex.
    from verso.core.folds.index import build_index
    from verso.core.records.encode import encode_namespace
    from verso.core.records.ids import RecordIds
    from verso.ru.facts.extract.common import SlotIndex
    from verso.ru.pipeline.facts import assertions_of
    k = "r1:Маниловка/47-9-755/1842/birth/m3"
    ns = {"births": _births(birth(3, Gender.MALE, 3, 4, child=person("Иванъ"),
                                  god_parent1=person("Марья", gender=Gender.FEMALE),
                                  god_parent2=person("Петръ", gender=Gender.MALE)))}
    record = ns["births"].records[0]

    def named(by_sex: bool) -> list[set[str]]:
        doc: Any = encode_namespace(ns, village="Маниловка", file="1842/f.py", sha256="0" * 64,
                                    ids=Ids(roles_by_sex=by_sex))
        encoded = {p["id"] for p in doc["documents"][0]["pages"][0]["records"][0]["persons"]}
        ids = RecordIds(roles_by_sex=by_sex)
        ids.walk(ns)
        folds = set(build_index([ns], ids))
        counted = {ids.persona(record, "godparent", 1), ids.persona(record, "godparent", 2)}
        claims = assertions_of([("f.py", ns["births"])], village="Маниловка", slots=SlotIndex(), drafts=True, ids=ids)
        facts = {str(getattr(c, "subject", "")) for c in claims}
        return [{i for i in s if "/god" in i} for s in (encoded, folds, counted, facts)]

    assert named(False) == [{f"{k}/godparent1", f"{k}/godparent2"}] * 4
    assert named(True) == [{f"{k}/godmother", f"{k}/godfather"}] * 4


@pytest.mark.parametrize("tag", ["b​", "­b", "﻿b"])
def test_a_tag_with_an_invisible_character_is_refused(tag: str):
    from verso.core.records.ids import check_tag
    with pytest.raises(FormatError):
        check_tag(tag)


def test_one_tag_twice_in_a_group_is_refused():
    # Two records of one number tagged alike would be cited alike: the second id asked is refused.
    rs = _births(birth(1, Gender.MALE, 3, 4, child=person("Иванъ")),
                 birth(1, Gender.MALE, 5, 6, child=person("Петръ"), tag="b"),
                 birth(1, Gender.MALE, 7, 8, child=person("Савва"), tag="b"))
    ids = Ids()
    with pytest.raises(FormatError):
        [ids.of(rs, r) for r in rs.records]
    other = Ids()
    assert other.document_id(book_key(rs), tag="b").endswith("~b")
    with pytest.raises(FormatError):
        other.document_id(book_key(rs), tag="b")


def test_a_tagged_records_token_is_still_a_pair():
    # A caller unpacks the token (`prefix, number = entry_token(record)`, verso-app): the tag is asked apart.
    from verso.core.records.ids import entry_tag
    rs = _births(birth(1, Gender.MALE, 3, 4, child=person("Иванъ")),
                 birth(1, Gender.MALE, 5, 6, child=person("Петръ"), tag="b"))
    prefix, number = entry_token(rs.records[1])
    assert (prefix, number, entry_tag(rs.records[1]), entry_tag(rs.records[0])) == ("m", "1", "b", None)
    ids = Ids()
    assert [ids.of(rs, r) for r in rs.records] == [f"{book_key(rs)}/m1", f"{book_key(rs)}/m1~b"]
