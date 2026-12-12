"""The number a new record of a metric book starts with (`verso.ru.numbering.next_number`), and the DSL's skeleton
that writes it (`verso.ru.dsl.source.insert`). A book numbered by sex — the boys 1…n, the girls 1…n — gives the new
record the previous number of its own sex + 1; a book numbered through, the neighbour's + 1. The kind of book is told
from its records: numbered by sex once both sexes have a № 1. The books below are invented."""
from __future__ import annotations

import pytest

from verso.ru.dsl import source
from verso.ru.numbering import next_number, numbered_by_sex

M, F = "м", "ж"


# ------------------------------------------------------------------- the rule

def test_a_book_numbered_through_follows_the_neighbour():
    book = [(1, M), (2, F), (3, F)]
    assert next_number(book, 2, "after", M) == 4
    assert next_number(book, 2, "after", F) == 4
    assert next_number(book, 1, "before", M) == 1


def test_a_book_numbered_by_sex_follows_the_previous_of_the_same_sex():
    book = [(1, M), (1, F), (2, M), (2, F), (3, F)]
    assert next_number(book, 4, "after", M) == 3
    assert next_number(book, 4, "after", F) == 4
    assert next_number(book, 2, "after", F) == 2


def test_before_a_record_of_a_book_numbered_by_sex_counts_the_records_before_it():
    book = [(1, M), (1, F), (2, M), (2, F), (3, M)]
    assert next_number(book, 4, "before", M) == 3
    assert next_number(book, 4, "before", F) == 3
    assert next_number(book, 0, "before", F) == 1


def test_a_sex_with_no_record_yet_starts_at_one():
    book = [(1, M), (1, F), (2, M)]
    assert next_number(book, 1, "before", F) == 1


def test_one_sex_numbered_from_one_is_not_yet_a_book_numbered_by_sex():
    # The boys 1, 2 and a girl 3: through, until a girl is № 1.
    book = [(1, M), (2, M), (3, F)]
    assert next_number(book, 2, "after", M) == 4


def test_records_entered_before_the_book_was_read_whole_do_not_lead_it_astray():
    # Two boys typed in early (12, 22), then the book from its start: the previous boy, not the largest.
    book = [(12, M), (22, M), (1, M), (1, F), (2, M)]
    assert next_number(book, 4, "after", M) == 3


def test_a_number_that_is_no_number_is_passed_over():
    book = [(1, M), (1, F), (2, M), ("2а", M)]
    assert next_number(book, 3, "after", M) == 3
    assert next_number([(1, M), ("1а", F)], 1, "after", F) is None


def test_a_record_of_no_sex_follows_the_neighbour():
    assert next_number([(1, M), (1, F), (2, M)], 2, "after", None) == 3
    assert next_number([(1, None), (2, None)], 1, "after", None) == 3


def test_a_number_written_as_digits_counts_as_its_number():
    assert next_number([("4", None)], 0, "after", None) == 5


def test_no_number_below_one():
    assert next_number([(1, M)], 0, "before", M) is None


def test_the_first_record_of_a_set_is_number_one():
    assert next_number([], None, "after", M) == 1


def test_a_book_is_numbered_by_sex_once_both_sexes_have_a_number_one():
    assert numbered_by_sex([(1, M), (1, F), (2, M)])
    assert numbered_by_sex([(12, M), ("1", F), (1, M)])        # a № 1 written as digits counts
    assert not numbered_by_sex([(1, M), (2, M), (3, F)])       # one sex alone: numbered through
    assert not numbered_by_sex([(1, M), ("1а", F)])            # «1а» is no № 1
    assert not numbered_by_sex([(1, None), (1, "")])           # no sex is none
    assert not numbered_by_sex([])


def test_the_rule_numbers_by_sex_exactly_where_the_book_is_numbered_by_sex():
    for book in ([(1, M), (1, F), (2, M)], [(1, M), (2, F), (3, M)], [(5, M), (1, F), (1, M), (2, F)]):
        by_sex = numbered_by_sex(book)
        last = len(book) - 1
        for sex in (M, F):
            previous = next((n for n, s in reversed(book) if s == sex), 0)      # the previous of its sex, not the largest
            assert next_number(book, last, "after", sex) == (previous + 1 if by_sex else book[last][0] + 1), (book, sex)


def test_where_is_after_or_before():
    with pytest.raises(ValueError):
        next_number([(1, M)], 0, "over", M)


# ------------------------------------------------------------------- the DSL's skeleton

BY_SEX = '''from verso.ru.dsl import Gender, birth, birth_records, person

births = birth_records(
    "ГАТО", "1", "2", "3", "Маниловка", "Пробная церковь", 1901,
    birth(1, Gender.MALE, 2, 3, child=person("Петръ")),
    birth(1, Gender.FEMALE, 4, 5, child=person("Анна")),
    birth(2, Gender.MALE, 6, 7, child=person("Кузьма")),
    birth(2, Gender.FEMALE, 8, 9, child=person("Марія")),
    birth(3, Gender.FEMALE, 9, 10, child=person("Ольга")),
)
'''

THROUGH = BY_SEX.replace("birth(1, Gender.FEMALE", "birth(2, Gender.FEMALE", 1)\
    .replace("birth(2, Gender.MALE, 6", "birth(3, Gender.MALE, 6", 1)\
    .replace("birth(2, Gender.FEMALE, 8", "birth(4, Gender.FEMALE, 8", 1)\
    .replace("birth(3, Gender.FEMALE, 9", "birth(5, Gender.FEMALE, 9", 1)


def _new(text: str, anchor: int, where: str = "after", ops=()) -> source.Record:
    rec = source.find_records(text)[anchor]
    new, ordinal = source.insert(text, anchor, rec.sha, where, list(ops), draft=True)
    return source.find_records(new)[ordinal]


def _gender(code: str) -> dict[str, object]:
    return {"op": "set", "path": ["gender"], "value": {"kind": "const", "value": code}}


def test_the_skeleton_follows_the_neighbours_sex_in_a_book_numbered_by_sex():
    rec = _new(BY_SEX, 4)
    assert (rec.record_num, rec.gender) == (4, F)


def test_a_new_record_of_the_other_sex_takes_its_own_sexs_number():
    rec = _new(BY_SEX, 4, ops=[_gender("Gender.MALE")])
    assert (rec.record_num, rec.gender) == (3, M)


def test_a_number_typed_stays_whatever_the_sex():
    rec = _new(BY_SEX, 4, ops=[_gender("Gender.MALE"),
                               {"op": "set", "path": ["record_num"], "value": {"kind": "int", "value": 7}}])
    assert (rec.record_num, rec.gender) == (7, M)


def test_a_book_numbered_through_follows_the_neighbour_whatever_the_sex():
    assert _new(THROUGH, 4, ops=[_gender("Gender.MALE")]).record_num == 6
    assert _new(THROUGH, 4).record_num == 6


def test_before_a_record_in_a_book_numbered_by_sex():
    assert _new(BY_SEX, 2, "before").record_num == 2          # before boy № 2: the boy after № 1
    assert _new(BY_SEX, 2, "before", [_gender("Gender.FEMALE")]).record_num == 2


def test_a_record_set_counts_its_own_records_alone():
    text = BY_SEX + '''
more = birth_records(
    "ГАТО", "1", "2", "4", "Маниловка", "Пробная церковь", 1902,
    birth(1, Gender.MALE, 2, 3, child=person("Иванъ")),
)
'''
    # The second book has one boy and no girl № 1: through, the neighbour's + 1 for a girl too.
    assert _new(text, 5, ops=[_gender("Gender.FEMALE")]).record_num == 2
    # The first book is untouched by the second: a boy after its last girl is boy № 3.
    assert _new(text, 4, ops=[_gender("Gender.MALE")]).record_num == 3


TWO_BOOKS = '''from verso.ru.dsl import Gender, birth, birth_records, book, person

births = birth_records(
    "ГАТО", "1", "2", "3", "Маниловка", "Пробная церковь", 1901,
    *book("11", person("Петръ", "Ивановъ"),
          birth(1, Gender.MALE, 2, 3, child=person("Петръ")),
          birth(1, Gender.FEMALE, 4, 5, child=person("Анна")),
          birth(2, Gender.FEMALE, 6, 7, child=person("Марія"))),
    *book("12", person("Кузьма", "Лукинъ"),
          birth(1, Gender.MALE, 2, 3, child=person("Кузьма"))),
)
'''


def test_each_book_of_a_record_set_is_numbered_of_its_own():
    # Book 12 has one boy and no girl № 1 yet: a girl after its boy is numbered through, not after book 11's girls.
    assert _new(TWO_BOOKS, 3, ops=[_gender("Gender.FEMALE")]).record_num == 2
    # Before book 12's first boy: nothing before it in its book.
    assert _new(TWO_BOOKS, 3, "before").record_num is None
    # Book 11, numbered by sex, still counts its own girls.
    assert _new(TWO_BOOKS, 2, ops=[_gender("Gender.MALE")]).record_num == 2
