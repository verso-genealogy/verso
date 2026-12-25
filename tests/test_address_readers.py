"""Every reader of a plan's or a state's addresses names a resource through `verso.core.targets.geni.address`: a
`for_each` block's keys are two resources, not one `p`; a label reads as it did. The keys are invented."""
from __future__ import annotations

import json
import subprocess
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from verso.core.targets.geni import address

K1 = "r1:Заманиловка Нижняя/48-1-930/1853/birth/m4/child"
K2 = "r1:Заманиловка Нижняя/48-1-930/1853/birth/f5/godparent2"


def _rc(rtype: str, key: str | None, actions: list[str], before: dict[str, Any] | None = None,
        after: dict[str, Any] | None = None, label: str = "_x") -> dict[str, Any]:
    """A plan's `resource_changes[]` entry as Terraform writes it: keyed (`index`) or a label."""
    if key is None:
        return {"address": f"{rtype}.{label}", "mode": "managed", "type": rtype, "name": label,
                "change": {"actions": actions, "before": before, "after": after}}
    return {"address": address.render(rtype, key), "mode": "managed", "type": rtype,
            "name": address.KIND_LABEL[rtype], "index": key,
            "change": {"actions": actions, "before": before, "after": after}}


def _state(rtype: str, guids: dict[str, str], *, labels: dict[str, str] | None = None) -> dict[str, Any]:
    """A state: one `for_each` block of `guids` (key → guid), and a resource for each label (label → guid)."""
    keyed = {"mode": "managed", "type": rtype, "name": address.KIND_LABEL[rtype], "each": "map",
             "instances": [{"index_key": k, "attributes": {"guid": g, "id": g}} for k, g in guids.items()]}
    alone = [{"mode": "managed", "type": rtype, "name": label, "instances": [{"attributes": {"guid": g, "id": g}}]}
             for label, g in (labels or {}).items()]
    return {"resources": [keyed, *alone]}


def _tool(name: str) -> str:
    return name


def _ran(stdout: str) -> Callable[..., subprocess.CompletedProcess[str]]:
    """A stand-in for subprocess.run that prints `stdout`."""
    def run(*args: object, **kwargs: object) -> subprocess.CompletedProcess[str]:
        return subprocess.CompletedProcess([str(a) for a in args], 0, stdout=stdout, stderr="")
    return run


def test_the_names():
    """The three helpers the readers take."""
    assert address.name(address.render("geni_profile", K1)) == K1
    assert address.name("geni_profile._1913_01_30_x") == "_1913_01_30_x"
    assert address.change_name(_rc("geni_union", K2, ["create"])) == K2
    assert address.change_name({"mode": "data", "type": "geni_profile", "name": "x",
                                "address": "data.geni_profile.x"}) == "x"
    state = _state("geni_profile", {K1: "g1"})
    assert address.instance_name(state["resources"][0], state["resources"][0]["instances"][0]) == K1
    assert address.instance_name({"mode": "data", "type": "geni_profile", "name": "x"}, {}) == "x"


def test_detector_names_each_key():
    from verso.ru.consolidation import detector
    plan = {"resource_changes": [_rc("geni_profile", K1, ["no-op"], {"id": "profile-1"}),
                                 _rc("geni_profile", K2, ["no-op"], {"id": "profile-1"}),
                                 _rc("geni_profile", None, ["no-op"], {"id": "profile-1"}, label="_old")]}
    assert detector.collect_profile_ids(plan) == {"profile-1": [K1, K2, "_old"]}


def test_triage_unions_names_a_key():
    from verso.ru.consolidation import triage_unions
    assert triage_unions._resource_name(address.render("geni_profile", K1)) == K1
    assert triage_unions._resource_name("geni_profile._old") == "_old"


def test_document_sync_names_each_key(tmp_path: Path):
    from verso.ru.consolidation import document_sync
    changes = [_rc("geni_document", key, ["update"], {"id": f"document-{i}"}, {"text": "т", "projects": []})
               for i, key in enumerate((K1, K2))]
    (tmp_path / "plan.json").write_text(json.dumps({"resource_changes": changes}), encoding="utf-8")
    assert [d["name"] for d in document_sync.changed_documents(tmp_path / "plan.json")] == [K1, K2]


def test_moved_blocks_reads_a_key_as_its_name():
    from verso.ru.consolidation import moved_blocks
    plan = {"resource_changes": [_rc("geni_profile", K1, ["delete"], {"id": "profile-1"}),
                                 _rc("geni_profile", K2, ["delete"], {"id": "profile-2"})]}
    _, unpaired = moved_blocks.pair_profiles(plan)
    assert sorted(unpaired) == sorted([(K1, "profile-1"), (K2, "profile-2")])


def test_batches_build_finds_a_keyed_diff():
    from verso.ru.consolidation.batches import build
    keyed = address.render("geni_profile", K1)
    text = (f"  # {keyed} will be updated in-place\n  ~ resource \"geni_profile\" \"p\" {{\n      x = 1\n    }}\n"
            "  # geni_profile._old will be updated in-place\n  ~ resource \"geni_profile\" \"_old\" {\n"
            "      x = 2\n    }\n")
    assert sorted(build.diffs_by_address(text)) == sorted([keyed, "geni_profile._old"])


def test_stale_moved_reads_each_key_of_the_state(monkeypatch: pytest.MonkeyPatch):
    from verso.ru.consolidation import stale_moved
    listed = "\n".join([address.render("geni_profile", K1), address.render("geni_profile", K2),
                        "geni_profile._old", "data.geni_profile.x", "geni_union.u[\"k\"]"]) + "\n"
    monkeypatch.setattr(stale_moved, "tool", _tool)
    monkeypatch.setattr(stale_moved.subprocess, "run",
                        _ran(listed))
    assert stale_moved.read_state("Заманиловка Нижняя") == {K1, K2, "_old"}


def test_review_ratchet_reads_each_document_key(tmp_path: Path):
    from verso.ru.cli import review_ratchet
    dump = tmp_path / "state.txt"
    dump.write_text("\n".join([address.render("geni_document", K1), address.render("geni_document", K2),
                               "geni_document._old", "geni_profile._x"]) + "\n", encoding="utf-8")
    assert review_ratchet.state_documents(tmp_path, str(dump)) == {K1, K2, "_old"}


@pytest.mark.parametrize(("module", "function"), [("verso.ru.consolidation.candidates", "build_state_guid_index"),
                                                  ("verso.ru.consolidation.conflict_capture", "guid_to_resource")])
def test_the_guid_indexes_name_each_key(module: str, function: str, monkeypatch: pytest.MonkeyPatch,
                                        tmp_path: Path):
    import importlib
    mod = importlib.import_module(module)
    state = json.dumps(_state("geni_profile", {K1: "g1", K2: "g2"}, labels={"_old": "g3"}))
    monkeypatch.setattr(mod, "tool", _tool)
    monkeypatch.setattr(mod.subprocess, "run", _ran(state))
    index = getattr(mod, function)(tmp_path)
    by_name = index if function == "build_state_guid_index" else {v: k for k, v in index.items()}
    assert by_name == {K1: "g1", K2: "g2", "_old": "g3"}


def test_facts_compares_two_keys(monkeypatch: pytest.MonkeyPatch, tmp_path: Path):
    from verso.ru.cli import facts
    state = json.dumps(_state("geni_profile", {K1: "g1", K2: "g2"}))
    monkeypatch.setattr(facts, "tool", _tool)
    monkeypatch.setattr(subprocess, "run", _ran(state))
    assert facts.state_compare(tmp_path)([K1, K2]) == "https://www.geni.com/merge/compare/g1?to=g2"


def test_generate_tf_reads_a_keyed_moved_block():
    from verso.ru.cli import generate_tf
    text = (f"moved {{\n  from = geni_profile._old\n  to   = {address.render('geni_profile', K1)}\n}}\n"
            "moved {\n  from = geni_profile._a\n  to   = geni_profile._b\n}\n")
    assert generate_tf._previous_keepers(text) == {K1: "_old", "_b": "_a"}


def test_merge_plan_reads_each_key():
    from verso.ru.consolidation import merge_plan
    plan = {"resource_changes": [
        _rc("geni_profile", K1, ["no-op"], {"id": "profile-1", "gender": "male"}),
        {**_rc("geni_profile", K2, ["no-op"], {"id": "profile-2", "gender": "female"}),
         "previous_address": "geni_profile._old"}]}
    view = merge_plan.read_plan(plan)
    assert sorted(view.profiles) == sorted([K1, K2])
    assert view.profiles[K2].previous == "_old"
    assert merge_plan._parse_into([f"{address.render('geni_profile', K1)}=geni_profile._b", "_c=profile-9"]) == \
        {K1: "_b", "_c": "profile-9"}


def test_projection_takes_an_id_for_local_kin():
    from verso.ru.familio.projection import _is_local_res_name
    assert _is_local_res_name("r1:Село/profile-1/1853/birth/m4/child")
    assert _is_local_res_name("_1913_01_30_x")
    assert not _is_local_res_name("profile-123")
    assert not _is_local_res_name("data.geni_profile.x")
    assert not _is_local_res_name(None)


# A label a res_name spells with a letter of the books (`Іоаннъ` → `іoann`, a number `12а`): Terraform takes any
# letter, and so does every reader.
CYR = "_1880_іoann_12а"


def test_a_label_with_a_letter_of_the_books_reads_as_its_name():
    assert address.name(f"geni_document.{CYR}") == CYR
    assert address.parse(f"geni_profile.{CYR}") == address.Address("geni_profile", CYR, None)
    assert not address.is_keyed(f"geni_profile.{CYR}") and address.is_keyed(f'geni_profile.p["{CYR}"]')
    assert not address.is_keyed('geni_union.wed["a"]')      # a hand-written for_each block, not the kind's one


def test_the_detector_and_triage_read_a_label_of_the_books_and_a_deferred_data_source():
    from verso.ru.consolidation import detector, triage_unions
    data = {"address": "data.geni_profile.x", "mode": "data", "type": "geni_profile", "name": "x",
            "change": {"actions": ["read"], "before": None, "after": {"id": "profile-9"}}}
    plan = {"resource_changes": [_rc("geni_profile", None, ["no-op"], {"id": "profile-1"}, label=CYR), data,
                                 _rc("geni_union", None, ["delete"], {"id": "union-1"}, label=CYR)]}
    assert detector.collect_profile_ids(plan) == {"profile-1": [CYR], "profile-9": ["x"]}
    detector.collect_destroy_and_update_addresses(plan)
    assert triage_unions._profile_id_to_name(plan)["profile-1"] == CYR
    assert triage_unions._resource_name(f"geni_profile.{CYR}") == CYR


def test_review_ratchet_reads_a_document_label_of_the_books(tmp_path: Path):
    from verso.ru.cli import review_ratchet
    dump = tmp_path / "state.txt"
    dump.write_text(f"geni_document.{CYR}\n", encoding="utf-8")
    assert review_ratchet.state_documents(tmp_path, str(dump)) == {CYR}


def test_generate_tf_reads_a_moved_block_of_labels_of_the_books():
    from verso.ru.cli import generate_tf
    text = "moved {\n  from = geni_profile._1880_іoann_a\n  to   = geni_profile._1880_іoann\n}\n"
    assert generate_tf._previous_keepers(text) == {"_1880_іoann": "_1880_іoann_a"}


def test_merge_plan_reads_a_label_of_the_books():
    from verso.ru.consolidation import merge_plan
    rc = {**_rc("geni_profile", None, ["no-op"], {"id": "profile-1"}, label=CYR),
          "previous_address": "geni_profile._1880_іoann_a"}
    assert merge_plan.read_plan({"resource_changes": [rc]}).profiles[CYR].previous == "_1880_іoann_a"
    assert merge_plan._parse_into([f"geni_profile.{CYR}=geni_profile._b"]) == {CYR: "_b"}


def test_batches_build_finds_a_diff_whose_key_holds_a_quote():
    from verso.ru.consolidation.batches import build
    keyed = address.render("geni_profile", 'r1:x/m1/"y"')
    text = f"  # {keyed} will be created\n  + resource \"geni_profile\" \"p\" {{\n      x = 1\n    }}\n"
    assert list(build.diffs_by_address(text)) == [keyed]


def test_generate_tf_reads_a_moved_block_of_labels_with_a_combining_mark():
    from verso.ru.cli import generate_tf
    text = "moved {\n  from = geni_profile._1850_iván_a\n  to   = geni_profile._1850_iván\n}\n"
    assert generate_tf._previous_keepers(text) == {"_1850_iván": "_1850_iván_a"}
