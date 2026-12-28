"""Which proofsheets offer the pre-reform letters (`verso.ru.proofsheet.letters`): the years of the records decide."""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
from dataclasses import replace
from html import unescape
from pathlib import Path

import pytest

pytest.importorskip("PIL")

from tests.ru.proofsheet.fixture import BIRTHS, mini_world
from tests.ru.proofsheet.test_example import EXAMPLE
from tests.ru.site.test_search_browser import _chrome
from verso.core.proofsheet.page import render_page
from verso.core.proofsheet.spec import Crop, Spec, load_spec
from verso.core.scans.cli import main
from verso.ru.proofsheet.kinds import CROP_KINDS
from verso.ru.proofsheet.letters import LETTERS, letters_for
from verso.ru.proofsheet.plan import CropPlan
from verso.ru.proofsheet.records import RecordIndex, RecordRef


def example() -> Spec:
    spec, findings = load_spec(EXAMPLE, CROP_KINDS)
    assert spec is not None and findings == []
    return spec


def unquoted() -> Spec:
    """The example with its facts, and so its quotes, taken away."""
    spec = example()
    return replace(spec, questions=tuple(replace(q, facts=()) for q in spec.questions))


def plan_of(year: int | None) -> CropPlan:
    ref = RecordRef("", "Хлестаковка", "1-2-3", year, "birth", 1, 1, "м", None, None)
    return CropPlan("q1", 1, Crop("record", "c"), "a", ("1",), None, 0.0, "remembered", 1.0, ref=ref)


@pytest.mark.parametrize(("years", "offered"), [
    ([1843], True), ([1918], True), ([1921], True),   # the old letters outlived the reform by some years
    ([1922], False), ([1924, 1926], False),
    ([1900, 1926], True),                             # one old book is enough
    ([None, 1926], True), ([], True),                 # no year said
])
def test_the_years_of_the_records_decide(years: list[int | None], offered: bool):
    assert letters_for(unquoted(), [plan_of(y) for y in years], None) == (LETTERS if offered else ())


def test_a_quote_and_a_mark_say_their_record_s_year(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    world = mini_world(tmp_path)
    records = RecordIndex.load(world.records, world.village.name)
    assert letters_for(example(), [plan_of(1926)], records) == LETTERS   # the example quotes records of 1900

    leaf = replace(plan_of(None), ref=None, crop=Crop("page", "c", params={"marks": [{"record": f"{BIRTHS}/m5"}]}))
    assert letters_for(unquoted(), [plan_of(1926), leaf], records) == LETTERS
    m5 = records.get(f"{BIRTHS}/m5")
    assert m5 is not None
    late = replace(m5, year=1926)

    def get(_id: str) -> RecordRef:
        return late

    monkeypatch.setattr(records, "get", get)
    assert letters_for(unquoted(), [plan_of(1926), leaf], records) == ()


def test_a_crop_of_no_record_says_no_year():
    leaf = replace(plan_of(None), ref=None, crop=Crop("page", "c"))
    assert letters_for(unquoted(), [plan_of(1926), leaf], None) == LETTERS


def test_a_built_page_carries_the_letters(tmp_path: Path):
    world = mini_world(tmp_path)
    spec = world.village / "proofsheets" / "toy-1900-godparents" / "spec.toml"
    spec.parent.mkdir(parents=True)
    shutil.copy(EXAMPLE, spec)
    assert main(["proofsheet", "build", str(spec), "--frames", str(world.frames), "--out", str(tmp_path / "out")]) == 0
    html = (tmp_path / "out" / "index.html").read_text(encoding="utf-8")
    found = re.search(r'id="proofsheet-data">(.*?)</script>', html, re.S)
    assert found and "".join(x["letter"] for x in json.loads(found.group(1))["letters"]) == "ѣіѳѯѵ"


# Run in the built page: what the page's own listeners are given by a mouse and a keyboard, and what comes of it.
DRIVE = """
const out = {}, own = (q) => document.querySelector(`[data-own="${q}"]`), tile = () => document.getElementById("letters");
const press = (n, more) => { const e = new MouseEvent("mousedown", {bubbles: true, cancelable: true, ...more});
  tile().querySelectorAll("button")[n].dispatchEvent(e); return e.defaultPrevented; };
const key = (code, more) => document.activeElement.dispatchEvent(
  new KeyboardEvent("keydown", {code, bubbles: true, cancelable: true, ...more}));
const field = own("q1");
out.before = tile() === null;
field.focus();
field.value = "едоръ Матвxxвъ"; field.setSelectionRange(0, 0);
out.refused = press(2, {shiftKey: true});
out.caret = [field.selectionStart, field.selectionEnd];
field.setSelectionRange(11, 13); press(0);
field.setSelectionRange(field.value.length, field.value.length);
key("KeyB", {altKey: true}); key("KeyB", {altKey: true, shiftKey: true}); key("KeyB", {altKey: true, ctrlKey: true});
out.focus = document.activeElement === field;
out.value = field.value;
out.shown = !tile().hidden;
own("q2.a").focus(); press(4);
out.second = own("q2.a").value;
own("q2.a").blur(); out.gone = tile().hidden;
out.kept = Object.keys(localStorage).sort().map((k) => [k.split(":").at(-1), JSON.parse(localStorage[k])]);
document.body.dataset.out = JSON.stringify(out);
"""


def test_the_tile_types_at_the_caret_and_keeps_the_focus(tmp_path: Path):
    chrome = _chrome()
    if chrome is None:
        assert not os.environ.get("CI"), "CI has a Chrome"
        pytest.skip("no Chrome")
    page = tmp_path / "index.html"
    html = render_page(example(), {}, {}, LETTERS)
    page.write_text(html.replace("</body>", f"<script>{{{DRIVE}}}</script></body>"), encoding="utf-8")
    dom = subprocess.run([chrome, "--headless", "--no-sandbox", "--disable-gpu", f"--user-data-dir={tmp_path / 'profile'}",
                          "--dump-dom", page.as_uri()], capture_output=True, text=True, timeout=60, check=True).stdout
    found = re.search(r'data-out="([^"]*)"', dom)
    assert found, dom[-2000:]
    out = json.loads(unescape(found.group(1)))
    assert out["before"] and out["refused"] and out["focus"] and out["shown"] and out["gone"]
    assert out["caret"] == [1, 1]
    assert out["value"] == "Ѳедоръ МатвѣвъіІ" and out["second"] == "ѵ"
    assert out["kept"] == [["q1", {"key": None, "own": out["value"]}], ["q2.a", {"key": None, "own": "ѵ"}]]
