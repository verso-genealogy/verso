"""The round trip: build the fixture sheet, answer it as the page would, take the block with `answers`."""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import tomllib
from typing import Any
from pathlib import Path

import pytest

pytest.importorskip("PIL")

from tests.ru.proofsheet.fixture import BIRTHS, World, block_for, mini_world
from verso.core.proofsheet import page
from verso.core.scans.cli import main

SPEC = '''
schema = "proofsheet-v1"
id = "toy"
rev = 1
title = "t"
date = "2026-12-08"

[[question]]
id = "q1"
kind = "reading"
title = "t"
ask = "a"
pro = "p"
con = "c"
[[question.fact]]
label = "now"
role = "current"
text = "x"
[[question.fact]]
label = "new"
role = "proposed"
text = "y"
[[question.option]]
key = "a"
text = "как предлагается"
[[question.option]]
key = "b"
text = "как сейчас"
[[question.crop]]
kind = "record"
record = "{record}/m5"
caption = "{caption}"

[[question]]
id = "q2"
kind = "fold"
title = "t"
ask = "a"
pro = "p"
none_found = true
[[question.part]]
key = "a"
text = "один"
[[question.part]]
key = "b"
text = "два"
'''


def write_spec(world: World, caption: str = "c") -> Path:
    path = world.village / "proofsheets" / "toy" / "spec.toml"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(SPEC.format(record=BIRTHS, caption=caption), encoding="utf-8")
    return path


def build(world: World, spec: Path, out: Path) -> dict[str, object]:
    assert main(["proofsheet", "build", str(spec), "--frames", str(world.frames), "--out", str(out)]) == 0
    html = (out / "index.html").read_text(encoding="utf-8")
    m = re.search(r'<script type="application/json" id="proofsheet-data">(.*?)</script>', html, re.S)
    assert m
    return json.loads(m.group(1))


@pytest.fixture
def world(tmp_path: Path) -> World:
    return mini_world(tmp_path)


def take(spec: Path, block: str, *extra: str) -> int:
    path = spec.parent / "block.txt"
    path.write_text(block, encoding="utf-8")
    return main(["proofsheet", "answers", str(spec), "--from", str(path), *extra])


def test_build_answer_take_round_trip(world: World, tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    spec = write_spec(world)
    data = build(world, spec, tmp_path / "out")
    assert data["targets"] == ["q1", "q2.a", "q2.b"]
    block = block_for(data, {"q1": ("b", None), "q2.b": ("no", "только если «в 1911» \"так\"\nи ещё")})
    capsys.readouterr()
    assert take(spec, block) == 0
    toml = tomllib.loads((spec.parent / "answers.toml").read_text(encoding="utf-8"))
    assert toml["sheet"] == "toy"
    assert toml["answers"]["q1"] == {"key": "b"}
    assert toml["answers"]["q2.b"] == {"key": "no", "own": "только если «в 1911» \"так\"\nи ещё"}
    assert "q2.a" not in toml["answers"]
    capsys.readouterr()
    assert main(["proofsheet", "answers", str(spec), "--show"]) == 0
    lines = capsys.readouterr().out.splitlines()
    assert [ln.split()[0] for ln in lines] == ["q1", "q2.a", "q2.b"]
    assert lines[0].startswith("q1  b («как сейчас»)")
    assert lines[1] == "q2.a  —"
    assert lines[2].startswith("q2.b  no («") and "  own: «только если" in lines[2] and "\\nи ещё»" in lines[2]


def test_answers_that_cannot_be_written_exit_2(world: World, tmp_path: Path, capsys: pytest.CaptureFixture[str],
                                               monkeypatch: pytest.MonkeyPatch):
    spec = write_spec(world)
    block = block_for(build(world, spec, tmp_path / "out"), {"q1": ("a", None)})
    real = Path.write_text

    def refuse(self: Path, *args: Any, **kwargs: Any) -> int:
        if self.name == "answers.toml":
            raise PermissionError(13, "Permission denied", str(self))
        return real(self, *args, **kwargs)

    monkeypatch.setattr(Path, "write_text", refuse)
    capsys.readouterr()
    assert take(spec, block) == 2
    err = capsys.readouterr().err
    assert "Permission denied" in err and "Traceback" not in err


def test_block_from_stdin(world: World, tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    import io
    spec = write_spec(world)
    data = build(world, spec, tmp_path / "out")
    monkeypatch.setattr("sys.stdin", io.StringIO(block_for(data, {"q1": ("a", None)})))
    assert main(["proofsheet", "answers", str(spec)]) == 0
    assert (spec.parent / "answers.toml").is_file()


@pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")
def test_page_script_writes_the_same_block(world: World, tmp_path: Path):
    spec = write_spec(world)
    data = build(world, spec, tmp_path / "out")
    choices = {"q1": ("a", 'своё "слово" \\ и nbsp\u2028 и\nперенос'), "q2.a": ("yes", None),
               "q2.b": (None, "  только слово  ")}
    state = {t: {"key": k, "own": o} for t, (k, o) in choices.items()}
    page_js = Path(page.__file__).parent / "assets" / "page.js"
    assert page_js.is_file()
    script = ("const g = require(process.argv[1]); const d = JSON.parse(process.argv[2]);"
              "process.stdout.write(g.proofsheet.formatBlock(d, JSON.parse(process.argv[3]), 'COPIED'));")
    done = subprocess.run(["node", "-e", script, str(page_js), json.dumps(data), json.dumps(state)],
                          capture_output=True, text=True, check=True)
    expected = block_for(data, choices, copied="COPIED")
    assert done.stdout == expected


def test_rebuilt_spec_refuses_old_block(world: World, tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    spec = write_spec(world)
    old = block_for(build(world, spec, tmp_path / "out1"), {"q1": ("a", None)})
    new_data = build(world, write_spec(world, caption="другая подпись"), tmp_path / "out2")
    capsys.readouterr()
    assert take(spec, old) == 1
    err = capsys.readouterr().err
    assert str(new_data["hash"]) in err
    assert not (spec.parent / "answers.toml").exists()


def test_unknown_key_refused_nothing_written(world: World, tmp_path: Path):
    spec = write_spec(world)
    data = build(world, spec, tmp_path / "out")
    assert take(spec, block_for(data, {"q1": ("zzz", None)})) == 1
    assert not (spec.parent / "answers.toml").exists()


def test_close(world: World, tmp_path: Path):
    spec = write_spec(world)
    data = build(world, spec, tmp_path / "out")
    assert main(["proofsheet", "answers", str(spec), "--close", "x"]) == 1   # nothing taken yet
    assert take(spec, block_for(data, {"q1": ("a", None)})) == 0
    assert main(["proofsheet", "answers", str(spec), "--close", "applied in DSL"]) == 0
    toml = tomllib.loads((spec.parent / "answers.toml").read_text(encoding="utf-8"))
    assert toml["closed"]["note"] == "applied in DSL"
    assert toml["closed"]["date"]
    assert toml["answers"]["q1"] == {"key": "a"}
