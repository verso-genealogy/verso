"""`modernize_orthography`: the «і» that stood for «й» (data/orthography/i_as_short_i.toml) and the «і» that is «и»."""

import tomllib
from importlib.resources import files

import pytest

from verso.ru.naming.orthography import modernize_orthography

_TABLE = tomllib.loads(
    (files("verso.ru.naming") / "data/orthography/i_as_short_i.toml").read_text(encoding="utf-8"))


@pytest.mark.parametrize(("old", "modern"), [
    ("маіоръ", "майор"),
    ("маіорша", "майорша"),
    ("Маіорскій", "Майорский"),
    ("МАІОРСКІЙ", "МАЙОРСКИЙ"),
    ("іодъ", "йод"),
    ("Іодистый", "Йодистый"),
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
    ("Георгіевскій", "Георгиевский"),
    # a stem inside a word is no stem: «Діодоръ» holds «іод», «Віоркинъ» holds «іорк»
    ("Діодоръ", "Диодор"),
    ("Віоркинъ", "Виоркин"),
])
def test_every_other_i_before_a_vowel_is_i(old, modern):
    assert modernize_orthography(old) == modern


def test_each_stem_is_small_with_one_i_before_a_vowel():
    for entry in _TABLE["stem"]:
        stem = entry["stem"]
        assert stem == stem.lower(), stem
        assert stem.count("і") == 1, stem
        assert stem[stem.index("і") + 1] in "аеиоуыэюяѣѵ", stem
        assert entry["source"], stem


def test_each_stem_gives_its_example():
    for entry in _TABLE["stem"]:
        old, modern = entry["example"].split(" → ")
        assert [modernize_orthography(word) for word in old.split(", ")] == modern.split(", "), entry["stem"]
