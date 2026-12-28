"""Tests of verso.core.proofsheet.page: one file, nothing outside it, every target answerable."""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import tomllib
from typing import Any
from pathlib import Path

import pytest

from tests.core.proofsheet.test_spec import EXAMPLE, KINDS
from verso.core import i18n, proofsheet
from verso.core.messages import t
from verso.core.proofsheet.page import Image, Letter, Quote, QuoteKey, _json_for_script, quote_key, render_page
from verso.core.proofsheet.spec import Spec, parse_spec

M5 = "r1:Хлестаковка/755-473-169/1900/birth/m5"
M2 = "r1:Хлестаковка/755-473-169/1900/birth/m2"
M8 = "r1:Хлестаковка/755-473-169/1900/birth/m8"


def spec_of(text: str = EXAMPLE) -> Spec:
    spec, findings = parse_spec(tomllib.loads(text), KINDS)
    assert spec is not None and findings == []
    return spec


def quotes_of(spec: Spec) -> dict[QuoteKey, tuple[Quote, ...]]:
    """Each quoting fact's quotes, one a record, as `verso scans proofsheet build` hands them."""
    return {quote_key(f): tuple(Quote(f"№ {i[-2:]}, 1900", (("child", "Ivan"),)) for i in f.quote)
            for q in spec.questions for f in q.facts if f.quote}


def images(**extra: list[Image]) -> dict[str, list[Image]]:
    out: dict[str, list[Image]] = {
        "n1": [Image("crops/n01-01-frame7.jpg", "кадр 7", "page", None, False, None)],
        "q1": [Image("crops/q01-01-frame7.jpg", "№ м5", "remembered", "proposed", False, None),
               Image("crops/q01-02-frame8.jpg", "№ м5 (2)", "row-guess", None, False, None)],
        "q2": [Image("crops/q02-01-frame7.jpg", "№ м2", "remembered", None, False, "pair"),
               Image("crops/q02-02-frame8.jpg", "№ м8", "remembered", None, False, "pair")],
        "q2.more1": [Image("crops/q02-03-frame9.jpg", "кадр 9", "page", None, False, None)],
    }
    out.update(extra)
    return out


def render(spec: Spec | None = None, imgs: dict[str, list[Image]] | None = None) -> str:
    spec = spec or spec_of()
    return render_page(spec, imgs if imgs is not None else images(), quotes_of(spec))


def data_block(html: str) -> tuple[str, dict[str, Any]]:
    m = re.search(r'<script type="application/json" id="proofsheet-data">(.*?)</script>', html, re.S)
    assert m
    return m.group(1), json.loads(m.group(1))


def test_page_has_no_external_reference():
    html = render()
    assert "http://" not in html and "https://" not in html and "@import" not in html and "<link" not in html
    assert not re.search(r"""(?:src|href)\s*=\s*["']?//""", html)
    assert ('<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; img-src \'self\' file:; '
            'style-src \'unsafe-inline\'; script-src \'unsafe-inline\'">') in html
    srcs = re.findall(r'src="([^"]+)"', html)
    assert srcs and all(s.startswith("crops/") for s in srcs)


def page_style() -> str:
    m = re.search(r"<style>(.*?)</style>", render(), re.S)
    assert m
    return re.sub(r"/\*.*?\*/", "", m.group(1), flags=re.S)


def colours(style: str) -> dict[str, tuple[str, str]]:
    """The page's named colours: name -> (light, dark)."""
    return {n: (a, b) for n, a, b in re.findall(r"--ps-([\w-]+):light-dark\((#\w+),(#\w+)\)", style)}


def contrast(a: str, b: str) -> float:
    """WCAG's contrast of two `#rgb` or `#rrggbb` colours."""
    def luminance(colour: str) -> float:
        digits = colour[1:]
        if len(digits) == 3:
            digits = "".join(2 * d for d in digits)
        parts = [int(digits[k:k + 2], 16) / 255 for k in (0, 2, 4)]
        r, g, b = (p / 12.92 if p <= 0.04045 else ((p + 0.055) / 1.055) ** 2.4 for p in parts)
        return 0.2126 * r + 0.7152 * g + 0.0722 * b
    high, low = sorted((luminance(a), luminance(b)), reverse=True)
    return (high + 0.05) / (low + 0.05)


def test_page_follows_the_theme_and_names_its_ground():
    """The system's theme, or a viewer's: the ground and the text turn together and outrank a viewer's own."""
    style = page_style()
    root = re.search(r"^:root\{(.*?)\}", style, re.M | re.S)
    assert root and "color-scheme:light dark;background:var(--ps-ground)!important" in root.group(1)
    body = re.search(r"^:root body\{(.*?)\}", style, re.M)
    assert body and {"background:var(--ps-ground)!important", "color:var(--ps-text)!important"} <= set(body.group(1).split(";"))
    for theme in ("light", "dark"):
        assert f":root[data-theme={theme}]{{color-scheme:{theme}}}" in style
    assert "@media print{:root:root{color-scheme:light!important}}" in style


def test_every_colour_has_both_themes():
    """A colour written outside the pairs would stay as it is when the theme turns."""
    style = page_style()
    assert set(re.findall(r"var\(--([\w-]+)\)", style)) == {f"ps-{name}" for name in colours(style)}
    rules = re.sub(r"--[\w-]+:light-dark\([^)]*\);?", "", style)
    for prop, value in re.findall(r"([\w-]*(?:color|background|border[\w-]*))\s*:\s*([^;}]+)", rules):
        if prop in ("color-scheme", "border-radius", "border-collapse"):
            continue
        rest = re.sub(r"var\(--ps-[\w-]+\)|!important|\b\d+px\b|\bsolid\b|\bnone\b|\b0\b", "", value).strip()
        assert not rest, (prop, value)


def test_the_light_theme_is_as_the_sheets_were():
    assert {name: light for name, (light, _) in colours(page_style()).items()} == {
        "ground": "#fff", "text": "#222", "soft": "#555", "faint": "#777", "link": "#456", "clear": "#789",
        "hint": "#757575", "rule": "#ddd", "line": "#ccc", "frame": "#bbb", "head": "#eee", "panel": "#f6f6f6",
        "red": "#c0392b", "red-bg": "#fdeeee", "green": "#2a9d4b", "green-bg": "#eef8ee",
        "gold": "#e0b000", "gold-bg": "#fff7d6"}


def test_a_crop_keeps_the_colours_of_the_scan():
    style = page_style()
    assert not re.search(r"filter|blend", style)
    faded = re.findall(r"([^{}]+)\{[^{}]*opacity", style)
    assert [selector.strip() for selector in faded] == ["textarea::placeholder"]


def test_text_is_readable_in_the_dark():
    pairs = {name: dark for name, (_, dark) in colours(page_style()).items()}
    for ink, grounds in {"text": ("ground", "head", "panel", "red-bg", "green-bg", "gold-bg"), "soft": ("ground", "head"),
                         "faint": ("ground",), "link": ("ground", "head"), "clear": ("panel",), "green": ("panel",),
                         "hint": ("panel",)}.items():
        for ground in grounds:
            assert contrast(pairs[ink], pairs[ground]) >= 4.5, (ink, ground)
    for mark, ground in (("red", "red-bg"), ("green", "green-bg"), ("gold", "gold-bg"), ("red", "ground"), ("green", "ground")):
        assert contrast(pairs[mark], pairs[ground]) >= 3, (mark, ground)


def test_storage_key_carries_hash():
    spec = spec_of()
    _, data = data_block(render(spec))
    assert {k: data[k] for k in ("id", "rev", "hash", "targets")} == {
        "id": spec.id, "rev": spec.rev, "hash": spec.hash, "targets": list(spec.targets())}
    assert spec.id in render() and spec.hash in render()


def test_every_target_has_an_answer_control():
    spec = spec_of()
    html = render(spec)
    for target in spec.targets():
        radios = re.findall(rf'<input type="radio" name="{re.escape(target)}" value="([^"]+)"', html)
        assert radios == [o.key for o in spec.options_for(target)]
        assert html.count(f'data-own="{target}"') == 1  # own = true by default
    no_own = spec_of(EXAMPLE.replace('ask = "Какое чтение записать?"', 'ask = "x"\nown = false'))
    assert 'data-own="q1"' not in render(no_own)


def test_option_less_free_question_has_one_textarea():
    free = spec_of(EXAMPLE.replace('kind = "reading"', 'kind = "free"', 1)
                   .replace('[[question.option]]\nkey = "a"\ntext = "как предлагается"\nrecommended = true\n', '')
                   .replace('[[question.option]]\nkey = "b"\ntext = "как сейчас"\n', ''))
    html = render(free)
    assert 'name="q1"' not in html and html.count('data-own="q1"') == 1


def test_images_grouped_collapsed_and_guessed():
    html = render()
    row = re.search(r'<div class="row">(.*?)</div>\s*(?=<(?:details|p|div class="(?:pro|con|ask))|<h2)', html, re.S)
    assert row and row.group(1).count("<figure") == 2 and "q02-01" in row.group(1) and "q02-02" in row.group(1)
    guessed = str(t("proofsheet.page.guessed"))
    assert re.search(rf"№ м5 \(2\)[^<]*<i>{guessed}</i>", html)
    plain = re.search(r"<figure.*?q01-01.*?</figure>", html, re.S)
    assert plain and guessed not in plain.group(0)
    hidden = images(q1=[Image("crops/q01-01-x.jpg", "old crop", "remembered", None, True, None)])
    html = render(imgs=hidden)
    assert re.search(r"<details><summary>old crop</summary>\s*<figure.*?q01-01-x.*?</details>", html, re.S)


def test_a_collapsed_image_inside_a_group_is_folded_within_the_row():
    grouped = images(q1=[Image("crops/q01-01-x.jpg", "kept open", "remembered", None, False, "pair"),
                         Image("crops/q01-02-x.jpg", "folded", "remembered", None, True, "pair")])
    html = render(imgs=grouped)
    row = re.search(r'<div class="row">(.*?)</div>\s*(?=<)', html, re.S)
    assert row and row.group(1).count("<figure") == 2
    assert re.search(r"<details><summary>folded</summary>\s*<figure[^>]*><img src=\"crops/q01-02-x.jpg\"", row.group(1))
    assert "<details><summary>kept open" not in row.group(1)


def test_more_is_one_details_with_text_and_images():
    html = render()
    m = re.search(r"<details class=\"more\"><summary>Для сравнения[^<]*</summary>(.*?)</details>", html, re.S)
    assert m and "Соседние записи" in m.group(1) and "q02-03-frame9" in m.group(1)


def test_role_tints_and_quotes():
    html = render()
    assert 'class="current"' in html and 'class="proposed"' in html
    assert "№ m5, 1900" in html and "child: Ivan" in html
    assert "№ m2, 1900; " not in html  # no stray join of different records' lines
    assert "figure class=\"proposed\"" in html


def test_two_facts_quoting_one_record_for_other_roles_keep_their_own_lines():
    spec = spec_of(EXAMPLE.replace('label = "Записи"', f'''label = "Младенец"
quote = ["{M5}"]
roles = ["child"]
[[question.fact]]
label = "Отец"
quote = ["{M5}"]
roles = ["father"]
[[question.fact]]
label = "Записи"'''))
    child, father = (f for q in spec.questions for f in q.facts if f.label in ("Младенец", "Отец"))
    quotes = {quote_key(child): (Quote("№ m5, 1900", (("child", "Ivan"),)),),
              quote_key(father): (Quote("№ m5, 1900", (("father", "Petr"),)),)}
    html = render_page(spec, images(), quotes)
    assert re.search(r"<th>Младенец</th><td><div>№ m5, 1900 — child: Ivan</div>", html)
    assert re.search(r"<th>Отец</th><td><div>№ m5, 1900 — father: Petr</div>", html)


def test_header_notes_outro_case():
    html = render()
    assert "755-473-169" in html and "Ответы можно и просто написать в чат." in html
    assert "Где запись" in html and "<h2>1. " in html and "<h2>2. " in html
    assert str(t("proofsheet.page.none_found")) in html


@pytest.mark.parametrize("lang", ["en", "ru"])
def test_interface_text_in_both_languages(lang: str):
    with i18n.use(lang):
        html = render()
        copy = str(t("proofsheet.page.copy"))
        for key in ("pro", "ask", "recommended", "none_found"):
            assert str(t(f"proofsheet.page.{key}")) in html
    assert f">{copy}</button>" in html and f'lang="{lang}"' in html
    _, data = data_block(html)
    with i18n.use(lang):
        assert data["ui"]["failed"] == str(t("proofsheet.page.failed"))


def test_languages_differ():
    with i18n.use("en"):
        en = render()
    with i18n.use("ru"):
        ru = render()
    assert "Copy answers" in en and "Скопировать ответы" in ru


def test_script_closing_tag_in_prose_cannot_break_out():
    evil = EXAMPLE.replace('title = "№ м5: имя младенца"', 'title = "</script><b>\u2028\u2029"').replace(
        'title = "Где запись"', 'title = "<!--<script"')
    spec = spec_of(evil)
    html = render(spec)
    raw, data = data_block(html)
    assert not any(c in raw for c in "<>&\u2028\u2029")
    assert data["id"] == spec.id
    assert "</script><b>" not in html and "&lt;/script&gt;&lt;b&gt;" in html


def test_prose_is_escaped_in_page():
    spec = spec_of(EXAMPLE.replace('con = "Перо смазано."', 'con = "<img src=x onerror=alert(1)> [a](javascript:b)"'))
    html = render(spec)
    assert "<img src=x" not in html and "&lt;img src=x" in html and "<a " not in html


NODE = """
const m = require(process.argv[1]);
const [data, state, iso] = JSON.parse(process.argv[2]);
process.stdout.write(m.proofsheet.formatBlock(data, state, iso));
"""


def format_block(data: dict[str, Any], state: dict[str, Any], iso: str = "2026-12-08T14:03:00+03:00") -> str:
    node = shutil.which("node")
    if node is None:
        pytest.skip("node is not on PATH")
    assert node
    js = Path(proofsheet.__file__ or "").parent / "assets" / "page.js"
    out = subprocess.run([node, "-e", NODE, str(js), json.dumps([data, state, iso])],
                         capture_output=True, text=True, check=True)
    return out.stdout


def test_format_block_by_node():
    data = {"id": "toy", "rev": 2, "hash": "0a1b2c3d4e5f", "targets": ["q1", "q2.a", "q2.b", "q3"]}
    state = {"q1": {"key": "a", "own": None},
             "q2.b": {"key": "no", "own": 'только "если"\nв 1911 \\ г.'},
             "q3": {"key": None, "own": "слово"}}
    block = format_block(data, state)
    lines = block.split("\n")
    assert lines[:2] == ["proofsheet-v1 toy 2 0a1b2c3d4e5f", "copied 2026-12-08T14:03:00+03:00"]
    assert lines[2:5] == ["q1: a", "q2.a: —", 'q2.b: no own="только \\u0022если\\u0022\\nв 1911 \\\\ г."']
    assert lines[5] == 'q3: own="слово"'
    own = lines[4].split(" own=", 1)[1]
    assert own.count('"') == 2 and json.loads(own) == 'только "если"\nв 1911 \\ г.'


def test_own_word_with_line_separators_round_trips():
    word = "a\u2028b\u2029c\u0085d\u00a0e \"q\" \\ \n"
    block = format_block({"id": "t", "rev": 1, "hash": "0" * 12, "targets": ["q1"]}, {"q1": {"key": None, "own": word}})
    assert len(block.splitlines()) == 3 and "\u2028" not in block and "\u00a0" not in block
    own = block.splitlines()[2].split("own=", 1)[1]
    assert json.loads(own) == word


def test_whitespace_only_word_is_unanswered():
    block = format_block({"id": "t", "rev": 1, "hash": "0" * 12, "targets": ["q1"]}, {"q1": {"key": None, "own": " \n "}})
    assert block.splitlines()[2] == "q1: \u2014"


def test_option_caption_summary_take_the_marks():
    spec = spec_of(EXAMPLE.replace('text = "как предлагается"', 'text = "**да** и `код`"')
                   .replace('summary = "Для сравнения — кадр 9 целиком"', 'summary = "**Для** сравнения"'))
    html = render(spec, images(q1=[Image("crops/a.jpg", "**cap** <x>", "page", None, True, None)]))
    assert "<b>да</b> и <code>код</code>" in html and "<summary><b>Для</b> сравнения</summary>" in html
    assert "<figcaption><b>cap</b> &lt;x&gt;</figcaption>" in html and 'alt="**cap** &lt;x&gt;"' in html


def test_json_for_script_has_no_raw_markup():
    value = {"t": "</script><!--  &>"}
    out = _json_for_script(value)
    assert not any(c in out for c in "<>&\u2028\u2029")
    assert json.loads(out) == value


LETTERS = (Letter("ѣ", "KeyT", "е"), Letter("ѵ"))


def test_letters_are_offered_only_where_they_are_given():
    spec = spec_of()
    _, bare = data_block(render(spec))
    assert "letters" not in bare and set(bare["ui"]) == {"copied", "failed"}
    html = render_page(spec, images(), quotes_of(spec), LETTERS)
    _, data = data_block(html)
    assert data["letters"] == [{"letter": "ѣ", "code": "KeyT", "key": "е"}, {"letter": "ѵ", "code": None, "key": None}]
    assert "{ch}" in data["ui"]["insert"] and {"{ch}", "{keys}"} <= set(re.findall(r"{\w+}", data["ui"]["insert_key"]))
    # what the owner's answers are kept and copied by is the same with the letters and without
    assert {k: v for k, v in data.items() if k not in ("letters", "ui")} == {k: v for k, v in bare.items() if k != "ui"}


@pytest.mark.parametrize(("event", "typed"), [
    ({"code": "KeyT", "altKey": True}, "ѣ"),
    ({"code": "KeyT", "altKey": True, "shiftKey": True}, "Ѣ"),
    ({"code": "KeyT"}, None),
    ({"code": "KeyT", "altKey": True, "metaKey": True}, None),
    ({"code": "KeyT", "altKey": True, "ctrlKey": True}, None),   # AltGr
    ({"code": "KeyY", "altKey": True}, None),
    ({"code": "", "altKey": True}, None),                         # a soft keyboard's key has no place
])
def test_alt_types_a_letter_by_the_key_s_place(event: dict[str, Any], typed: str | None):
    node = shutil.which("node")
    if node is None:
        pytest.skip("node is not on PATH")
    js = Path(proofsheet.__file__ or "").parent / "assets" / "page.js"
    letters = [{"letter": x.letter, "code": x.code, "key": x.key} for x in LETTERS]
    out = subprocess.run([node, "-e", "const m = require(process.argv[1]); const [l, e] = JSON.parse(process.argv[2]);"
                          "process.stdout.write(JSON.stringify(m.proofsheet.altLetter(l, e)));", str(js),
                          json.dumps([letters, event])], capture_output=True, text=True, check=True)
    assert json.loads(out.stdout) == typed
