"""The sync reference (`verso/ru/records/sync_reference/*.json`, docs/records-json.md): shipped with the plugin, what the library
makes of each case is what the case says, and the set only grows (`tools/sync_reference.py`)."""
from __future__ import annotations

import copy
import json
from importlib import resources
from pathlib import Path
from typing import Any

import pytest

from tools import release
from tools import sync_reference as reference

_SHIPPED = resources.files("verso.ru.records") / "sync_reference"
CASES = {path.name.removesuffix(".json"): path.read_text(encoding="utf-8")
         for path in sorted(_SHIPPED.iterdir(), key=lambda p: p.name) if path.name.endswith(".json")}


@pytest.mark.parametrize("name", CASES)
def test_the_library_makes_what_the_case_says(name: str):
    case = reference.remade(json.loads(CASES[name]))
    assert reference.text(case) == CASES[name], "make sync-reference write=1, and look at the diff"
    assert reference.wrong(name, case) == []


def test_the_set_holds_every_step_and_the_ways_an_id_left_the_rules_before():
    """A repeat cited by its tag, a card's key that ends in digits, and godparents by sex on a record typed on a page."""
    said = {name: json.loads(text) for name, text in CASES.items()}
    assert {step["op"] for case in said.values() for step in case.get("steps", ())} == set(reference.OPS)
    ids = {rid for case in said.values() for state in (case, *case.get("steps", ()))
           for rid in reference.ids_of(state["expected"])}
    assert any("~май" in rid for rid in ids) and any(rid.endswith("/kartochka_12") for rid in ids)
    typed = [(case, step) for case in said.values() for step in case.get("steps", ()) if step["op"] == "create"]
    assert any(case["roles_by_sex"] and f"{step['record']}/godfather" in json.dumps(step["expected"], ensure_ascii=False)
               for case, step in typed)


def _case() -> dict[str, Any]:
    return json.loads(CASES["repeats-tagged-numberless"])


def test_a_step_that_does_another_thing_than_it_says_is_named():
    case = _case()
    case["steps"][0]["record"] = "r1:Маниловка/47-9-755/1900/birth/m_7"
    assert reference.wrong("x", case) == ["x, шаг 1: remove — записи до и после шага с ним не сходятся"]
    case = _case()
    left = case["steps"][0]["expected"]["1900/births.py"][0]["records"][0]
    left["written"]["birth_day"] = {"another": "day"}       # the step rewrites a record it does not name
    assert reference.wrong("x", case) == ["x, шаг 1: remove — записи до и после шага с ним не сходятся"]
    case["steps"][0] = {**case["steps"][0], "op": "drop"}
    assert [line.split(" — ")[0] for line in reference.wrong("x", case)] == ["x, шаг 1: op drop с ключами record"]


def test_the_set_only_grows_and_a_moved_case_is_named():
    old = _case()
    longer, rewritten, moved = (copy.deepcopy(old) for _ in range(3))
    longer["steps"].append(copy.deepcopy(old["steps"][0]))
    longer["about"] = "said better"
    rewritten["files"]["1900/births.py"][0] += "  # another"
    moved["steps"][0]["expected"]["1900/births.py"][0]["records"][0]["id"] += "x"
    assert reference.against({"a": old}, {"a": longer, "b": old}) == ([], [])
    assert reference.against({"a": old}, {"a": moved}) == ([], ["a"])
    lost, _ = reference.against({"a": old, "b": old}, {"a": rewritten})
    assert [line.split(":")[0] for line in lost] == ["a", "b"]
    assert reference.against({"a": longer}, {"a": old})[0]


@pytest.mark.parametrize("fragment, waited, said", [
    (None, None, False), ("Sync rules changed: b.", None, True), ("Sync rules changed: a, b.", "Sync rules changed: a.", True),
    ("Sync rules changed: a.", "Sync rules changed: a.", False)], ids=["none", "new", "changed", "of-another-change"])
def test_a_moved_case_asks_for_its_line_of_the_changelog(
        fragment: str | None, waited: str | None, said: bool, tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str]):
    """A line of its own: one that waited there at the base already says another change."""
    name = "repeats-tagged-numberless"
    before = _case()
    before["expected"]["1900/births.py"][0]["records"][0]["id"] += "x"
    found: list[release.Fragment] = []
    if fragment is not None:
        (tmp_path / "x.sync.md").write_text(fragment, encoding="utf-8")
        found.append(release.Fragment(tmp_path / "x.sync.md", "x", release.SYNC))

    def at(_rev: str, directory: Path, _suffix: str) -> dict[str, str]:
        if directory == reference.CASES:
            return {f"{name}.json": reference.text(before)}
        return {} if waited is None else {"x.sync.md": waited}
    monkeypatch.setattr(reference, "committed", lambda: {name: _case()})
    monkeypatch.setattr(reference, "_at", at)
    waiting = (found, list[str]())
    monkeypatch.setattr(release, "fragments", lambda: waiting)
    assert reference.main(["--base", "main"]) == (0 if said else 1)
    assert ("changelog.d/<имя>.sync.md" in capsys.readouterr().out) is not said
