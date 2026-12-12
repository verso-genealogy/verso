"""verso-ru's subcommands of `verso scans` (`Plugin.scans`): listed with the core's, each answering `--help` in both
languages, and `cards` writing the cards' windows."""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

from tests.scans_album import draw_cards
from verso.core.cli import main
from verso.core.scans.cli import CORE, subcommands
from verso.ru.plugin import PLUGIN, SCANS

def test_the_plugin_brings_its_subcommands():
    assert PLUGIN.scans is SCANS
    assert sorted(SCANS) == ["cards", "check", "crops", "headers", "proofsheet", "rows", "spread", "zoom"]
    assert subcommands() == {**CORE, **SCANS}


@pytest.mark.parametrize("lang", ["en", "ru"])
def test_every_subcommand_answers_help(lang: str, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("VERSO_LANG", lang)
    assert main(["scans", "--help"]) == 0
    listing = capsys.readouterr().out
    for name in {**CORE, **SCANS}:
        assert f"\n    {name} " in listing
        assert main(["scans", name, "--help"]) == 0
        assert capsys.readouterr().out.startswith(f"usage: verso scans {name} ")


def test_the_windows_are_not_this_commands(capsys: pytest.CaptureFixture[str], tmp_path: Path):
    """`--record`, `--remember` and `--gender` write a window into scans.toml: the App's, not the library's."""
    for flag in ("--record", "--remember", "--gender"):
        assert main(["scans", "zoom", str(tmp_path), "--folio", "1", flag]) == 2
        assert f"unrecognized arguments: {flag}" in capsys.readouterr().err


def _run(argv: list[str], cwd: Path) -> tuple[int, str, str]:
    done = subprocess.run([sys.executable, *argv], cwd=cwd, env={**os.environ, "PYTHONIOENCODING": "utf-8"},
                          capture_output=True, text=True, encoding="utf-8", timeout=300, check=False)
    return done.returncode, done.stdout, done.stderr


@pytest.mark.parametrize(("flags", "written"), [
    ([], {"00.jpg", "01.jpg", "02.jpg", "numbers.jpg", "leaves.jpg"}),
    (["--table", "0:0:0.7:0.4"], {"00.jpg", "01.jpg", "02.jpg", "numbers.jpg", "leaves.jpg"}),
    (["--zoom", "1:0.2:0.1:0.6:0.4"], {"zoom_01.jpg"}),
])
def test_cards_writes_the_cards_windows(tmp_path: Path, flags: list[str], written: set[str]):
    pytest.importorskip("PIL")
    album = draw_cards(tmp_path)
    code, out, err = _run(["-m", "verso.core.cli", "scans", "cards", str(album), str(tmp_path / "out"), *flags], tmp_path)
    assert code == 0, err
    assert {p.name for p in (tmp_path / "out").iterdir()} == written
    if not flags:
        assert out.splitlines() == ["00  card_00", "01  card_01", "02  card_02"]


def test_cards_of_an_empty_album_is_refused(tmp_path: Path):
    (tmp_path / "empty").mkdir()
    code, _, err = _run(["-m", "verso.core.cli", "scans", "cards", str(tmp_path / "empty"), str(tmp_path / "a")], tmp_path)
    assert code == 1
    assert str(tmp_path / "empty") in err


def test_cards_reads_every_suffix_the_scan_tools_open(tmp_path: Path):
    """A TIFF card (or a phone's HEIC) is a card: `cards` takes the frames `IMAGE_SUFFIXES` names, as every subcommand."""
    Image = pytest.importorskip("PIL.Image")
    album = tmp_path / "tiffs"
    album.mkdir()
    for index in range(2):
        Image.new("RGB", (880, 670), (230, 222, 200)).save(album / f"card_{index:02d}.tif")
    code, out, err = _run(["-m", "verso.core.cli", "scans", "cards", str(album), str(tmp_path / "out")], tmp_path)
    assert code == 0, err
    assert out.splitlines() == ["00  card_00", "01  card_01"]


@pytest.mark.parametrize("sub", ["check", "headers", "crops", "spread", "zoom", "rows"])
def test_a_broken_scans_toml_is_refused_with_exit_2(sub: str, tmp_path: Path, capsys: pytest.CaptureFixture[str],
                                                    monkeypatch: pytest.MonkeyPatch):
    """`check` reads the stanza now, and is a skill's first command: a `scans.toml` that is no TOML is said in a
    line and exits 2, in every subcommand that reads it — no traceback."""
    pytest.importorskip("PIL")
    monkeypatch.setenv("VERSO_LANG", "en")
    (tmp_path / "0001_10об.jpg").write_bytes(b"")
    (tmp_path / "scans.toml").write_text("[album.\"Маниловка 1902\"\nframes = spread\n", encoding="utf-8")
    more = {"headers": ["--out", str(tmp_path / "h")], "crops": ["--out", str(tmp_path / "c")],
            "spread": ["--folio", "10об"], "zoom": ["--folio", "10об"], "rows": ["--part", "1", "--folio", "10об"]}
    assert main(["scans", sub, str(tmp_path), *more.get(sub, [])]) == 2
    err = capsys.readouterr().err
    assert err.startswith("verso scans: ") and "scans.toml is not TOML" in err and "Traceback" not in err


@pytest.mark.parametrize("window", ['folio = "10"\nbox = [0.1, 0.2, 0.9, 0.3]\n',
                                    'folio = "10"\nrecord = 5\npart = "x"\nbox = [0.1, 0.2, 0.9, 0.3]\n',
                                    'folio = "10"\nrecord = 5\npart = 1\nbox = ["a", 0.2, 0.9, 0.3]\n'])
def test_a_malformed_remembered_window_is_refused_with_exit_2(window: str, tmp_path: Path,
                                                              capsys: pytest.CaptureFixture[str],
                                                              monkeypatch: pytest.MonkeyPatch):
    """A hand-written window with no `record`, a junk `part` or a non-numeric box is said in a line, not a traceback."""
    pytest.importorskip("PIL")
    monkeypatch.setenv("VERSO_LANG", "en")
    (tmp_path / "0001_10.jpg").write_bytes(b"")
    (tmp_path / "scans.toml").write_text(
        '[album."Hamlet 1902"]\nframes = "side"\n\n[[album."Hamlet 1902".box]]\n' + window, encoding="utf-8")
    assert main(["scans", "zoom", str(tmp_path), "--folio", "10", "--box", "0", "0", "1", "1"]) == 2
    err = capsys.readouterr().err
    assert err.startswith("verso scans: ") and "remembered window" in err and "Traceback" not in err


@pytest.mark.parametrize("single", [True, False])
def test_a_frame_the_stanza_declares_single_is_one_page(single: bool, tmp_path: Path,
                                                        capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch):
    """`single = ["11об"]`: the spread `0002_11об.jpg` lies on its side as `0001_10об.jpg` does, yet every subcommand
    that reads the stanza takes it for one page — л. 12, its right half, is no page of the album. Undeclared, it is."""
    pytest.importorskip("PIL")
    from tests.scans_album import SPREAD_TOML, draw_spreads
    album = draw_spreads(tmp_path)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("VERSO_LANG", "en")
    (album / "scans.toml").write_text(SPREAD_TOML + ('single = ["11об"]\n' if single else ""), encoding="utf-8")
    pages = "лл. 10об, 11, 11об, 12об" if single else "лл. 10об, 11, 11об, 12, 12об"

    main(["scans", "check", str(album)])
    assert ("absent from the album: 12" in capsys.readouterr().out) is single
    assert main(["scans", "headers", str(album), "--out", str(tmp_path / "h")]) == 0
    assert f"headers_00.jpg: {pages}\n" in capsys.readouterr().out
    assert main(["scans", "crops", str(album), "--out", str(tmp_path / "c")]) == 0
    assert ("0002_12_a.jpg" in {p.name for p in (tmp_path / "c").iterdir()}) is not single
    assert (main(["scans", "zoom", str(album), "--folio", "12", "--out", str(tmp_path / "z.jpg")]) == 0) is not single
    capsys.readouterr()
    assert (main(["scans", "rows", str(album), "--part", "1", "--folio", "12",
                  "--out", str(tmp_path / "r.jpg")]) == 0) is not single
