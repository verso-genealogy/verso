"""What reads a keyed village's folds answers one thing before `verso r1-finish` and after it: the candidate search, the
name variants, the recurring pairs and the merge plan know a fold by its persons' mentions once no `legacy` string
stands. Заманиловка (`tests/ru/folds_fixture.py`, invented) with three more births of Фома and Агафья: one, under
another surname of the household, in their folds; two in none."""
from __future__ import annotations

import json
import re
from collections.abc import Generator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

import pytest

from tests.ru import folds_fixture
from tests.test_r1_finish import _GENI, _finish, _geni_dir
from tests.test_r1_folds_by_mentions import _GODPARENT, _HINTS, _MEMBER2
from tests.test_r1_migrate import _run, _settled
from verso.core.records.ids import RecordIds
from verso.core.targets.geni import address
from verso.ru.cli import facts, generate_tf, r1_rekey
from verso.ru.cli.r1_migrate import MOVED_FILE
from verso.ru.consolidation import candidates, merge_plan, name_variants
from verso.ru.consolidation.fold_writer import (
    PERSONS_MODULE, append_statement, calls, ensure_import, fold_drafts, load_errors, minted_map, remove_statement)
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
def _village(tmp_path: Path, *, crosswise: bool = False, by_sex: bool = False) -> Generator[Path]:
    """The village migrated, its `geni.py` still writing `legacy`, two of its union hints naming loose profiles.
    `by_sex`: its ids name godparents by sex; `crosswise`: they do, birth 9 has a godmother in the first slot and a godfather in the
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
        if crosswise or by_sex:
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


#: The two loose births' fathers, as the draft gives them to the fold that is their person.
_APPENDED = [f'mention("r1:Заманиловка/12-3-46/1850/birth/{birth}/father", "foma_lukich_brjukvin")'
             for birth in ("m9", "m10")]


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
    corroborates — the same report, byte for byte, with `legacy` and without; the draft alone is written as the village
    writes its folds."""
    with _village(tmp_path) as v:
        before = _sweep(v, tmp_path / "before", capsys)
        assert _finish(v, "--write") == 0
        assert "legacy" not in (v / "geni.py").read_text(encoding="utf-8")
        after = _sweep(v, tmp_path / "after", capsys)
    assert before["learned"] and all(m in before["report"] for m in _APPENDED)
    before["report"], legacy_draft = before["report"].split("=" * 70)
    after["report"], draft = after["report"].split("=" * 70)
    assert after == before
    assert "legacy=" in legacy_draft and "legacy=" not in draft


def test_a_synthesized_report_knows_the_folds_after_finish(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    """`--synthesize` reads the candidates again: its draft is the sweep's."""
    verdicts = tmp_path / "verdicts.json"
    verdicts.write_text("[]", encoding="utf-8")
    with _village(tmp_path) as v:
        assert _finish(v, "--write") == 0
        swept = _sweep(v, tmp_path / "out", capsys)["report"]
        assert candidates.main(["--village", str(v), "--sweep", "--out", str(tmp_path / "out" / "c.json"),
                                "--synthesize", str(verdicts)]) == 0
    assert capsys.readouterr().out == swept and all(m in swept for m in _APPENDED)


def _drafted(v: Path, role: str, clusters: dict[str, list[str]], *, tree: bool = True) -> str:
    """The draft of the two loose births' persons of one role, taken for one high-confidence pair."""
    ids = RecordIds.for_village(v)
    gen, _ = translate_village(v, ids=ids)
    minted = minted_map(gen, ids)
    occs = candidates.by_stub(candidates.load_occurrences(gen), gen.consolidation)
    first, second = (minted.minted[f"r1:Заманиловка/12-3-46/1850/birth/{birth}/{role}"] for birth in ("m9", "m10"))
    pair = {"target": occs[first].public(), "geni": [],
            "local": [{"confidence": "high", "score": 120, "evidence": [], "cand": occs[second].public()}]}
    return candidates.draft_config([pair], clusters, {}, occs, fold_drafts(v, minted, tree=tree))


def _paste(v: Path, draft: str) -> None:
    """The draft put into the files it names: a person there is already has its calls replaced."""
    for rel, call in re.findall(r"(?ms)^# (persons/\S+\.py|geni\.py)\n((?:person|geni)\(.*?\))\n?(?=\n|\Z|# )", draft):
        path = v / rel
        name, key = re.match(r'(\w+)\("([^"]+)"', call).groups()  # type: ignore[union-attr]
        text = path.read_text(encoding="utf-8") if path.exists() else "# A new file of folds.\n"
        found = calls(text, name).get(key)
        text = append_statement(remove_statement(text, found[0]) if found else text, call)
        path.write_text(ensure_import(text, PERSONS_MODULE, ["mention", "person"]) if name == "person" else text,
                        encoding="utf-8")


@pytest.mark.parametrize("finished", [True, False])
@pytest.mark.parametrize(("role", "person", "clusters"), [
    ("father", "foma_lukich_brjukvin", ["_1850_03_04_foma_lukich_brjukvin_mk_births_7_father"]),    # a person there is
    ("godparent1", None, None)])
def test_a_pasted_draft_loads_and_generates(tmp_path: Path, capsys: pytest.CaptureFixture[str], finished: bool,
                                            role: str, person: str | None, clusters: list[str] | None):
    with _village(tmp_path) as v:
        if finished:
            assert _finish(v, "--write") == 0
        persons = (v / "persons" / "brjukvin.py").read_text(encoding="utf-8")
        draft = _drafted(v, role, {person: clusters} if person and clusters else {})
        assert (v / "persons" / "brjukvin.py").read_text(encoding="utf-8") == persons
        for birth in ("m9", "m10"):
            assert f'mention("r1:Заманиловка/12-3-46/1850/birth/{birth}/{role}"' in draft
        assert "moved=True" in draft and "profiles_to_consolidate" not in draft and ("legacy=" in draft) is not finished
        if person is not None:
            assert f'person("{person}"' in draft
            if finished:        # its profile is the person's own: the keeper is a mention it had, not one it takes
                assert 'keeper="r1:Заманиловка/12-3-46/1850/birth/m7/father"' in draft
        elif finished:
            assert 'keeper="r1:Заманиловка/12-3-46/1850/birth/m9/godparent1"' in draft
        _paste(v, draft)
        assert load_errors(v) == []
        assert generate_tf.main(["--village", str(v)]) == 0, capsys.readouterr().err


def test_a_draft_without_a_geni_tree_keeps_no_profile(tmp_path: Path):
    with _village(tmp_path) as v:
        assert _finish(v, "--write") == 0
        draft = _drafted(v, "godparent1", {}, tree=False)
    assert "geni(" in draft and "keeper=" not in draft and "moved=True" not in draft


def test_a_draft_that_takes_a_person_whole_names_the_call_to_delete(tmp_path: Path):
    """A person with no `geni(…)` entry whose mention the fold takes: left there, the mention would be claimed twice."""
    with _village(tmp_path) as v:
        assert _finish(v, "--write") == 0
        other = v / "persons" / "other.py"
        other.write_text('from verso.ru.dsl.persons import mention, person\n\nperson("savva_other",\n'
                         '       mention("r1:Заманиловка/12-3-46/1850/birth/m10/godparent1", "savva_kuzmich_chernilkin"))\n',
                         encoding="utf-8")
        assert load_errors(v) == []
        draft = _drafted(v, "godparent1", {})
        assert re.search(r'(?m)^# .*person\("savva_other", …\).*persons/other\.py', draft)
        _paste(v, draft)
        assert load_errors(v) != []
        other.unlink()
        assert load_errors(v) == []


def test_a_draft_never_takes_the_id_of_a_person_with_no_geni_entry(tmp_path: Path):
    with _village(tmp_path) as v:
        assert _finish(v, "--write") == 0
        persons = v / "persons" / "brjukvin.py"
        persons.write_text(persons.read_text(encoding="utf-8") + (
            '\nperson("savva_kuzmich_chernilkin",\n'
            '       mention("r1:Заманиловка/12-3-46/1850/birth/m7/father", "savva_kuzmich_chernilkin"))\n').replace(
                "birth/m7/father", "birth/m8/godparent1"), encoding="utf-8")
        draft = _drafted(v, "godparent1", {})
        assert 'person("savva_kuzmich_chernilkin_2"' in draft
        _paste(v, draft)
        assert load_errors(v) == []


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


def test_merge_plan_takes_a_profile_by_its_key(tmp_path: Path):
    """`--into` names the forgotten profile by its key, which the plan holds as its previous address; a name the plan
    forgets no profile by is a decision lost, and the report says the key beside the absorbed name."""
    dup = f"{_FOLDED}/father"
    plan = _plan(tmp_path, dup=dup)
    absorbed = address.loose_name(address.absorbed("geni_profile", dup))
    built = merge_plan.build(plan, {absorbed: "foma_lukich_brjukvin"}, into={dup: "sidor_chuzhoj"})
    [merge] = built.merges
    assert (merge.canonical, merge.keep_id, merge.via) == ("sidor_chuzhoj", "profile-3", "--into")
    assert f"{absorbed} ({dup})" in merge_plan.format_report(built, village="v", source="p")
    assert merge_plan.unmatched_into(plan, [dup, absorbed, _GODPARENT]) == [_GODPARENT]


@pytest.mark.parametrize("moved", [False, True], ids=["claimed twice", "against legacy"])
def test_merge_plan_refuses_folds_the_generator_refuses(tmp_path: Path, moved: bool):
    """With `legacy` standing, a mention two persons claim, or one that `legacy` gives to another person, is no
    merge: the generator refuses the village, and so does the command."""
    with _village(tmp_path) as v:
        assert merge_plan.load_move_list(v)
        [file] = [p for p in (v / "persons").glob("*.py") if f"{_FOLDED}/father" in p.read_text(encoding="utf-8")]
        text = file.read_text(encoding="utf-8")
        line = next(ln for ln in text.splitlines(keepends=True) if f'"{_FOLDED}/father"' in ln)
        if moved:
            text = text.replace(line, "")
        other = next(ln for ln in text.splitlines(keepends=True) if f'"{_FOLDED}/mother"' in ln)
        file.write_text(text.replace(other, other + line), encoding="utf-8")
        with pytest.raises(SystemExit, match="cannot load"):
            merge_plan.load_move_list(v)


@pytest.mark.parametrize("finished", [False, True], ids=["legacy", "mentions"])
def test_merge_plan_refuses_an_id_whose_slug_is_another_person(tmp_path: Path, finished: bool):
    """A mention's slug says whom its id named: where the record names another person there now, the id is not the
    fold's, and its profile merges into nobody."""
    with _village(tmp_path) as v:
        if finished:
            assert _finish(v, "--write") == 0
        [file] = [p for p in (v / "persons").glob("*.py") if f"{_FOLDED}/father" in p.read_text(encoding="utf-8")]
        text = file.read_text(encoding="utf-8")
        held = f'mention("{_FOLDED}/father", "{_slug("father")}")'
        assert held in text
        file.write_text(text.replace(held, held.replace(_slug("father"), "sidor_chuzhoj")), encoding="utf-8")
        with pytest.raises(SystemExit, match="cannot load"):
            merge_plan.load_move_list(v)


def test_merge_plan_refuses_a_config_of_res_names_for_a_keyed_plan(tmp_path: Path):
    """A config's res_names name no profile of a keyed plan: with it the unions alone would answer."""
    config = tmp_path / "old_config.py"
    config.write_text("profiles_to_consolidate = {}\nprofile_move_list = {}\n", encoding="utf-8")
    with _village(tmp_path) as v, pytest.raises(SystemExit, match="--config"):
        merge_plan.load_move_list(v, config)


@pytest.mark.parametrize("finished", [False, True], ids=["legacy", "mentions"])
def test_merge_plan_reads_the_folds_a_config_path_stands_for(tmp_path: Path, finished: bool):
    """`--config` of a village that writes its folds names the village: its mentions answer there too."""
    with _village(tmp_path) as v:
        if finished:
            assert _finish(v, "--write") == 0
        path = v / "generate_config_names.py.legacy"
        path.write_text("profiles_to_consolidate = {}\nprofile_move_list = {}\n", encoding="utf-8")
        moves = merge_plan.load_move_list(v, path)
        assert moves[f"{_FOLDED}/father"] == "foma_lukich_brjukvin" and moves == merge_plan.load_move_list(v)


def test_rekey_refuses_a_keyed_village(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    """An id of a keyed village is a resource's key: `verso r1-rekey --write` moves none, writes nothing and says what is
    written by hand."""
    with _village(tmp_path, crosswise=True) as v:
        assert _finish(v, "--write") == 0
        before = {p: p.read_bytes() for p in v.rglob("*") if p.is_file() and "__pycache__" not in p.parts}
        capsys.readouterr()
        assert r1_rekey.main(["--village", str(v), "--write"]) == 2
        out, err = capsys.readouterr()
        assert f"{_CROSSWISE}/godfather\t{_CROSSWISE}/godmother" in out and "gender=" in err
        assert {p: p.read_bytes() for p in v.rglob("*") if p.is_file() and "__pycache__" not in p.parts} == before


def test_a_repeat_of_a_keyed_village_is_tagged_by_hand(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    """A new record of a number written before the applied one takes its id, a live key: the command, which goes by the
    order, would tag the applied record. It refuses, and the tag written on the new record leaves every key alone."""
    with _village(tmp_path, by_sex=True) as v:
        assert _finish(v, "--write") == 0
        births = v / "1850" / "zamanilovka_births_1850.py"
        text = births.read_text(encoding="utf-8")
        profiles = _geni_dir(v) / "mk_1850_birth.tf"
        applied = _keys(profiles)
        new = _BIRTH.format(num=10, day=2, child="Титъ", surname="Чернилкинъ").lstrip()
        at = text.index("birth(10,")
        births.write_text(text[:at] + new + "\n                 " + text[at:], encoding="utf-8")
        capsys.readouterr()
        assert generate_tf.main(["--village", str(v)]) == 2 and "REP001" in capsys.readouterr().err
        written = births.read_bytes()
        assert r1_rekey.main(["--village", str(v), "--write"]) == 2 and "tag=" in capsys.readouterr().err
        assert births.read_bytes() == written
        births.write_text(text[:at] + new.replace("birth(10, Gender.MALE, 2, 2,", 'birth(10, Gender.MALE, 2, 2, tag="b",')
                          + "\n                 " + text[at:], encoding="utf-8")
        assert generate_tf.main(["--village", str(v)]) == 0, capsys.readouterr().err
        now = _keys(profiles)
        assert applied.items() <= now.items() and any("m10~b" in key for key in now)


def _keys(path: Path) -> dict[str, str]:
    """Each keyed entry of a generated file, by its key: what stands to the next one."""
    text = path.read_text(encoding="utf-8")
    parts = re.split(r'(?m)^ *"(r1:[^"]+)" *= *\{', text)
    return {key: body.split("\n    }")[0] for key, body in zip(parts[1::2], parts[2::2], strict=True)}


def test_ids_are_rewritten_past_a_unicode_line_break():
    """A line separator inside a comment ends no line of Python's: the literals after it are found where they stand."""
    text = '# one\u2028two\n# a\x0cb\nmention("old", "иван"), mention("other")\n'
    assert r1_rekey.rewrite_ids(text, {"old": "new"}) == text.replace('"old"', '"new"')
