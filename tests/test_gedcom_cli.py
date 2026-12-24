"""`verso export-gedcom`: the command over records JSON — a folder (`--records`) or a village's workspace export
(`--village`) — its exit codes, what it prints, the golden files of the invented rich fixture, and that no DSL is
executed.

Regenerate the golden files with `VERSO_GOLDEN=update pytest tests/test_gedcom_cli.py`."""
from __future__ import annotations

import json
import os
import shutil
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

import village_fixture
from test_gedcom_projection import VILLAGE, _rich_files
from verso.core.pipeline import load, records
from verso.core.pipeline.records import export_village
from verso.core.targets.gedcom import Checked, Warned
from verso.ru.cli import export_gedcom
from verso.ru.gedcom import GedcomOptions, project, projection
from verso.ru.messages import t

GOLDEN = Path(__file__).parent / "golden" / "gedcom"
GOLDEN_NAMES = {"5.5.1": "fixture-551.ged", "7": "fixture-7.ged"}


def _folder(tmp_path: Path, files: list[tuple[str, dict[str, Any]]], *, index: bool = False,
            name: str = "export") -> Path:
    folder = tmp_path / name
    for rel, node in files:
        target = folder / VILLAGE / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(node, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    if index:
        (folder / VILLAGE / "index.json").write_text("{}\n", encoding="utf-8")
    return folder


def _checked(problems: tuple[str, ...], warnings: tuple[str, ...]) -> Callable[[bytes, str], Checked]:
    def check(data: bytes, standard: str) -> Checked:
        return Checked(problems, tuple(Warned(n, w, f"line {n}: {w}") for n, w in enumerate(warnings, 1)))

    return check


def _run(args: list[str], capsys: pytest.CaptureFixture[str]) -> tuple[int, str, str]:
    code = export_gedcom.main(args)
    out, err = capsys.readouterr()
    return code, out, err


def test_cli_writes_and_counts(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    folder, out = _folder(tmp_path, _rich_files(), index=True), tmp_path / "out" / "tree.ged"
    code, said, _ = _run(["--records", str(folder), "--standard", "7", "--out", str(out)], capsys)
    assert code == 0 and out.is_file()
    p = project(_rich_files(), village=VILLAGE, options=GedcomOptions(standard="7"))
    g = p.gedcom
    assert said.startswith(f"INDI {len(g.individuals)}, FAM {len(g.families)}, SOUR {len(g.sources)}; ")
    assert said.rstrip().endswith(str(p.clergy)) and f" {p.left_out}; " in said
    assert p.left_out > 0 and p.clergy > 0
    assert out.read_bytes().startswith(b"\xef\xbb\xbf0 HEAD")


def test_cli_ai_notes_flag(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    files = _rich_files()
    files[0][1]["ai_note"] = [{"text": "Прочитано по скану.", "anchor": {"to": "file"}}]
    folder, out = _folder(tmp_path, files), tmp_path / "x.ged"
    for flags, there in (([], False), (["--ai-notes"], True)):
        assert _run(["--records", str(folder), "--standard", "5.5.1", *flags, "--out", str(out)], capsys)[0] == 0
        assert ("ИИ: Прочитано по скану." in out.read_text(encoding="utf-8")) is there


def test_cli_patronymic_default_is_the_standards(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    folder, out = _folder(tmp_path, _rich_files()), tmp_path / "x.ged"
    for standard, flags, there in (("5.5.1", [], False), ("5.5.1", ["--patronymic", "both"], True), ("7", [], True)):
        assert _run(["--records", str(folder), "--standard", standard, *flags, "--out", str(out)], capsys)[0] == 0
        assert ("\n2 _PATR " in out.read_text(encoding="utf-8")) is there, (standard, flags)


def test_cli_records_dir_without_index(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    files = _rich_files()
    with_index = _folder(tmp_path, files, index=True, name="a")
    without = _folder(tmp_path, list(reversed(files)), name="b")
    outs = []
    for i, folder in enumerate((with_index, without)):
        outs.append(tmp_path / f"{i}.ged")
        assert _run(["--records", str(folder), "--standard", "5.5.1", "--drafts", "--out", str(outs[-1])], capsys)[0] == 0
    assert outs[0].read_bytes() == outs[1].read_bytes()


def test_cli_two_villages_refused(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    files = _rich_files()
    other = json.loads(json.dumps(files[0][1]))
    other["village"] = "Другая"
    folder = _folder(tmp_path, [*files, ("1851/z.json", other)])
    out = tmp_path / "x.ged"
    code, said, err = _run(["--records", str(folder), "--standard", "7", "--out", str(out)], capsys)
    assert code == 2 and not out.exists() and said == "" and "Другая" in err and VILLAGE in err


def _skip(folder: Path, skipped: dict[str, str]) -> None:
    (folder / VILLAGE / "index.json").write_text(json.dumps({"schema": "records-v1", "skipped": skipped}), encoding="utf-8")


def test_cli_skipped_file_refused_unless_allowed(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    folder, out = _folder(tmp_path, _rich_files()), tmp_path / "x.ged"
    _skip(folder, {"1900/broken.py": "ImportError: no", "1901/mute.py": ""})
    code, said, err = _run(["--records", str(folder), "--standard", "7", "--out", str(out)], capsys)
    assert code == 2 and not out.exists() and said == ""
    assert "1900/broken.py" in err and "ImportError: no" in err and "1901/mute.py" in err
    code, said, err = _run(["--records", str(folder), "--standard", "7", "--allow-skipped", "--out", str(out)], capsys)
    assert code == 0 and out.is_file() and said.startswith("INDI ") and "1900/broken.py" in err


def test_cli_village_skipped_file_refused(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    village = village_fixture.root(tmp_path) / "Маниловка"
    (village / "1900" / "broken.py").write_text('from verso.ru.dsl import person\nx = person("Хщъ")\n', encoding="utf-8")
    export_village(village, tmp_path / "rec")
    out = tmp_path / "v.ged"
    with records.use(tmp_path / "rec"):
        code, _, err = _run(["--village", str(village), "--standard", "7", "--out", str(out)], capsys)
        assert code == 2 and not out.exists() and "broken.py" in err
        code, _, _ = _run(["--village", str(village), "--standard", "7", "--allow-skipped", "--out", str(out)], capsys)
    assert code == 0 and out.is_file()


def test_cli_foreign_json_refused(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    folder = _folder(tmp_path, _rich_files())
    (folder / VILLAGE / "stray.json").write_text('{"schema": "something-else"}\n', encoding="utf-8")
    out = tmp_path / "x.ged"
    code, _, err = _run(["--records", str(folder), "--standard", "7", "--out", str(out)], capsys)
    assert code == 2 and not out.exists() and "stray.json" in err
    empty = tmp_path / "empty"
    empty.mkdir()
    assert _run(["--records", str(empty), "--standard", "7", "--out", str(out)], capsys)[0] == 2
    assert _run(["--records", str(tmp_path / "nope"), "--standard", "7", "--out", str(out)], capsys)[0] == 2
    assert not out.exists()


def test_cli_input_the_projection_refuses(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """What only the projection finds wrong — the records of another village than the one named (a village's
    directory renamed, its export with it), a file the codec cannot read — is a message and exit 2: no traceback,
    nothing written."""
    village = village_fixture.root(tmp_path) / "Маниловка"
    export_village(village, tmp_path / "rec")
    renamed = village.parent / "Переименовка"
    shutil.copytree(village, renamed)
    shutil.copytree(tmp_path / "rec" / "Маниловка", tmp_path / "rec" / "Переименовка")
    out = tmp_path / "x.ged"
    with records.use(tmp_path / "rec"):
        code, said, err = _run(["--village", str(renamed), "--standard", "7", "--out", str(out)], capsys)
    assert code == 2 and not out.exists() and said == "" and "Маниловка" in err and "Переименовка" in err
    files = _rich_files()
    broken = json.loads(json.dumps(files[0][1]))
    broken["documents"][0]["kind"] = "no_such_set"
    folder = _folder(tmp_path, [(files[0][0], broken), *files[1:]], name="broken")
    code, said, err = _run(["--records", str(folder), "--standard", "7", "--out", str(out)], capsys)
    assert code == 2 and not out.exists() and said == "" and "no_such_set" in err


def test_cli_standard_is_required(tmp_path: Path) -> None:
    with pytest.raises(SystemExit) as caught:
        export_gedcom.main(["--records", str(tmp_path), "--out", str(tmp_path / "x.ged")])
    assert caught.value.code == 2


def test_cli_village_reads_the_workspace_export(tmp_path: Path, capsys: pytest.CaptureFixture[str],
                                                monkeypatch: pytest.MonkeyPatch) -> None:
    village = village_fixture.root(tmp_path) / "Маниловка"
    export_village(village, tmp_path / "rec")
    out = tmp_path / "v.ged"

    def no_dsl(*_: object, **__: object) -> None:
        raise AssertionError("a DSL file was executed")

    monkeypatch.setattr(load, "load_module", no_dsl)
    with records.use(tmp_path / "rec"):
        code, said, _ = _run(["--village", str(village), "--standard", "5.5.1", "--drafts", "--out", str(out)], capsys)
    assert code == 0 and said.startswith("INDI ") and out.is_file()


def test_cli_stale_village_refused(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    village = village_fixture.root(tmp_path) / "Маниловка"
    export_village(village, tmp_path / "rec")
    births = village / "1900" / "manilovka_births_1900.py"
    births.write_text(births.read_text(encoding="utf-8") + "\n# правка\n", encoding="utf-8")
    out = tmp_path / "v.ged"
    with records.use(tmp_path / "rec"):
        code, said, err = _run(["--village", str(village), "--standard", "7", "--out", str(out)], capsys)
    assert code == 2 and not out.exists() and said == "" and "устарела" in err
    with records.use(tmp_path / "never-exported"):
        code, _, err = _run(["--village", str(village), "--standard", "7", "--out", str(out)], capsys)
    assert code == 2 and not out.exists() and "нет выгрузки" in err


def test_cli_invalid_writes_nothing(tmp_path: Path, capsys: pytest.CaptureFixture[str],
                                    monkeypatch: pytest.MonkeyPatch) -> None:
    folder, out = _folder(tmp_path, _rich_files()), tmp_path / "x.ged"
    monkeypatch.setattr(projection, "check", _checked(("a broken structure",), ("a warning",)))
    code, said, err = _run(["--records", str(folder), "--standard", "7", "--out", str(out)], capsys)
    assert code == 1 and not out.exists() and said == ""
    assert "a broken structure" in err and "a warning" in err


def test_cli_warnings_are_printed_and_the_file_written(tmp_path: Path, capsys: pytest.CaptureFixture[str],
                                                      monkeypatch: pytest.MonkeyPatch) -> None:
    folder, out = _folder(tmp_path, _rich_files()), tmp_path / "x.ged"
    monkeypatch.setattr(projection, "check", _checked((), ("a warning",)))
    code, said, err = _run(["--records", str(folder), "--standard", "7", "--out", str(out)], capsys)
    assert code == 0 and out.is_file() and said.startswith("INDI ") and "a warning" in err


def test_cli_warnings_one_line_per_kind(tmp_path: Path, capsys: pytest.CaptureFixture[str],
                                       monkeypatch: pytest.MonkeyPatch) -> None:
    """Tens of thousands of one warning (every REFN of a village is over 5.5.1's 20) are one line: the kind, how
    many, the first line it is on."""
    folder, out = _folder(tmp_path, _rich_files()), tmp_path / "x.ged"
    monkeypatch.setattr(projection, "check", _checked((), ("too long", "too long", "too wide", "too long")))
    code, _, err = _run(["--records", str(folder), "--standard", "7", "--out", str(out)], capsys)
    assert code == 0 and err.splitlines() == [
        str(t("cli.export_gedcom.warnings", kind="too long", count=3, line=1)),
        str(t("cli.export_gedcom.warnings", kind="too wide", count=1, line=3))]
    monkeypatch.undo()
    code, _, err = _run(["--records", str(folder), "--standard", "5.5.1", "--out", str(out)], capsys)
    indi = project(_rich_files(), village=VILLAGE, options=GedcomOptions(standard="5.5.1")).gedcom.individuals
    lines = err.splitlines()
    assert code == 0 and len(lines) == len(set(lines)) < len(indi)
    (refn,) = [x for x in lines if "INDI.REFN" in x]
    assert f"×{len(indi)}," in refn


@pytest.mark.parametrize("standard", ["5.5.1", "7"])
def test_golden_fixture(standard: str, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """The rich fixture with its drafts, byte for byte."""
    out = tmp_path / "g.ged"
    folder = _folder(tmp_path, _rich_files())
    assert _run(["--records", str(folder), "--standard", standard, "--drafts", "--out", str(out)], capsys)[0] == 0
    golden = GOLDEN / GOLDEN_NAMES[standard]
    if os.environ.get("VERSO_GOLDEN") == "update":
        golden.parent.mkdir(parents=True, exist_ok=True)
        golden.write_bytes(out.read_bytes())
    assert out.read_bytes() == golden.read_bytes()


def test_executes_no_dsl(tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch) -> None:
    def refuse(*_: object, **__: object) -> None:
        raise AssertionError("load_module ran")

    monkeypatch.setattr(load, "load_module", refuse)
    folder = _folder(tmp_path, _rich_files())
    assert _run(["--records", str(folder), "--standard", "7", "--out", str(tmp_path / "x.ged")], capsys)[0] == 0
