"""Tests of verso.core.proofsheet.spec: the proofsheet-v1 format — parse, structural check, hash."""
from __future__ import annotations

import re
import tomllib
from pathlib import Path

import pytest

from verso.core.proofsheet.spec import SpecError, load_spec, parse_spec, spec_hash

# The core names no crop kind: a toy table of its own.
KINDS = {
    "record": frozenset({"record", "album", "folio", "number", "piece", "row"}),
    "page": frozenset({"album", "folio", "marks"}),
}

EXAMPLE = '''
schema = "proofsheet-v1"
id = "toy-1900-godparents"
rev = 1
title = "Хлестаковка 1900: восприемники № м5 и свод"
date = "2026-12-08"                  # a string: a bare TOML date is C1
intro = """Ничего не менялось: ни DSL, ни свод. Кропы — по окнам из `scans.toml`."""
outro = "Ответы можно и просто написать в чат."

[source]
album = "Хлестаковка 1900"           # default for crops naming no album and no record
case = "755-473-169"                 # the дело, shown in the header

[[note]]
title = "Где запись"
text = "№ м5 начат на кадре 7 и **продолжен** на кадре 8."
[[note.crop]]
kind = "page"
folio = "кадр7"
caption = "кадр 7 целиком"
marks = [{ record = "r1:Хлестаковка/755-473-169/1900/birth/m5", role = "current" }]

[[question]]
id = "q1"
kind = "reading"
title = "№ м5: имя младенца"
pro = "Вторая буква — «и», как строкой выше."
con = "Перо смазано."
ask = "Какое чтение записать?"
[[question.fact]]
label = "Сейчас в DSL"
role = "current"
quote = ["r1:Хлестаковка/755-473-169/1900/birth/m5"]
roles = ["child"]
[[question.fact]]
label = "Предлагается"
role = "proposed"
text = "**другое** чтение"
[[question.crop]]
kind = "record"
record = "r1:Хлестаковка/755-473-169/1900/birth/m5"   # two windows → two images
scale = "reading"
role = "proposed"
caption = "№ м5"
[[question.option]]
key = "a"
text = "как предлагается"
recommended = true
[[question.option]]
key = "b"
text = "как сейчас"

[[question]]
id = "q2"
kind = "fold"
title = "Отцы № м2 и № м8 — один человек?"
none_found = true                    # nothing against was found: said on the page, not left out
pro = "Имя, отчество, звание и село совпадают."
ask = "Сводить?"
[[question.fact]]
label = "Записи"
quote = ["r1:Хлестаковка/755-473-169/1900/birth/m2", "r1:Хлестаковка/755-473-169/1900/birth/m8"]
roles = ["father"]
[[question.part]]
key = "a"
text = "№ м2 и № м8"                 # a fold's options default to yes/no
[[question.crop]]
kind = "record"
record = "r1:Хлестаковка/755-473-169/1900/birth/m2"
caption = "№ м2"
group = "pair"
[[question.crop]]
kind = "record"
record = "r1:Хлестаковка/755-473-169/1900/birth/m8"
caption = "№ м8"
group = "pair"
[[question.more]]
summary = "Для сравнения — кадр 9 целиком"
text = "Соседние записи того же месяца."
[[question.more.crop]]
kind = "page"
folio = "кадр9"
caption = "кадр 9"
'''

FREE = EXAMPLE.replace('kind = "reading"', 'kind = "free"', 1)


def parse(text: str):
    return parse_spec(tomllib.loads(text), KINDS)


def codes(text: str) -> list[tuple[str, str]]:
    return [(f.code, f.where) for f in parse(text)[1]]


def test_example_parses():
    spec, findings = parse(EXAMPLE)
    assert findings == [] and spec is not None
    assert len(spec.questions) == 2
    assert spec.targets() == ("q1", "q2.a")
    assert [o.key for o in spec.options_for("q2.a")] == ["yes", "no"]
    assert [o.key for o in spec.options_for("q1")] == ["a", "b"]
    assert len(spec.notes) == 1 and [c.kind for c in spec.notes[0].crops] == ["page"]
    q2 = spec.questions[1]
    assert len(q2.more) == 1 and len(q2.more[0].crops) == 1
    fact = q2.facts[0]
    assert len(fact.quote) == 2 and fact.roles == ("father",)
    assert re.fullmatch(r"[0-9a-f]{12}", spec.hash)
    assert spec.album == "Хлестаковка 1900" and spec.case == "755-473-169"
    crop = spec.questions[0].crops[0]
    assert crop.scale == "reading" and str(crop.params["record"]).startswith("r1:")
    assert "scale" not in crop.params


def test_unknown_target_is_a_key_error():
    spec, _ = parse(EXAMPLE)
    assert spec is not None
    with pytest.raises(KeyError):
        spec.options_for("q9")


def test_fold_without_options_gets_yes_no():
    start = EXAMPLE.index("[[question.part]]")
    text = EXAMPLE[:start] + EXAMPLE[EXAMPLE.index("[[question.crop]]", start):]
    spec, findings = parse(text)
    assert findings == [] and spec is not None
    assert spec.targets() == ("q1", "q2")
    assert [o.key for o in spec.options_for("q2")] == ["yes", "no"]


def test_toml_date_refused():
    out = parse(EXAMPLE.replace('date = "2026-12-08"', "date = 2026-12-08"))
    assert out[0] is None
    assert [(f.code, f.where) for f in out[1]] == [("C1", "date")]


def test_hash_is_stable_and_moves_on_any_edit():
    base = parse(EXAMPLE)[0]
    assert base is not None
    again = parse(EXAMPLE)[0]
    assert again is not None and again.hash == base.hash
    lines = EXAMPLE.strip().splitlines()
    reordered = "\n".join([lines[1], lines[0], *lines[2:]]) + "\n"
    swapped = parse(reordered)[0]
    assert swapped is not None and swapped.hash == base.hash
    edited = parse(EXAMPLE.replace('caption = "№ м5"', 'caption = "№ м5!"'))[0]
    assert edited is not None and edited.hash != base.hash
    assert spec_hash(tomllib.loads(EXAMPLE)) == base.hash


@pytest.mark.parametrize("old, new, code, where", [
    ('id = "q2"', 'id = "q1"', "C1", "q2"),
    ('key = "a"\ntext = "как предлагается"', 'key = "A b"\ntext = "как предлагается"', "C1", "q1.option[1].key"),
    ('key = "a"\ntext = "как предлагается"', 'key = "clear"\ntext = "как предлагается"', "C1", "q1.option[1].key"),
    ('[[question.part]]', '[[question.option]]\nkey = "z"\ntext = "z"\n[[question.part]]', "C1", "q2"),
    ('scale = "reading"', 'rows = 3', "C1", "q1.crop[1]"),
    ('kind = "record"\nrecord = "r1:Хлестаковка/755-473-169/1900/birth/m5"', 'kind = "photo"\nrecord = "x"', "C1", "q1.crop[1]"),
    ('role = "proposed"\ntext', 'text', "C8", "q1"),
    ('none_found = true', '', "C9", "q2"),
    ('schema = "proofsheet-v1"', 'schema = "proofsheet-v2"', "C1", "schema"),
    ('id = "toy-1900-godparents"', 'id = "Toy"', "C1", "id"),
    ('text = "**другое** чтение"', 'text = "x"\nquote = ["r1:a"]', "C1", "q1.fact[2]"),
    ('key = "a"\ntext = "№ м2 и № м8"', 'key = "a.b"\ntext = "№ м2 и № м8"', "C1", "q2.part[1].key"),
])
def test_refusals(old: str, new: str, code: str, where: str):
    assert old in EXAMPLE
    assert (code, where) in codes(EXAMPLE.replace(old, new, 1))


def test_free_question_needs_no_pro_con():
    text = FREE.replace('pro = "Вторая буква — «и», как строкой выше."\n', "").replace('con = "Перо смазано."\n', "")
    text = re.sub(r"\[\[question.fact\]\].*?(?=\[\[question.crop\]\])", "", text, count=1, flags=re.S)
    text = re.sub(r"\[\[question.option\]\].*?(?=\n\[\[question\]\])", "", text, count=1, flags=re.S)
    spec, findings = parse(text)
    assert findings == [] and spec is not None
    assert spec.questions[0].kind == "free" and spec.options_for("q1") == ()


def test_free_question_with_own_false_refused():
    text = FREE.replace('ask = "Какое чтение записать?"', 'ask = "?"\nown = false', 1)
    assert ("C1", "q1") in codes(text)


def test_reading_without_current_fact_is_c8_and_spec_still_returned():
    spec, findings = parse(EXAMPLE.replace('role = "current"\nquote', 'quote', 1))
    assert [(f.code, f.where) for f in findings] == [("C8", "q1")]
    assert spec is not None


def test_note_crop_where():
    text = EXAMPLE.replace('kind = "page"\nfolio = "кадр7"', 'kind = "page"\nfolio = "кадр7"\nrows = 1', 1)
    assert ("C1", "n1.crop[1]") in codes(text)


def test_more_crop_where():
    text = EXAMPLE.replace('kind = "page"\nfolio = "кадр9"', 'kind = "page"\nfolio = "кадр9"\nrows = 1', 1)
    assert ("C1", "q2.more[1].crop[1]") in codes(text)


def test_load_spec(tmp_path: Path):
    path = tmp_path / "spec.toml"
    path.write_text(EXAMPLE, encoding="utf-8")
    spec, findings = load_spec(path, KINDS)
    assert spec is not None and findings == []
    path.write_text("not = [toml", encoding="utf-8")
    with pytest.raises(SpecError):
        load_spec(path, KINDS)
    with pytest.raises(SpecError):
        load_spec(tmp_path / "none.toml", KINDS)


def test_a_part_without_options_under_own_false_is_refused():
    text = '''
schema = "proofsheet-v1"
id = "toy"
rev = 1
title = "t"
date = "2026-12-08"
[[question]]
id = "q1"
kind = "value"
title = "t"
ask = "a"
pro = "p"
own = false
none_found = true
[[question.part]]
key = "a"
text = "x"
[[question.part.option]]
key = "y"
text = "yes"
[[question.part]]
key = "b"
text = "z"
'''
    assert codes(text) == [("C1", "q1.part[2]")]
    assert codes(text.replace('key = "b"\ntext = "z"\n', 'key = "b"\ntext = "z"\n[[question.part.option]]\n'
                                                      'key = "n"\ntext = "no"\n')) == []
