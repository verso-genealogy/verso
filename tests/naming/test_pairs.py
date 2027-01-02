"""A patronymic's two spellings as one record (`verso.ru.naming.pairs`): what a pair reads as, which halves are one pair, and
what an edit leaves of it."""
from __future__ import annotations

import random

import pytest

from verso.ru.gender import Gender
from verso.ru.naming.lexicon import PatronymicEntry
from verso.ru.naming.pairs import PairError, PatronymicPair, edited, joined_sources, of_entry, paired

M, F = Gender.MALE, Gender.FEMALE

SON = PatronymicEntry(M, "Зюзеин", "Зюзей", "Зюзеевич", "mk")
DAUGHTER = PatronymicEntry(F, "Зюзеина", "Зюзей", "Зюзеевна", "mk")
BOTH = PatronymicPair("Зюзеин", "Зюзеина", "Зюзей", "Зюзеевич", "Зюзеевна", "mk")


def test_a_pair_reads_as_its_halves() -> None:
    assert BOTH.kind == "father" and BOTH.halves == (SON, DAUGHTER) and BOTH.key == (M, "Зюзеин")
    modern = PatronymicPair("Зюзин", "Зюзина", None, "Зюзинович", "Зюзиновна", "mk")
    assert modern.kind == "modern" and modern.key == (M, "Зюзинович")
    assert modern.halves == (PatronymicEntry(M, "Зюзинович", source="mk", old="Зюзин"),
                             PatronymicEntry(F, "Зюзиновна", source="mk", old="Зюзина"))
    known = PatronymicPair(old_f="Зюзекова")
    assert known.kind == "unattached" and known.halves == (PatronymicEntry(F, "Зюзекова"),)
    assert all(entry.is_unattached for entry in known.halves)


def test_a_father_needs_no_modern_form() -> None:
    assert PatronymicPair("Зюзеин", None, "Зюзей").checked().halves == (PatronymicEntry(M, "Зюзеин", "Зюзей"),)


@pytest.mark.parametrize("cells", [
    PatronymicPair(),                                                   # nothing
    PatronymicPair(father="Зюзей"),                                     # a father of no form
    PatronymicPair("Зюзеин", None, "Зюзей", "Зюзеевич", "Зюзеевна"),    # a modern form whose short one is missing
    PatronymicPair("Зюзин", "Зюзина", None, "Зюзинович"),               # a half tied to nothing beside one that is tied
    PatronymicPair("", "", "Зюзей", "Зюзеевич"),                        # an empty cell is none
])
def test_cells_that_make_no_pair_are_refused(cells: PatronymicPair) -> None:
    with pytest.raises(PairError):
        cells.checked()


def test_an_empty_cell_is_none() -> None:
    assert of_entry(SON._replace(old="")) == of_entry(SON) == PatronymicPair("Зюзеин", "", "Зюзей", "Зюзеевич", "", "mk").checked()
    for entry in (SON._replace(form=""), SON._replace(father=""), PatronymicEntry(M, "")):
        with pytest.raises(PairError):
            of_entry(entry)


def test_an_entry_no_pair_can_hold_is_refused() -> None:
    with pytest.raises(PairError, match="Зюзеевич"):
        of_entry(PatronymicEntry(M, "Зюзеин", None, "Зюзеевич"))
    with pytest.raises(PairError):
        of_entry(PatronymicEntry(None, "Зюзеин", "Зюзей", "Зюзеевич"))


@pytest.mark.parametrize("son,daughter", [
    (SON, DAUGHTER),
    (SON, PatronymicEntry(F, "Зюзеинна", "Зюзей", "Зюзеевна", "mk")),                                          # her full form
    (PatronymicEntry(M, "Зюзьмич", old="Зюзьмин"), PatronymicEntry(F, "Зюзьминична", old="Зюзьмина")),
    (PatronymicEntry(M, "Зюзеков"), PatronymicEntry(F, "Зюзекова")),
])
def test_two_spellings_of_one_patronymic_are_one_pair(son: PatronymicEntry, daughter: PatronymicEntry) -> None:
    for given in ((son, daughter), (daughter, son)):
        (pair,) = paired(given)
        assert pair.halves == (son, daughter)


@pytest.mark.parametrize("son,daughter", [
    (SON, DAUGHTER._replace(father="Зюзень")),                                                                 # two fathers
    (SON, PatronymicEntry(F, "Зюзеева", "Зюзей", "Зюзеевна")),                                                 # two spellings
    (PatronymicEntry(M, "Зюзьмич", old="Зюзьмин"), PatronymicEntry(F, "Зюзеевна", old="Зюзьмина")),            # two names
    (SON, PatronymicEntry(None, "Зюзеина")),                                                                   # two kinds
])
def test_spellings_that_do_not_belong_together_stay_apart(son: PatronymicEntry, daughter: PatronymicEntry) -> None:
    assert sorted(len(p.halves) for p in paired([son, daughter])) == [1, 1]


def test_the_nearer_spelling_is_taken_first() -> None:
    full = PatronymicEntry(F, "Зюзеинна", "Зюзей", "Зюзеевна")
    pairs = paired([SON, full, DAUGHTER])
    assert {p.old_f: p.old_m for p in pairs} == {"Зюзеина": "Зюзеин", "Зюзеинна": None}


def test_pairing_loses_no_entry_and_does_not_rest_on_their_order() -> None:
    entries = [SON, DAUGHTER, SON._replace(form="Зюзеев"), DAUGHTER._replace(form="Зюзянова", father="Зюзян"),
               PatronymicEntry(M, "Зюзьмич", old="Зюзьмин"), PatronymicEntry(F, "Зюзьминична", old="Зюзьмина"),
               PatronymicEntry(M, "Зюзеков"), PatronymicEntry(M, "Зюзьмин", "Зюзьма", "Зюзьмич")]
    want = paired(entries)
    assert sorted((h for p in want for h in p.halves), key=repr) == sorted(entries, key=repr)
    for seed in range(5):
        shuffled = entries[:]
        random.Random(seed).shuffle(shuffled)
        assert paired(shuffled) == want


def test_one_source_is_said_once() -> None:
    assert joined_sources("mk", "mk") == "mk"
    assert joined_sources("МК 1901", "МК 1902") == "МК 1901; МК 1902"
    assert joined_sources("МК 1901; МК 1902", "МК 1902") == "МК 1901; МК 1902"
    assert joined_sources("ф. 1; оп. 5", "ф. 2; оп. 5") == "ф. 1; оп. 5; ф. 2; оп. 5"      # a source is never cut
    assert joined_sources("", "mk") == "mk"
    assert paired([SON, DAUGHTER._replace(source="editor")]) == [BOTH._replace(source="mk; editor")]


def test_a_form_given_no_sex_stands_where_its_ending_says_or_where_it_stands_already() -> None:
    assert paired([PatronymicEntry(None, "Зюзеков"), PatronymicEntry(None, "Зюзекова")]) == [PatronymicPair("Зюзеков", "Зюзекова")]
    (pair,) = paired([PatronymicEntry(None, "Зюзека", source="a"), PatronymicEntry(M, "Зюзека", source="b")])
    assert pair == PatronymicPair("Зюзека", source="b; a")
    held = PatronymicPair("Зюзека", "Зюзекина", source="x")
    assert edited([held], put=[PatronymicEntry(None, "Зюзека", source="x")]) == [held]
    assert edited([held], remove=[(None, "Зюзека")]) == [PatronymicPair(None, "Зюзекина", source="x")]


def test_a_form_both_tied_and_tied_to_nothing() -> None:
    """Given no sex, it is known for either: it stands in the half its father's pin leaves free, and takes no pin's place."""
    nothing = PatronymicEntry(None, "Зюзеин")
    want = [PatronymicPair(None, "Зюзеин"), of_entry(SON)]
    assert paired([SON, nothing]) == paired([nothing, SON]) == edited([of_entry(SON)], put=[nothing]) == want
    assert edited(want, put=[nothing]) == want
    assert edited(want, remove=[(None, "Зюзеин")]) == [of_entry(SON)]
    with pytest.raises(KeyError):
        edited([of_entry(SON)], remove=[(None, "Зюзеин")])
    with pytest.raises(PairError, match="Зюзеин"):
        edited([of_entry(SON), of_entry(SON._replace(sex=F))], put=[nothing])


def test_an_edit_says_one_thing_of_a_form() -> None:
    assert edited([of_entry(SON)], put=[PatronymicEntry(M, "Зюзеин")]) == [PatronymicPair("Зюзеин")]
    assert edited([PatronymicPair("Зюзеин")], put=[SON]) == [of_entry(SON)]


# -- edits

def test_the_other_spelling_joins_the_one_that_is_there() -> None:
    assert edited([of_entry(SON)], put=[DAUGHTER]) == [BOTH]
    assert edited([of_entry(DAUGHTER)], put=[SON]) == [BOTH]


def test_a_changed_half_stays_in_its_pair() -> None:
    (pair,) = edited([BOTH], put=[DAUGHTER._replace(modern="Зюзеична")])
    assert pair == BOTH._replace(modern_f="Зюзеична")


def test_a_half_given_to_another_father_leaves_the_pair() -> None:
    other = DAUGHTER._replace(father="Зюзень", modern="Зюзеневна")
    assert edited([BOTH], put=[other]) == [of_entry(other), of_entry(SON)]


def test_a_half_taken_out_leaves_the_other() -> None:
    assert edited([BOTH], remove=[DAUGHTER.key]) == [of_entry(SON)]
    assert edited([BOTH], remove=[SON.key, DAUGHTER.key]) == []
    with pytest.raises(KeyError):
        edited([BOTH], remove=[(F, "Зюзеин")])


def test_a_pair_is_written_as_given() -> None:
    respelt = BOTH._replace(old_m="Зюзеинъ", source="editor")
    assert edited([BOTH], put=[respelt], remove=[SON.key]) == [respelt]
    # Each half leaves the pair that held it.
    lone = of_entry(PatronymicEntry(M, "Зюзянов", "Зюзян", "Зюзянович"))
    given = PatronymicPair("Зюзянов", "Зюзеина", "Зюзян", "Зюзянович", "Зюзяновна")
    assert edited([BOTH, lone], put=[given]) == [of_entry(SON), given]


def test_a_form_in_two_pairs_is_refused() -> None:
    with pytest.raises(PairError, match="Зюзеин"):
        edited([BOTH, of_entry(SON)])


def test_no_run_of_edits_loses_an_entry() -> None:
    """Random edits against a plain table of keys: the pairs always hold exactly its entries, a source aside."""
    rng = random.Random(7)
    stems, fathers = ("Зюз", "Зюза", "Зюзн"), ("Зюзей", "Зюзень", None)
    forms = [s + e for s in stems for e in ("", "а", "на")]
    for _ in range(300):
        pairs: list[PatronymicPair] = []
        model: dict[tuple[Gender | None, str], PatronymicEntry] = {}
        for _ in range(12):
            sex = rng.choice((M, F))
            if model and rng.random() < 0.3:
                key = rng.choice(sorted(model, key=repr))
                pairs = edited(pairs, remove=[key])
                del model[key]
                continue
            father = rng.choice(fathers)
            entry = (PatronymicEntry(sex, rng.choice(forms), old=rng.choice(forms)) if father is None and rng.random() < 0.5
                     else PatronymicEntry(sex, rng.choice(forms), father, rng.choice(("Зюзич", None)) if father else None))
            pairs = edited(pairs, put=[entry])
            model[entry.key] = entry
            assert {h.key: h for p in pairs for h in p.halves} == model
            assert sum(len(p.halves) for p in pairs) == len(model)
            assert paired(model.values()) == paired(reversed(list(model.values())))
