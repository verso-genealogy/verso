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
from verso.core.targets.geni import address
from verso.ru.cli import facts, generate_tf, r1_rekey
from verso.ru.cli.r1_migrate import MOVED_FILE
from verso.ru.consolidation import candidates, merge_plan, name_variants
from verso.ru.pipeline.translate import translate_village

_BIRTH = '''
                 birth({num}, Gender.MALE, {day}, {day},
                       child=person("{child}"),
                       father=person("Фома", "Лукинъ", "{surname}"),
                       mother=person("Агафья", "Петрова"),
                       god_parent1=person("Савва", "Кузьминъ", "Чернилкинъ"),
                       god_parent2=person("Анна", "Иванова", "Брюквина")),'''
_FOLDED = "r1:Заманиловка/12-3-46/1850/birth/m8"
_CROSSWISE = "r1:Заманиловка/12-3-46/1850/birth/m9"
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
def _village(tmp_path: Path, *, crosswise: bool = False) -> Generator[Path]:
    """The village migrated, its `geni.py` still writing `legacy`, two of its union hints naming loose profiles.
    `crosswise`: its ids name godparents by sex, birth 9 has a godmother in the first slot and a godfather in the
    second, and the partner hint names the godmother."""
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
        text = text.replace(end, end[:-2] + "," + more[:-1] + "),")
        partner = _HINTED[_GODPARENT]
        if crosswise:
            at = text.index("birth(9,")
            act = text[at:]
            first, second = ('person("Савва", "Кузьминъ", "Чернилкинъ")', 'person("Анна", "Иванова", "Брюквина")')
            act = act.replace(f"god_parent1={first}", f"god_parent1={second}@", 1)
            act = act.replace(f"god_parent2={second}", f"god_parent2={first}", 1).replace("@", "")
            text = text[:at] + act
            partner = "_1850_03_14_anna_ivanovna_brjukvina_mk_births_9_god_parent_1"
            (v / "village.toml").write_text("schema = 1\n\n[records]\nr1_tags = true\n", encoding="utf-8")
        births.write_text(text, encoding="utf-8")
        persons = v / "persons" / "brjukvin.py"
        text = persons.read_text(encoding="utf-8")
        geni = _GENI + _HINTS.format(partner=partner, child=_HINTED[_MEMBER2])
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


def _plan(v: Path, *, dup: str, unions: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    """The plan of a fold whose blocks are not applied: `dup` (a key) moved to its absorbed name and forgotten, the two
    persons' profiles and a stranger's kept."""
    def profile(at: str, pid: str, actions: tuple[str, ...] = ("no-op",), previous: str | None = None) -> dict[str, Any]:
        a = address.parse(at)
        before = {"id": pid, "gender": "male", "unions": []}
        return {"address": at, "mode": "managed", "type": "geni_profile", "name": a.label,
                **({"index": a.key} if a.key is not None else {}),
                **({"previous_address": previous} if previous else {}),
                "change": {"actions": list(actions), "before": before,
                           "after": None if actions == ("forget",) else dict(before)}}
    kept = [("foma_lukich_brjukvin", "profile-1"), ("agafija_petrovna_brjukvina", "profile-2"),
            ("sidor_chuzhoj", "profile-3")]
    return {"resource_changes": [
        *(profile(address.render("geni_profile", key), pid) for key, pid in kept),
        profile(address.absorbed("geni_profile", dup), "profile-9", ("forget",), address.render("geni_profile", dup)),
        *(unions or [])]}


@pytest.mark.parametrize("finished", [False, True], ids=["legacy", "mentions"])
def test_merge_plan_reads_the_mentions(tmp_path: Path, finished: bool):
    """A keyed plan forgets a fold's profile under its absorbed name, its key the previous address: it merges into the
    person who mentions it, with `legacy` and without — and where the plan binds its union to another couple, the two
    answers are a conflict, never a merge into the stranger."""
    dup = f"{_FOLDED}/father"
    union = {"address": 'geni_union.u["r1:x#couple"]', "mode": "managed", "type": "geni_union", "name": "u",
             "index": "r1:x#couple", "change": {
                 "actions": ["update"], "before": {"id": "union-1", "partners": ["profile-9"], "children": []},
                 "after": {"id": "union-1", "partners": ["profile-3"], "children": []}}}
    with _village(tmp_path) as v:
        if finished:
            assert _finish(v, "--write") == 0
        moves = merge_plan.load_move_list(v)
    [merge] = merge_plan.build(_plan(v, dup=dup), moves).merges
    assert (merge.canonical, merge.keep_id, merge.phase) == ("foma_lukich_brjukvin", "profile-1", merge_plan.AFTER)
    [merge] = merge_plan.build(_plan(v, dup=dup, unions=[union]), moves).merges
    assert merge.phase == merge_plan.CONFLICT and "profile-3" in merge.note
    [merge] = merge_plan.build(_plan(v, dup=_GODPARENT), moves).merges
    assert merge.phase == merge_plan.UNRESOLVED                      # no person mentions it


def test_merge_plan_finds_a_pinned_canonical():
    """A person's profile held under its old address stands in the plan as `pinned_<hash>`: the merge goes to it."""
    dup = f"{_FOLDED}/father"
    plan = _plan(Path(), dup=dup)
    held = plan["resource_changes"][0]
    label = address.pinned(held["index"])
    held.update({"address": label, "name": label.split(".", 1)[1]})
    del held["index"]
    [merge] = merge_plan.build(plan, {address.loose_name(address.absorbed("geni_profile", dup)):
                                      "foma_lukich_brjukvin"}).merges
    assert (merge.canonical, merge.keep_id, merge.phase) == ("foma_lukich_brjukvin", "profile-1", merge_plan.AFTER)


def test_rekey_takes_the_ids_of_geni_py_along(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    """After finish `geni.py` names records by id: `verso r1-rekey` writes them anew with the persons' mentions. The
    godparents of birth 9 stand crosswise to their slots' sexes, so an id left behind would name the other of the two."""
    def partners(v: Path) -> tuple[object, object]:
        union = translate_village(v)[0].canonical_unions()["ignatij_brjukvin"]
        return union.partner_1, union.partner_2

    with _village(tmp_path, crosswise=True) as v:
        assert _finish(v, "--write") == 0
        text = (v / "geni.py").read_text(encoding="utf-8")
        assert f'undocumented_partner="{_CROSSWISE}/godfather"' in text
        before = partners(v)
        assert r1_rekey.main(["--village", str(v), "--write"]) == 0
        renames = dict(line.split("\t") for line in capsys.readouterr().out.splitlines() if line.startswith("r1:")
                       and "\t" in line)
        text = (v / "geni.py").read_text(encoding="utf-8")
        assert renames[f"{_CROSSWISE}/godfather"] == f"{_CROSSWISE}/godmother"
        assert f'undocumented_partner="{_CROSSWISE}/godmother"' in text
        assert partners(v) == before


@pytest.mark.parametrize(("key", "now"), [
    ("r1:В/1-1-1/1850/birth/m7~2/child", "r1:В/1-1-1/1850/birth/m7~b/child"),
    ("r1:В/1-1-1/1850/birth/m7~2#parents", "r1:В/1-1-1/1850/birth/m7~b#parents"),
    ("r1:В/1-1-1/1850/birth/m7~2/head", "r1:В/1-1-1/1850/birth/m7~b/head"),
    ("r1:В/1-1-1/1850/birth/m8#godfather", "r1:В/1-1-1/1850/birth/m8#godmother"),
    ("r1:В/1-1-1/1850/birth/m8#parents", None), ("r1:В/1-1-1/1850/birth/m7/child", None), ("foma", None)])
def test_a_key_grown_from_a_moved_id(key: str, now: str | None):
    """An id of the map moves, and so does what grows from it: a union's key, a household's implied head."""
    renames = {"r1:В/1-1-1/1850/birth/m7~2": "r1:В/1-1-1/1850/birth/m7~b",
               "r1:В/1-1-1/1850/birth/m7~2/child": "r1:В/1-1-1/1850/birth/m7~b/child",
               "r1:В/1-1-1/1850/birth/m8/godfather": "r1:В/1-1-1/1850/birth/m8/godmother"}
    assert r1_rekey.moved_id(key, renames) == now
