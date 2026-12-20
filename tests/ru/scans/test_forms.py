"""A book printed in the form before 1838, declared in its album's stanza (`form = "pre1838"`): `zoom --col`,
`crops --part` and `rows` cut by that form's presets, `--form` overrides the stanza, and a word that is no form is
refused with the forms there are. The leaf is drawn by Pillow — an invented album, nothing photographed."""
from __future__ import annotations

import argparse
from pathlib import Path

import pytest

pytest.importorskip("PIL")

from verso.core.cli import main
from verso.core.scans import stanza
from verso.ru.scans.cli import form_of
from verso.ru.scans.rows import count_window
from verso.ru.scans.zoom import COLUMNS, FORMS

TITLE = "Маниловка 1837"
LEAF = (800, 1000)
PAPER = (236, 226, 204)
INK = (30, 24, 20)
# The recto's rules, as fractions of the leaf: № м/ж | у кого кто родился | числа крещения | воспреемники.
RULES = (0.05, 0.085, 0.12, 0.50, 0.56, 0.88)
DAY = (0.13, 0.20)          # «Перваго числа» — the day written out at the head of the names column
CHRISTENING = (0.52, 0.54)  # the christening day, a number in its narrow column


def _leaf():
    from PIL import Image, ImageDraw
    w, h = LEAF
    im = Image.new("RGB", LEAF, PAPER)
    draw = ImageDraw.Draw(im)
    draw.line((0, int(h * 0.12), w, int(h * 0.12)), fill=INK, width=2)
    for x in RULES:
        draw.line((int(w * x), int(h * 0.12), int(w * x), h), fill=(120, 110, 100), width=1)
    for row in range(4):
        y = int(h * (0.18 + 0.2 * row))
        draw.rectangle((int(w * 0.06), y, int(w * 0.075), y + 18), fill=INK)                   # the number
        draw.rectangle((int(w * DAY[0]), y, int(w * DAY[1]), y + 14), fill=INK)
        draw.line((int(w * 0.22), y + 7, int(w * 0.48), y + 7), fill=INK, width=3)              # the names
        draw.rectangle((int(w * CHRISTENING[0]), y, int(w * CHRISTENING[1]), y + 14), fill=INK)
        draw.line((int(w * 0.58), y + 7, int(w * 0.86), y + 7), fill=INK, width=3)              # the godparents
    return im


@pytest.fixture
def album(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setenv("VERSO_LANG", "en")
    directory = tmp_path / TITLE
    directory.mkdir()
    _leaf().save(directory / "0002_1.jpg", quality=92)
    (directory / "scans.toml").write_text(f'[album."{TITLE}"]\nform = "pre1838"\n', encoding="utf-8")
    return directory


def _width(path: Path) -> int:
    from PIL import Image
    with Image.open(path) as im:
        return im.width


def test_zoom_cuts_the_christening_column_of_the_declared_form(album: Path, tmp_path: Path,
                                                               capsys: pytest.CaptureFixture[str]):
    out = tmp_path / "baptism.jpg"
    assert main(["scans", "zoom", str(album), "--folio", "1", "--part", "1", "--col", "baptism", "--scale", "2",
                 "--out", str(out)]) == 0
    said = capsys.readouterr().out
    x0, x1 = FORMS["pre1838"][1]["baptism"]
    assert ", ч.1 baptism (pre1838) at 2×" in said
    assert abs(_width(out) - (int(LEAF[0] * x1) - int(LEAF[0] * x0)) * 2) <= 2
    assert x0 < CHRISTENING[0] and CHRISTENING[1] < x1


def test_a_word_of_the_usual_form_lands_on_the_names_column(album: Path, tmp_path: Path):
    out = tmp_path / "name.jpg"
    assert main(["scans", "zoom", str(album), "--folio", "1", "--part", "1", "--col", "name", "--scale", "1",
                 "--out", str(out)]) == 0
    x0, x1 = FORMS["pre1838"][1]["name"]
    assert abs(_width(out) - (int(LEAF[0] * x1) - int(LEAF[0] * x0))) <= 2
    assert x0 < DAY[0], "the day written out heads the names column, and the window must hold it"


def test_form_overrides_the_stanza(album: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    assert main(["scans", "zoom", str(album), "--folio", "1", "--part", "1", "--col", "baptism", "--form", "1838",
                 "--out", str(tmp_path / "z.jpg")]) == 1
    assert "godparents" in capsys.readouterr().err                # the usual form has no christening column
    out = tmp_path / "usual.jpg"
    assert main(["scans", "zoom", str(album), "--folio", "1", "--part", "1", "--col", "godparents", "--form", "1838",
                 "--scale", "1", "--out", str(out)]) == 0
    x0, x1 = COLUMNS[1]["godparents"]
    assert abs(_width(out) - (int(LEAF[0] * x1) - int(LEAF[0] * x0))) <= 2


def test_a_stanzas_word_that_is_no_form_is_refused_with_the_forms_there_are(album: Path, tmp_path: Path,
                                                                             capsys: pytest.CaptureFixture[str]):
    (album / "scans.toml").write_text(f'[album."{TITLE}"]\nform = "1802"\n', encoding="utf-8")
    for argv in (["zoom", str(album), "--folio", "1", "--part", "1", "--col", "name"],
                 ["crops", str(album), "--part", "1"],
                 ["rows", str(album), "--part", "1", "--folio", "1"]):
        assert main(["scans", *argv, "--out", str(tmp_path / "x")]) == 1, argv
        assert "no column presets for the form '1802'. Known: 1838, pre1838" in capsys.readouterr().err, argv
    # `--form` answers for the album, and the stanza's word is not read.
    assert main(["scans", "crops", str(album), "--part", "1", "--form", "pre1838", "--out", str(tmp_path / "c")]) == 0


def test_crops_keep_the_day_at_the_head_of_the_names_column(album: Path, tmp_path: Path,
                                                            capsys: pytest.CaptureFixture[str]):
    from PIL import Image
    out = tmp_path / "crops"
    assert main(["scans", "crops", str(album), "--part", "1", "--out", str(out)]) == 0
    assert "x 0.1–1 at 2× (ч. 1 preset, pre1838)" in capsys.readouterr().out
    with Image.open(out / "0002_1_a.jpg") as crop:
        grey = crop.convert("L")
        # The leaf's x of the day block, on the crop: (x - x0) of the leaf, at the preset's zoom.
        left, right = (int((DAY[0] - 0.10) * LEAF[0] * 2) + 4, int((DAY[1] - 0.10) * LEAF[0] * 2) - 4)
        column = grey.crop((left, 0, right, grey.height))
        darkest, _ = column.getextrema()
        assert isinstance(darkest, int) and darkest < 80, "the day written out must be in the crop"
    # The usual form's preset begins past it.
    assert main(["scans", "crops", str(album), "--part", "1", "--form", "1838", "--out", str(tmp_path / "u")]) == 0
    assert "x 0.24–1 at 2.4× (ч. 1 preset, 1838)" in capsys.readouterr().out


def test_no_form_is_the_usual_presets_and_says_nothing_new(album: Path, tmp_path: Path,
                                                           capsys: pytest.CaptureFixture[str]):
    (album / "scans.toml").write_text(f'[album."{TITLE}"]\n', encoding="utf-8")
    assert main(["scans", "crops", str(album), "--part", "1", "--out", str(tmp_path / "c")]) == 0
    assert capsys.readouterr().out.endswith("x 0.24–1 at 2.4× (ч. 1 preset) → " + str(tmp_path / "c") + "\n")
    assert main(["scans", "zoom", str(album), "--folio", "1", "--part", "1", "--col", "godparents",
                 "--out", str(tmp_path / "z.jpg")]) == 0
    assert ", ч.1 godparents at 6×" in capsys.readouterr().out


def test_the_count_column_is_the_forms():
    assert count_window(1, 0.0, 1.0, "pre1838") == FORMS["pre1838"][1]["count"]
    assert count_window(1, 0.0, 1.0) == COLUMNS[1]["count"]


def test_another_programs_namespace_without_form_takes_the_stanzas_word(album: Path):
    # The review page's own `zoom` builds its Namespace from its own parser; one without `--form` reads the stanza.
    args = argparse.Namespace(layout=None, village=None)
    read_path, title, stanzas = stanza.for_album(album)
    assert form_of(args, album, read_path=read_path, title=title, album=stanzas.album(TITLE)) == "pre1838"


def test_rows_find_the_records_by_the_forms_count_column(album: Path, tmp_path: Path,
                                                        capsys: pytest.CaptureFixture[str]):
    assert main(["scans", "rows", str(album), "--part", "1", "--folio", "1", "--top", "0.12",
                 "--out", str(tmp_path / "r.jpg")]) == 0
    said = capsys.readouterr().out
    assert (tmp_path / "r.jpg").is_file()
    assert "л. 1, ч.1: 4 mark(s) in the счётъ column" in said, said
