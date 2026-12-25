"""The reading task: prompts present, schemas closed, the prompts' hash, stdlib-only imports."""
from __future__ import annotations

import ast
import hashlib
import json
import re
import sys
import tomllib
from importlib import resources
from pathlib import Path
from typing import Any

import pytest

import verso.ru.reading as reading
from verso.ru.dsl import CensusRole
from verso.ru.reading import marking, task

GROUPS = ("births", "marriages", "deaths", "census")
#: sha256 of the cleaned prompts and schemas. A change of a prompt or a schema changes what a model
#: answers: change it on purpose, re-measure it, then update this.
PROMPT_HASH = "e321bd29986bbcbea6029c2944080b92747b91f3f702a98bd88bce5ab794a4c3"


def test_prompts_present():
    for group in GROUPS:
        text = task.system_prompt(group)
        assert task.prompt_text("common.md").strip() in text
        assert task.prompt_text(f"{group}.md").strip() in text
    assert marking.system_prompt().strip()


def _walk(node):
    yield node
    if isinstance(node, dict):
        for v in node.values():
            yield from _walk(v)
    elif isinstance(node, list):
        for v in node:
            yield from _walk(v)


def _assert_closed(schema):
    for node in _walk(schema):
        if isinstance(node, dict) and node.get("type") == "object":
            assert node["additionalProperties"] is False
            assert node["required"] == list(node["properties"])


@pytest.mark.parametrize("group", GROUPS)
def test_schema_closed(group):
    schema = task.output_schema(group)
    _assert_closed(schema)
    persons = schema["properties"]["persons"]["items"]["properties"]
    assert persons["slot"]["enum"] == list(task.FAMILIES[group])
    assert tuple(schema["properties"]["record"]["properties"]) == task.RECORD_FIELDS[group]
    assert ("previous_age" in persons) == (group == "census")
    assert ("role" in persons) == (group == "census")



@pytest.mark.parametrize("group", GROUPS)
def test_alternatives_schema(group):
    """A name read two or three ways: the likelier in the field, the others by the field's path (П15)."""
    schema = task.output_schema(group)
    alternatives = schema["properties"]["alternatives"]
    assert alternatives["type"] == "array"
    item = alternatives["items"]
    assert item["properties"] == {"path": {"type": "string"}, "readings": {"type": "array", "items": {"type": "string"}}}
    assert list(schema["properties"]) == ["record", "persons", "doubtful", "alternatives"]


def test_prompt_asks_for_alternatives():
    text = task.prompt_text("common.md")
    assert "`alternatives`" in text
    assert "persons[2].name" in text

def test_marking_schema_converts():
    schema = marking.output_schema()
    _assert_closed(schema)
    assert json.loads(json.dumps(schema)) == schema
    rec = schema["properties"]["records"]["items"]["properties"]
    assert set(rec) == {"number", "kind", "gender", "box_2d", "continues", "continued"}
    assert rec["kind"]["enum"] == ["birth", "marriage", "death"]
    assert rec["box_2d"] == {"type": "array", "items": {"type": "integer"}, "minItems": 4, "maxItems": 4}
    assert schema["properties"]["doubtful"]["items"] == {"type": "string"}


@pytest.mark.parametrize("group", (*GROUPS, "marking", "marking-roll"))
def test_schemas_in_geminis_subset(group):
    """The converter's contract, stdlib-only: a nullable is `anyOf` of one type and null, or a type array
    of one type and "null"; no oneOf/allOf/$ref/patternProperties or other keyword outside the subset."""
    schema = (marking.output_schema() if group == "marking" else marking.output_schema("roll")
              if group == "marking-roll" else task.output_schema(group))
    keywords = {"type", "properties", "required", "additionalProperties", "items", "enum", "anyOf",
                "minItems", "maxItems"}

    def check(node):
        assert isinstance(node, dict)
        assert set(node) <= keywords, set(node) - keywords
        if "anyOf" in node:
            assert set(node) == {"anyOf"}
            a, b = node["anyOf"]
            assert b == {"type": "null"} and a.get("type") != "null" and "anyOf" not in a
            check(a)
        t = node.get("type")
        if isinstance(t, list):
            assert len(t) == 2 and "null" in t and t.count("null") == 1
        if t == "object":
            for sub in node["properties"].values():
                check(sub)
        if t == "array":
            check(node["items"])

    check(schema)


def _persons(group):
    return task.output_schema(group)["properties"]["persons"]["items"]["properties"]


def _nullable_count(group):
    """What Gemini counts over the whole schema: an `anyOf` with a null branch, a `type` list holding "null"."""
    n = 0
    for node in _walk(task.output_schema(group)):
        if not isinstance(node, dict):
            continue
        n += any(b == {"type": "null"} for b in node.get("anyOf", ())) or (
            isinstance(node.get("type"), list) and "null" in node["type"])
    return n


def _records_dir():
    return resources.files("verso.ru.records")


def test_relationships_are_records_v1s():
    schema = json.loads(_records_dir().joinpath("records-v1.json").read_text(encoding="utf-8"))
    enum = schema["$defs"]["written_relative"]["properties"]["relationship"]["enum"]
    assert enum == [*task.RELATIONSHIPS, None]


def _ref_choices(kind):
    hints = tomllib.loads(_records_dir().joinpath("ui-hints.toml").read_text(encoding="utf-8"))
    refs = [node["ref"] for node in _walk(hints["kinds"][kind]) if isinstance(node, dict)
            if node.get("path") == "relationship_ref" and "ref" in node]
    assert len(refs) == 1
    return refs[0]["choices"]


@pytest.mark.parametrize("group,kind", (("births", "birth"), ("marriages", "marriage")))
def test_relationship_of_is_the_ui_hints_choices(group, kind):
    """The role part of a choice is a `relationship_ref` choice; a numbered role is one whose word has `{n}`."""
    choices = _ref_choices(kind)
    assert task.RELATIONSHIP_OF[group] == tuple(c["role"] for c in choices)
    numbered = {c["role"] for c in choices if "{n}" in c["word"]}
    assert numbered == set(task.NUMBERED_PARTIES) & set(task.RELATIONSHIP_OF[group])
    enum = _persons(group)["relationship_of"]["anyOf"][0]["enum"]
    assert enum == task.relationship_of_choices(group)
    assert {c.split(" ")[0] for c in enum} == set(task.RELATIONSHIP_OF[group])
    assert all((" " in c) == (c.split(" ")[0] in numbered) for c in enum)
    assert "relationship_of_number" not in _persons(group)


@pytest.mark.parametrize("group", ("births", "marriages", "deaths"))
def test_relationship_in_person(group):
    persons = _persons(group)
    assert persons["relationship"]["anyOf"][0]["enum"] == list(task.RELATIONSHIPS)
    assert ("relationship_of" in persons) == (group != "deaths")
    assert "role" not in persons


def test_party_counts_are_records_v1s():
    """How many godparents and witnesses a record can hold: the `god_parentN` and `witnessN` properties."""
    defs = json.loads(_records_dir().joinpath("records-v1.json").read_text(encoding="utf-8"))["$defs"]

    def numbered(kind, stem):
        return sum(bool(re.fullmatch(stem + r"\d+", p)) for p in defs[kind]["properties"])
    assert task.NUMBERED_PARTIES == {"godparent": numbered("written_birth", "god_parent"),
                                     "witness": numbered("written_marriage", "witness")}


def test_relationship_of_choices():
    assert task.relationship_of_choices("births") == ["mother", "godparent 1", "godparent 2", "godparent 3",
                                                      "godparent 4"]
    assert task.relationship_of_choices("marriages") == ["groom", "bride", *(f"witness {n}" for n in range(1, 7))]


def test_census_person_has_no_relationship():
    assert not {"relationship", "relationship_of"} & set(_persons("census"))


def test_nullable_count_per_group():
    """Gemini takes 16 nullable fields at most (record + person): every group stays within it."""
    counts = {g: _nullable_count(g) for g in GROUPS}
    assert counts == {"births": 16, "marriages": 16, "deaths": 16, "census": 13}
    assert max(counts.values()) <= 16


#: A standing pin per group: sha256 of the group's system prompt and answer schema. The metric groups are main's
#: (0.1.55); census is the household reading as measured on the benchmark. A failure names the group that moved:
#: change it on purpose, re-measure, then update the group's hash (and `PROMPT_HASH`).
GROUP_HASHES = {
    "births": "26b6e5d5585a84e47096e97c67033c2967a02e316bb5d68c38e726cfd9d59b07",
    "marriages": "2424e4aa173394cb267a0766e1132030a2b19ae7a8b11fd12e52d9c8d4fc0256",
    "deaths": "5773573aac8ed8553e6a0a193a7e25141db75a5f9fd2dcf35c20e472372e7ebf",
    "census": "ebc8ab6b97527ecb21f948f3c2e13a7dd01f62f709e9d2b5849efb9a299132b6",
}
CENSUS_PERSON = ("slot", "number", "name", "patronymic", "surname", "status", "residence", "role", "of", "age",
                 "previous_age", "departure_year", "departure_reason")


@pytest.mark.parametrize("group", sorted(GROUP_HASHES))
def test_group_prompts_pinned(group):
    h = hashlib.sha256()
    h.update(task.system_prompt(group).encode())
    h.update(json.dumps(task.output_schema(group), sort_keys=True).encode())
    assert h.hexdigest() == GROUP_HASHES[group]


def test_census_schema_has_of_and_departure():
    persons = _persons("census")
    assert tuple(persons) == CENSUS_PERSON
    for f in ("of", "departure_year", "departure_reason"):
        assert persons[f] == {"type": ["string", "null"]}
    assert not {"of", "departure_year", "departure_reason"} & set(_persons("births"))


def test_census_person_fits_gemini_limit():
    persons = _persons("census")
    nullable = [f for f, node in persons.items()
                if node.get("type") == ["string", "null"] or {"type": "null"} in node.get("anyOf", ())]
    assert len(nullable) == 12
    assert len(nullable) <= 16


def test_census_prompt_names_whose_and_departure():
    text = task.system_prompt("census")
    for word in ("`of`", "`departure_year`", "`departure_reason`", "`grandson`"):
        assert word in text


def test_card_kinds():
    assert task.CARD_KINDS == {"revision": "ревизская сказка", "confession": "исповедная роспись"}
    for label in task.CARD_KINDS.values():
        assert task.card({"kind": label}) == f"Вид записи: {label}"


def test_census_roles_are_the_dsls():
    assert dict(task.CENSUS_ROLES) == {m.name.lower(): m.value for m in CensusRole}


def test_lines_and_card():
    assert marking.MARK_LINE == "Найди на листе все записи и верни их рамки в JSON по схеме."
    assert task.TASK_LINE == "Прочитай запись на снимке и верни её поля в JSON по схеме."
    assert task.card({"village": "Маниловка", "year": 1850, "folio": ""}) == "Село: Маниловка\nГод: 1850"


def _digest() -> str:
    h = hashlib.sha256()
    for group in GROUPS:
        h.update(task.system_prompt(group).encode())
        h.update(json.dumps(task.output_schema(group), sort_keys=True).encode())
    h.update(marking.system_prompt().encode())
    h.update(json.dumps(marking.output_schema(), sort_keys=True).encode())
    return h.hexdigest()


#: sha256 of the metric marking prompt and of its schema (`json.dumps(…, sort_keys=True)`), as 0.1.57 shipped them:
#: a roll's marking was added beside them and moved neither.
MARKING_PROMPT_SHA = "a30a57266757ca15f4b389ea8cf6eb5135b661e480c2855e357d306e50191504"
MARKING_SCHEMA_SHA = "dfc53f870330688222aca31a3e6a011f85e3baafc3165b669d9bb29742a41fa6"


def test_metric_marking_pinned():
    assert hashlib.sha256(marking.system_prompt().encode()).hexdigest() == MARKING_PROMPT_SHA
    schema = json.dumps(marking.output_schema(), sort_keys=True)
    assert hashlib.sha256(schema.encode()).hexdigest() == MARKING_SCHEMA_SHA


#: sha256 of a roll's marking prompt and schema: a leaf of a revision or confession list marked by household.
ROLL_MARKING_HASH = "ef3b71e2f998662438f43943b3384c5dd03067a1c91add318b9a719b0b0ed89b"


def test_roll_marking_pinned():
    h = hashlib.sha256()
    h.update(marking.system_prompt("roll").encode())
    h.update(json.dumps(marking.output_schema("roll"), sort_keys=True).encode())
    assert h.hexdigest() == ROLL_MARKING_HASH


def test_marking_kinds():
    assert "household" in marking.KINDS
    assert marking.KINDS == (*marking.METRIC_KINDS, *marking.ROLL_KINDS)
    assert marking.METRIC_KINDS == ("birth", "marriage", "death")
    assert marking.system_prompt("metric") == marking.system_prompt()
    assert marking.output_schema("metric") == marking.output_schema()
    assert marking.BOOKS == ("metric", "roll")
    bad: Any = "census"
    with pytest.raises(ValueError, match="unknown book"):
        marking.system_prompt(bad)
    with pytest.raises(ValueError, match="unknown book"):
        marking.output_schema(bad)


def test_roll_marking_schema():
    schema = marking.output_schema("roll")
    _assert_closed(schema)
    assert json.loads(json.dumps(schema)) == schema
    rec = schema["properties"]["records"]["items"]["properties"]
    assert set(rec) == {"number", "kind", "box_2d", "continues", "continued"}
    assert rec["kind"]["enum"] == ["household"]


def test_roll_marking_prompt():
    text = marking.system_prompt("roll")
    assert text != marking.system_prompt()
    for words in ("разворот ревизской сказки", "одна рамка через обе страницы", "не переходит через сгиб",
                  "внизу страницы", "«Число людей»", "не номер двора",
                  "`continues`", "`continued`", "`household`", "`doubtful`"):
        assert words in text, words


def test_prompt_hash():
    assert _digest() == PROMPT_HASH, "a prompt or a schema changed: re-measure, then update PROMPT_HASH"


def test_no_imports():
    allowed = set(sys.stdlib_module_names) | {"verso"}
    for path in Path(reading.__file__).parent.glob("*.py"):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            mods = ([a.name for a in node.names] if isinstance(node, ast.Import)
                    else [node.module or ""] if isinstance(node, ast.ImportFrom) and not node.level else [])
            for mod in mods:
                assert mod.split(".")[0] in allowed, f"{path.name} imports {mod}"
                if mod.startswith("verso"):
                    assert mod.startswith("verso.ru.reading"), f"{path.name} imports {mod}"


def _members(*rows: tuple[object, ...]) -> list[dict[str, object]]:
    return [dict(zip(("number", "role", "of"), row, strict=True)) for row in rows]


def _targets(*rows):
    return [(t.target, t.doubtful) for t in task.of_targets(_members(*rows))]


def test_of_by_number():
    # head 5, wife 6 under him (no `of`), son 7 of the wife, grandson 8 of the son
    assert _targets(("5", "head", None), ("6", "wife", None), ("7", "son", "6"), ("8", "grandson", "7")) == [
        (None, False), (None, False), (1, False), (2, False)]


def test_of_by_place_when_no_numbers():
    assert _targets((None, "head", None), (None, "son", "1"), (None, "wife", "2"), (None, "daughter", "2")) == [
        (None, False), (None, False), (1, False), (1, False)]


def test_of_naming_the_head_is_empty():
    assert _targets(("1", "head", None), ("2", "son", "1"), ("3", "wife", "2")) == [
        (None, False), (None, False), (1, False)]


def test_of_naming_nobody_or_oneself_is_empty():
    assert _targets(("1", "head", None), ("2", "son", "9"), ("3", "wife", "3"), ("4", "son", "x")) == [
        (None, False)] * 4
    assert _targets((None, "head", None), (None, "son", "7"), (None, "wife", "3")) == [(None, False)] * 3


def test_of_naming_a_number_of_both_series():
    # An исповедная роспись counts the sexes apart: the wife 7 is under the son 7, not under herself; the grandson's «7»
    # may be either of the two, so it is nobody's.
    assert _targets(("6", "head", None), ("7", "son", None), ("7", "wife", "7"), ("8", "grandson", "7")) == [
        (None, False), (None, False), (1, False), (None, False)]


def test_of_naming_the_head_whose_number_a_woman_shares():
    # the first household of a roll: the head and his wife are both № 1
    got = task.of_targets(_members(("1", "head", None), ("1", "wife", None), ("2", "son", "1"), ("2", "daughter", None)))
    assert got[2] == task.OfTarget(None, False, True)


def test_of_in_a_household_numbered_in_part_is_by_number():
    # the second member is unnumbered: «of» 2 names nobody (not the place), 5 names the numbered one
    assert _targets(("5", "head", None), (None, "wife", None), ("6", "son", "2"), ("7", "grandson", "6")) == [
        (None, False), (None, False), (None, False), (2, False)]


def test_a_flagged_of_resolves_and_says_so():
    assert _targets(("1", "head", None), ("2", "son", "1"), ("3", "wife", "2?")) == [
        (None, False), (None, False), (1, True)]
    assert _targets(("1", "head", None), ("2", "son", "7?")) == [(None, False), (None, True)]
