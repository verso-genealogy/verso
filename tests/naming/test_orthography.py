"""`modernize_orthography`: the «і» that stood for «й» (data/orthography/i_as_short_i.toml) and the «і» that is «и»."""

import tomllib
from importlib.resources import files

import pytest

from verso.ru.naming.orthography import modernize_orthography, short_i_pattern

_TABLE = tomllib.loads(
    (files("verso.ru.naming") / "data/orthography/i_as_short_i.toml").read_text(encoding="utf-8"))


@pytest.mark.parametrize(("old", "modern"), [
    ("маіоръ", "майор"),
    ("маіорша", "майорша"),
    ("Маіорскій", "Майорский"),
    ("МАІОРСКІЙ", "МАЙОРСКИЙ"),
    ("іодъ", "йод"),
    ("Іода", "Йода"),
    ("Іодистый", "Йодистый"),
    ("іодоформъ", "йодоформ"),
    ("Іоркъ", "Йорк"),
    ("Нью-Іоркъ", "Нью-Йорк"),
    ("маіолика", "майолика"),
    ("маіонезъ", "майонез"),
    ("раіонъ", "район"),
    ("Марія Маіорская", "Мария Майорская"),
    ("маіоръ, іодъ", "майор, йод"),
])
def test_a_listed_stem_keeps_its_short_i(old, modern):
    assert modernize_orthography(old) == modern


@pytest.mark.parametrize(("old", "modern"), [
    ("Марія", "Мария"),
    ("Даніилъ", "Даниил"),
    ("Іоаннъ", "Иоанн"),
    ("ІОАННЪ", "ИОАНН"),
    ("Родіоновъ", "Родионов"),
    ("Мелетіевскій", "Мелетиевский"),
    # a stem inside a word is no stem: «Діодоръ» holds «іод», «Віоркинъ» holds «іорк»
    ("Діодоръ", "Диодор"),
    ("Віоркинъ", "Виоркин"),
    # «іод» is a word, not a stem: a name that only starts with it keeps «и»
    ("Іодко", "Иодко"),
    ("Іодай", "Иодай"),
    # a stress mark is inside the word, no word's edge
    ("Д́іодоръ", "Д́иодор"),
])
def test_every_other_i_before_a_vowel_is_i(old, modern):
    assert modernize_orthography(old) == modern


def test_each_stem_names_its_source():
    assert all(entry["source"] for entry in _TABLE["stem"])


@pytest.mark.parametrize("stem", ["Маіор", "маі", "маіръ", "маор", "іоіа"])
def test_a_stem_that_is_no_small_stem_with_one_i_before_a_vowel_is_refused(stem):
    with pytest.raises(ValueError, match=stem):
        short_i_pattern(f'[[stem]]\nstem = "{stem}"\n')


def test_each_stem_gives_its_example():
    for entry in _TABLE["stem"]:
        old, modern = entry["example"].split(" → ")
        assert [modernize_orthography(word) for word in old.split(", ")] == modern.split(", "), entry["stem"]
