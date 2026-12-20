"""The gate of a migration's plan (`check_plan(..., moves_only=True)`, `verso verify-plan --moves-only`) and the check
every plan of a village keyed by its records' ids passes (`identity_shift`): a key whose profile takes the person
another key of its record had. The people, the records and the archive are invented."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from verso.ru.consolidation import verify_plan as vp

_RECORD = "r1:Заманиловка/12-3-46/1850/birth/m7"


def _names(first: str, middle: str | None, last: str | None) -> dict[str, Any]:
    return {"ru": {"first_name": first, "middle_name": middle, "last_name": last, "birth_last_name": None,
                   "display_name": None, "nicknames": None}}


def _profile(gender: str, first: str, middle: str | None = None, last: str | None = None, **more: Any) -> dict[str, Any]:
    return {"id": "profile-1", "gender": gender, "names": _names(first, middle, last), **more}


def _keyed(rtype: str, key: str, actions: list[str], before: dict[str, Any] | None = None,
           after: dict[str, Any] | None = None, previous: str | None = None) -> dict[str, Any]:
    label = {"geni_profile": "p", "geni_union": "u", "geni_document": "d"}[rtype]
    change: dict[str, Any] = {"address": f'{rtype}.{label}["{key}"]', "mode": "managed", "type": rtype, "name": label,
                              "index": key, "change": {"actions": actions, "before": before, "after": after}}
    if previous is not None:
        change["previous_address"] = previous
    return change


def _plan(*changes: dict[str, Any], outputs: dict[str, Any] | None = None) -> dict[str, Any]:
    return {"resource_changes": list(changes), "output_changes": outputs or {}}


_ANNA = _profile("female", "Анна", "Ивановна", "Брюквина")
_SAVVA = _profile("male", "Савва", "Кузьмич", "Чернилкин")
_ILJA = _profile("male", "Илья", "Петрович", "Лежебокин")


def _kinds(violations: list[vp.Violation]) -> list[tuple[str, str]]:
    return [(v.kind, v.severity) for v in violations]


# --- --moves-only ----------------------------------------------------------------------------------------------

def test_moves_only_accepts_noop_moves():
    plan = _plan(_keyed("geni_profile", f"{_RECORD}/child", ["no-op"], _ANNA, _ANNA,
                        previous="geni_profile._1850_03_04_anna_ivanovna_brjukvina_mk_births_7_child"),
                 _keyed("geni_union", f"{_RECORD}#parents", ["no-op"], {"id": "union-1"}, {"id": "union-1"},
                        previous="geni_union.foma_and_agafija_7_1850"))
    assert vp.check_plan(plan, moves_only=True) == []


def test_moves_only_passes_a_changed_output():
    # The keyed tree's `<type>_keys_once` outputs are new in its first plan: the gate reads the resources alone.
    plan = _plan(_keyed("geni_profile", f"{_RECORD}/child", ["no-op"], _ANNA, _ANNA, previous="geni_profile.x"),
                 outputs={"geni_profile_keys_once": {"actions": ["create"], "before": None, "after": True}})
    assert vp.check_plan(plan, moves_only=True) == []


def test_moves_only_rejects_update():
    fixed = _profile("female", "Анна", "Ивановна", "Брюквина", about="Из записок семьи.")
    plan = _plan(_keyed("geni_profile", f"{_RECORD}/child", ["update"], _ANNA, fixed))
    violations = vp.check_plan(plan, moves_only=True)
    assert _kinds(violations) == [("not_a_move", "error")]
    assert violations[0].address == f'geni_profile.p["{_RECORD}/child"]'
    assert vp.check_plan(plan) == []                    # an update is what an ordinary plan is made of


@pytest.mark.parametrize("actions", [["forget"], ["create"], ["delete"], ["delete", "create"]])
def test_moves_only_rejects_forget(actions: list[str]):
    # A `removed` in a migration's batch is a `forget`: the batch moves, it releases nothing.
    plan = _plan(_keyed("geni_union", f"{_RECORD}#parents", actions, {"id": "union-1", "children": []}, None))
    assert ("not_a_move", "error") in _kinds(vp.check_plan(plan, moves_only=True))


def test_moves_only_passes_a_data_source_read():
    read = {"address": "data.geni_project.zamanilovka", "mode": "data", "type": "geni_project", "name": "zamanilovka",
            "change": {"actions": ["read"], "before": None, "after": {}}}
    assert vp.check_plan(_plan(read), moves_only=True) == []


# --- identity_shift --------------------------------------------------------------------------------------------

def _shifts(plan: dict[str, Any]) -> list[vp.Violation]:
    return [v for v in vp.check_plan(plan) if v.kind == "identity_shift"]


def test_identity_shift_insert_front():
    # `relatives=[A]` → `[X, A]`: relative1 becomes X, relative2 is created as A.
    plan = _plan(_keyed("geni_profile", f"{_RECORD}/relative1", ["update"], _SAVVA, _ILJA),
                 _keyed("geni_profile", f"{_RECORD}/relative2", ["create"], None, _SAVVA))
    shifts = _shifts(plan)
    assert [(v.severity, v.address) for v in shifts] == [("error", f'geni_profile.p["{_RECORD}/relative1"]')]
    assert f"{_RECORD}/relative2" in shifts[0].detail
    assert "moved" in shifts[0].detail


def test_identity_shift_insert_middle():
    # `[A, B]` → `[A, X, B]`: relative2 B → X, relative3 created as B.
    plan = _plan(_keyed("geni_profile", f"{_RECORD}/relative1", ["no-op"], _ANNA, _ANNA),
                 _keyed("geni_profile", f"{_RECORD}/relative2", ["update"], _SAVVA, _ILJA),
                 _keyed("geni_profile", f"{_RECORD}/relative3", ["create"], None, _SAVVA))
    assert [v.address for v in _shifts(plan)] == [f'geni_profile.p["{_RECORD}/relative2"]']


def test_identity_shift_same_first_name():
    # Two Savvas of different surnames swapped places: each key takes the other's person.
    other = _profile("male", "Савва", "Ильич", "Лежебокин")
    plan = _plan(_keyed("geni_profile", f"{_RECORD}/witness1", ["update"], _SAVVA, other),
                 _keyed("geni_profile", f"{_RECORD}/witness2", ["update"], other, _SAVVA))
    shifts = _shifts(plan)
    assert len(shifts) == 1                             # one pair, said once
    assert f"{_RECORD}/witness1" in shifts[0].detail and f"{_RECORD}/witness2" in shifts[0].detail


def test_identity_shift_godparent_swap():
    godmother = _profile("female", "Анна", "Ивановна", "Брюквина")
    plan = _plan(_keyed("geni_profile", f"{_RECORD}/godfather", ["update"], _SAVVA, {**godmother, "id": "profile-2"}),
                 _keyed("geni_profile", f"{_RECORD}/godmother", ["update"], godmother, {**_SAVVA, "id": "profile-3"}))
    assert len(_shifts(plan)) == 1


def test_edit_beside_namesake_passes():
    # One Savva's surname is fixed; the other Savva of the record is not touched.
    fixed = _profile("male", "Савва", "Кузьмич", "Чернилкинъ")
    plan = _plan(_keyed("geni_profile", f"{_RECORD}/witness1", ["update"], _SAVVA, fixed),
                 _keyed("geni_profile", f"{_RECORD}/witness2", ["no-op"], _profile("male", "Савва", "Ильич", "Сонин"),
                        _profile("male", "Савва", "Ильич", "Сонин")))
    assert _shifts(plan) == []


def test_name_fix_passes():
    fixed = _profile("female", "Анна", "Ивановна", "Брюквина-Сонина")
    plan = _plan(_keyed("geni_profile", f"{_RECORD}/mother", ["update"], _ANNA, fixed),
                 _keyed("geni_profile", f"{_RECORD}/father", ["update"], _SAVVA, {**_SAVVA, "about": "Из записок."}))
    assert _shifts(plan) == []


def test_identity_shift_reads_one_record_alone():
    # The same person under a key of another record is no shift: two records may name one man.
    other = "r1:Заманиловка/12-3-45/1849/marriage/3"
    plan = _plan(_keyed("geni_profile", f"{_RECORD}/relative1", ["update"], _SAVVA, _ILJA),
                 _keyed("geni_profile", f"{other}/witness1", ["create"], None, _SAVVA))
    assert _shifts(plan) == []


def test_identity_shift_passes_a_label_village():
    # A village still addressed by labels has no record to read a key's people by.
    before, after = _SAVVA, _ILJA
    plan = _plan({"address": "geni_profile.a", "mode": "managed", "type": "geni_profile", "name": "a",
                  "change": {"actions": ["update"], "before": before, "after": after}},
                 {"address": "geni_profile.b", "mode": "managed", "type": "geni_profile", "name": "b",
                  "change": {"actions": ["create"], "before": None, "after": before}})
    assert _shifts(plan) == []


def test_identity_shift_mutual_swap_across_records():
    # Two records' people corrected into each other: m7's child becomes m8's, m8's becomes m7's.
    other = "r1:Заманиловка/12-3-46/1850/birth/m8"
    plan = _plan(_keyed("geni_profile", f"{_RECORD}/child", ["update"], _SAVVA, _ILJA),
                 _keyed("geni_profile", f"{other}/child", ["update"], _ILJA, _SAVVA))
    shifts = _shifts(plan)
    assert len(shifts) == 1
    assert f"{_RECORD}/child" in shifts[0].detail and f"{other}/child" in shifts[0].detail


def test_namesakes_updated_in_two_records_pass():
    # One Savva in each of two records, each given the same fix: no one took anyone's place.
    other = "r1:Заманиловка/12-3-46/1850/birth/m8"
    fixed = _profile("male", "Савва", "Кузьмич", "Чернилкинъ")
    plan = _plan(_keyed("geni_profile", f"{_RECORD}/witness1", ["update"], _SAVVA, fixed),
                 _keyed("geni_profile", f"{other}/witness1", ["update"], _SAVVA, fixed),
                 _keyed("geni_profile", f"{other}/father", ["update"], _ILJA, _profile("male", "Илья", "Петрович",
                                                                                        "Лежебокинъ")))
    assert _shifts(plan) == []


def test_identity_shift_cycle_of_three_records():
    # Three records' children corrected round: m7's person goes to m8, m8's to m9, m9's to m7.
    fedot = _profile("male", "Федот", "Ильич", "Сонин")
    keys = [f"r1:Заманиловка/12-3-46/1850/birth/m{n}/child" for n in (7, 8, 9)]
    plan = _plan(_keyed("geni_profile", keys[0], ["update"], _SAVVA, _ILJA),
                 _keyed("geni_profile", keys[1], ["update"], _ILJA, fedot),
                 _keyed("geni_profile", keys[2], ["update"], fedot, _SAVVA))
    shifts = _shifts(plan)
    assert len(shifts) == 3
    assert all(any(key in v.detail for v in shifts) for key in keys)


def test_a_chain_of_namesakes_across_records_passes():
    # m8's child takes the name m7's child had, m7's child another: a chain, no one's place taken round.
    fedot = _profile("male", "Федот", "Ильич", "Сонин")
    plan = _plan(_keyed("geni_profile", f"{_RECORD}/child", ["update"], _SAVVA, _ILJA),
                 _keyed("geni_profile", "r1:Заманиловка/12-3-46/1850/birth/m8/child", ["update"], fedot, _SAVVA),
                 _keyed("geni_profile", "r1:Заманиловка/12-3-46/1850/birth/m9/child", ["update"], _ILJA, fedot
                        | {"names": {"ru": {"first_name": "Федот", "middle_name": "Ильичъ", "last_name": "Сонин"}}}))
    assert _shifts(plan) == []


def test_r1_union_replace_is_its_delete():
    plan = _plan(_keyed("geni_union", f"{_RECORD}#parents", ["delete", "create"],
                        {"id": "union-1", "children": ["profile-7"]}, {"children": ["profile-7"]}))
    assert _kinds(vp.check_plan(plan)) == [("union_delete", "error")]


def test_r1_union_delete_is_error():
    plan = _plan(_keyed("geni_union", f"{_RECORD}#parents", ["delete"], {"id": "union-1", "children": None}, None))
    assert _kinds(vp.check_plan(plan)) == [("union_delete", "error")]
    label = {"address": "geni_union.foma_and_agafija_7_1850", "type": "geni_union", "name": "foma_and_agafija_7_1850",
             "change": {"actions": ["delete"], "before": {"id": "union-1", "children": None}, "after": None}}
    assert _kinds(vp.check_plan(_plan(label))) == [("union_delete", "warning")]


def test_the_flag_reads_the_plan_as_moves_only(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    path = tmp_path / "plan.json"
    path.write_text(json.dumps(_plan(_keyed("geni_profile", f"{_RECORD}/child", ["update"], _ANNA,
                                            {**_ANNA, "about": "x"}))), encoding="utf-8")
    assert vp.main(["--plan", str(path)]) == 0
    assert vp.main(["--plan", str(path), "--moves-only"]) == 1
    assert "not_a_move" in capsys.readouterr().out
