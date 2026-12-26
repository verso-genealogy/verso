"""verso.ru.consolidation.merge_plan — the Geni-side work of a consolidation apply.

The synthetic plan is a miniature of a consolidation apply, whose merges and
detaches were worked out by hand from the plan JSON: a census head folded into
his canonical (a single-partner union left behind), a couple folded on both
sides (two unions Geni fuses), a renamed record, a dissolved canonical key, a
godparent, and a partner the plan drops.
"""
from __future__ import annotations

import csv
import json
import subprocess
from pathlib import Path
from typing import Any

import pytest

from verso.ru.consolidation import merge_plan as mp

# Geni ids — the canonicals' and the stubs' (dups).
NESTOR, VERA = "profile-1000008", "profile-1000012"       # canonical couple 1819
AVDEJ, AKSINJA = "profile-1000005", "profile-1000001"     # canonical couple 1827
FEOFAN, PRASKOVJA = "profile-1000004", "profile-1000073"  # Nestor's children, canonical
SILANTIJ, AGAFJA = "profile-1000006", "profile-1000014"    # the second couple, canonical
CHILD_1874, CHILD_1877, CHILD_1879 = "profile-1000013", "profile-1000009", "profile-1000007"
LUKJAN, GURIJ, SPIRIDON = "profile-1000011", "profile-1000029", "profile-1000038"
SON = "profile-1000016"

NESTOR_1858 = "profile-1000048"    # roll of 1858, household 21, member 1 → nestor_1780
EVGRAF_1858 = "profile-1000049"    # roll of 1858, member 2 → avdej_1811
AGRAFENA_1858 = "profile-1000046"  # roll of 1858, member 10, re-read «Аксинья» → aksinja_1811
SILANTIJ_1877 = "profile-1000003"   # dissolved key silantij_jakimovich_1877
OLGA_1877 = "profile-1000002"      # dissolved key olga_kondratievna_1877
GODPARENT = "profile-1000015"      # 1842 godfather → avdej_1811
LUKJAN_GP = "profile-1000010"      # 1872 godfather «Титъ Лукьяновъ», re-read Лукьянъ

MOVE_LIST = {
    "_1819_08_01_nestor_lavrentievich_mk_births_42_father": "nestor_1780",
    "_1858_01_18_nestor_lavrentievich_rs_21_1_family_member": "nestor_1780",
    "_1827_07_01_avdej_nestorovich_mk_marriages_6_groom": "avdej_1811",
    "_1858_01_18_evgraf_nestorovich_rs_21_2_family_member": "avdej_1811",
    "_1842_01_04_avdej_nestorovich_mk_births_1_god_parent_1": "avdej_1811",
    "_1827_07_01_aksinja_savelievna_mk_marriages_6_bride": "aksinja_1811",
    "_1858_01_18_aksinja_savelievna_rs_21_10_family_member": "aksinja_1811",
    "_1872_04_08_lukjan_jakimovich_mk_births_19_god_parent_1": "lukjan_jakimovich",
}


def _profile(name: str, pid: str, actions: tuple[str, ...] = ("no-op",), *,
             gender: str = "male", previous: str | None = None,
             unions: tuple[str, ...] = ()) -> dict[str, Any]:
    before = {"id": pid, "gender": gender, "unions": list(unions)}
    rc: dict[str, Any] = {
        "address": f"geni_profile.{name}", "type": "geni_profile", "name": name,
        "change": {"actions": list(actions), "before": before,
                   "after": None if actions == ("forget",) else dict(before)},
    }
    if previous:
        rc["previous_address"] = f"geni_profile.{previous}"
    return rc


def _union(name: str, uid: str | None, actions: tuple[str, ...], partners: list[str],
           children: list[str], after_partners: list[str | None] | None = None,
           after_children: list[str | None] | None = None, *,
           previous: str | None = None, unknown: tuple[str, ...] = ()) -> dict[str, Any]:
    """`unknown` names the sets that get a member the plan creates: Terraform leaves the whole of such a set out of
    `after` and says `true` in `after_unknown` (terraform 1.11.4 over the provider's schema)."""
    before = None if uid is None else {"id": uid, "partners": partners, "children": children}
    leaves = actions in (("forget",), ("delete",))
    after = None if leaves else {
        "id": uid,
        "partners": partners if after_partners is None else after_partners,
        "children": children if after_children is None else after_children,
    }
    rc: dict[str, Any] = {"address": f"geni_union.{name}", "type": "geni_union", "name": name,
                          "change": {"actions": list(actions), "before": before, "after": after}}
    if after is not None and unknown:
        rc["change"]["after"] = {k: v for k, v in after.items() if k not in unknown}
        rc["change"]["after_unknown"] = dict.fromkeys(unknown, True)
    if previous:
        rc["previous_address"] = f"geni_union.{previous}"
    return rc


def z2_plan() -> dict[str, Any]:
    return {"resource_changes": [
        # Canonicals. nestor_1780 is NEW this wave: `moved` from its keeper record, so
        # the keeper's id stands at the canonical address and the keeper's own
        # res_name addresses nothing (the CAUTION in the module docstring).
        _profile("nestor_1780", NESTOR, ("update",),
                 previous="_1819_08_01_nestor_lavrentievich_mk_births_42_father"),
        _profile("vera_1783", VERA, gender="female"),
        _profile("avdej_1811", AVDEJ, ("update",)),
        _profile("aksinja_1811", AKSINJA, gender="female"),
        _profile("feofan_1820", FEOFAN),
        _profile("praskovja_1807", PRASKOVJA, gender="female"),
        _profile("son_1840", SON),
        _profile("silantij_jakimovich_1874", SILANTIJ, ("update",)),
        _profile("agafja_kondratievna", AGAFJA, ("update",), gender="female"),
        _profile("child_1874", CHILD_1874),
        _profile("child_1877", CHILD_1877),
        _profile("child_1879", CHILD_1879, gender="female"),
        _profile("lukjan_jakimovich", LUKJAN),
        _profile("gurij_1840", GURIJ),
        _profile("spiridon_1830", SPIRIDON, gender="female"),
        # Stubs leaving terraform alive.
        _profile("_1858_01_18_nestor_lavrentievich_rs_21_1_family_member", NESTOR_1858, ("forget",)),
        _profile("_1858_01_18_evgraf_nestorovich_rs_21_2_family_member", EVGRAF_1858, ("forget",)),
        _profile("_1858_01_18_agrafena_savelievna_rs_21_10_family_member", AGRAFENA_1858, ("forget",),
                 gender="female"),
        _profile("silantij_jakimovich_1877", SILANTIJ_1877, ("forget",)),
        _profile("olga_kondratievna_1877", OLGA_1877, ("forget",), gender="female"),
        _profile("_1842_01_04_avdej_nestorovich_mk_births_1_god_parent_1", GODPARENT, ("forget",)),
        _profile("_1872_04_08_tit_lukjanovich_kuvshinnikov_mk_births_19_god_parent_1", LUKJAN_GP, ("forget",)),
        # Unions.
        _union("nestor_1780_and_vera_1783", "union-200015", ("update",), [NESTOR, VERA], [],
               after_children=[AVDEJ, FEOFAN, PRASKOVJA]),
        _union("_1858_01_18_nestor_lavrentievich_rs_21_1_family_member", "union-200004", ("forget",),
               [NESTOR_1858], [FEOFAN, EVGRAF_1858, PRASKOVJA]),
        _union("avdej_1811_and_aksinja_1811", "union-200001", ("update",), [AVDEJ, AKSINJA], [],
               after_children=[SON], previous="avdej_and_aksinja_m6_1827"),
        _union("evgraf_nestorovich_rs2_1858", "union-200005", ("forget",),
               [AGRAFENA_1858, EVGRAF_1858], [SON]),
        _union("silantij_jakimovich_1874_and_agafja_kondratievna", "union-200006", ("update",),
               [AGAFJA, SILANTIJ], [CHILD_1874],
               after_children=[CHILD_1874, CHILD_1877, CHILD_1879]),
        _union("silantij_jakimovich_1877_and_olga_kondratievna_1877", "union-200002", ("forget",),
               [OLGA_1877, SILANTIJ_1877], [CHILD_1877, CHILD_1879]),
        _union("spiridon_rs41_1858", "union-200003", ("update",), [GURIJ, SPIRIDON], [],
               after_partners=[SPIRIDON]),
        {"address": "geni_document.ir_1838", "type": "geni_document", "name": "ir_1838",
         "change": {"actions": ["delete", "create"], "before": {"id": "document-1"},
                    "after": {}}},
    ]}


def _by_dup(plan: mp.MergePlan) -> dict[str, mp.Merge]:
    return {m.dup_id: m for m in plan.merges}


def test_each_forgotten_stub_is_a_merge_into_its_canonical() -> None:
    merges = _by_dup(mp.build(z2_plan(), MOVE_LIST))
    assert {d: (m.keep_id, m.canonical) for d, m in merges.items()} == {
        NESTOR_1858: (NESTOR, "nestor_1780"),
        EVGRAF_1858: (AVDEJ, "avdej_1811"),
        AGRAFENA_1858: (AKSINJA, "aksinja_1811"),
        SILANTIJ_1877: (SILANTIJ, "silantij_jakimovich_1874"),
        OLGA_1877: (AGAFJA, "agafja_kondratievna"),
        GODPARENT: (AVDEJ, "avdej_1811"),
        LUKJAN_GP: (LUKJAN, "lukjan_jakimovich"),
    }
    assert merges[NESTOR_1858].command() == f"geni profile merge -yes {NESTOR} {NESTOR_1858}"


def test_keeper_id_is_read_under_the_canonical_address() -> None:
    # The keeper record's res_name is nowhere in the plan: `moved` already put its
    # id at the canonical's address.
    view = mp.read_plan(z2_plan())
    assert "_1819_08_01_nestor_lavrentievich_mk_births_42_father" not in view.profiles
    assert mp._holder_id(view, "nestor_1780") == NESTOR


def test_union_members_merge_before_the_apply_and_godparents_after() -> None:
    merges = _by_dup(mp.build(z2_plan(), MOVE_LIST))
    before = {d for d, m in merges.items() if m.phase == mp.BEFORE}
    after = {d for d, m in merges.items() if m.phase == mp.AFTER}
    assert before == {NESTOR_1858, EVGRAF_1858, AGRAFENA_1858, SILANTIJ_1877, OLGA_1877}
    assert after == {GODPARENT, LUKJAN_GP}
    assert any("collapsed: partner" in u for u in merges[NESTOR_1858].unions)


def test_a_union_geni_lists_but_this_state_does_not_manage_counts_too() -> None:
    plan = {"resource_changes": [
        _profile("tit_1800", "profile-1"),
        _profile("_1842_01_04_tit_mk_births_1_god_parent_1", "profile-2", ("forget",),
                 unions=("union-77",)),
    ]}
    merge = mp.build(plan, {"_1842_01_04_tit_mk_births_1_god_parent_1": "tit_1800"}).merges[0]
    assert merge.phase == mp.BEFORE
    assert merge.unions == ("union-77 (not in this state)",)


def test_old_name_of_a_renamed_record_finds_the_new_name_s_canonical() -> None:
    merges = _by_dup(mp.build(z2_plan(), MOVE_LIST))
    assert merges[AGRAFENA_1858].via == (
        "renamed record → _1858_01_18_aksinja_savelievna_rs_21_10_family_member")
    assert merges[LUKJAN_GP].via.startswith("renamed record")


def test_a_dissolved_key_is_found_through_the_union_its_children_join() -> None:
    merges = _by_dup(mp.build(z2_plan(), MOVE_LIST))
    assert merges[SILANTIJ_1877].via == "unions"
    assert merges[OLGA_1877].keep_id == AGAFJA  # by sex, not by order


def test_record_slot() -> None:
    assert mp.record_slot("_1872_04_08_tit_lukjanovich_kuvshinnikov_mk_births_19_god_parent_1") == (
        "_1872_04_08", "_mk_births_19_god_parent_1")
    assert mp.record_slot("_1838_06_28_zinaida_nikanorovna_ir_19_103_family_member") == (
        "_1838_06_28", "_ir_19_103_family_member")
    assert mp.record_slot("_1917_uljana_ermilovna_ezhevikina_list_110_listed") == (
        "_1917", "_list_110_listed")
    assert mp.record_slot("_1915_10_26_savelij_falaleev_ext_gwar_4_external") == (
        "_1915_10_26", "_ext_gwar_4_external")
    assert mp.record_slot("silantij_jakimovich_1877") is None


# A village keyed by its records' ids (`[geni] addresses = "r1"`): a plan's profile is a key — a persona's id, or a
# person's (`persons/*.py`). Invented: Обломовка, its book 99-9-999.
_R1_RECORD = "r1:Обломовка/99-9-999/1872/birth/19"
_R1_GODFATHER = f"{_R1_RECORD}/godfather"


def _keyed_profile(key: str, pid: str, actions: tuple[str, ...] = ("no-op",), *,
                   previous: str | None = None) -> dict[str, Any]:
    from verso.core.targets.geni import address
    before = {"id": pid, "gender": "male", "unions": []}
    rc: dict[str, Any] = {"address": address.render("geni_profile", key), "mode": "managed",
                          "type": "geni_profile", "name": "p", "index": key,
                          "change": {"actions": list(actions), "before": before,
                                     "after": None if actions == ("forget",) else dict(before)}}
    if previous:
        rc["previous_address"] = previous
    return rc


def test_record_slot_r1() -> None:
    """A persona's key is its record's id and its role; a person's id, a record's id alone and a union's key are no
    slot of a record."""
    assert mp.record_slot(_R1_GODFATHER) == (_R1_RECORD, "godfather")
    assert mp.record_slot("r1:Обломовка/99-9-999/1872/birth/m19~февр/godmother2") == (
        "r1:Обломовка/99-9-999/1872/birth/m19~февр", "godmother2")
    assert mp.record_slot("r1:Обломовка/99-9-999;2/1858/census/21/member7") == (
        "r1:Обломовка/99-9-999;2/1858/census/21", "member7")
    assert mp.record_slot("r1:Обломовка/card/wwi/99-9-999%2F12/person") == (
        "r1:Обломовка/card/wwi/99-9-999%2F12", "person")
    assert mp.record_slot(_R1_RECORD) is None
    assert mp.record_slot(f"{_R1_RECORD}#parents") is None
    assert mp.record_slot("tit_lukjanovich_kuvshinnikov") is None


def test_a_key_is_never_a_renamed_record() -> None:
    """A re-reading moves no key: the res_names of the same record and role in the move list name no canonical of
    a key."""
    move_list = {"_1872_04_08_tit_lukjanovich_mk_births_19_god_parent_1": "tit_1800",
                 f"{_R1_RECORD}/godfather2": "tit_1800"}
    assert mp.renamed_record(_R1_GODFATHER, move_list) is None


def test_merge_plan_over_a_keyed_plan() -> None:
    """A keyed plan: a persona forgotten, the person's profile and another persona of the record kept, a profile
    absorbed into a person (`absorbed_<hash>`, its key the previous address). No merge is resolved as a renamed
    record, and nothing breaks."""
    from verso.core.targets.geni import address
    absorbed = address.absorbed("geni_profile", f"{_R1_RECORD}/father")
    plan = {"resource_changes": [
        _keyed_profile(_R1_GODFATHER, "profile-1", ("forget",)),
        _keyed_profile(f"{_R1_RECORD}/child", "profile-2"),
        _keyed_profile("tit_lukjanovich_kuvshinnikov", "profile-3"),
        {**_profile(absorbed.split(".", 1)[1], "profile-4", ("forget",)),
         "previous_address": address.render("geni_profile", f"{_R1_RECORD}/father")},
    ]}
    move_list = {"_1872_04_08_tit_lukjanovich_kuvshinnikov_mk_births_19_god_parent_1": "tit_lukjanovich_kuvshinnikov",
                 "_1872_04_08_lukjan_titov_mk_births_19_father": "tit_lukjanovich_kuvshinnikov"}
    merges = _by_dup(mp.build(plan, move_list))
    assert set(merges) == {"profile-1", "profile-4"}
    assert not any(m.via.startswith("renamed record") for m in merges.values())
    assert merges["profile-1"].phase == mp.UNRESOLVED
    assert merges["profile-1"].dup == _R1_GODFATHER
    into = _by_dup(mp.build(plan, move_list, into={_R1_GODFATHER: "tit_lukjanovich_kuvshinnikov"}))
    assert (into["profile-1"].keep_id, into["profile-1"].via) == ("profile-3", "--into")


def test_single_partner_union_left_behind_is_detached_after_the_apply() -> None:
    plan = mp.build(z2_plan(), MOVE_LIST)
    detaches = {(d.profile_id, d.union_id) for d in plan.detaches}
    # Евграф (a dup) is detached as the canonical he merges into.
    assert {(FEOFAN, "union-200004"), (AVDEJ, "union-200004"), (PRASKOVJA, "union-200004")} <= detaches
    d = next(d for d in plan.detaches if d.profile_id == FEOFAN)
    assert d.command() == f"geni profile detach-union -yes {FEOFAN} union-200004"
    assert "one partner" in d.reason
    assert d.also_in.startswith("union-200015")


def test_a_couple_folded_on_both_sides_fuses_and_needs_no_detach() -> None:
    plan = mp.build(z2_plan(), MOVE_LIST)
    assert not any(d.union_id in ("union-200005", "union-200002") for d in plan.detaches)
    fuses = {(w.union_id, w.partner_union_id) for w in plan.watches if w.expect == "fuses"}
    assert fuses == {("union-200005", "union-200001"), ("union-200002", "union-200006")}
    assert any(w.union_id == "union-200004" and w.expect == "stays" for w in plan.watches)


def test_a_partner_the_plan_drops_is_detached_after_the_apply() -> None:
    plan = mp.build(z2_plan(), MOVE_LIST)
    dropped = [d for d in plan.detaches if d.union_id == "union-200003"]
    assert [d.profile_id for d in dropped] == [GURIJ]
    assert "drops a partner" in dropped[0].reason


def test_a_live_union_that_gets_a_new_member_loses_nobody() -> None:
    # A child, then a wife, that the plan creates: the set is unknown whole, and the living in it stay.
    plan = {"resource_changes": [
        _profile("father", "profile-1"), _profile("mother", "profile-2", gender="female"),
        _profile("elder", "profile-3"), _profile("widower", "profile-4"),
        _union("father_and_mother", "union-1", ("update",), ["profile-1", "profile-2"], ["profile-3"],
               unknown=("children",)),
        _union("widower", "union-2", ("update",), ["profile-4"], ["profile-3"], unknown=("partners",)),
        _union("both", "union-3", ("update",), ["profile-4"], ["profile-3"], unknown=("partners", "children")),
    ]}
    out = mp.build(plan, {})
    assert out.detaches == []
    (note,) = out.notes
    assert "3 union(s)" in note and "union-1 father_and_mother" in note and "second, refreshed tf-plan" in note
    text = mp.format_report(out, village="Глуповы Горы", source="_plan.json")
    assert "detach-union" not in text and note in text


def test_a_member_dropped_from_the_known_set_is_detached_beside_an_unknown_one() -> None:
    plan = {"resource_changes": [
        _profile("father", "profile-1"), _profile("stranger", "profile-2", gender="female"),
        _profile("elder", "profile-3"),
        _union("father", "union-1", ("update",), ["profile-1", "profile-2"], ["profile-3"],
               after_partners=["profile-1"], unknown=("children",)),
    ]}
    assert [(d.profile_id, d.union_id) for d in mp.build(plan, {}).detaches] == [("profile-2", "union-1")]


def test_a_living_member_is_never_detached_on_geni_by_run_after() -> None:
    plan = {"resource_changes": [
        _profile("father", "profile-1"), _profile("elder", "profile-3"),
        _profile("_1842_01_04_father_mk_births_1_god_parent_1", "profile-9", ("forget",)),
        _union("father", "union-1", ("update",), ["profile-1"], ["profile-3"], unknown=("children",)),
    ]}
    out = mp.build(plan, {"_1842_01_04_father_mk_births_1_god_parent_1": "father"})
    geni = FakeGeni(unions={"union-1": {"partners": ["profile-1"], "children": ["profile-3"]}})
    assert mp.run_detaches(out.detaches, geni, mp.Log(None), pause=0, say=_quiet) == 0
    assert not [c for c in geni.calls if c[0] == "detach"]
    assert [m.dup_id for m in out.phase(mp.AFTER)] == ["profile-9"]      # the merges are as before


def test_a_forgotten_union_s_child_that_a_new_member_hides_is_named_not_orphaned() -> None:
    stub = "_1858_01_18_father_rs_21_1_family_member"

    def notes(**known: Any) -> tuple[list[mp.Detach], str]:
        out = mp.build({"resource_changes": [
            _profile("father", "profile-1"), _profile("mother", "profile-2", gender="female"),
            _profile(stub, "profile-9", ("forget",)), _profile("elder", "profile-3"),
            _union("father_and_mother", "union-1", ("update",), ["profile-1", "profile-2"], [], **known),
            _union(stub, "union-5", ("forget",), ["profile-9"], ["profile-3"]),
        ]}, {stub: "father"})
        return out.detaches, "\n".join(out.notes)

    detaches, said = notes(unknown=("children",))
    assert detaches == [] and "only parent union" not in said
    assert "union-1 father_and_mother" in said and "geni profile detach-union -yes profile-3 union-5" in said
    detaches, _ = notes(after_children=["profile-3"])
    assert [(d.profile_id, d.union_id) for d in detaches] == [("profile-3", "union-5")]


def test_a_union_whose_child_is_hidden_names_no_canonical() -> None:
    # Two children leave with their union: one joins union-1, the other may join union-2, whose children are unknown.
    def plan(*unknown: str) -> dict[str, Any]:
        return {"resource_changes": [
            _profile("other", "profile-1"), _profile("tit", "profile-2"),
            _profile("tit_1877", "profile-9", ("forget",)),
            _profile("c1", "profile-3"), _profile("c2", "profile-4"),
            _union("other", "union-1", ("update",), ["profile-1"], [], after_children=["profile-3"]),
            _union("tit", "union-2", ("update",), ["profile-2"], [], unknown=unknown),
            _union("tit_1877", "union-9", ("forget",), ["profile-9"], ["profile-3", "profile-4"]),
        ]}
    (merge,) = mp.build(plan("children"), {}).merges
    assert (merge.phase, merge.keep_id) == (mp.UNRESOLVED, None)
    assert "profile-1" in merge.note and "--into" in merge.note
    # So does a child shown in union-1 that stood in union-2 already.
    stood = plan("children")
    stood["resource_changes"][5]["change"]["after"]["children"] = ["profile-3", "profile-4"]
    stood["resource_changes"][6]["change"]["before"]["children"] = ["profile-4"]
    assert mp.build(stood, {}).merges[0].phase == mp.UNRESOLVED
    # Against the config's answer the same evidence still stops the merge.
    assert mp.build(plan("children"), {"tit_1877": "tit"}).merges[0].phase == mp.CONFLICT
    assert mp.build(plan(), {}).merges[0].keep_id == "profile-1"


def test_a_union_kept_under_another_address_loses_nobody() -> None:
    # One Geni union under two addresses: the forgotten one lets go of nothing the other keeps.
    people = [_profile("father", "profile-1"), _profile("elder", "profile-3"), _profile("younger", "profile-4"),
              _profile("mother", "profile-2", gender="female")]
    gone = _union("twin", "union-1", ("forget",), ["profile-1"], ["profile-3"])
    hidden = _union("father", "union-1", ("update",), ["profile-1"], ["profile-3"], unknown=("partners",))
    shown = _union("father", "union-1", ("update",), ["profile-1"], ["profile-3"],
                   after_partners=["profile-1", "profile-2"])
    for kept in (hidden, shown):
        assert mp.build({"resource_changes": [*people, gone, kept]}, {}).detaches == []
    both = ["profile-3", "profile-4"]           # two addresses kept, each listing one of the children
    out = mp.build({"resource_changes": [
        *people, _union("a", "union-1", ("update",), ["profile-1"], both, after_children=["profile-3"]),
        _union("b", "union-1", ("update",), ["profile-1"], both, after_children=["profile-4"])]}, {})
    assert out.detaches == []


def test_a_child_that_may_join_a_stranger_s_union_is_said_so() -> None:
    # The union the child may stand in shares no partner with the one forgotten; more of them are counted.
    out = mp.build({"resource_changes": [
        _profile("x", "profile-1"), _profile("a", "profile-2"), _profile("c", "profile-3"),
        _union("x", "union-1", ("forget",), ["profile-1"], ["profile-3"]),
        _union("a", "union-2", ("update",), ["profile-2"], [], unknown=("children",)),
    ]}, {})
    (note,) = out.notes
    assert "union-2 a" in note and "only parent union" not in note
    assert "geni profile detach-union -yes profile-3 union-1" in note


def test_a_union_that_fuses_before_its_new_partner_comes_is_not_detached_from() -> None:
    # The merge leaves two unions of the father alone, which Geni fuses before the apply adds the wife it creates.
    stub = "_1858_01_18_father_rs_21_1_family_member"
    out = mp.build({"resource_changes": [
        _profile("father", "profile-1"), _profile(stub, "profile-9", ("forget",)), _profile("elder", "profile-3"),
        _union("father", "union-1", ("update",), ["profile-1"], ["profile-3"], unknown=("partners",)),
        _union(stub, "union-9", ("forget",), ["profile-9"], ["profile-3"]),
    ]}, {stub: "father"})
    assert out.detaches == []
    assert {(w.union_id, w.expect) for w in out.watches} == {("union-9", "fuses"), ("union-1", "absorbs")}
    # No merge, nothing to fuse them: the child both unions hold is detached from the one forgotten.
    out = mp.build({"resource_changes": [
        _profile("father", "profile-1"), _profile("elder", "profile-3"),
        _union("father", "union-1", ("update",), ["profile-1"], [], after_children=["profile-3"], unknown=("partners",)),
        _union("twin", "union-9", ("forget",), ["profile-1"], ["profile-3"]),
    ]}, {})
    assert [(d.profile_id, d.union_id) for d in out.detaches] == [("profile-3", "union-9")]


def test_a_couple_hidden_from_the_child_s_side_cannot_confirm_a_merge() -> None:
    # The dup's union leaves, its child shown in a union whose partners are unknown.
    stub = "_1858_01_18_tit_rs_21_1_family_member"

    def merge(move_list: dict[str, str], **known: Any) -> mp.Merge:
        return mp.build({"resource_changes": [
            _profile("tit", "profile-1"), _profile("ermolaj", "profile-2"), _profile(stub, "profile-9", ("forget",)),
            _profile("elder", "profile-3"),
            _union("ermolaj", "union-1", ("update",), ["profile-2"], [], after_children=["profile-3"], **known),
            _union(stub, "union-9", ("forget",), ["profile-9"], ["profile-3"]),
        ]}, move_list).merges[0]
    assert merge({stub: "tit"}).phase == mp.CONFLICT
    unread = merge({stub: "tit"}, unknown=("partners",))
    assert unread.phase == mp.BEFORE and "check by hand" in unread.note and "union-1 ermolaj" in unread.note
    nobody = merge({}, unknown=("partners",))
    assert nobody.phase == mp.UNRESOLVED and "union-1 ermolaj" in nobody.note and "dropped from the DSL" not in nobody.note


def test_a_merge_the_unions_cannot_confirm_says_so() -> None:
    stub = "_1850_01_01_tit_mk_births_3_father"

    def merge(**known: Any) -> mp.Merge:
        return mp.build({"resource_changes": [
            _profile("tit", "profile-1"), _profile("ermolaj", "profile-2"), _profile(stub, "profile-9", ("forget",)),
            _union("u", "union-1", ("update",), ["profile-9"], [], **known),
        ]}, {stub: "tit"}).merges[0]
    assert merge(after_partners=["profile-2"]).phase == mp.CONFLICT
    unread = merge(unknown=("partners",))
    assert unread.phase == mp.BEFORE and "check by hand" in unread.note and "union-1 u" in unread.note
    assert merge(after_partners=["profile-1"]).note == ""


def test_no_detach_from_a_union_while_a_partner_s_merge_is_open() -> None:
    # The dup's union leaves, one child shown beside the canonical, the other hidden: who the dup is stays open.
    def plan(*unknown: str) -> dict[str, Any]:
        return {"resource_changes": [
            _profile("tit", "profile-1"), _profile("mother", "profile-2", gender="female"),
            _profile("stranger", "profile-5"), _profile("tit_1877", "profile-9", ("forget",)),
            _profile("c1", "profile-3"), _profile("c2", "profile-4"),
            _union("tit_and_mother", "union-1", ("update",), ["profile-1", "profile-2"], [],
                   after_children=["profile-3"]),
            _union("stranger", "union-5", ("update",), ["profile-5"], [], unknown=unknown),
            _union("tit_1877", "union-9", ("forget",), ["profile-9", "profile-2"], ["profile-3", "profile-4"]),
        ]}
    out = mp.build(plan("children"), {})
    assert out.merges[0].phase == mp.UNRESOLVED and out.detaches == []
    shown, hidden = out.notes
    assert "profile-3 also stands in union-1 tit_and_mother" in shown and "profile-4 may also stand in" in hidden
    for note, child in ((shown, "profile-3"), (hidden, "profile-4")):
        assert "merge of profile-9 is not decided" in note and "BEFORE the apply" in note
        assert note.endswith(f"geni profile detach-union -yes {child} union-9")
    # Once named, the two unions fuse; named as another man, his child is detached.
    assert mp.build(plan("children"), {}, into={"tit_1877": "tit"}).detaches == []
    other = mp.build(plan("children"), {}, into={"tit_1877": "stranger"})
    assert [(d.profile_id, d.union_id) for d in other.detaches] == [("profile-3", "union-9")]


def test_no_detach_from_a_union_that_may_be_another_couple_s() -> None:
    # The union swaps the stub for another man than the config's, and its child with him.
    stub = "_1850_01_01_tit_mk_births_3_father"
    plan = {"resource_changes": [
        _profile("tit", "profile-1"), _profile("ermolaj", "profile-2"), _profile(stub, "profile-9", ("forget",)),
        _profile("elder", "profile-3"), _profile("younger", "profile-4"),
        _union("u", "union-1", ("update",), ["profile-9"], ["profile-3"], after_partners=["profile-2"],
               after_children=["profile-4"]),
    ]}
    out = mp.build(plan, {stub: "tit"})
    assert out.merges[0].phase == mp.CONFLICT and out.detaches == []
    assert "the plan drops the child profile-3" in out.notes[0]
    out = mp.build(plan, {stub: "tit"}, into={stub: "ermolaj"})
    assert [(d.profile_id, d.union_id) for d in out.detaches] == [("profile-3", "union-1")]


def test_a_union_that_names_a_dup_by_its_id_follows_the_merge() -> None:
    # A hand-written union lists the dup's own Geni id: after the merge it holds the canonical.
    people = [_profile("tit", "profile-1"), _profile("mother", "profile-2", gender="female"),
              _profile("elder", "profile-3"), _profile("tit_gp", "profile-9", ("forget",))]
    by_hand = _union("by_hand", "union-7", ("no-op",), ["profile-9", "profile-2"], ["profile-3"])
    out = mp.build({"resource_changes": [*people, by_hand]}, {"tit_gp": "tit"})
    assert out.merges[0].phase == mp.BEFORE and out.detaches == [] and out.notes == []
    # A forgotten union of the same couple fuses with it.
    twin = _union("tit", "union-8", ("forget",), ["profile-1", "profile-2"], ["profile-3"])
    out = mp.build({"resource_changes": [*people, by_hand, twin]}, {"tit_gp": "tit"})
    assert out.detaches == []
    assert ("union-8", "fuses", "union-7") in {(w.union_id, w.expect, w.partner_union_id) for w in out.watches}
    # As a child: the one detached is the survivor, from the union forgotten.
    listed = _union("by_hand", "union-7", ("no-op",), ["profile-2"], ["profile-9"])
    alone = _union("old", "union-8", ("forget",), ["profile-3"], ["profile-9"])
    out = mp.build({"resource_changes": [*people, listed, alone]}, {"tit_gp": "tit"})
    assert [(d.profile_id, d.union_id) for d in out.detaches] == [("profile-1", "union-8")]


def test_a_dup_merged_into_another_dup_is_followed_to_the_last() -> None:
    def build(union: dict[str, Any], *more: dict[str, Any]) -> mp.MergePlan:
        return mp.build({"resource_changes": [
            _profile("tit", "profile-1"), _profile("mother", "profile-2", gender="female"),
            _profile("elder", "profile-3"), _profile("tit_gp", "profile-9", ("forget",)),
            _profile("tit_old", "profile-8", ("forget",)), union, *more,
        ]}, {"tit_gp": "tit"}, into={"tit_old": "profile-9"})
    for named in ("profile-9", "profile-1"):    # the union names the middle of the chain, or its end
        out = build(_union("u", "union-7", ("update",), ["profile-8", "profile-2"], ["profile-3"],
                           after_partners=[named, "profile-2"]))
        assert {m.keep_id for m in out.merges} == {"profile-9", "profile-1"} and out.detaches == []
    out = build(_union("u", "union-7", ("no-op",), ["profile-9", "profile-2"], ["profile-3"]),
                _union("old", "union-8", ("forget",), ["profile-8", "profile-2"], ["profile-3"]))
    assert out.detaches == []
    assert ("union-8", "fuses") in {(w.union_id, w.expect) for w in out.watches}


def test_no_detach_while_the_other_union_s_couple_or_the_child_is_open() -> None:
    people = [_profile("tit", "profile-1"), _profile("mother", "profile-2", gender="female"),
              _profile("elder", "profile-3"), _profile("ermolaj", "profile-5"),
              _profile("lost", "profile-9", ("forget",))]
    couple = ["profile-1", "profile-2"]
    lost_before = _union("b", "union-2", ("update",), ["profile-9"], [], after_partners=["profile-1", "profile-5"],
                         after_children=["profile-3"])
    lost_after = _union("b", "union-2", ("update",), ["profile-5"], [], after_partners=["profile-9"],
                        after_children=["profile-3"])
    for other in (lost_before, lost_after):
        for left in (_union("a", "union-1", ("update",), couple, ["profile-3"], after_children=[]),
                     _union("a", "union-1", ("forget",), couple, ["profile-3"])):
            out = mp.build({"resource_changes": [*people, left, other]}, {})
            assert out.merges[0].phase == mp.UNRESOLVED
            assert "profile-3" not in {d.profile_id for d in out.detaches}
            assert any("detach-union -yes profile-3 union-1" in n and "profile-9 is not decided" in n for n in out.notes)
    # The child itself is the one not decided.
    out = mp.build({"resource_changes": [
        *people, _union("a", "union-1", ("forget",), couple, ["profile-9"]),
        _union("b", "union-2", ("no-op",), ["profile-5"], ["profile-9"])]}, {})
    assert out.detaches == [] and any("detach-union -yes profile-9 union-1" in n for n in out.notes)


def test_no_detach_while_another_union_may_be_the_same_couple() -> None:
    # `lost` may be Tit: then union-2 is his marriage too, and Geni fuses it with union-1.
    def said(left: dict[str, Any], *more: dict[str, Any], partners: list[str], into: dict[str, str] | None = None,
             **known: Any) -> tuple[set[tuple[str, str]], str]:
        out = mp.build({"resource_changes": [
            _profile("tit", "profile-1"), _profile("mother", "profile-2", gender="female"),
            _profile("elder", "profile-3"), _profile("ermolaj", "profile-5"),
            _profile("lost", "profile-9", ("forget",)), left,
            _union("b", "union-2", ("update",), partners, [], **known), *more,
        ]}, {}, into=into)
        return {(d.profile_id, d.union_id) for d in out.detaches}, "\n".join(out.notes)
    couple = ["profile-1", "profile-2"]
    partner = _union("a", "union-1", ("update",), couple, [], after_partners=["profile-5", "profile-2"])
    child = _union("a", "union-1", ("update",), couple, ["profile-3"], after_children=[])
    cases: list[tuple[dict[str, Any], str, tuple[str, ...]]] = [
        (partner, "profile-1", ()), (child, "profile-3", ("children",))]
    for left, member, unknown in cases:
        detaches, notes = said(left, partners=["profile-9", "profile-2"], unknown=unknown)
        assert detaches == set() and "profile-9 is not decided" in notes
        assert f"detach-union -yes {member} union-1" in notes
        # No couple of his: the drop is a drop.
        assert said(left, partners=["profile-9", "profile-5"], unknown=unknown)[0] == {(member, "union-1")}
    # A forgotten union beside it, its child in a third.
    gone = _union("a", "union-1", ("forget",), couple, ["profile-3"])
    third = _union("c", "union-3", ("update",), ["profile-5"], [], after_children=["profile-3"])
    detaches, notes = said(gone, third, partners=["profile-9", "profile-2"])
    assert detaches == set() and "profile-9 is not decided" in notes
    # Settled, the two fuse, though the apply gives the kept one another partner.
    detaches, notes = said(gone, partners=["profile-9", "profile-2"], after_partners=["profile-5", "profile-2"],
                           after_children=["profile-3"], into={"lost": "tit"})
    assert ("profile-3", "union-1") not in detaches


def test_a_partner_s_parents_not_decided_do_not_hold_his_own_detach() -> None:
    out = mp.build({"resource_changes": [
        _profile("tit", "profile-1"), _profile("mother", "profile-2", gender="female"),
        _profile("lost", "profile-9", ("forget",)),
        _union("u", "union-1", ("update",), ["profile-1", "profile-2"], [], after_partners=["profile-2"]),
        _union("parents", "union-3", ("no-op",), ["profile-9"], ["profile-1"]),
    ]}, {})
    assert [(d.profile_id, d.union_id) for d in out.detaches] == [("profile-1", "union-1")]


def test_a_circle_of_merges_ends() -> None:
    out = mp.build({"resource_changes": [
        _profile("a", "profile-8", ("forget",)), _profile("b", "profile-9", ("forget",)), _profile("c", "profile-3"),
        _union("u", "union-1", ("forget",), ["profile-8"], ["profile-3"]),
    ]}, {}, into={"a": "profile-9", "b": "profile-8"})
    assert out.detaches == [] and len(out.merges) == 2


def test_two_kept_unions_the_merges_make_one_couple_lose_nobody() -> None:
    def build(**known: Any) -> mp.MergePlan:
        return mp.build({"resource_changes": [
            _profile("tit", "profile-1"), _profile("mother", "profile-2", gender="female"),
            _profile("elder", "profile-3"), _profile("tit_1877", "profile-9", ("forget",)),
            _union("a", "union-1", ("update",), ["profile-1", "profile-2"], ["profile-3"], after_children=[]),
            _union("b", "union-2", ("update",), ["profile-9", "profile-2"], [],
                   after_partners=["profile-1", "profile-2"], **known),
        ]}, {"tit_1877": "tit"})
    for known in ({"after_children": ["profile-3"]}, {"unknown": ("children",)}):
        out = build(**known)
        assert out.detaches == [] and "Geni fuses the two" in out.notes[0] and "union-2 b" in out.notes[0]
        assert "stand apart: geni profile detach-union -yes profile-3 union-1" in out.notes[0]
    assert [(d.profile_id, d.union_id) for d in build().detaches] == [("profile-3", "union-1")]
    # Two of one couple already: nothing makes Geni fuse them, but a merge of a partner both name may.
    def alike(father: str) -> mp.MergePlan:
        return mp.build({"resource_changes": [
            _profile("tit", "profile-1"), _profile("mother", "profile-2", gender="female"),
            _profile("elder", "profile-3"), _profile("tit_1877", "profile-9", ("forget",)),
            _union("a", "union-1", ("update",), [father, "profile-2"], ["profile-3"], after_children=[]),
            _union("b", "union-2", ("no-op",), [father, "profile-2"], ["profile-3"]),
        ]}, {"tit_1877": "tit"})
    assert [(d.profile_id, d.union_id) for d in alike("profile-1").detaches] == [("profile-3", "union-1")]
    assert alike("profile-9").detaches == [] and "union-2 b" in alike("profile-9").notes[0]


def test_only_a_union_that_can_be_the_couple_s_holds_a_detach() -> None:
    # A father's own union is forgotten, his child in the marriage: whose union `lost` keeps matters only if it may be his.
    def detaches(lost: str, before: list[str], after: list[str | None]) -> set[tuple[str, str]]:
        out = mp.build({"resource_changes": [
            _profile("tit", "profile-1"), _profile("mother", "profile-2", gender="female"),
            _profile("elder", "profile-3"), _profile("ermolaj", "profile-5"),
            _profile("lost", "profile-9", ("forget",), gender=lost),
            _union("couple", "union-1", ("no-op",), ["profile-1", "profile-2"], ["profile-3"]),
            _union("death", "union-8", ("forget",), ["profile-1"], ["profile-3"]),
            _union("of_lost", "union-2", ("update",), before, [], after_partners=after),
        ]}, {})
        return {(d.profile_id, d.union_id) for d in out.detaches if d.union_id == "union-8"}
    listed = {("profile-3", "union-8")}
    assert detaches("male", ["profile-9"], ["profile-9", "profile-2"]) == set()      # as it stands before the apply
    assert detaches("male", ["profile-9", "profile-2"], ["profile-9"]) == set()      # and after it
    assert detaches("female", ["profile-9"], ["profile-9"]) == listed                # a woman is not Tit
    assert detaches("male", ["profile-9", "profile-5"], ["profile-9", "profile-5"]) == listed    # nor is a couple he alone


def test_a_hand_written_union_that_names_an_undecided_dup_loses_nobody() -> None:
    # The union names `lost` by his Geni id in the place of a member: he may be that member.
    def detaches(lost: str = "male", **after: Any) -> list[tuple[str, str]]:
        out = mp.build({"resource_changes": [
            _profile("tit", "profile-1"), _profile("mother", "profile-2", gender="female"),
            _profile("elder", "profile-3"), _profile("lost", "profile-9", ("forget",), gender=lost),
            _union("u", "union-1", ("update",), ["profile-1", "profile-2"], ["profile-3"], **after),
        ]}, {})
        assert out.merges[0].phase == mp.UNRESOLVED
        assert bool(out.detaches) != any("profile-9 is not decided" in n for n in out.notes)
        return [(d.profile_id, d.union_id) for d in out.detaches]
    assert detaches(after_partners=["profile-9", "profile-2"]) == []
    assert detaches(after_children=["profile-9"]) == []
    assert detaches("female", after_children=["profile-9"]) == [("profile-3", "union-1")]     # a girl is not `elder`
    # Another address of the same union names him.
    couple = ["profile-1", "profile-2"]
    out = mp.build({"resource_changes": [
        _profile("tit", "profile-1"), _profile("mother", "profile-2", gender="female"),
        _profile("elder", "profile-3"), _profile("lost", "profile-9", ("forget",)),
        _union("u", "union-1", ("update",), couple, ["profile-3"], after_children=[]),
        _union("by_hand", "union-1", ("update",), couple, [], after_children=["profile-9"]),
    ]}, {})
    assert out.detaches == [] and any("detach-union -yes profile-3 union-1" in n for n in out.notes)


def test_a_dup_whose_id_a_kept_profile_has_is_merged_already() -> None:
    # A refreshed plan after the merge, the dup's key gone from the config: only the id says who he is.
    def build(move_list: dict[str, str], after: str = "profile-1", *, into: dict[str, str] | None = None,
              tit: tuple[str, ...] = ("no-op",)) -> mp.MergePlan:
        return mp.build({"resource_changes": [
            _profile("tit", "profile-1", tit), _profile("mother", "profile-2", gender="female"),
            _profile("elder", "profile-3"), _profile("ermolaj", "profile-5"),
            _profile("tit_1877", "profile-1", ("forget",)),
            _union("tit_and_mother", "union-1", ("update",), ["profile-1", "profile-2"], ["profile-3"],
                   after_partners=[after, "profile-2"]),
            _union("tit_1877", "union-9", ("forget",), ["profile-1"], ["profile-3"]),
        ]}, move_list, into=into)
    out = build({})
    assert (out.merges[0].phase, out.merges[0].canonical, out.merges[0].keep_id) == (mp.DONE, "tit", "profile-1")
    assert [(d.profile_id, d.union_id) for d in out.detaches] == [("profile-3", "union-9")]
    # A living man is no dup of whoever takes his place in a union.
    assert build({}, after="profile-5").merges[0].phase == mp.DONE
    # The config folds him into another man than the one who has his id: nobody is merged.
    out = build({"tit_1877": "ermolaj"})
    assert out.merges[0].phase == mp.CONFLICT and "profile-1 is tit's too" in out.merges[0].note
    assert "--into tit_1877=tit" in out.merges[0].note
    # Nor by hand, for the merge would take the living Tit away; his own drop is then a note.
    out = build({"tit_1877": "ermolaj"}, after="profile-5", into={"tit_1877": "ermolaj"})
    assert out.merges[0].phase == mp.CONFLICT and "profile-1" not in {d.profile_id for d in out.detaches}
    assert any("detach-union -yes profile-1 union-1" in n for n in out.notes)
    assert build({"tit_1877": "ermolaj"}, into={"tit_1877": "tit"}).merges[0].phase == mp.DONE
    # An address the plan deletes keeps nobody.
    assert build({}, tit=("delete",)).merges[0].phase == mp.UNRESOLVED


def test_merges_that_go_round_are_never_run() -> None:
    out = mp.build({"resource_changes": [
        _profile("a", "profile-8", ("forget",)), _profile("b", "profile-9", ("forget",)),
        _profile("mother", "profile-2", gender="female"), _profile("elder", "profile-3"),
        _profile("c", "profile-7", ("forget",)),
        _union("u", "union-1", ("update",), ["profile-8", "profile-2"], ["profile-3"],
               after_partners=["profile-9", "profile-2"]),
    ]}, {}, into={"a": "profile-9", "b": "profile-8", "c": "profile-8"})
    merges = _by_dup(out)
    for dup in ("profile-8", "profile-9"):
        assert (merges[dup].phase, merges[dup].keep_id) == (mp.UNRESOLVED, None)
        assert "go round" in merges[dup].note and "--into" in merges[dup].note
    assert merges["profile-7"].phase == mp.AFTER        # it leads into the circle, and is none of it
    assert out.detaches == []


def test_a_child_a_fusion_leaves_with_two_couples_is_said_so() -> None:
    def notes(third: bool = True, **known: Any) -> list[str]:
        out = mp.build({"resource_changes": [
            _profile("tit", "profile-1"), _profile("elder", "profile-3"), _profile("ermolaj", "profile-5"),
            _profile("tit_1877", "profile-9", ("forget",)),
            _union("tit", "union-1", ("update",), ["profile-1"], [], **known),
            _union("tit_1877", "union-9", ("forget",), ["profile-9"], ["profile-3"]),
            _union("ermolaj", "union-3", ("update",), ["profile-5"], [], after_children=["profile-3"] if third else []),
        ]}, {}, into={"tit_1877": "tit"})
        assert out.detaches == [] and {w.expect for w in out.watches} >= {"fuses", "absorbs"}
        return [n for n in out.notes if "profile-3 goes to" in n]
    (note,) = notes()
    assert "goes to union-3 ermolaj" in note and "with union-1 tit" in note and "second, refreshed tf-plan" in note
    assert notes(after_children=["profile-3"]) == [] and notes(unknown=("children",)) == []
    assert notes(third=False) == []


def test_a_detach_already_listed_needs_no_note_of_the_fusion() -> None:
    out = mp.build({"resource_changes": [
        _profile("tit", "profile-1"), _profile("elder", "profile-3"), _profile("ermolaj", "profile-5"),
        _profile("tit_1877", "profile-9", ("forget",)),
        _union("tit", "union-1", ("update",), ["profile-1"], ["profile-3"], after_children=[]),
        _union("tit_1877", "union-9", ("forget",), ["profile-9"], ["profile-3"]),
        _union("ermolaj", "union-3", ("update",), ["profile-5"], [], after_children=["profile-3"]),
    ]}, {}, into={"tit_1877": "tit"})
    assert [(d.profile_id, d.union_id) for d in out.detaches] == [("profile-3", "union-1")] and out.notes == []


def test_a_child_with_no_other_parent_union_is_not_detached() -> None:
    plan = {"resource_changes": [
        _profile("father", "profile-1"),
        _profile("_1842_09_13_father_mk_deaths_38_relative", "profile-2", ("forget",)),
        _profile("infant", "profile-3"),
        _union("infant_and_father_d38_1842", "union-5", ("forget",), ["profile-2"], ["profile-3"]),
    ]}
    out = mp.build(plan, {"_1842_09_13_father_mk_deaths_38_relative": "father"})
    assert out.detaches == []
    assert any("only parent union" in n for n in out.notes)


def test_config_and_unions_disagreeing_is_a_conflict_and_never_run() -> None:
    # The config folds the stub into `tit`, but the union swaps it for `ermolaj`.
    plan = {"resource_changes": [
        _profile("tit", "profile-1"),
        _profile("ermolaj", "profile-2"),
        _profile("_1850_01_01_tit_mk_births_3_father", "profile-9", ("forget",)),
        _union("u", "union-1", ("update",), ["profile-9"], [], after_partners=["profile-2"]),
    ]}
    out = mp.build(plan, {"_1850_01_01_tit_mk_births_3_father": "tit"})
    assert out.merges[0].phase == mp.CONFLICT
    assert "profile-2" in out.merges[0].note
    assert mp.run_merges(out.merges, FakeGeni(), mp.Log(None), pause=0, say=lambda _: None) == []
    # --into is the operator's decision and overrides the cross-check.
    out = mp.build(plan, {"_1850_01_01_tit_mk_births_3_father": "tit"},
                   into={"_1850_01_01_tit_mk_births_3_father": "tit"})
    assert out.merges[0].phase == mp.BEFORE


def test_unresolved_and_already_merged() -> None:
    plan = {"resource_changes": [
        _profile("tit", "profile-1"),
        _profile("_1850_01_01_lost_mk_births_3_child", "profile-8", ("forget",)),
        # A refreshed plan after the merge: state already follows the survivor.
        _profile("_1850_01_01_tit_mk_births_4_father", "profile-1", ("forget",)),
    ]}
    out = _by_dup(mp.build(plan, {"_1850_01_01_tit_mk_births_4_father": "tit"}))
    assert out["profile-8"].phase == mp.UNRESOLVED
    assert "--into" in out["profile-8"].note
    assert out["profile-1"].phase == mp.DONE


def test_into_names_a_canonical_or_a_profile() -> None:
    plan = {"resource_changes": [
        _profile("tit", "profile-1"),
        _profile("_1850_01_01_lost_mk_births_3_child", "profile-8", ("forget",)),
    ]}
    for target in ("tit", "profile-1"):
        merge = mp.build(plan, {}, into={"_1850_01_01_lost_mk_births_3_child": target}).merges[0]
        assert (merge.keep_id, merge.canonical, merge.phase) == ("profile-1", "tit", mp.AFTER)


def test_a_dissolved_key_in_no_union_is_found_in_the_config_history() -> None:
    plan = {"resource_changes": [
        _profile("tit_gp_1817", "profile-1"),
        _profile("tit_gp_1820", "profile-2", ("forget",)),
    ]}
    moves = {"_1820_01_01_tit_mk_births_3_god_parent_1": "tit_gp_1817"}

    def history(key: str) -> tuple[list[str], str] | None:
        return (["_1820_01_01_tit_mk_births_3_god_parent_1"], "abc^") if key == "tit_gp_1820" else None

    merge = mp.build(plan, moves, history=history).merges[0]
    assert (merge.keep_id, merge.canonical, merge.phase) == ("profile-1", "tit_gp_1817", mp.AFTER)
    assert merge.via == "git abc^: the key's records"


def test_profile_names_in_reads_the_config_without_running_it() -> None:
    source = (
        "from nowhere import GeniProfile\n"
        "profiles_to_consolidate = {\n"
        "    'a': {'profile_names': ['x', 'y'], 'preference': GeniProfile(last_name='Z')},\n"
        "}\n"
        "profiles_to_consolidate.update({'b': {'profile_names': ['z']}})\n")
    assert mp.profile_names_in(source, "a") == ["x", "y"]
    assert mp.profile_names_in(source, "b") == ["z"]
    assert mp.profile_names_in(source, "c") is None


def test_declared_in_history_reads_the_revision_before_the_key_was_dropped(tmp_path: Path) -> None:
    def git(*args: str) -> None:
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *args],
                       cwd=tmp_path, check=True, capture_output=True)

    config = tmp_path / "village" / "generate_config_names.py"
    config.parent.mkdir()
    git("init", "-q")
    config.write_text("profiles_to_consolidate = {'old_key': {'profile_names': ['r1', 'r2']}}\n")
    git("add", ".")
    git("commit", "-qm", "add")
    config.write_text("profiles_to_consolidate = {'new_key': {'profile_names': ['r1', 'r2']}}\n")
    git("commit", "-qam", "dissolve")
    found = mp.declared_in_history(config, "old_key")
    assert found is not None and found[0] == ["r1", "r2"] and found[1].endswith("^")
    assert mp.declared_in_history(config, "never_there") is None
    # Dropped in the working tree only: HEAD still declares it.
    config.write_text("profiles_to_consolidate = {}\n")
    assert mp.declared_in_history(config, "new_key") == (["r1", "r2"], "HEAD")


def test_report_orders_the_work() -> None:
    text = mp.format_report(mp.build(z2_plan(), MOVE_LIST), village="Глуповы Горы",
                            source="plan.json", plan_json="plan.json")
    sections = [text.index(f"── {n}.") for n in range(1, 7)]
    assert sections == sorted(sections)
    assert text.index(f"merge -yes {NESTOR} {NESTOR_1858}") < sections[1]
    assert sections[3] < text.index(f"merge -yes {AVDEJ} {GODPARENT}") < sections[4]
    assert sections[4] < text.index(f"detach-union -yes {FEOFAN} union-200004") < sections[5]
    assert "1 geni_document(s) replaced" in text
    assert f"geni conflicts show {NESTOR}" in text



def test_the_apply_step_runs_the_gate_in_the_village_module() -> None:
    """Step 3 is typed from the workspace root: each terraform line names the village's module, the plan
    is saved and exported where verify-plan reads it, the gate runs before the apply, and the apply takes
    the plan the gate read — never a bare `terraform apply`."""
    text = mp.format_report(mp.build(z2_plan(), MOVE_LIST), village="Глуповы Горы",
                            source="plan.json", plan_json="plan.json")
    step = text[text.index("── 3."):text.index("── 4.")]
    module = "-chdir='Глуповы Горы/terraform/geni'"
    expected = [f"terraform {module} plan -out=.plan",
                f"terraform {module} show -json .plan > 'Глуповы Горы/_plan.json'",
                "verso verify-plan --village 'Глуповы Горы'",
                f"terraform {module} apply .plan"]
    said = [line for line in step.splitlines() if line.startswith(("terraform", "verso verify-plan"))]
    assert said == expected


# ── Running it ─────────────────────────────────────────────────────────────


def _quiet(_: str) -> None:
    pass


def _guid(profile_id: str) -> str:
    """An invented guid of a short profile id: Geni's are another number."""
    return "6000" + profile_id.removeprefix("profile-")


class FakeGeni:
    """Geni as far as merge_plan talks to it. `flip` lists keeps Geni absorbs."""

    def __init__(self, flip: set[str] | None = None,
                 unions: dict[str, dict[str, Any]] | None = None) -> None:
        self.merged_into: dict[str, str] = {}
        self.flip = flip or set()
        self.unions = unions or {}
        self.calls: list[tuple[str, ...]] = []
        self.profile_unions: dict[str, list[str]] = {}   # what `profile get` lists (API urls)
        self.web: dict[str, list[dict[str, Any]]] = {}    # what `profile unions` lists (the tree view)
        self.web_ids: dict[str, str] = {}                 # a web id → the short id of its union

    def profile(self, profile_id: str) -> dict[str, Any]:
        return {"id": profile_id, "merged_into": self.merged_into.get(profile_id),
                "guid": _guid(profile_id), "unions": self.profile_unions.get(profile_id, [])}

    def web_unions(self, profile_id: str) -> list[dict[str, Any]]:
        self.calls.append(("unions", profile_id))
        return self.web.get(profile_id, [])

    def union(self, union_id: str) -> dict[str, Any]:
        return self.unions.get(union_id, {"id": union_id})

    def merge(self, keep: str, dup: str) -> str:
        self.calls.append(("merge", keep, dup))
        survivor, absorbed = (dup, keep) if keep in self.flip else (keep, dup)
        self.merged_into[absorbed] = survivor
        return json.dumps({"result": f"{absorbed} merged into {survivor} with conflicts"})

    def detach(self, profile_id: str, union_id: str) -> str:
        self.calls.append(("detach", profile_id, union_id))
        u = self.unions[self.web_ids.get(union_id, union_id)]
        u["children"] = [c for c in u.get("children") or [] if c != profile_id]
        return json.dumps({"status": "detached"})


def test_run_merges_reports_a_flip_and_follows_it(tmp_path: Path) -> None:
    plan = mp.build(z2_plan(), MOVE_LIST)
    geni = FakeGeni(flip={AVDEJ})
    log = mp.Log(tmp_path / "log.tsv")
    out = mp.run_merges(plan.phase(mp.BEFORE), geni, log, pause=0, say=lambda _: None)
    flip = next(o for o in out if o.status == "flip")
    assert (flip.keep, flip.survivor) == (AVDEJ, EVGRAF_1858)
    assert "FLIP  avdej_1811" in mp.format_flips(out)

    # After the flip the godfather goes to the survivor, not into the husk (a 403).
    after = mp.run_merges(plan.phase(mp.AFTER), geni, log, pause=0, say=lambda _: None)
    assert ("merge", EVGRAF_1858, GODPARENT) in geni.calls
    assert all(o.status == "merged" for o in after)

    # A re-run skips what is done.
    again = mp.run_merges(plan.phase(mp.BEFORE), geni, log, pause=0, say=lambda _: None)
    assert {o.status for o in again} == {"skipped"}

    rows = list(csv.DictReader((tmp_path / "log.tsv").open(encoding="utf-8"), delimiter="\t"))
    assert rows[0].keys() >= {"keep", "dup", "survivor", "status"}
    assert [r["status"] for r in rows].count("flip") == 1


def test_check_unions_says_which_way_geni_fused() -> None:
    plan = mp.build(z2_plan(), MOVE_LIST)
    geni = FakeGeni(unions={
        "union-200001": {"id": "union-200001", "partners": [AVDEJ, AKSINJA], "children": [SON]},
        "union-200005": {"id": "union-200005"},                                   # husk: as planned
        "union-200002": {"id": "union-200002", "partners": [SILANTIJ, AGAFJA]},  # Geni kept it
        "union-200006": {"id": "union-200006"},                                   # ...and emptied ours
        "union-200004": {"id": "union-200004", "partners": [NESTOR], "children": [FEOFAN]},
    })
    lines = mp.check_unions(plan.watches, geni)
    text = "\n".join(lines)
    assert "HUSK  union-200005" in text and "✓ fused into union-200001" in text
    assert "⚠ Geni kept THIS union and emptied union-200006" in text
    assert any(line.startswith("HUSK  union-200006") and "points at a husk" in line for line in lines)
    assert "✓ stays" in text


def test_run_detaches_follows_merges_and_skips_non_members() -> None:
    geni = FakeGeni(unions={"union-200004": {"id": "union-200004", "children": [EVGRAF_1858, FEOFAN]}})
    geni.merged_into[AVDEJ] = EVGRAF_1858   # the flip of the before-merges
    detaches = [mp.Detach(AVDEJ, "union-200004", "geni_union.x", "why"),
                mp.Detach(PRASKOVJA, "union-200004", "geni_union.x", "why")]
    said: list[str] = []
    failures = mp.run_detaches(detaches, geni, mp.Log(None), pause=0, say=said.append)
    assert failures == 0
    assert geni.calls == [("detach", EVGRAF_1858, "union-200004")]
    assert said[-1] == f"union-200004: still holds {FEOFAN}"
    mp.run_detaches([mp.Detach(FEOFAN, "union-200004", "geni_union.x", "why")], geni,
                    mp.Log(None), pause=0, say=said.append)
    assert said[-1] == "union-200004: now an empty husk — terraform no longer manages it"


def test_main_reads_a_village(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    village = tmp_path / "Село"
    village.mkdir()
    (village / "generate_config_names.py").write_text(
        "profile_move_list = {}\n"
        f"profiles_to_consolidate = {{k: {{'profile_names': []}} for k in {sorted(set(MOVE_LIST.values()))!r}}}\n"
        + "".join(f"profiles_to_consolidate[{v!r}]['profile_names'].append({k!r})\n"
                  for k, v in MOVE_LIST.items()),
        encoding="utf-8")
    (village / "_plan.json").write_text(json.dumps(z2_plan()), encoding="utf-8")
    assert mp.main(["--village", str(village)]) == 0
    out = capsys.readouterr().out
    assert f"geni profile merge -yes {NESTOR} {NESTOR_1858}" in out
    assert mp.main(["--village", str(village), "--json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert len(data["merges"]) == 7 and len(data["detaches"]) == 4


# ── A larger synthetic plan ────────────────────────────────────────────────


def test_z2_reproduces_the_merges_worked_out_by_hand() -> None:
    """tests/data/merge_plan_z2.json is a synthetic fast plan cut to what matters.
    The merges are the ones worked out by hand; the detaches are the ones run
    after the apply (Прасковья, Авдей, Феофан; Нифонт; Гурий from Спиридон's union)."""
    data = json.loads((Path(__file__).parent / "data" / "merge_plan_z2.json").read_text("utf-8"))
    plan = mp.build(data["plan"], data["move_list"])
    pairs = {ph: {(m.keep_id, m.dup_id) for m in plan.phase(ph)} for ph in (mp.BEFORE, mp.AFTER)}
    assert pairs[mp.BEFORE] == {(f"profile-{k}", f"profile-{d}") for k, d in (
        ("1000050", "1000044"), ("1000077", "1000035"),
        ("1000074", "1000072"), ("1000056", "1000064"),
        ("1000081", "1000037"), ("1000054", "1000017"),
        ("1000043", "1000028"), ("1000051", "1000059"))}
    assert pairs[mp.AFTER] == {(f"profile-{k}", f"profile-{d}") for k, d in (
        ("1000077", "1000062"), ("1000030", "1000019"),
        ("1000045", "1000024"), ("1000047", "1000075"))}
    assert {(d.profile_id, d.union_id) for d in plan.detaches} == {
        ("profile-1000079", "union-200033"), ("profile-1000077", "union-200033"),
        ("profile-1000060", "union-200033"), ("profile-1000041", "union-200034"),
        ("profile-1000070", "union-200018")}
    # Geni kept 200013 and 200010, as the moved blocks expect.
    assert {(w.union_id, w.partner_union_id) for w in plan.watches if w.expect == "fuses"} == {
        ("union-200023", "union-200013"), ("union-200016", "union-200010")}
    assert plan.documents_replaced == 26


def test_z2_flips_carry_into_the_after_apply_work() -> None:
    """Geni flipped two of the eight: Авдей kept 1000035 (the 1858 stub) and
    Силантий 1000028. The godfather's merge and Авдей's detach then go to
    the survivors — the 403 on a husk the batch path warns about, avoided."""
    data = json.loads((Path(__file__).parent / "data" / "merge_plan_z2.json").read_text("utf-8"))
    plan = mp.build(data["plan"], data["move_list"])
    unions = {"union-200033": {"children": ["profile-1000060", "profile-1000035",
                                               "profile-1000079"]}}
    geni = FakeGeni(flip={"profile-1000077", "profile-1000043"}, unions=unions)
    before = mp.run_merges(plan.phase(mp.BEFORE), geni, mp.Log(None), pause=0, say=_quiet)
    assert sorted((o.keep, o.survivor) for o in before if o.status == "flip") == [
        ("profile-1000043", "profile-1000028"),
        ("profile-1000077", "profile-1000035")]
    mp.run_merges(plan.phase(mp.AFTER), geni, mp.Log(None), pause=0, say=_quiet)
    assert ("merge", "profile-1000035", "profile-1000062") in geni.calls
    mp.run_detaches([d for d in plan.detaches if d.union_id == "union-200033"], geni,
                    mp.Log(None), pause=0, say=_quiet)
    assert ("detach", "profile-1000035", "union-200033") in geni.calls
    assert unions["union-200033"]["children"] == []


# ── Detach by the web id where a profile stands in two unions ─────────────

_API = "https://www.geni.com/api/"


def _two_parent_unions() -> FakeGeni:
    """A son in the father's one-parent union the plan forgot (union-300001) and in the couple's union the plan
    keeps (union-300002): the same child, a partner shared — go-geni's own match finds both."""
    son, father, mother = "profile-3000001", "profile-3000002", "profile-3000003"
    geni = FakeGeni(unions={"union-300001": {"id": "union-300001", "partners": [father], "children": [son]},
                            "union-300002": {"id": "union-300002", "partners": [father, mother], "children": [son]}})
    geni.profile_unions[son] = [_API + "union-300001", _API + "union-300002"]
    geni.web[son] = [
        {"web_id": "6000000999000000002", "partners": [_guid(father), _guid(mother)], "children": [_guid(son)]},
        {"web_id": "6000000999000000001", "partners": [_guid(father)], "children": [_guid(son)]},
        {"web_id": "6000000999000000001", "partners": [_guid(father)], "children": [_guid(son)]},  # repeated
    ]
    geni.web_ids = {"6000000999000000001": "union-300001", "6000000999000000002": "union-300002"}
    return geni


def test_a_detach_from_one_of_two_unions_goes_by_the_web_id() -> None:
    geni = _two_parent_unions()
    said: list[str] = []
    failures = mp.run_detaches([mp.Detach("profile-3000001", "union-300001", "geni_union.x", "why")], geni,
                               mp.Log(None), pause=0, say=said.append)
    assert failures == 0
    assert geni.calls == [("unions", "profile-3000001"), ("detach", "profile-3000001", "6000000999000000001")]
    assert said[0].startswith("detach  profile-3000001 from union-300001 (web id 6000000999000000001): ")
    assert said[-1] == "union-300001: still holds profile-3000002"           # the father's alone, as before


def test_a_detach_from_a_profiles_only_union_keeps_the_short_id() -> None:
    geni = _two_parent_unions()
    geni.profile_unions["profile-3000001"] = [_API + "union-300001"]
    mp.run_detaches([mp.Detach("profile-3000001", "union-300001", "geni_union.x", "why")], geni,
                    mp.Log(None), pause=0, say=_quiet)
    assert geni.calls == [("detach", "profile-3000001", "union-300001")]


def test_a_tree_view_placeholder_partner_does_not_hide_the_union() -> None:
    geni = _two_parent_unions()
    geni.web["profile-3000001"][1]["partners"].append("-123456789f")      # a slot the API omits
    mp.run_detaches([mp.Detach("profile-3000001", "union-300001", "geni_union.x", "why")], geni,
                    mp.Log(None), pause=0, say=_quiet)
    assert ("detach", "profile-3000001", "6000000999000000001") in geni.calls


def test_a_web_id_no_union_answers_is_a_failure_that_says_so(tmp_path: Path) -> None:
    geni = _two_parent_unions()
    geni.web["profile-3000001"][1]["children"] = []
    geni.web["profile-3000001"][2]["children"] = ["6000999"]          # one web id, listed with other members
    said: list[str] = []
    log = mp.Log(tmp_path / "log.tsv")
    failures = mp.run_detaches([mp.Detach("profile-3000001", "union-300001", "geni_union.x", "why")], geni,
                               log, pause=0, say=said.append)
    assert failures == 1
    assert not any(c[0] == "detach" for c in geni.calls)
    assert said[0] == ("FAILED  detach profile-3000001 from union-300001: none of the 2 union(s) the tree view "
                       "lists for profile-3000001 (6000000999000000001, 6000000999000000002) holds union-300001's "
                       "members — read "
                       "`geni profile unions profile-3000001` and detach by the web id: "
                       "geni profile detach-union -yes profile-3000001 <web-id>")
    rows = list(csv.DictReader((tmp_path / "log.tsv").open(encoding="utf-8"), delimiter="\t"))
    assert rows[0]["status"] == "failed"


def test_two_unions_of_the_same_members_are_refused_by_name() -> None:
    geni = _two_parent_unions()
    twin = {"web_id": "6000000999000000003", "partners": [_guid("profile-3000002")],
            "children": [_guid("profile-3000001")]}
    geni.web["profile-3000001"].append(twin)
    said: list[str] = []
    failures = mp.run_detaches([mp.Detach("profile-3000001", "union-300001", "geni_union.x", "why")], geni,
                               mp.Log(None), pause=0, say=said.append)
    assert failures == 1
    assert "union-300001's members are those of 2 unions of profile-3000001 " \
           "(6000000999000000001, 6000000999000000003)" in said[0]


def test_geni_cli_reads_the_tree_views_unions(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: list[list[str]] = []

    def run(args: list[str], **_: Any) -> Any:
        seen.append(args)
        out = '{"profile": "6000123", "unions": null}' if args[1:3] == ["profile", "unions"] else "{}"
        return type("Done", (), {"returncode": 0, "stdout": out, "stderr": ""})()
    monkeypatch.setattr(mp.subprocess, "run", run)
    assert mp.GeniCli("geni").web_unions("profile-123") == []
    assert seen == [["geni", "profile", "unions", "profile-123"]]


def test_the_couples_union_is_never_taken_for_the_one_the_tree_view_lacks() -> None:
    """The forgotten union has no web id the tree view gives: only the couple's union is listed, which shares the
    child and a partner — go-geni's own rule would take it. Refused instead."""
    geni = _two_parent_unions()
    geni.web["profile-3000001"] = geni.web["profile-3000001"][:1]
    said: list[str] = []
    assert mp.run_detaches([mp.Detach("profile-3000001", "union-300001", "geni_union.x", "why")], geni,
                           mp.Log(None), pause=0, say=said.append) == 1
    assert not any(c[0] == "detach" for c in geni.calls)
    assert "the tree view lists 1 union(s) of profile-3000001 (6000000999000000002), the API 2" in said[0]


def test_a_partner_slot_only_the_tree_view_has_does_not_match_a_partnerless_union() -> None:
    geni = _two_parent_unions()
    geni.unions["union-300001"]["partners"] = []
    geni.web["profile-3000001"][1]["partners"] = ["-123456789f"]
    geni.web["profile-3000001"][2]["partners"] = ["-123456789f"]
    mp.run_detaches([mp.Detach("profile-3000001", "union-300001", "geni_union.x", "why")], geni,
                    mp.Log(None), pause=0, say=_quiet)
    assert ("detach", "profile-3000001", "6000000999000000001") in geni.calls
    geni.calls.clear()
    geni.unions["union-300001"]["children"] = ["profile-3000001"]   # back as it stood
    geni.web["profile-3000001"][0]["partners"] = ["-1f"]          # now the couple's union reads partnerless too
    assert mp.run_detaches([mp.Detach("profile-3000001", "union-300001", "geni_union.x", "why")], geni,
                           mp.Log(None), pause=0, say=_quiet) == 1


def test_a_member_without_a_guid_is_said(monkeypatch: pytest.MonkeyPatch) -> None:
    geni = _two_parent_unions()
    real = geni.profile

    def profile(pid: str) -> dict[str, Any]:
        return {**real(pid), "guid": None} if pid == "profile-3000002" else real(pid)
    monkeypatch.setattr(geni, "profile", profile)
    said: list[str] = []
    mp.run_detaches([mp.Detach("profile-3000001", "union-300001", "geni_union.x", "why")], geni,
                    mp.Log(None), pause=0, say=said.append)
    assert "profile-3000002, a member of the union, has no guid on Geni" in said[0]


def test_a_profile_listing_bare_union_ids_counts_them_too() -> None:
    geni = _two_parent_unions()
    geni.profile_unions["profile-3000001"] = ["union-300001", "union-300002", "union-300001"]
    mp.run_detaches([mp.Detach("profile-3000001", "union-300001", "geni_union.x", "why")], geni,
                    mp.Log(None), pause=0, say=_quiet)
    assert ("detach", "profile-3000001", "6000000999000000001") in geni.calls
