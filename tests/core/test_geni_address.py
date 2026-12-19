"""verso.core.targets.geni.address — a Geni resource's address in its two forms: the label of the past
(`geni_profile._1913_01_30_x`) and the key of `for_each` (`geni_profile.p["r1:…"]`). The keys are invented."""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from verso.core.records.ids import escape
from verso.core.targets.geni import address
from verso.core.targets.geni.address import KIND_LABEL, Address

GODMOTHER = "r1:Заманиловка Нижняя/48-1-930/1853/birth/f23~февр/godparent2"
KEYS = [
    GODMOTHER,
    'r1:Заманиловка Нижняя/48-1-930/1853/birth/m4/"прозвище"',
    "r1:Заманиловка Нижняя/48-1-930/1853/birth/m5\\child",
    "r1:Заманиловка Нижняя/48-1-930/1853/birth/m6/${x}",
    "r1:Заманиловка Нижняя/48-1-930/1853/birth/m7/%{x}",
    "r1:Заманиловка Нижняя/48-1-930/1853/birth/m8/a%2Fb",
    "r1:Заманиловка Нижняя/48-1-930/1853/birth/m3#parents",
    "ivan_petrovich_x",
    "r1:Заманиловка\u00a0Нижняя/48-1-930/1853/birth/m9\u200b/child",    # NBSP, a zero-width space
]


@pytest.mark.parametrize("rtype", sorted(KIND_LABEL))
@pytest.mark.parametrize("key", KEYS)
def test_render_parses_back(rtype: str, key: str):
    assert address.parse(address.render(rtype, key)) == Address(rtype, KIND_LABEL[rtype], key)


def test_render_and_ref():
    assert address.render("geni_profile", GODMOTHER) == f'geni_profile.p["{GODMOTHER}"]'
    assert address.ref("geni_union", "k") == 'geni_union.u["k"].id'
    assert address.render("geni_document", "k") == 'geni_document.d["k"]'


def test_hcl_string_escapes_what_hcl_reads():
    assert address.hcl_string('a"b\\c${d}%{e}$f%g') == '"a\\"b\\\\c$${d}%%{e}$f%g"'


@pytest.mark.parametrize("key", ["a\nb", "a\rb", "a\tb", "a\x00b", ""])
def test_a_key_with_a_control_character_is_refused(key: str):
    with pytest.raises(ValueError):
        address.hcl_string(key)


def test_a_key_not_in_nfc_is_refused_and_the_ids_write_nfc():
    decomposed = "Заманиловка Нижняя-\u0418\u0306"      # Й written as И and its breve (NFD)
    with pytest.raises(ValueError):
        address.hcl_string(decomposed)
    assert escape(decomposed) == "Заманиловка Нижняя-\u0419"
    address.hcl_string(escape(decomposed))


def test_a_label_has_no_key():
    assert address.parse("geni_profile._1913_01_30_x") == Address("geni_profile", "_1913_01_30_x", None)
    assert address.name_of(address.parse("geni_profile._1913_01_30_x")) == "_1913_01_30_x"
    assert address.name_of(address.parse(address.render("geni_profile", GODMOTHER))) == GODMOTHER


def test_absorbed_and_pinned():
    absorbed = address.absorbed("geni_union", "k")
    assert re.fullmatch(r"geni_union\.absorbed_[0-9a-f]{12}", absorbed)
    assert absorbed == address.absorbed("geni_union", "k") != address.absorbed("geni_union", "k2")
    assert re.fullmatch(r"geni_profile\.pinned_[0-9a-f]{12}", address.pinned(GODMOTHER))
    parsed = address.parse(absorbed)
    assert (parsed.key, parsed.form) == (None, "absorbed")
    assert address.parse(address.pinned(GODMOTHER)).form == "pinned"
    assert address.parse("geni_profile._1913_01_30_x").form == "label"
    assert address.parse(address.render("geni_profile", "k")).form == "key"


@pytest.mark.parametrize("text", ["data.geni_profile.x", "module.m.geni_profile.x", "geni_profile", "geni_profile.p[0]",
                                  'geni_profile.p["a"', 'geni_profile.p["a"].id', "geni_profile.1x", ""])
def test_what_is_no_address_is_refused(text: str):
    with pytest.raises(ValueError):
        address.parse(text)


def test_from_change_and_from_state():
    assert address.from_change({"address": f'geni_profile.p["{GODMOTHER}"]', "type": "geni_profile", "name": "p",
                                "index": GODMOTHER}) == Address("geni_profile", "p", GODMOTHER)
    assert address.from_change({"address": "geni_union._x", "type": "geni_union", "name": "_x"}) == \
        Address("geni_union", "_x", None)
    resource = {"mode": "managed", "type": "geni_profile", "name": "p"}
    assert address.from_state(resource, {"index_key": "k"}) == Address("geni_profile", "p", "k")
    assert address.from_state({"mode": "managed", "type": "geni_profile", "name": "_x"}, {}) == \
        Address("geni_profile", "_x", None)
    with pytest.raises(ValueError):
        address.from_state({"mode": "data", "type": "geni_profile", "name": "x"}, {})
    with pytest.raises(ValueError):
        address.from_change({"address": "data.geni_profile.x", "mode": "data", "type": "geni_profile", "name": "x"})


_TERRAFORM = shutil.which("terraform")


@pytest.mark.skipif(_TERRAFORM is None and not os.environ.get("VERSO_REQUIRE_TERRAFORM"),
                    reason="terraform is not on PATH")
def test_terraform_roundtrip(tmp_path: Path):
    """Terraform itself reads the keys as `hcl_string` writes them: a local state of one resource a label, `moved`
    from each label to its key, and the plan's addresses are exactly those keys — no apply, the state written by hand
    (CI sets VERSO_REQUIRE_TERRAFORM, so there it never skips)."""
    assert _TERRAFORM is not None, "VERSO_REQUIRE_TERRAFORM is set and terraform is not on PATH"
    terraform = _TERRAFORM
    labels = {key: f"_old_{i}" for i, key in enumerate(KEYS)}
    env = {**os.environ, "TF_IN_AUTOMATION": "1", "CHECKPOINT_DISABLE": "1"}

    def run(*args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run([terraform, *args], cwd=tmp_path, env=env, check=True, capture_output=True, text=True)

    def instance(key: str) -> dict[str, object]:
        value = {"value": key, "type": "string"}
        return {"schema_version": 0, "attributes": {"id": f"id-{labels[key]}", "input": value, "output": value,
                                                    "triggers_replace": None}, "sensitive_attributes": []}

    provider = 'provider["terraform.io/builtin/terraform"]'
    state = {"version": 4, "terraform_version": "1.17.0", "serial": 1, "lineage": "00000000-0000-0000-0000-000000000000",
             "outputs": {}, "check_results": None,
             "resources": [{"mode": "managed", "type": "terraform_data", "name": label, "provider": provider,
                            "instances": [instance(key)]} for key, label in labels.items()]}
    (tmp_path / "terraform.tfstate").write_text(json.dumps(state), encoding="utf-8")
    keyed = "".join(f"    {address.hcl_string(key)} = {address.hcl_string(key)}\n" for key in KEYS)
    moves = "".join(f"moved {{\n  from = terraform_data.{label}\n  to   = terraform_data.p[{address.hcl_string(key)}]\n}}\n"
                    for key, label in labels.items())
    (tmp_path / "main.tf").write_text(
        f"locals {{\n  keys = {{\n{keyed}  }}\n}}\n"
        f'resource "terraform_data" "p" {{\n  for_each = local.keys\n  input    = each.value\n}}\n{moves}',
        encoding="utf-8")
    run("init", "-input=false", "-no-color")
    run("plan", "-input=false", "-no-color", "-refresh=false", "-out=plan.bin")
    plan = json.loads(run("show", "-json", "plan.bin").stdout)
    changes = plan["resource_changes"]
    assert {action for c in changes for action in c["change"]["actions"]} == {"no-op"}
    assert sorted(c["index"] for c in changes) == sorted(KEYS)
    assert sorted(str(address.from_change(c).key) for c in changes) == sorted(KEYS)
    # The plan's address string spells the key as `render` does: a reader that has the string alone reads it back.
    assert all(address.parse(c["address"]) == address.from_change(c) for c in changes)
    assert {c["previous_address"] for c in changes} == {f"terraform_data.{label}" for label in labels.values()}


@pytest.mark.parametrize(("printed", "key"), [('geni_profile.p["a\\u00a0b"]', "a b"),
                                              ('geni_profile.p["a\\u200bb"]', "a​b"),
                                              ('geni_profile.p["a\\U0001d400b"]', "a\U0001d400b"),
                                              ('geni_profile.p["a\\nb"]', "a\nb")])
def test_parse_reads_the_escapes_terraform_prints(printed: str, key: str):
    # Terraform prints a character it does not show (`unicode.IsPrint`) as an escape in a plan's address and in
    # `state list`; `render` writes it raw, which HCL reads.
    assert address.parse(printed).key == key


def test_loose_name_reads_what_the_readers_read_before_the_keys():
    assert address.loose_name(address.render("geni_profile", "k")) == "k"
    assert address.loose_name("geni_profile._x") == "_x"
    assert address.loose_name("data.geni_profile.x") == "geni_profile.x"
    assert address.loose_name("bare") == "bare"


def test_a_label_with_a_combining_mark_reads_whole():
    # `generate_res_name("Ива́н")` keeps the stress mark; HCL takes it in an identifier.
    label = "_1850_iván_a"
    assert address.name(f"geni_profile.{label}") == label
    assert re.fullmatch(address.ADDRESS_PATTERN, f"geni_profile.{label}")


def test_change_name_reads_a_module_or_count_entry_as_before():
    module = {"address": "module.m.geni_profile.x", "module_address": "module.m", "mode": "managed",
              "type": "geni_profile", "name": "x"}
    counted = {"address": "geni_profile.x[0]", "mode": "managed", "type": "geni_profile", "name": "x", "index": 0}
    assert address.change_name(module) == "m.geni_profile.x"
    assert address.change_name(counted) == "x[0]"
