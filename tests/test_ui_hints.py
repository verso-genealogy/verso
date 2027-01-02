"""The Russian books' interface schema: ui-v1.json is built from verso-ru's hints, places every
field of the vocabulary, labels each in both languages, and names in its references only the words
the translator reads."""
from __future__ import annotations

import copy
from typing import Any

import pytest

from verso.core import i18n, plugins
from verso.core.records.fields import PERSON, ListOf, param_names, role_of
from verso.core.records.ui import UiError, build_ui, load_ui, main
from verso.ru.linters.checks.relationship_ref import is_allowed
from verso.ru.records.vocabulary import VOCABULARY as V
from verso.ru.facts.signals import DATE_ORDER_STOOD_DOWN, STAND_DOWN


def _schema() -> dict[str, Any]:
    return build_ui(V, plugins.ui())


def _labels(node: object) -> set[str]:
    out: set[str] = set()
    if isinstance(node, dict):
        for key, value in node.items():
            if key in ("label", "row_label", "quick", "of", "help") and isinstance(value, str):
                out.add(value)
            else:
                out |= _labels(value)
    elif isinstance(node, list):
        for item in node:
            out |= _labels(item)
    return out


def test_ui_v1_is_built_from_the_hints():
    assert load_ui() == _schema()
    assert main(["--check"]) == 0


def _entity_list(t: object) -> bool:
    return isinstance(t, ListOf) and isinstance(t.item, type) and t.item in V.specs and t.item not in V.value_classes


def test_every_record_field_is_placed():
    """Each of the vocabulary's 312 data fields stands in the schema or is hidden: a value class's
    fields by the field holding it, hidden, or (a book's defaults) by `books.*.defaults`."""
    schema = _schema()
    placed: dict[str, set[str]] = {"person": {f["path"] for f in schema["persona"]["fields"]}}
    for code, kind in schema["kinds"].items():
        placed[code] = {f["path"] for f in kind["fields"]}
        for group in kind["groups"]:
            item = V.specs[V.by_code[code]].field(group["name"]).type
            assert isinstance(item, ListOf) and isinstance(item.item, type)
            placed.setdefault(V.specs[item.item].code, set()).update(f["path"] for f in group["item"]["fields"])
    for code, book in schema["books"].items():
        placed[code] = {f["path"] for f in book["fields"]} | {f["field"] for f in book["flags"]}
    defaults = {d["field"] for book in schema["books"].values() for d in book["fills"]}
    count = 0
    for cls, spec in V.specs.items():
        keys = V.json_keys[cls]
        for f in spec.fields:
            if f.type == PERSON or _entity_list(f.type):
                continue
            count += 1
            if cls in V.value_classes:
                if spec.code == "record_defaults":
                    assert f.name in defaults, f"{spec.code}.{f.name}"
                continue
            assert keys[f.name] in placed.get(spec.code, set()), f"{spec.code}: {keys[f.name]}"
    assert count == 312


def test_every_label_has_both_languages():
    labels = _labels(_schema())
    assert labels
    for lang in ("en", "ru"):
        catalog = i18n.catalog("verso.ru", lang)
        missing = sorted(key for key in labels if key not in catalog)
        assert not missing, (lang, missing)
        assert not labels & i18n.untranslated("verso.ru", lang)


def test_the_ref_words_are_the_sources():
    """Every word a reference offers is one the translator reads (`relationship_ref`'s allowlist)."""
    words: list[str] = []
    for kind in _schema()["kinds"].values():
        for group in kind["groups"]:
            for field in group["item"]["fields"]:
                for choice in field.get("ref", {}).get("choices", ()):
                    words.append(choice["word"])
                    slot = next(s for s in kind["slots"] if s["role"] == choice["role"])
                    if "{n}" in choice["word"]:
                        lo, hi = slot["slots"]
                        for n in range(lo, hi + 1):
                            assert is_allowed(choice["word"].replace("{n}", str(n))), choice
                    else:
                        assert is_allowed(choice["word"]), choice
    assert {"жених", "невеста", "мать"} <= set(words)


def test_the_slots_are_the_vocabulary_s():
    schema = _schema()

    def slots(kind: str) -> dict[str, list[int] | None]:
        return {s["role"]: s.get("slots") for s in schema["kinds"][kind]["slots"]}

    assert slots("birth")["godparent"] == [1, 4]
    assert slots("marriage")["witness"] == [1, 6]
    assert slots("death")["witness"] == [1, 2]
    for code, kind in schema["kinds"].items():
        spec = V.specs[V.by_code[code]]
        roles = {role_of(f.name)[0] for f in spec.fields if f.type == PERSON}
        assert {s["role"] for s in kind["slots"]} == roles, code
    sides = [(code, s["role"], s["party"]) for code, kind in schema["kinds"].items() for s in kind["slots"]
             if s.get("party")]
    assert sides == [("marriage", "witness", "side")]
    # …and the slot whose person a page offers as another slot's wife on the record's day: a birth's mother, the father's.
    wives = [(code, s["role"], s["wife_of"]) for code, kind in schema["kinds"].items() for s in kind["slots"]
             if s.get("wife_of")]
    assert wives == [("birth", "mother", "father"), ("christening", "mother", "father")]
    # …the person's field that says the side, an enum of the persona.
    side = next(f for f in schema["persona"]["fields"] if f["path"] == "side")
    assert side["type"] == "enum"


def test_the_page_s_tables_are_in_the_hints():
    """What app.js keeps today, spot-checked: a burial's day is labelled as a burial's, the dates and
    their lateness, the drafts, a roll member's layout and references, the books' defaults."""
    schema = _schema()
    ru = i18n.catalog("verso.ru", "ru")

    def label(kind: str, path: str) -> str:
        return str(ru[next(f for f in schema["kinds"][kind]["fields"] if f["path"] == path)["label"]])

    assert label("death", "burial.day") == "день погреб." and label("birth", "birth.day") == "день рожд."
    assert label("birth", "calendar_note") == "имя не по святцам — верно"
    assert label("birth", "lag_note") == "позднее крещение — верно"
    assert label("death", "lag_note") == "позднее погребение — верно"
    assert label("marriage", "age_note") == "возраст при венчании — верно"
    assert label("divorce", "calendar_note") == "брак в запретный день — верно"
    assert label("divorce", "source_date_error") == "ошибка даты в подлиннике"
    late = {k: [r["days"] for r in v["rules"] if r["rule"] == "late"] for k, v in schema["kinds"].items()}
    assert (late["birth"], late["death"], late["marriage"]) == ([12], [4], [])
    # The field that stands each late rule down is the one the signal of its check names (STAND_DOWN).
    for kind, check in (("birth", "baptism-lag"), ("death", "burial-lag")):
        (rule,) = [r for r in schema["kinds"][kind]["rules"] if r["rule"] == "late"]
        assert (rule["stand_down"], rule["stand_down_before"]) == (STAND_DOWN[check], STAND_DOWN["date-order"])
    assert DATE_ORDER_STOOD_DOWN == {"baptism_before_birth", "burial_before_death", "divorce_before_marriage"}
    follows = [r for r in schema["kinds"]["birth"]["rules"] if r["rule"] == "follows"]
    assert follows == [{"rule": "follows", "from": "birth.month", "to": "baptism.month",
                        "advance": {"day_from": "birth.day", "day_to": "baptism.day"}}]
    assert {r["rule"] for r in schema["kinds"]["household"]["rules"]} == {
        "shown_when", "renumber", "ref_hint", "patronymic_hint", "age_gap", "number_series"}
    assert {k: v["draft"]["slots"] for k, v in schema["kinds"].items() if v["draft"]["creatable"]} == {
        "birth": ["child", "father", "mother"], "marriage": ["groom", "bride"], "death": ["deceased"],
        "household": []}
    (members,) = schema["kinds"]["household"]["groups"]
    assert members["layout"][0] == ["number", "role", "ref_member"]
    refs = {f["path"]: f["ref"]["to"] for f in members["item"]["fields"] if "ref" in f}
    assert refs == dict.fromkeys(("ref_member", "parent_member", "spouse_member", "secondary_ref_member"), "item")
    groom = next(s for s in schema["kinds"]["marriage"]["slots"] if s["role"] == "groom")
    assert groom["row"] == ["groom_age", "groom_marriage_number"] and groom["gender"] == "male"
    births = schema["books"]["births"]
    assert [d["field"] for d in births["fills"]] == ["residence", "status_male", "status_female", "status_mother"]
    assert births["fills"][3]["fallback"] == "status_female"
    # …each typed as a field is: a place is text, a status a constant of its catalog.
    assert {d["field"]: (d["type"], d.get("catalog")) for d in births["fills"]} == {
        "residence": ("text", None), "status_male": ("catalog", "status"), "status_female": ("catalog", "status"),
        "status_mother": ("catalog", "status")}
    deaths = schema["books"]["deaths"]
    assert next(d for d in deaths["fills"] if d["field"] == "cause_of_death")["catalog"] == "cause"
    assert schema["books"]["census"]["flags"] == [{"field": "female_previous_age", "label": "ui.book.female_previous_age"}]
    assert [str(ru[m["forms"]["gen"]]) for m in schema["enums"]["month"]][:2] == ["января", "февраля"]
    assert schema["enums"]["census_role"][0] == {"code": "head", "label": "ui.enum.census_role.head", "gender": None}


def test_one_person_has_one_father_mother_husband_and_wife():
    """The owner's choice (2026-12-20): the in-laws, the step- and foster relations and the children stay many; the
    linter's RLA004 reads the same members."""
    from verso.ru.linters.checks.relative_attachment import single_relationships
    members = _schema()["enums"]["relationship"]
    single = {m["code"] for m in members if m["single"]}
    assert single == {"father", "mother", "husband", "wife"}
    assert single_relationships() == {code.upper() for code in single}
    assert all("single" not in m for m in _schema()["enums"]["census_role"])


def _fields(node: object) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    if isinstance(node, dict):
        if "path" in node and "type" in node and "label" in node:
            out.append(node)
        for value in node.values():
            out += _fields(value)
    elif isinstance(node, list):
        for item in node:
            out += _fields(item)
    return out


def test_the_notes_to_the_checks_are_marked_and_nothing_else():
    """«Так в подлиннике», «не по святцам — верно», «тёзка»: what only stands a check down is offered in no «+ поле»
    (`checks`) — on every kind that has it, a roll member's two age notes too; a field of the record is never so marked."""
    notes = {"source_date_error", "calendar_note", "source_kin_error", "source_age_error", "namesake", "previous_age_error",
             "lag_note", "age_note"}
    shown = [f for kind in _schema()["kinds"].values() for f in _fields(kind) if not f.get("hidden")]
    assert {f["path"] for f in shown if f.get("checks")} == notes
    assert all(f.get("checks") for f in shown if f["path"] in notes)


def test_the_birth_surname_is_offered_to_women_who_are_not_a_newborn():
    """«фамилия при рождении» (Geni's and Familio's birth surname): a newborn girl's is derived from her parents, a man's is his
    surname — so a «+» offers it to a woman alone, and not to the child of a birth or a christening."""
    field = next(f for f in _schema()["persona"]["fields"] if f["path"] == "maiden_surname.modern")
    assert field["offer"] == {"gender": "female", "not_in": ["child"]}
    assert i18n.render(i18n.Message("verso.ru", "ui.field.maiden_surname_modern", {}), "ru") == "фамилия при рождении"


def test_what_the_plugin_sets_itself_is_marked_auto():
    """«фамилия в книге»: unticked by the plugin wherever it derives a surname (a mother's, a wife's), and whose a burial's
    relative is, the deceased's always — offered in no «+». Nor is a member's father outside the household, whom the field
    names by a fold's technical name."""
    marked = [f["path"] for f in _fields(_schema()) if f.get("auto")]
    assert sorted(marked) == ["father_ref", "relationship_ref", "surname.in_book"]


def test_a_member_the_source_does_not_name_says_what_the_mark_is_for():
    """«нет в источнике», the label of `hidden`: with words of its own on hover (`help`), the only field that has any."""
    helped = {f["path"]: f["help"] for f in _fields(_schema()) if "help" in f}
    assert helped == {"hidden": "ui.help.hidden"}
    assert i18n.render(i18n.Message("verso.ru", "ui.field.hidden", {}), "ru") == "нет в источнике"


def _refused(kind: str, rule: str, edit: dict[str, Any]) -> tuple[str, dict[str, object]]:
    """The build's refusal of verso-ru's hints with `edit` merged into the first `rule` of `kind`."""
    hints = copy.deepcopy(dict(plugins.ui()))
    target = next(r for r in hints["kinds"][kind]["rules"] if r["rule"] == rule)
    target.update(edit)
    with pytest.raises(UiError) as caught:
        build_ui(V, hints)
    return caught.value.key, dict(caught.value.params)


def test_a_rule_s_tables_and_the_item_fields_it_reads_are_checked():
    """A typo one level down is refused as one at the top: `when` and `advance` take their own keys and are tables, and
    the item field a rule reads besides its `path` — the one a member's gender is of — is the group's."""
    when = {"book": "previous_age", "women": "female_previous_age", "gender_of": "role"}
    assert _refused("household", "shown_when", {"when": {**when, "gendre_of": "role"}}) == (
        "records.ui.unknown_rule_key", {"kind": "household", "rule": "shown_when", "key": "when.gendre_of"})
    assert _refused("household", "shown_when", {"when": "previous_age"}) == (
        "records.ui.rule_not_table", {"kind": "household", "rule": "shown_when", "key": "when"})
    hints = copy.deepcopy(dict(plugins.ui()))
    del next(r for r in hints["kinds"]["household"]["rules"] if r["rule"] == "shown_when")["when"]
    with pytest.raises(UiError) as caught:
        build_ui(V, hints)
    assert (caught.value.key, caught.value.params.get("key")) == ("records.ui.rule_not_table", "when")
    assert _refused("household", "shown_when", {"when": {**when, "gender_of": "rol"}}) == (
        "records.ui.unknown_path", {"kind": "household", "path": "rol"})
    assert _refused("birth", "follows", {"advance": [["day_from", "birth.day"], ["day_to", "baptism.day"]]}) == (
        "records.ui.rule_not_table", {"kind": "birth", "rule": "follows", "key": "advance"})



def test_the_household_is_drawn_as_a_table_of_its_members():
    (members,) = _schema()["kinds"]["household"]["groups"]
    assert members["view"] == "table"
    item = {f["path"] for f in members["item"]["fields"]}
    persona = {f["path"] for f in _schema()["persona"]["fields"]}
    for column in members["columns"]:
        owner, _, rest = column.partition(".")
        assert column in item or (owner in members["item"]["persons"] and rest in persona), column


def test_a_member_s_previous_age_stands_before_todays_as_the_roll_writes_them():
    """The table and the card's rows give the two ages in the roll's order: both are read beside the scan."""
    (members,) = _schema()["kinds"]["household"]["groups"]
    at = members["columns"].index("previous_age")
    assert members["columns"][at:at + 2] == ["previous_age", "age"]
    assert ["previous_age", "age"] in members["layout"]
    paths = [f["path"] for f in members["item"]["fields"]]          # the village site's table follows the fields
    assert paths.index("previous_age") + 1 == paths.index("age")


def _member_fields() -> tuple[dict[str, Any], dict[str, dict[str, Any]]]:
    """The household's members group, and every field its «+» could offer: the member's own and their person's."""
    schema = _schema()
    (members,) = schema["kinds"]["household"]["groups"]
    own = {f["path"]: f for f in members["item"]["fields"]}
    theirs = {f"person.{f['path']}": f for f in schema["persona"]["fields"]}
    return members, {p: f for p, f in (own | theirs).items() if not any(f.get(k) for k in ("hidden", "checks", "auto"))}


def test_a_member_s_menu_holds_every_field_it_may_offer_once():
    """The menu is the whole of what a «+» offers: a field of a member that it leaves out is one the page shows already (a
    column, the person's line), another part of a date it has, the second of a pair, a person's twin of the member's own
    field, or a surety's side — a new field not placed in it would be offered nowhere."""
    members, offered = _member_fields()
    placed = [p for column in members["menu"] for section in column for p in section["fields"]]
    assert len(placed) == len(set(placed)) and set(placed) <= set(offered)
    shown = {p for p, f in offered.items() if p.startswith("person.") and (f.get("line") or f.get("column"))}
    shown |= {"number", "role", "ref_member", "previous_age", "age", "source_number"}      # columns of every household's table
    beside = {"birth.month", "birth.year", "secondary_ref_member", "person.comment", "person.occupation", "person.side"}
    assert set(offered) - set(placed) == shown | beside


def test_a_member_s_menu_follows_the_book():
    """A coming and a going are a revision's, the confession a confession list's (`offer`'s `with` and `without`, by the book's
    `previous_age`), and a section holds fields of one book alone or has others to stand on in the other."""
    members, offered = _member_fields()
    roll = {p for p, f in offered.items() if f.get("offer", {}).get("with") == "previous_age"}
    listed = {p for p, f in offered.items() if f.get("offer", {}).get("without") == "previous_age"}
    assert roll == {"arrival.year", "arrival.reason", "arrival.place", "departure.year", "departure.reason", "departure.place",
                    "record_number"}
    assert listed == {"confession.mark", "confession.reason"}
    titled = {s["label"]: set(s["fields"]) for column in members["menu"] for s in column if "label" in s}
    assert titled["ui.menu.confession"] == listed and titled["ui.menu.moves"] == roll - {"record_number"}
    assert i18n.render(i18n.Message("verso.ru", "ui.row.confession_mark", {}), "ru") == "отметка"


def test_a_member_s_second_role_and_its_number_are_a_pair():
    members, offered = _member_fields()
    assert members["pairs"] == [["secondary_role", "secondary_ref_member"]]
    assert offered["secondary_ref_member"]["row_label"] == "ui.row.secondary_ref_member"
    assert ["confession.mark", "confession.reason"] in members["layout"]


def _members_refused(**edit: Any) -> tuple[str, object]:
    """The build's refusal of verso-ru's hints with the household's members group changed: the key, the path it names."""
    hints = copy.deepcopy(dict(plugins.ui()))
    hints["kinds"]["household"]["groups"][0].update(edit)
    with pytest.raises(UiError) as caught:
        build_ui(V, hints)
    return caught.value.key.removeprefix("records.ui."), caught.value.params.get("path")


def test_a_menu_and_the_pairs_name_what_the_item_has():
    for menu in ({}, [], [[]], ["comment"], [[{}]], [[{"fields": []}]], [[{"fields": "comment"}]], [[{"fields": ["comment"], "row": 1}]]):
        assert _members_refused(menu=menu) == ("bad_menu", None), menu
    # No field, one no «+» offers (`auto`, `checks`, a hidden one of the person), and the second of a pair.
    for path in ("nowhere", 1, "person.nowhere", "father_ref", "source_age_error", "person.patronymic.modern", "secondary_ref_member"):
        assert _members_refused(menu=[[{"fields": [path]}]]) == ("unknown_path", path)
    assert _members_refused(menu=[[{"fields": ["comment"]}], [{"fields": ["comment"]}]]) == ("repeated", "comment")
    assert _members_refused(menu=[[{"label": "ui.nowhere", "fields": ["comment"]}]]) == ("unknown_label", None)
    for pairs in ({}, ["ab"], [["secondary_role"]]):
        assert _members_refused(pairs=pairs) == ("bad_pairs", None), pairs
    assert _members_refused(pairs=[["secondary_role", "nowhere"]]) == ("unknown_path", "nowhere")
    assert _members_refused(pairs=[["secondary_role", "secondary_role"]]) == ("repeated", "secondary_role")
    assert _members_refused(pairs=[], layout=[["confession.mark", "confession.reason"]]) == (
        "row_label_not_here", "secondary_ref_member")     # its short label with no field beside it


def test_a_mark_of_confession_has_a_word_for_a_man_and_a_woman():
    marks = _schema()["enums"]["confession"]
    assert [m["code"] for m in marks] == ["attended", "confessed_only", "absent"]
    said = [[i18n.render(i18n.Message("verso.ru", m["forms"][form], {}), "ru") for form in ("any", "male", "female")] for m in marks]
    assert said == [["был(а)", "был", "была"],
                    ["исповедался(-ась), но не причащался(-ась)", "исповедался, но не причащался", "исповедалась, но не причащалась"],
                    ["не был(а)", "не был", "не была"]]
    assert all(m["label"] == m["forms"]["any"] for m in marks)


def test_a_burial_s_relative_is_not_asked_whose_it_is():
    """The deceased's, always: the field names no one to choose, so no «+» offers it; it is shown where written."""
    kinds = _schema()["kinds"]
    for kind, asked in (("birth", True), ("marriage", True), ("death", False)):
        (relatives,) = [g for g in kinds[kind]["groups"] if g["name"] == "relatives"]
        (ref,) = [f for f in relatives["item"]["fields"] if f["path"] == "relationship_ref"]
        assert ("ref" in ref) is asked and bool(ref.get("auto")) is not asked and not ref.get("hidden"), kind


def test_the_page_rules_of_a_household_name_only_what_it_has():
    """`ref_hint`'s path, `patronymic_hint`'s person field and `age_gap`'s table are the kind's: refused else."""
    for rule, edit, path in (("ref_hint", {"path": "nowhere"}, "nowhere"),
                             ("patronymic_hint", {"path": "patronymic.original"}, "patronymic.original"),
                             ("patronymic_hint", {"path": "person.nowhere"}, "person.nowhere"),
                             ("age_gap", {"group": "nobody"}, "nobody")):
        assert _refused("household", rule, edit) == ("records.ui.unknown_path", {"kind": "household", "path": path})
    assert _refused("household", "ref_hint", {"min_gap": "15"}) == (
        "records.ui.rule_bad_value", {"kind": "household", "rule": "ref_hint", "key": "min_gap"})
    assert _refused("household", "age_gap", {"gaps": {"1850": "1834"}}) == (
        "records.ui.rule_bad_value", {"kind": "household", "rule": "age_gap", "key": "gaps"})
    assert _refused("household", "age_gap", {"gaps": [1850]})[0] == "records.ui.rule_not_table"
    assert _refused("household", "ref_hint", {"gap": 15}) == (
        "records.ui.unknown_rule_key", {"kind": "household", "rule": "ref_hint", "key": "gap"})


#: The item fields each household hint reads, by the rule's key: the page reads a member only through them.
HINT_FIELDS = {"ref_hint": ("role", "number", "age"), "patronymic_hint": ("role", "number", "ref"),
               "age_gap": ("age", "previous", "departure_year", "departure_reason", "hidden", "comment"),
               "number_series": ("path", "role", "hidden")}


def test_the_household_hints_name_the_item_fields_they_read():
    rules = {r["rule"]: r for r in _schema()["kinds"]["household"]["rules"]}
    (members,) = _schema()["kinds"]["household"]["groups"]
    item = {f["path"] for f in members["item"]["fields"]}
    for rule, keys in HINT_FIELDS.items():
        for key in keys:
            assert rules[rule][key] in item, (rule, key)
    assert rules["ref_hint"]["path"] in item


@pytest.mark.parametrize("rule, key", [(rule, key) for rule, keys in HINT_FIELDS.items() for key in keys])
def test_a_hint_s_item_field_the_group_lacks_is_refused(rule: str, key: str):
    assert _refused("household", rule, {key: "nowhere"}) == (
        "records.ui.unknown_path", {"kind": "household", "path": "nowhere"})
    hints = copy.deepcopy(dict(plugins.ui()))
    del next(r for r in hints["kinds"]["household"]["rules"] if r["rule"] == rule)[key]
    with pytest.raises(UiError) as caught:
        build_ui(V, hints)
    assert (caught.value.key, dict(caught.value.params)) == (
        "records.ui.rule_bad_value", {"kind": "household", "rule": rule, "key": key})


def test_a_column_the_group_lacks_is_refused():
    hints = copy.deepcopy(dict(plugins.ui()))
    next(g for g in hints["kinds"]["household"]["groups"])["columns"].append("person.nowhere")
    with pytest.raises(UiError) as caught:
        build_ui(V, hints)
    assert caught.value.key == "records.ui.unknown_path"


@pytest.mark.parametrize("rule, edit", [
    ("patronymic_hint", {"of_role": 1}), ("patronymic_hint", {"from_role": None}), ("patronymic_hint", {"of_role": ""}),
    ("age_gap", {"prior_comment": 5}), ("ref_hint", {"spouse": ["wife"]}), ("ref_hint", {"children": "son"}),
    ("ref_hint", {"parents": [1]}), ("ref_hint", {"min_husband_age": 15.5}), ("ref_hint", {"max_wife_older": True}),
    ("ref_hint", {"min_gap": None}), ("ref_hint", {"role": ["role"]}), ("ref_hint", {"role": {"role": 1}}),
    ("ref_hint", {"path": ["ref"]}), ("ref_hint", {"spouse_above": 1}), ("ref_hint", {"spouse_above": None}),
])
def test_a_hint_s_parameter_of_the_wrong_kind_is_refused(rule: str, edit: dict[str, Any]):
    """A role, a number, a pattern of the wrong kind is a wrong value — not «must be a table»."""
    (key,) = edit
    assert _refused("household", rule, edit) == ("records.ui.rule_bad_value",
                                                 {"kind": "household", "rule": rule, "key": key})


def test_a_renumber_s_number_must_be_a_path_text():
    assert _refused("household", "renumber", {"number": ["number"]}) == (
        "records.ui.rule_bad_value", {"kind": "household", "rule": "renumber", "key": "number"})


def _group_refused(edit: dict[str, Any], drop: tuple[str, ...] = ()) -> tuple[str, dict[str, object]]:
    hints = copy.deepcopy(dict(plugins.ui()))
    group = next(g for g in hints["kinds"]["household"]["groups"])
    group.update(edit)
    for key in drop:
        del group[key]
    with pytest.raises(UiError) as caught:
        build_ui(V, hints)
    return caught.value.key, dict(caught.value.params)


def test_a_view_and_its_columns_go_together():
    assert _group_refused({"view": "cards"}) == (
        "records.ui.bad_view", {"kind": "household/members", "view": "cards", "views": "table"})
    assert _group_refused({}, drop=("columns",))[0] == "records.ui.bad_view"
    assert _group_refused({}, drop=("view",))[0] == "records.ui.bad_view"
    assert _group_refused({"columns": []})[0] == "records.ui.bad_view"


def test_a_preset_needs_a_name():
    def refused(name: object) -> tuple[str, dict[str, object]]:
        hints = copy.deepcopy(dict(plugins.ui()))
        hints["books"]["census"]["presets"] = [{"name": name, "label": "ui.set.confessions"}]
        with pytest.raises(UiError) as caught:
            build_ui(V, hints)
        return caught.value.key, dict(caught.value.params)
    assert refused(5) == ("records.ui.bad_preset", {"kind": "census", "name": 5})
    assert refused("")[0] == "records.ui.bad_preset"
    hints = copy.deepcopy(dict(plugins.ui()))
    hints["books"]["census"]["presets"] *= 2
    with pytest.raises(UiError) as caught:
        build_ui(V, hints)
    assert caught.value.key == "records.ui.repeated"


def test_a_wife_is_of_a_slot_of_her_own_kind():
    hints = copy.deepcopy(plugins.ui())
    mother = next(s for s in hints["kinds"]["birth"]["slots"] if s["role"] == "mother")
    mother["wife_of"] = "groom"
    with pytest.raises(UiError):
        build_ui(V, hints)


def test_no_two_labels_of_one_person_s_row_say_whose_it_is_or_the_same():
    """In its person's block a field needs no «жениха»: the row's words are short, and tell its fields apart."""
    schema = load_ui()
    said: dict[tuple[str, str], list[str]] = {}
    for kind, spec in schema["kinds"].items():
        fields = {f["path"]: f for f in spec["fields"] if not f.get("hidden")}
        for slot in spec["slots"]:
            if "row" in slot:
                keys = [fields[p].get("row_label", fields[p]["label"]) for p in slot["row"]]
                said[kind, slot["role"]] = [i18n.render(i18n.Message("verso.ru", k, {}), "ru") for k in keys]
    assert said == {
        ("birth", "father"): ["возраст"], ("birth", "mother"): ["возраст"],
        ("marriage", "groom"): ["возраст", "который брак"], ("marriage", "bride"): ["возраст", "который брак"],
        ("death", "deceased"): ["возраст", "причина смерти"],
        ("divorce", "husband"): ["возраст"], ("divorce", "wife"): ["возраст"],
        ("external_record", "person"): ["возраст", "год рождения", "родился", "семейное положение"]}
    # The full label stays, for where the person is not beside it: a history, a refusal, the title.
    ages = {f["path"]: f["label"] for f in schema["kinds"]["marriage"]["fields"] if not f.get("hidden")}
    assert i18n.render(i18n.Message("verso.ru", ages["groom_age"], {}), "ru") == "возраст жениха"


def test_the_three_calls_of_a_catalogue_s_entry_have_a_name_and_fields_of_their_own():
    """One class and three calls: what the page calls each, the fields it does not take, the document types it takes."""
    entry = _schema()["kinds"]["external_record"]
    ru = i18n.catalog("verso.ru", "ru")
    assert {verb: ru[v["label"]] for verb, v in entry["verbs"].items()} == {
        "criminal_record": "Судимость", "wwi_record": "Первая мировая", "wwii_record": "Великая Отечественная"}
    shown = {f["path"] for f in entry["fields"] if not f.get("hidden")}
    for verb, factory in V.verbs[V.by_code["external_record"]].items():
        without = set(entry["verbs"][verb]["without"])
        assert without <= shown
        assert shown - without == shown & param_names(factory), verb
    assert "original_text" not in entry["verbs"]["criminal_record"]["without"]
    assert "draft_board" in entry["verbs"]["wwi_record"]["without"]
    codes = [m["code"] for m in _schema()["enums"]["wwi_document_type|wwii_document_type"]]
    for verb in ("wwi_record", "wwii_record"):
        own = entry["verbs"][verb]["enums"]["document_type"]
        assert [c for c in codes if c.startswith(f"{own}.")], verb


def test_every_catalogue_s_entry_has_its_shelfmark_and_its_page_on_the_web():
    entry = _schema()["kinds"]["external_record"]
    assert entry["source"] == {"fields": ["archive", "fund", "inventory", "case", "archive_location", "bibliography"],
                               "link": "source_url", "scans": "scan_file"}
    assert [code for code, kind in _schema()["kinds"].items() if "source" in kind] == ["external_record"]


def test_a_date_is_a_field_of_its_own_type():
    dates = {(code, f["path"]) for code, kind in _schema()["kinds"].items() for f in kind["fields"]
             if f.get("type") == "date" and not f.get("hidden")}
    assert dates == {("divorce", "marriage_date"), *(("external_record", p) for p in (
        "date", "birth_date", "draft_date", "casualty_date", "feat_date"))}


def test_every_kind_of_book_is_a_filter_of_the_queue():
    assert all(book["queue"] for book in _schema()["books"].values())
