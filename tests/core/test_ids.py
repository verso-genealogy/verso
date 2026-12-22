"""Ids by rule r1 on the toy plugin's citation: the core counts and spells, the plugin
says what a record is cited by."""
from __future__ import annotations

import pytest

from tests.core.toy import note, notes, who
from verso.core.records import FormatError
from verso.core.records.ids import Ids, RecordIds, Token, book_key, entry_token, parse, persona_id, person_label, record_label

pytestmark = pytest.mark.usefixtures("toy_workspace")


def _book():
    return notes("Село", "1", "2", "3", 1850, note(3, who("Анна")), note(4, who("Пётр")), note(3, who("Иван")))


def test_toy_records_take_their_ids_and_a_repeat_takes_a_tilde():
    book = _book()
    ids = Ids()
    assert [ids.of(book, r) for r in book.records] == [
        "r1:Село/1-2-3/1850/note/3", "r1:Село/1-2-3/1850/note/4", "r1:Село/1-2-3/1850/note/3~2"]
    assert str(book_key(book)) == "r1:Село/1-2-3/1850/note"
    assert entry_token(book.records[1]) == Token("", "4")       # the toy states no tag
    counted = RecordIds()
    counted.walk({"book": book, "again": book, "other": 7})
    assert len(counted) == 3 and counted(book.records[2]) == "r1:Село/1-2-3/1850/note/3~2"


def test_a_toy_persona_id_and_parse_round_trip():
    book = _book()
    record_id = Ids().of(book, book.records[0])
    assert record_label(book.records[0]) == "Анна" == person_label(book.records[0].who)
    found = parse(persona_id(record_id, "who", None))
    assert (found.village, found.shelfmark, found.year, found.kind, found.token, found.repeat, found.persona) == (
        "Село", "1-2-3", 1850, "note", "3", None, "who")
    yearless = parse("r1:Село/1-2-3/note/3~2")
    assert (yearless.year, yearless.kind, yearless.token, yearless.repeat) == (None, "note", "3", "2")


def test_a_set_counted_or_tagged_parses_to_its_kind_and_its_repeat():
    book = _book()
    ids = Ids()
    first, second = ids.document_id(book_key(book)), ids.document_id(book_key(book))
    tagged = ids.document_id(book_key(book), tag="весна")
    assert (first, second, tagged) == ("r1:Село/1-2-3/1850/note", "r1:Село/1-2-3/1850/note~2",
                                       "r1:Село/1-2-3/1850/note~весна")
    assert [(p.kind, p.token, p.repeat) for p in map(parse, (first, second, tagged))] == [
        ("note", None, None), ("note", None, "2"), ("note", None, "весна")]


def test_a_number_spelled_as_a_numberless_record_is_refused():
    # A numberless record is `_k`: a record numbered `_1` would take its id, the two counted apart.
    key = book_key(_book())
    for order in ((Token("", ""), Token("", "_1")), (Token("", "_1"), Token("", ""))):
        ids = Ids()
        ids.record_id(key, order[0])
        with pytest.raises(FormatError, match=r"r1:Село/1-2-3/1850/note/_1"):
            ids.record_id(key, order[1])


@pytest.mark.parametrize("id_", ["r1:Село", "r1:Село/1-2-3", "r1:Село/1-2-3/1850",
                                 "r1:Село/1-2-3/1850/note/3/who/again", "r1:Село/1-2-3/note/3/who/again",
                                 "r1:Село/1-2-3/1850/note/3~", "r1:Село/1-2-3/1850/note~"])
def test_an_id_of_too_few_or_too_many_segments_or_an_empty_repeat_is_refused(id_: str):
    with pytest.raises(ValueError, match="r1"):
        parse(id_)


def test_a_persona_reads_back_as_it_was_written():
    record_id = Ids().of(_book(), _book().records[0])
    written = persona_id(record_id, "свидетель/2", None)
    assert written == f"{record_id}/свидетель%2F2"
    assert parse(written).persona == "свидетель/2"


def test_an_escaped_kind_is_unescaped_once():
    assert [parse(id_).kind for id_ in ("r1:Село/1-2-3/1850/a%2525b", "r1:Село/1-2-3/1850/a%2525b~2",
                                         "r1:Село/1-2-3/1850/a%2525b/3")] == ["a%25b"] * 3


@pytest.mark.parametrize(("first", "second", "tag"), [
    (Token("m", "12"), Token("", "m12"), None),                       # a sex written into the number
    (Token("", "12\u0439"), Token("", "12\u0438\u0306"), None),     # one number, NFC and NFD
    (Token("m", ""), Token("m", "_a"), "a"),                          # a numberless record's tag, a number `_a`
])
def test_numbers_spelled_alike_are_refused_whatever_their_key(first: Token, second: Token, tag: str | None):
    key = book_key(_book())
    ids = Ids()
    ids.record_id(key, first, tag)
    with pytest.raises(FormatError, match="r1:Село"):
        ids.record_id(key, second)
