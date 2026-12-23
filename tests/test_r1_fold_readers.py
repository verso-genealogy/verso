"""What reads a keyed village's folds answers one thing before `verso r1-finish` and after it: the candidate search, the
name variants, the recurring pairs and the merge plan know a fold by its persons' mentions once no `legacy` string
stands. Заманиловка (`tests/ru/folds_fixture.py`, invented) with three more births of Фома and Агафья: one, under
another surname of the household, in their folds; two in none."""
from __future__ import annotations

import json
from collections.abc import Generator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

import pytest

from tests.ru import folds_fixture
from tests.test_r1_finish import _GENI, _finish, _geni_dir
from tests.test_r1_folds_by_mentions import _GODPARENT, _HINTS, _MEMBER2
from tests.test_r1_migrate import _run, _settled
from verso.ru.cli import facts, generate_tf
from verso.ru.cli.r1_migrate import MOVED_FILE
from verso.ru.consolidation import candidates, merge_plan, name_variants

_BIRTH = '''
                 birth({num}, Gender.MALE, {day}, {day},
                       child=person("{child}"),
                       father=person("Фома", "Лукинъ", "{surname}"),
                       mother=person("Агафья", "Петрова"),
                       god_parent1=person("Савва", "Кузьминъ", "Чернилкинъ"),
                       god_parent2=person("Анна", "Иванова", "Брюквина")),'''
_FOLDED = "r1:Заманиловка/12-3-46/1850/birth/m8"
_LABELS = {role: f"_1850_03_09_{name}_mk_births_8_{role}" for role, name in (
    ("father", "foma_lukich_chernilkin"), ("mother", "agafija_petrovna_chernilkina"))}
_HINTED = {_GODPARENT: "_1850_03_04_anna_ivanovna_brjukvina_mk_births_7_god_parent_2",
           _MEMBER2: "_1850_00_00_foma_ignatevich_brjukvin_rs_4_2_family_member"}


@pytest.fixture(autouse=True)
def _no_fmt(monkeypatch: pytest.MonkeyPatch) -> None:
    def unformatted(_directory: Path) -> None:
        return None
    monkeypatch.setattr(generate_tf, "_terraform_fmt", unformatted)


@contextmanager
def _village(tmp_path: Path) -> Generator[Path]:
    """The village migrated, its `geni.py` still writing `legacy`, two of its union hints naming loose profiles."""
    with folds_fixture.village(tmp_path / "village") as v:
        births = v / "1850" / "zamanilovka_births_1850.py"
        text = births.read_text(encoding="utf-8")
        more = "".join(_BIRTH.format(num=num, day=day, child=child, surname=surname)
                       for num, day, child, surname in (
                           (8, 9, "Нилъ", "Чернилкинъ"),
                           (9, 14, "Карпъ", "Брюквинъ"),
                           (10, 21, "Пётръ", "Брюквинъ")))
        end = 'god_parent2=person("Анна", "Иванова", "Брюквина"))),'
        assert text.count(end) == 1
        births.write_text(text.replace(end, end[:-2] + "," + more[:-1] + "),"), encoding="utf-8")
        persons = v / "persons" / "brjukvin.py"
        text = persons.read_text(encoding="utf-8")
        geni = _GENI + _HINTS.format(partner=_HINTED[_GODPARENT], child=_HINTED[_MEMBER2])
        for role, slug, last in (("father", "foma_lukich_brjukvin", "foma_lukich_brjukvin_mk_births_7_father"),
                                 ("mother", "agafija_petrovna_brjukvina",
                                  "agafija_petrovna_brjukvina_mk_births_7_mother")):
            held = f'       mention("r1:Заманиловка/12-3-46/1850/birth/m7/{role}", "{slug}"),\n'
            assert held in text and f'"_1850_03_04_{last}"]' in geni
            text = text.replace(held, held + f'       mention("{_FOLDED}/{role}", "{_slug(role)}"),\n')
            geni = geni.replace(f'"_1850_03_04_{last}"]', f'"_1850_03_04_{last}", "{_LABELS[role]}"]')
        persons.write_text(text, encoding="utf-8")
        (v / "geni.py").write_text(geni, encoding="utf-8")
        assert generate_tf.main(["--village", str(v)]) == 0
        assert _run(v, _settled(v), tmp_path, "--write") == 0
        (_geni_dir(v) / MOVED_FILE).unlink()
        assert generate_tf.main(["--village", str(v)]) == 0
        yield v


def _slug(role: str) -> str:
    return {"father": "foma_lukich_chernilkin", "mother": "agafija_petrovna_chernilkina"}[role]


def _sweep(v: Path, out: Path, capsys: pytest.CaptureFixture[str]) -> dict[str, Any]:
    out.mkdir()
    capsys.readouterr()
    assert candidates.main(["--village", str(v), "--sweep", "--out", str(out / "c.json")]) == 0
    said = capsys.readouterr()
    return {"candidates": json.loads((out / "c.json").read_text(encoding="utf-8")), "report": said.out,
            "learned": [line for line in said.err.splitlines() if line.startswith("learned")]}


def test_the_sweep_knows_the_folds_after_finish(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    """The draft appends the two loose births to the fold that is their person, and the surname the fold taught
    corroborates — the same report, byte for byte, with `legacy` and without."""
    with _village(tmp_path) as v:
        before = _sweep(v, tmp_path / "before", capsys)
        assert _finish(v, "--write") == 0
        assert "legacy" not in (v / "geni.py").read_text(encoding="utf-8")
        after = _sweep(v, tmp_path / "after", capsys)
    assert before["learned"] and "APPEND to existing cluster (3 existing + 2 new)" in before["report"]
    assert after == before


def test_a_synthesized_report_knows_the_folds_after_finish(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    """`--synthesize` reads the candidates again: its draft is the sweep's."""
    verdicts = tmp_path / "verdicts.json"
    verdicts.write_text("[]", encoding="utf-8")
    with _village(tmp_path) as v:
        assert _finish(v, "--write") == 0
        swept = _sweep(v, tmp_path / "out", capsys)["report"]
        assert candidates.main(["--village", str(v), "--sweep", "--out", str(tmp_path / "out" / "c.json"),
                                "--synthesize", str(verdicts)]) == 0
    assert capsys.readouterr().out == swept and "APPEND to existing cluster" in swept


def test_a_profile_a_hint_names_is_not_loose_after_finish(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    """A union fold's hint names a standing profile by its res_name, by its key after: it is folded by hand, not a loose
    one, to the name variants and to the recurring pairs alike."""
    def read(v: Path) -> dict[str, str]:
        capsys.readouterr()
        said = {}
        name_variants.main(["--village", str(v), "--all"])
        said["name-variants"] = capsys.readouterr().out
        facts.main(["--village", str(v), "--kind", "birth"])
        said["pairs"] = capsys.readouterr().out
        return said

    with _village(tmp_path) as v:
        before = read(v)
        assert _finish(v, "--write") == 0
        after = read(v)
    assert f"folded: {_HINTED[_GODPARENT]}" in before["pairs"]
    assert _HINTED[_MEMBER2] not in before["name-variants"]
    assert after == before


def test_merge_plan_reads_the_mentions_after_finish(tmp_path: Path):
    """A keyed plan names profiles by their keys, and so do the mentions: each is its person's."""
    with _village(tmp_path) as v:
        assert _finish(v, "--write") == 0
        moves = merge_plan.load_move_list(v)
    assert moves[f"{_FOLDED}/father"] == "foma_lukich_brjukvin"
    assert merge_plan.canonical_of(f"{_FOLDED}/mother", moves) == "agafija_petrovna_brjukvina"
    assert _GODPARENT not in moves
