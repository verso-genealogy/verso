"""The folds' tools: `verso folds-check`, `folds-repin`, `folds-index` (the cache) and the editor's rule PRS001."""
from __future__ import annotations

import os
from pathlib import Path

import pytest

from tests.ru.folds_fixture import village
from verso.core.folds.cache import cache_path, read_index_cache, stale
from verso.core.pipeline.folds import village_index
from verso.ru.folds import check, index_cli, slugs
from verso.ru.linters.checks import folds as prs001

PERSONS = Path("persons") / "brjukvin.py"
WRONG = '"r1:Заманиловка/12-3-46/1850/birth/m7/mother", "agafija_petrovna_brjukvina"'
RENAMED = '"r1:Заманиловка/12-3-46/1850/birth/m7/mother", "agafija_brjukvina"'


def _edit(path: Path, old: str, new: str) -> None:
    text = path.read_text(encoding="utf-8")
    assert old in text, old
    path.write_text(text.replace(old, new, 1), encoding="utf-8")


def test_folds_check_clean(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    with village(tmp_path) as v:
        assert check.main(["--village", str(v)]) == 0
        assert check.main(["--village", str(v), "--translate"]) == 0, capsys.readouterr().err


def test_folds_check_translate_flags_unknown_union(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    with village(tmp_path) as v:
        _edit(v / "geni.py", '"foma_lukich_brjukvin_and_agafija_petrovna_m3_1849",',
              '"foma_lukich_brjukvin_and_agafija_petrovna_m3_1849", "nobody_and_noone_m9_1849",')
        assert check.main(["--village", str(v)]) == 0
        assert check.main(["--village", str(v), "--translate"]) == 1
        assert "nobody_and_noone_m9_1849" in capsys.readouterr().err


def test_folds_check_reports_a_stale_slug(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    with village(tmp_path) as v:
        _edit(v / PERSONS, WRONG, RENAMED)
        assert check.main(["--village", str(v)]) == 1
        assert "persons/brjukvin.py:" in capsys.readouterr().err


def test_slugs_rewrite_lists_then_applies(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    with village(tmp_path) as v:
        _edit(v / PERSONS, WRONG, RENAMED)
        before = (v / PERSONS).read_text(encoding="utf-8")
        assert slugs.main(["--village", str(v)]) == 0
        out = capsys.readouterr()
        assert "persons/brjukvin.py:14: r1:Заманиловка/12-3-46/1850/birth/m7/mother: было «agafija_brjukvina» → " \
            "стало «agafija_petrovna_brjukvina»" in out.out
        assert (v / PERSONS).read_text(encoding="utf-8") == before  # listing changes nothing
        assert slugs.main(["--village", str(v), "--yes"]) == 0
        after = (v / PERSONS).read_text(encoding="utf-8")
        assert after == before.replace(RENAMED, WRONG)  # that literal and nothing else
        assert slugs.stale_slugs(v) == []
        assert check.main(["--village", str(v)]) == 0


def test_slugs_rewrite_never_touches_an_unknown_id(tmp_path: Path):
    with village(tmp_path) as v:
        _edit(v / PERSONS, "birth/m7/mother", "birth/m8/mother")
        assert slugs.stale_slugs(v) == []


def test_index_cache_roundtrip_and_staleness(tmp_path: Path):
    with village(tmp_path) as v:
        assert stale(v) and read_index_cache(v) is None
        assert index_cli.main(["--village", str(v)]) == 0
        assert cache_path(v).is_file() and not stale(v)
        cached = read_index_cache(v)
        index = village_index(v)
        assert cached is not None and dict(cached) == dict(index) and dict(cached.records) == dict(index.records)
        dsl = next(v.glob("1850/*.py"))
        later = cache_path(v).stat().st_mtime + 10
        os.utime(dsl, (later, later))
        assert stale(v)


def test_prs001(tmp_path: Path):
    with village(tmp_path) as v:
        path = v / PERSONS
        assert prs001.check_file(path) == []  # no cache: silent
        index_cli.main(["--village", str(v)])
        assert prs001.check_file(path) == []
        _edit(path, WRONG, RENAMED)
        _edit(path, "1849/marriage/3/groom", "1849/marriage/4/groom")
        found = prs001.check_file(path)
        assert len(found) == 2, found
        assert any("marriage/4/groom" in f for f in found)
        assert any("agafija_petrovna_brjukvina" in f for f in found)
        _edit(path, '"head", "nil_ignatevich_brjukvin"', '"father", "nil_ignatevich_brjukvin"')
        assert len(prs001.check_file(path)) == 3


def test_prs001_stale_cache_says_so(tmp_path: Path):
    with village(tmp_path) as v:
        index_cli.main(["--village", str(v)])
        dsl = next(v.glob("1850/*.py"))
        later = cache_path(v).stat().st_mtime + 10
        os.utime(dsl, (later, later))
        found = prs001.check_file_structured(v / PERSONS)
        assert [d["line"] for d in found] == [1]
        assert "индекс устарел" in str(found[0]["message"])
