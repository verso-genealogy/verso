"""Tests of verso.core.proofsheet.answers: the answers block of the page and answers.toml."""
from __future__ import annotations

import json
import tomllib
from dataclasses import replace
from datetime import date
from pathlib import Path

import pytest

from tests.core.proofsheet.test_spec import EXAMPLE, KINDS
from verso.core.proofsheet.answers import (
    Answer,
    Answers,
    BlockError,
    check_block,
    close,
    dump_answers,
    load_answers,
    merge,
    parse_block,
)
from verso.core.proofsheet.spec import Spec, parse_spec


def _spec() -> Spec:
    spec = parse_spec(tomllib.loads(EXAMPLE), KINDS)[0]
    assert spec is not None
    return spec


SPEC = _spec()
H = SPEC.hash


def own_json(text: str) -> str:
    """What the page's `ownJson` writes: JSON, every inner quote as \\u0022."""
    s = json.dumps(text, ensure_ascii=False)[1:-1]
    s = s.replace('\\"', "\\u0022")
    for ch in "\u0085\u00a0\u2028\u2029":
        s = s.replace(ch, f"\\u{ord(ch):04x}")
    return f'"{s}"'


def block(*lines: str, id: str = "toy-1900-godparents", rev: int = 1, h: str = H) -> str:
    head = [f"proofsheet-v1 {id} {rev} {h}", "copied 2026-12-08T14:03:00+03:00"]
    return "\n".join([*head, *lines])


def test_block_round_trip():
    b = parse_block(block("q1: a", 'q2.a: no own="только если в 1911"'))
    assert check_block(b, SPEC) == []
    assert b.copied == "2026-12-08T14:03:00+03:00"
    ans, changes = merge(None, b)
    assert len(changes) == 2
    assert dump_answers(ans) == (
        'schema = "proofsheet-answers-v1"\n'
        'sheet = "toy-1900-godparents"\n'
        "rev = 1\n"
        f'hash = "{H}"\n'
        'copied = "2026-12-08T14:03:00+03:00"\n'
        "\n"
        "[answers]\n"
        'q1 = { key = "a" }\n'
        '"q2.a" = { key = "no", own = "только если в 1911" }\n'
    )


def test_own_word_round_trips_quotes_newlines():
    own = 'он сказал "нет"\nи ещё \\ строка'
    assert json.dumps(own, ensure_ascii=False) == '"он сказал \\"нет\\"\\nи ещё \\\\ строка"'
    b = parse_block(block(f"q1: own={own_json(own)}"))
    assert b.answers["q1"] == Answer(None, own)
    ans, _ = merge(None, b)
    read = tomllib.loads(dump_answers(ans))
    assert read["answers"]["q1"] == {"own": own}


def test_own_word_with_unicode_separators_and_guillemets():
    own = "слово «а» и\u2028вот так»"
    b = parse_block(block(f"q1: a own={own_json(own)}"))
    assert b.answers["q1"] == Answer("a", own)
    ans, _ = merge(None, b)
    assert tomllib.loads(dump_answers(ans))["answers"]["q1"] == {"key": "a", "own": own}


def test_curly_quotes_and_dashes_are_taken():
    text = "\r\n".join([
        f"proofsheet-v1 toy-1900-godparents 1 {H}",
        "copied 2026-12-08T14:03:00+03:00",
        "q1: b own=“как есть”",
        "q2.a: –",
    ])
    b = parse_block(text)
    assert b.answers["q1"] == Answer("b", "как есть")
    assert "q2.a" not in b.answers
    assert "q2.a" not in parse_block(block("q2.a: -")).answers
    assert "q2.a" not in parse_block(block("q2.a: —")).answers


def test_curled_fenced_block_keeps_the_words():
    own = 'он сказал "нет"\nи всё'
    raw = block("q1: a own=" + own_json(own), "q2.a: yes")
    lines = raw.split("\n")
    lines[2] = lines[2].replace('own="', "own=“")
    lines[2] = lines[2][:-1] + "”"
    text = "```\n" + "\n".join(lines) + "\n```"
    b = parse_block(text)
    assert b.answers["q1"] == Answer("a", own)
    assert b.answers["q2.a"] == Answer("yes", None)


def test_guillemet_delimiters_are_taken():
    b = parse_block(block("q1: own=«слово «а»»"))
    assert b.answers["q1"].own == "слово «а»"


def test_chat_text_around_the_block_is_ignored():
    text = "Вот мои ответы:\nспасибо!\n\n" + block("q1: a", "q2.a: —") + "\n\nА ещё: подумаю\nq9 потом"
    b = parse_block(text)
    assert dict(b.answers) == {"q1": Answer("a", None)}


def test_no_header_refused():
    with pytest.raises(BlockError):
        parse_block("q1: a")
    with pytest.raises(BlockError):
        parse_block(f"proofsheet-v1 toy-1900-godparents 1 {H}\nq1: a")


def test_malformed_answer_line_refused():
    with pytest.raises(BlockError):
        parse_block(block("q1: a b"))
    with pytest.raises(BlockError):
        parse_block(block('q1: own="\\x"'))
    with pytest.raises(BlockError):
        parse_block(block("q1: a", "q1: b"))


def test_block_of_other_hash_refused():
    b = parse_block(block("q1: a", h="0a1b2c3d4e5f"))
    msgs = [str(m) for m in check_block(b, SPEC)]
    assert len(msgs) == 1 and "0a1b2c3d4e5f" in msgs[0] and H in msgs[0]
    msgs = [str(m) for m in check_block(parse_block(block("q1: a", rev=2)), SPEC)]
    assert msgs == ["the block is of rev 2, the spec is rev 1"]
    msgs = [str(m) for m in check_block(parse_block(block("q1: a", id="other")), SPEC)]
    assert any("other" in m and "toy-1900-godparents" in m for m in msgs)


def test_unknown_target_and_key_refused():
    msgs = [str(m) for m in check_block(parse_block(block("q1: z", "q9: a", "q1.a: yes", "q2.a: —")), SPEC)]
    assert len(msgs) == 3
    assert any("«z»" in m for m in msgs) and any("q9" in m for m in msgs) and any("q1.a" in m for m in msgs)


def test_own_only_answer_and_unanswered_are_fine():
    b = parse_block(block('q1: own="x"', "q2.a: —"))
    assert check_block(b, SPEC) == []


def test_block_replaces_and_says_what_changed():
    existing, _ = merge(None, parse_block(block("q1: a")))
    new, changes = merge(existing, parse_block(block("q1: clear", "q2.a: no")))
    assert dict(new.answers) == {"q2.a": Answer("no", None)}
    text = "\n".join(changes)
    assert "q1" in text and "q2.a" in text
    assert len(changes) == 2
    again, none = merge(new, parse_block(block("q2.a: no")))
    assert none == [] and again.answers == new.answers
    _changed, ch = merge(new, parse_block(block("q2.a: yes")))
    assert "no" in ch[0] and "yes" in ch[0]


def test_answers_of_another_hash_move_to_previous():
    old, _ = merge(None, parse_block(block("q1: b", h="0a1b2c3d4e5f", rev=1)))
    new, changes = merge(old, parse_block(block("q2.a: yes")))
    assert dict(new.answers) == {"q2.a": Answer("yes", None)}
    assert dict(new.previous["r1-0a1b2c3d4e5f"]) == {"q1": Answer("b", None)}
    assert new.hash == H
    read = tomllib.loads(dump_answers(new))
    assert read["previous"]["r1-0a1b2c3d4e5f"]["answers"] == {"q1": {"key": "b"}}
    assert read["answers"] == {"q2.a": {"key": "yes"}}
    assert any("r1-0a1b2c3d4e5f" in c for c in changes)
    # the old ones survive another block, untouched
    again, _ = merge(new, parse_block(block("q1: a")))
    assert dict(again.previous["r1-0a1b2c3d4e5f"]) == {"q1": Answer("b", None)}


def test_close_marks_and_keeps_answers(tmp_path: Path):
    ans, _ = merge(None, parse_block(block("q1: a")))
    closed = close(ans, "applied in DSL", date(2026, 12, 9))
    assert closed.answers == ans.answers
    assert closed.closed == {"date": "2026-12-09", "note": "applied in DSL"}
    p = tmp_path / "answers.toml"
    p.write_text(dump_answers(closed), encoding="utf-8")
    back = load_answers(p)
    assert back == closed
    assert tomllib.loads(p.read_text(encoding="utf-8"))["closed"]["note"] == "applied in DSL"


def test_load_answers_missing_and_bad(tmp_path: Path):
    assert load_answers(tmp_path / "none.toml") is None
    bad = tmp_path / "answers.toml"
    bad.write_text("schema = 'other'\n", encoding="utf-8")
    with pytest.raises(BlockError):
        load_answers(bad)


def test_dump_follows_spec_order_when_given():
    ans = Answers("s", 1, H, "c", {"q2.a": Answer("no", None), "q1": Answer("a", None)}, {}, None)
    text = dump_answers(ans, order=SPEC.targets())
    assert text.index("q1 =") < text.index('"q2.a" =')


def test_blank_line_mid_block_keeps_the_later_answer():
    b = parse_block(block("q1: a", "", "   ", "q2.a: no"))
    assert dict(b.answers) == {"q1": Answer("a", None), "q2.a": Answer("no", None)}
    assert check_block(b, SPEC) == []


def test_block_missing_a_target_is_refused():
    b = parse_block(block("q1: a"))
    msgs = [str(m) for m in check_block(b, SPEC)]
    assert len(msgs) == 1 and "q2.a" in msgs[0] and "q1," not in msgs[0]


def test_bulleted_block_is_refused_not_merged_as_withdrawals():
    existing, _ = merge(None, parse_block(block("q1: a", "q2.a: no")))
    b = parse_block(block("- q1: a", "- q2.a: no"))
    assert b.listed == ()
    msgs = [str(m) for m in check_block(b, SPEC)]
    assert len(msgs) == 1 and "q1" in msgs[0] and "q2.a" in msgs[0]
    assert existing.answers  # nothing was touched


def test_answer_to_a_question_with_parts_names_its_parts():
    msgs = [str(m) for m in check_block(parse_block(block("q1: a", "q2: yes", "q2.a: —")), SPEC)]
    assert len(msgs) == 1 and "q2.a" in msgs[0] and "no question" not in msgs[0]


def test_two_blocks_refused():
    with pytest.raises(BlockError):
        parse_block(block("q1: a") + "\n\n" + block("q1: b"))


@pytest.mark.parametrize("copied", ["2026-12-08", "2026-12-08T14:03:00", "2026-12-08T14:03+03:00", "yesterday"])
def test_copied_needs_seconds_and_offset(copied: str):
    with pytest.raises(BlockError):
        parse_block(block("q1: a").replace("2026-12-08T14:03:00+03:00", copied))
    assert parse_block(block("q1: a").replace("+03:00", "Z")).copied == "2026-12-08T14:03:00Z"


def test_lone_surrogate_in_own_is_a_block_error():
    with pytest.raises(BlockError):
        parse_block(block('q1: own="\\ud800"'))


def test_previous_is_never_overwritten():
    h = "0a1b2c3d4e5f"
    first, _ = merge(None, parse_block(block("q1: a", h=h)))
    second, _ = merge(first, parse_block(block("q1: b")))
    third, _ = merge(second, parse_block(block("q1: b", h=h)))
    fourth, _ = merge(third, parse_block(block("q1: a")))
    assert dict(fourth.previous["r1-" + h]) == {"q1": Answer("a", None)}
    assert dict(fourth.previous["r1-" + h + "~2"]) == {"q1": Answer("b", None)}
    assert dict(fourth.previous["r1-" + H]) == {"q1": Answer("b", None)}


def test_closed_keys_are_quoted_and_round_trip(tmp_path: Path):
    ans, _ = merge(None, parse_block(block("q1: a")))
    closed = replace(close(ans, 'a "quoted" note', date(2026, 12, 9)), closed={"date": "2026-12-09", "a b": "c\nd"})
    p = tmp_path / "answers.toml"
    p.write_text(dump_answers(closed), encoding="utf-8")
    assert load_answers(p) == closed


def test_a_dash_line_for_a_target_the_spec_lacks_is_refused():
    msgs = [str(m) for m in check_block(parse_block(block("q1: —", "q2.a: —", "q9: —")), SPEC)]
    assert len(msgs) == 1 and "q9" in msgs[0]


def test_nbsp_is_taken_in_the_header_and_copied_lines():
    text = block("q1: —", "q2.a: —").replace("proofsheet-v1 ", "proofsheet-v1 ").replace(
        "copied ", "copied ")
    assert " " in text
    assert check_block(parse_block(text), SPEC) == []
