from __future__ import annotations

from pathlib import Path

import pytest

from tests.ru.proofsheet.fixture import BIRTHS, World, mini_world
from verso.core.scans.cli import main, subcommands

SPEC = '''
schema = "proofsheet-v1"
id = "toy"
rev = 1
title = "t"
date = "2026-12-08"
[[question]]
id = "q1"
kind = "fold"
title = "t"
ask = "a"
pro = "p"
none_found = true
[[question.crop]]
kind = "record"
record = "{record}"
caption = "c"
'''


def write_spec(world: World, record: str) -> Path:
    """The spec where the data keeps it: `<village>/proofsheets/<id>/spec.toml`."""
    path = world.village / "proofsheets" / "toy" / "spec.toml"
    path.parent.mkdir(parents=True)
    path.write_text(SPEC.format(record=record), encoding="utf-8")
    return path


@pytest.fixture
def mini(tmp_path: Path) -> World:
    return mini_world(tmp_path)


def test_proofsheet_is_a_scans_subcommand():
    assert subcommands()["proofsheet"] == "verso.ru.proofsheet.cli"


def test_check_cli_exit_codes(mini: World, tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    clean = write_spec(mini, f"{BIRTHS}/m5")
    assert main(["proofsheet", "check", str(clean), "--frames", str(mini.frames)]) == 0
    out = capsys.readouterr().out
    assert out.strip().splitlines()[-1] == "вопросов: 1, изображений: 2, отказов: 0, предупреждений: 1"

    clean.write_text(SPEC.format(record=f"{BIRTHS}/f5"), encoding="utf-8")
    assert main(["proofsheet", "check", str(clean), "--frames", str(mini.frames)]) == 1
    out = capsys.readouterr().out
    assert any(line.startswith("C5 q1.crop[1]: ") for line in out.splitlines())

    bad = tmp_path / "bad.toml"
    bad.write_text("schema = [", encoding="utf-8")
    assert main(["proofsheet", "check", str(bad)]) == 2
    assert main(["proofsheet", "check", str(tmp_path / "missing.toml")]) == 2

    unknown = tmp_path / "elsewhere" / "spec.toml"
    unknown.parent.mkdir()
    unknown.write_text(SPEC.format(record=f"{BIRTHS}/m999"), encoding="utf-8")
    assert main(["proofsheet", "check", str(unknown), "--structure"]) == 0
    assert capsys.readouterr().out.strip().splitlines()[-1].startswith("вопросов: 1, изображений: 1")


def test_check_names_village_and_records_outright(mini: World, tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    spec = tmp_path / "loose" / "spec.toml"
    spec.parent.mkdir()
    spec.write_text(SPEC.format(record=f"{BIRTHS}/m999"), encoding="utf-8")
    assert main(["proofsheet", "check", str(spec)]) == 2               # no village to be found
    capsys.readouterr()
    assert main(["proofsheet", "check", str(spec), "--village", str(mini.village), "--records",
                 str(mini.records), "--frames", str(mini.frames)]) == 1
    assert "C2 q1.crop[1]: " in capsys.readouterr().out
    assert main(["proofsheet", "check", str(spec), "--village", str(mini.village), "--records",
                 str(tmp_path / "no-export")]) == 2


def test_c1_spec_exits_1(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    spec = tmp_path / "spec.toml"
    spec.write_text(SPEC.format(record="x").replace('kind = "record"', 'kind = "file"'), encoding="utf-8")
    assert main(["proofsheet", "check", str(spec), "--structure"]) == 1
    assert "C1 q1.crop[1]: " in capsys.readouterr().out


def test_hints_are_filled_in_the_output(mini: World, capsys: pytest.CaptureFixture[str]):
    spec = write_spec(mini, f"{BIRTHS}/m5")
    empty = mini.frames.parent / "empty"
    empty.mkdir()
    assert main(["proofsheet", "check", str(spec), "--frames", str(empty),
                 "--export-hint", "export '{album}' into '{dir}'"]) == 1
    assert f"export 'Хлестаковка 1900' into '{empty / 'Хлестаковка 1900'}'" in capsys.readouterr().out


def test_build_of_no_spec_and_answers_not_yet(tmp_path: Path):
    assert main(["proofsheet", "build", str(tmp_path / "spec.toml"), "--frames", str(tmp_path)]) == 2
    with pytest.raises(SystemExit):                                   # --frames: a build cuts from the frames
        main(["proofsheet", "build", str(tmp_path / "spec.toml")])
    assert main(["proofsheet", "answers", str(tmp_path / "spec.toml")]) == 2


def test_village_scans_toml_not_toml_exits_2(mini: World, capsys: pytest.CaptureFixture[str]):
    spec = write_spec(mini, f"{BIRTHS}/m5")
    (mini.village / "scans.toml").write_text("[album.", encoding="utf-8")
    assert main(["proofsheet", "check", str(spec), "--village", str(mini.village), "--frames", str(mini.frames)]) == 2
    assert "scans.toml" in capsys.readouterr().err


def test_a_corrupt_records_export_exits_2(mini: World, capsys: pytest.CaptureFixture[str]):
    spec = write_spec(mini, f"{BIRTHS}/m5")
    next(mini.records.glob("*/*/*.json")).write_text("{not json", encoding="utf-8")
    assert main(["proofsheet", "check", str(spec), "--frames", str(mini.frames)]) == 2
    assert "Traceback" not in capsys.readouterr().err
