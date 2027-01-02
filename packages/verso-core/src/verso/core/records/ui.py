"""ui-v1.json — the review page's schema, built from the vocabulary and a plugin's hints.

The vocabulary says what a record holds: its fields, their types, their JSON keys, its people's
slots and its lists of entities. What it does not say is how a page draws them: in which order,
under which label, which slot a record's field belongs beside, which fields are a date. That is
the plugin's hints (`Plugin.ui`, a TOML file of its package; the Russian books' is
`verso/ru/records/ui-hints.toml`), and this module joins the two into one schema, `ui-v1`:

    {"schema": "ui-v1", "records": "records-v1", "package": <the catalog the labels are keys of>,
     "kinds":  {<record kind>: {"label", "fields", "slots", "groups", "events", "draft", "rules",
                                "sections"?, "source"?, "verbs"?}},
     "persona": {"fields"},  # a person's fields, wherever a person stands
     "enums":  {<enum>: [{"code", "label", "gender", "single"?}]},
     "books":  {<record set>: {"label", "fields", "fills", "flags", "presets", "queue"}}}

A field's `type` is the vocabulary's, never the hints': `str` → `text`, `strs` → `texts` (a text, or a list of
them), `int` → `integer`, `bool` → `boolean`, `age` and `intstr` → `age` (a number or a scribe's «17 л 2 мес»), an enum class →
`enum`, a scalar of the vocabulary → `catalog`, the vocabulary's date class (alone or beside a text an
older file wrote) → `date`; a field the hints give a `ref` is a `ref`. Its
`path` is its JSON key (records v1). A label is a key of the plugin's catalog, checked against its
English one. The hints place every field of every kind they name — in `fields`, or `hidden` — and
the build refuses rather than guesses: a path the vocabulary lacks, a field left unplaced, a label
the catalog lacks, a path placed twice, a rule of no known kind or a key its kind does not read
(`UiError`, `records.ui.*`).

Three keys a kind has only where its hints give them. `sections`: its own fields a page draws under a
rule of their own after its people, each `{"label", "fields"}`. `source`: where one record is kept, for a
kind whose every record has a source of its own — `{"fields", "link"?, "scans"?}`, the fields of its shelfmark, the
one that holds its address on the web and the one that names the images of it (`texts`). `verbs`: the calls that make a record of the kind
(`Vocabulary.verbs`), `{<verb>: {"label", "without", "enums"?}}` — what the page calls it, the fields the call
does not take, and which class of a field's several enums its members are.

The schema is generated, not written, and committed beside `records-v1.json`
(`Vocabulary.schema_package`):

    python -m verso.core.records.ui --write    # regenerate ui-v1.json
    python -m verso.core.records.ui --check    # exit 1 if the committed file is stale

The core names no record kind here: every word of a kind comes from the vocabulary or the hints.
"""
from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Callable, Iterable, Mapping, Sequence
from enum import Enum
from functools import cache
from importlib.resources import files
from pathlib import Path
from typing import Any

from verso.core import i18n
from verso.core.i18n import Message
from verso.core.messages import t
from verso.core.records import SCHEMA_ID
from verso.core.records.fields import (
    PERSON, ListOf, OneOf, TypeSpec, Vocabulary, code, enum_code, param_names, role_of)

UI_FILE = "ui-v1.json"
UI_ID = "ui-v1"

#: The kinds of rule a page may run on a record's own fields, and the keys each reads: any other kind, and any other key
#: (a typo the page would never read), is refused.
RULE_KEYS: dict[str, frozenset[str]] = {
    "follows": frozenset({"rule", "from", "to", "advance"}),
    "shown_when": frozenset({"rule", "group", "path", "when"}),
    "renumber": frozenset({"rule", "group", "number", "refs"}),
    "ref_choices": frozenset({"rule", "group", "path", "party"}),
    "late": frozenset({"rule", "after", "event", "days", "stand_down", "stand_down_before"}),
    # A group's household page: whose a row is (`path`: the field it fills), the patronymic a row may take from the
    # head (`path`: the person's field), the age gap a revision implies (`gaps`: year → the previous revision's year).
    # Each names the item fields it reads besides (`HINT_FIELDS`): a page reads a member through them alone.
    "ref_hint": frozenset({"rule", "group", "path", "children", "parents", "spouse", "min_gap", "min_husband_age",
                           "max_wife_older", "spouse_above", "role", "number", "age"}),
    "patronymic_hint": frozenset({"rule", "group", "path", "of_role", "from_role", "role", "number", "ref"}),
    "age_gap": frozenset({"rule", "group", "gaps", "prior_comment", "age", "previous", "departure_year",
                          "departure_reason", "hidden", "comment"}),
    # The number the source itself gives an item, counted apart by sex (`path`), in a book whose reading `without` is no.
    "number_series": frozenset({"rule", "group", "path", "without", "role", "hidden"}),
}
RULES = frozenset(RULE_KEYS)
#: The household hints' keys that each name an item field of the rule's group — the fields it reads, every one of them
#: required: the role, the number, the reference and the ages a hint goes by.
HINT_FIELDS: dict[str, tuple[str, ...]] = {
    "ref_hint": ("role", "number", "age"),
    "patronymic_hint": ("role", "number", "ref"),
    "age_gap": ("age", "previous", "departure_year", "departure_reason", "hidden", "comment"),
    "number_series": ("path", "role", "hidden"),
}
#: The household hints' other keys, by the kind of value each holds: a list of codes, a code (or a pattern), a whole
#: number, a flag (true or false).
HINT_VALUES: dict[str, dict[str, str]] = {
    "ref_hint": {"children": "codes", "parents": "codes", "spouse": "code", "min_gap": "whole",
                 "min_husband_age": "whole", "max_wife_older": "whole", "spouse_above": "flag"},
    "patronymic_hint": {"of_role": "code", "from_role": "code"},
    "age_gap": {"prior_comment": "code"},
    "number_series": {"without": "code"},
}
#: A rule's keys that hold a table, and the keys each table takes: `follows`'s `advance` compares two days,
#: `shown_when`'s `when` names the book's two readings and the item field its gender is of.
#: A table whose keys are the book's own data (`age_gap`'s years) is open: its set is `None`, any key goes, its
#: values are whole numbers.
RULE_TABLES: dict[tuple[str, str], frozenset[str] | None] = {
    ("follows", "advance"): frozenset({"day_from", "day_to"}),
    ("shown_when", "when"): frozenset({"book", "women", "gender_of"}),
    ("age_gap", "gaps"): None,
}
#: How a group's items are drawn: a table, a column per field (`columns`).
VIEWS = frozenset({"table"})
GENDERS = frozenset({"male", "female", "of_record"})
WIDGETS = frozenset({"wide", "checkbox"})
REF_TO = frozenset({"item", "slot"})   # another item of the field's own group, or a slot
#: Where a page draws a person's field, and whether it suggests as it is typed: a column of the
#: people's table (`column`), the line every person shows (`line`), suggested (`suggest`). And a
#: field that only answers the corpus's checks — «так в подлиннике», «имя не по святцам — верно»
#: (`checks`): a page offers it in no «+ поле» and shows it where it is written. And a field the plugin
#: sets itself where it can — «фамилия в книге» unticked for a surname it derived —, or that no person fills in by hand
#: (`auto`): the same.
FLAGS = ("column", "line", "suggest", "checks", "auto")
#: Whom a page's «+» offers a person's field (`offer`): a person of this sex (`gender`), and not one
#: standing in these roles (`not_in`, a slot's or an item's role) — shown, all the same, where written.
#: And in which book: one whose reading `with` names says yes (a revision reads the previous age), or whose reading
#: `without` names says no.
OFFER_KEYS = frozenset({"gender", "not_in", "with", "without"})
OFFER_GENDERS = frozenset({"male", "female"})

#: The ui-v1 format's own words. Some are words a plugin's vocabulary uses too (a person, a role,
#: a day): here they are the format's keys and types, never a kind's fields.
FORMAT = (
    "schema", "records", "kinds", "person", "persona", "enums", "books", "label", "fields", "slots", "groups",
    "events", "draft", "rules", "rule", "path", "type", "enum", "catalog", "widget", "hidden", "ref",
    "to", "choices", "role", "gender", "party", "wife_of", "row", "row_label", "quick", "name", "item", "persons",
    "layout",
    "orderable", "day", "month", "year", "late_days", "follows", "creatable", "code", "forms",
    "fills", "flags", "presets", "field", "fallback", "package", "of", "queue",
    "from", "advance", "after", "event", "number", "refs",          # the rules' keys
    "children", "parents", "spouse", "min_gap", "gaps", "from_role", "prior_comment", "view", "columns",
    "min_husband_age", "max_wife_older", "spouse_above", "of_role", "previous", "departure_year", "departure_reason", "comment",
    "group", "days", "when", "stand_down", "stand_down_before", "day_from", "day_to", "book", "women", "gender_of",
    "offer", "not_in", "with",                                       # whom a «+» offers a field, and in which book
    "menu", "pairs",                                                 # what an item's «+» offers, and how
    "help",                                                          # a field's words on hover
    "single",                                                        # a relation one person has one of
    "sections", "source", "link", "scans", "verbs", "without",       # what a kind has where its hints give it
    "text", "texts", "integer", "boolean", "age", "date", *FLAGS,
)

_SCALAR = {"str": "text", "strs": "texts", "int": "integer", "bool": "boolean", "age": "age", "intstr": "age"}


class UiError(ValueError):
    """The hints and the vocabulary do not make a schema: `key` is the message's (`records.ui.*`),
    `params` what it names."""

    def __init__(self, message: Message) -> None:
        self.message = message
        self.key = message.key
        self.params: Mapping[str, object] = message.params
        super().__init__(message.key)

    def __str__(self) -> str:
        return str(self.message)


def _is_entity(voc: Vocabulary, spec: TypeSpec) -> bool:
    return isinstance(spec, type) and spec in voc.specs and spec not in voc.value_classes


def _entity_list(voc: Vocabulary, spec: TypeSpec) -> type | None:
    if isinstance(spec, ListOf) and _is_entity(voc, spec.item):
        assert isinstance(spec.item, type)
        return spec.item
    return None


class _Build:
    """One build: the labels it checks and the enums its fields name, in the order they are met."""

    def __init__(self, voc: Vocabulary, hints: Mapping[str, Any]) -> None:
        self.voc = voc
        self.hints = hints
        self.package = hints.get("package")
        self.labels = set(i18n.catalog(self.package, i18n.SOURCE)) if isinstance(self.package, str) else set()
        self.enums: dict[str, tuple[type[Enum], ...]] = {}

    def label(self, key: object) -> str:
        if not isinstance(key, str) or key not in self.labels:
            raise UiError(t("records.ui.unknown_label", key=key, package=self.package))
        return key

    def labelled(self, base: object, forms: Sequence[str]) -> dict[str, Any]:
        """A label, or a label of several forms (`forms`): `{label: <first form>, forms: {form: key}}`."""
        if not forms:
            return {"label": self.label(base)}
        keys = {form: self.label(f"{base}.{form}") for form in forms}
        return {"label": keys[forms[0]], "forms": keys}

    def typed(self, spec: TypeSpec) -> dict[str, Any] | None:
        """A field's type and what it names, or None for a value no page edits field by field."""
        if isinstance(spec, str):
            if spec in _SCALAR:
                return {"type": _SCALAR[spec]}
            if spec in self.voc.scalars:
                return {"type": "catalog", "catalog": spec}
            return None
        if self.voc.date is not None and self.voc.date in (spec.types if isinstance(spec, OneOf) else (spec,)):
            return {"type": "date"}
        if isinstance(spec, tuple):
            name = "|".join(enum_code(e) for e in spec)
            self.enums.setdefault(name, spec)
            return {"type": "enum", "enum": name}
        if isinstance(spec, type) and issubclass(spec, Enum):
            name = enum_code(spec)
            self.enums.setdefault(name, (spec,))
            return {"type": "enum", "enum": name}
        return None

    def offer(self, where: str, path: str, offer: object) -> dict[str, Any]:
        """Whom a «+» offers the field: `{gender?, not_in?, with?, without?}`, a sex of `OFFER_GENDERS`, a list of roles
        and a book's reading that is to say yes, or no."""
        if not isinstance(offer, Mapping) or not offer or set(offer) - OFFER_KEYS:
            raise UiError(t("records.ui.bad_offer", kind=where, path=path))
        out: dict[str, Any] = {}
        if "gender" in offer:
            if offer["gender"] not in OFFER_GENDERS:
                raise UiError(t("records.ui.bad_offer", kind=where, path=path))
            out["gender"] = offer["gender"]
        if "not_in" in offer:
            roles = offer["not_in"]
            if not isinstance(roles, list) or not roles or not all(isinstance(r, str) and r for r in roles):
                raise UiError(t("records.ui.bad_offer", kind=where, path=path))
            out["not_in"] = list(roles)
        for key in ("with", "without"):
            if key in offer:
                if not isinstance(offer[key], str) or not offer[key]:
                    raise UiError(t("records.ui.bad_offer", kind=where, path=path))
                out[key] = offer[key]
        return out

    def menu(self, where: str, menu: object, item_fields: Sequence[Mapping[str, Any]], persons: Sequence[str],
             pairs: Sequence[Sequence[str]]) -> list[list[dict[str, Any]]]:
        """What an item's «+» offers, the whole of it: its columns, each a list of sections `{label?, fields}` — the
        item's own fields and its persons' (`person.<path>`), each once. Refused: a field no «+» offers (hidden, `checks`,
        `auto`), and the second of a pair, which the first opens."""
        bad = UiError(t("records.ui.bad_menu", kind=where))
        if not isinstance(menu, list) or not menu:
            raise bad
        theirs = self.hints.get("person", {}).get("fields", ())
        of = {**{f["path"]: f for f in item_fields}, **{f"{p}.{f['path']}": f for p in persons for f in theirs}}
        opened = {second for _, second in pairs}
        taken: set[str] = set()
        out: list[list[dict[str, Any]]] = []
        for column in menu:
            if not isinstance(column, list) or not column:
                raise bad
            sections: list[dict[str, Any]] = []
            for section in column:
                if (not isinstance(section, Mapping) or set(section) - {"label", "fields"}
                        or not isinstance(section.get("fields"), list) or not section["fields"]):
                    raise bad
                for path in section["fields"]:
                    field = of.get(path) if isinstance(path, str) else None
                    if field is None or path in opened or any(field.get(k) for k in ("hidden", "checks", "auto")):
                        raise UiError(t("records.ui.unknown_path", kind=where, path=path))
                    if path in taken:
                        raise UiError(t("records.ui.repeated", kind=where, path=path))
                    taken.add(path)
                made: dict[str, Any] = {"label": self.label(section["label"])} if "label" in section else {}
                sections.append({**made, "fields": list(section["fields"])})
            out.append(sections)
        return out

    def placed(self, cls: type, where: str, hint: Mapping[str, Any], *,
               skip: Iterable[str] = (), taken: set[str] | None = None,
               quick: bool = False, short: bool = False) -> list[dict[str, Any]]:
        """The fields of `cls` as `hint` places them, in its order, then its hidden ones; every data
        field of `cls` but those of `skip` must be placed once. `quick`: a field may name its one-click
        adder, and the shorter label it has in a slot's row or a section (`row_label`) — a record's own field alone,
        never a person's or a book's. `short`: an item's field may have the shorter label too, in its line or pair."""
        spec = self.voc.specs[cls]
        keys = self.voc.json_keys[cls]
        data = {keys[f.name]: f.type for f in spec.fields
                if f.type != PERSON and _entity_list(self.voc, f.type) is None}
        # What the call takes and the object holds elsewhere (`written_only`) is a field the hints may place, not must.
        spare = {param: kind for (owner, param), kind in self.voc.written_only.items()
                 if owner is cls and param not in data and self.typed(kind) is not None}
        data |= spare
        taken = set() if taken is None else taken
        out: list[dict[str, Any]] = []

        def take(path: object) -> str:
            if not isinstance(path, str) or path not in data:
                raise UiError(t("records.ui.unknown_path", kind=where, path=path))
            if path in taken:
                raise UiError(t("records.ui.repeated", kind=where, path=path))
            taken.add(path)
            return path

        for item in hint.get("fields", ()):
            path = take(item.get("path"))
            typed = self.typed(data[path])
            if typed is None:
                raise UiError(t("records.ui.no_type", kind=where, path=path))
            field: dict[str, Any] = {"path": path, "type": typed["type"], "label": self.label(item.get("label"))}
            field.update({k: v for k, v in typed.items() if k != "type"})
            catalog = item.get("catalog")
            if catalog is not None:
                # A plain string the source writes as a constant of a catalog the plugin keeps.
                if typed["type"] != "text" or not isinstance(catalog, str):
                    raise UiError(t("records.ui.not_a_catalog", kind=where, path=path))
                field["type"] = "catalog"
                field["catalog"] = catalog
            widget = item.get("widget")
            if widget is not None:
                if widget not in WIDGETS:
                    raise UiError(t("records.ui.unknown_widget", kind=where, path=path, widget=widget))
                field["widget"] = widget
            if "quick" in item:
                if not quick:
                    raise UiError(t("records.ui.quick_not_here", kind=where, path=path))
                field["quick"] = self.label(item["quick"])   # the adder's words: «+ <field>»
            if "row_label" in item:
                if not quick and not short:
                    raise UiError(t("records.ui.row_label_not_here", kind=where, path=path))
                field["row_label"] = self.label(item["row_label"])
            if "help" in item:
                field["help"] = self.label(item["help"])     # what the field is for, where its label alone does not say
            for flag in FLAGS:
                if flag in item:
                    if item[flag] is not True:
                        raise UiError(t("records.ui.not_a_flag", kind=where, path=path, flag=flag))
                    field[flag] = True
            if "offer" in item:
                field["offer"] = self.offer(where, path, item["offer"])
            ref = item.get("ref")
            if ref is not None:
                field["type"] = "ref"
                field["ref"] = self.ref(where, path, ref)
            out.append(field)
        for path in hint.get("hidden", ()):
            path = take(path)
            typed = self.typed(data[path])
            hidden: dict[str, Any] = {"path": path}
            if typed is not None:
                hidden["type"] = typed["type"]
            hidden["hidden"] = True
            out.append(hidden)
        for path in data:
            if path not in taken and path not in skip and path not in spare:
                raise UiError(t("records.ui.unplaced", kind=where, path=path))
        return out

    def pairs(self, where: str, pairs: object, item_fields: Sequence[Mapping[str, Any]]) -> list[list[str]]:
        """An item's fields drawn two and two, a second one that says nothing without the first: each of one pair."""
        shown = {f["path"] for f in item_fields if not f.get("hidden")}
        taken: set[str] = set()
        if not isinstance(pairs, list) or any(not isinstance(pair, list) or len(pair) != 2 for pair in pairs):
            raise UiError(t("records.ui.bad_pairs", kind=where))
        for path in (p for pair in pairs for p in pair):
            if not isinstance(path, str) or path not in shown:
                raise UiError(t("records.ui.unknown_path", kind=where, path=path))
            if path in taken:
                raise UiError(t("records.ui.repeated", kind=where, path=path))
            taken.add(path)
        return [list(pair) for pair in pairs]

    def ref(self, where: str, path: str, ref: Mapping[str, Any]) -> dict[str, Any]:
        to = ref.get("to")
        if to not in REF_TO:
            raise UiError(t("records.ui.unknown_ref", kind=where, path=path, to=to))
        out: dict[str, Any] = {"to": to}
        if "choices" in ref:
            out["choices"] = [{**{k: v for k, v in choice.items() if k != "label"},
                               "label": self.label(choice.get("label"))} for choice in ref["choices"]]
        return out

    def kind(self, code_: str, cls: type, hint: Mapping[str, Any]) -> dict[str, Any]:
        spec = self.voc.specs[cls]
        fields = self.placed(cls, code_, hint, quick=True)
        paths = {f["path"] for f in fields}

        def known(path: object) -> str:
            if not isinstance(path, str) or path not in paths:
                raise UiError(t("records.ui.unknown_path", kind=code_, path=path))
            return path

        # The people: one slot per role, numbered where the vocabulary numbers it.
        roles: dict[str, list[int]] = {}
        for f in spec.fields:
            if f.type == PERSON:
                role, number = role_of(f.name)
                roles.setdefault(role, [])
                if number is not None:
                    roles[role].append(number)
        slots: list[dict[str, Any]] = []
        seen: set[str] = set()
        for item in hint.get("slots", ()):
            role = item.get("role")
            if role not in roles:
                raise UiError(t("records.ui.unknown_path", kind=code_, path=role))
            if role in seen:
                raise UiError(t("records.ui.repeated", kind=code_, path=role))
            seen.add(role)
            slot: dict[str, Any] = {"role": role, "label": self.label(item.get("label"))}
            if roles[role]:
                slot["slots"] = [min(roles[role]), max(roles[role])]
            gender = item.get("gender")
            if gender is not None and gender not in GENDERS:
                raise UiError(t("records.ui.unknown_gender", kind=code_, path=role, gender=gender))
            slot["gender"] = gender
            # The person's field that says whose party (side) the person stood for: the persona's own.
            side = item.get("party")
            if side is not None:
                person = self.voc.json_keys[self.voc.person].values()
                if not isinstance(side, str) or side not in person:
                    raise UiError(t("records.ui.unknown_path", kind=code_, path=side))
                slot["party"] = side
            # The slot whose person a page offers as this one's husband's wife on the record's day — a birth's
            # mother, the father's (verso.ru.persons.people `wives_for`): a slot of the same kind.
            husband = item.get("wife_of")
            if husband is not None:
                if husband not in roles or husband == role:
                    raise UiError(t("records.ui.unknown_path", kind=code_, path=husband))
                slot["wife_of"] = husband
            if "row" in item:
                slot["row"] = [known(p) for p in item["row"]]
            if "quick" in item:
                slot["quick"] = self.label(item["quick"])   # the adder's words: «+ <slot>»
            slots.append(slot)
        for role in roles:
            if role not in seen:
                raise UiError(t("records.ui.unplaced", kind=code_, path=role))
        # A field's shorter label stands under a title that says the rest: its person's block, its section. Nowhere else.
        beside = {p for slot in slots for p in slot.get("row", ())}
        titled = beside | {p for item in hint.get("sections", ()) for p in item.get("fields", ())}
        for f in fields:
            if "row_label" in f and f["path"] not in titled:
                raise UiError(t("records.ui.row_label_not_here", kind=code_, path=f["path"]))

        # The lists of entities: a group each, its items' fields placed as a class's are.
        lists = {f.name: item for f in spec.fields if (item := _entity_list(self.voc, f.type)) is not None}
        groups: list[dict[str, Any]] = []
        done: set[str] = set()
        for item in hint.get("groups", ()):
            name = item.get("name")
            if name not in lists:
                raise UiError(t("records.ui.unknown_path", kind=code_, path=name))
            if name in done:
                raise UiError(t("records.ui.repeated", kind=code_, path=name))
            done.add(name)
            item_cls = lists[name]
            where = f"{code_}/{name}"
            item_fields = self.placed(item_cls, where, item, short=True)
            persons = [f.name for f in self.voc.specs[item_cls].fields if f.type == PERSON]
            group: dict[str, Any] = {"name": name, "label": self.label(item.get("label")),
                                     # its items' persons' role in the records JSON (`item_roles`)
                                     "item": {"role": self.voc.item_roles.get(name), "fields": item_fields,
                                              "persons": persons},
                                     "orderable": bool(item.get("orderable", False))}
            if "view" in item or "columns" in item:
                # A group drawn otherwise than item by item: its view and its columns, the two together.
                view, columns = item.get("view"), item.get("columns")
                if view not in VIEWS or not isinstance(columns, list) or not columns:
                    raise UiError(t("records.ui.bad_view", kind=where, view=view, views=", ".join(sorted(VIEWS))))
                group["view"] = view
                group["columns"] = [self.column(where, p, item_fields, persons) for p in columns]
            if "layout" in item:
                item_paths = {f["path"] for f in item_fields}
                for line in item["layout"]:
                    for p in line:
                        if p not in item_paths:
                            raise UiError(t("records.ui.unknown_path", kind=where, path=p))
                group["layout"] = [list(line) for line in item["layout"]]
            pairs = item.get("pairs", [])
            if "pairs" in item:
                group["pairs"] = pairs = self.pairs(where, pairs, item_fields)
            if "menu" in item:
                group["menu"] = self.menu(where, item["menu"], item_fields, persons, pairs)
            # An item's field's shorter label stands beside the field that says the rest: in its line, in its pair.
            lined = {p for line in (*group.get("layout", ()), *pairs) for p in line}
            for f in item_fields:
                if "row_label" in f and f["path"] not in lined:
                    raise UiError(t("records.ui.row_label_not_here", kind=where, path=f["path"]))
            groups.append(group)
        for name in lists:
            if name not in done:
                raise UiError(t("records.ui.unplaced", kind=code_, path=name))

        events: list[dict[str, Any]] = []
        for item in hint.get("events", ()):
            event: dict[str, Any] = {"label": self.label(item.get("label")),
                                     "day": known(item.get("day")), "month": known(item.get("month"))}
            if "year" in item:
                event["year"] = known(item["year"])
            if "of" in item:
                event["of"] = self.label(item["of"])     # the event in the genitive: «… after the birth»
            for extra in ("late_days", "follows"):
                if extra in item:
                    event[extra] = item[extra]
            events.append(event)

        draft_hint = hint.get("draft", {})
        for role in draft_hint.get("slots", ()):
            if role not in roles:
                raise UiError(t("records.ui.unknown_path", kind=code_, path=role))
        draft = {"creatable": bool(draft_hint.get("creatable", False)), "slots": list(draft_hint.get("slots", ()))}

        rules: list[dict[str, Any]] = []
        for rule in hint.get("rules", ()):
            if rule.get("rule") not in RULES:
                raise UiError(t("records.ui.unknown_rule", kind=code_, rule=rule.get("rule")))
            self.check_rule(code_, rule, known, groups, events)
            rules.append(dict(rule))
        out: dict[str, Any] = {"label": self.label(hint.get("label")), "fields": fields, "slots": slots, "groups": groups,
                               "events": events, "draft": draft, "rules": rules}
        shown = {f["path"]: f for f in fields if not f.get("hidden")}
        dated = {e[part] for e in events for part in ("day", "month", "year") if part in e}
        self.apart(code_, hint, out, {p: f for p, f in shown.items() if p not in beside and p not in dated})
        if "verbs" in hint:
            out["verbs"] = self.verbs(code_, cls, hint["verbs"], shown)
        return out

    def apart(self, code_: str, hint: Mapping[str, Any], out: dict[str, Any], free: Mapping[str, Any]) -> None:
        """The kind's `sections` and its `source`: each names fields shown (`free`: beside no person, part of no event),
        and a field stands in one of them."""
        taken: set[str] = set()

        def take(path: object) -> str:
            if not isinstance(path, str) or path not in free:
                raise UiError(t("records.ui.unknown_path", kind=code_, path=path))
            if path in taken:
                raise UiError(t("records.ui.repeated", kind=code_, path=path))
            taken.add(path)
            return path

        if "sections" in hint:
            out["sections"] = [{"label": self.label(item.get("label")), "fields": [take(p) for p in item.get("fields", ())]}
                               for item in hint["sections"]]
        if "source" in hint:
            source: dict[str, Any] = {"fields": [take(p) for p in hint["source"].get("fields", ())]}
            if "link" in hint["source"]:
                source["link"] = take(hint["source"]["link"])
            if "scans" in hint["source"]:
                source["scans"] = scans = take(hint["source"]["scans"])
                if free[scans]["type"] != "texts":
                    raise UiError(t("records.ui.no_type", kind=code_, path=scans))
            out["source"] = source

    def verbs(self, code_: str, cls: type, hint: Mapping[str, Any],
              shown: Mapping[str, Mapping[str, Any]]) -> dict[str, Any]:
        """The calls that make a record of the kind, every one of the vocabulary's and no other."""
        factories = self.voc.verbs.get(cls, {})
        for verb in (*hint, *factories):
            if verb not in factories or verb not in hint:
                raise UiError(t("records.ui.unknown_path", kind=code_, path=verb))
        params = self.voc.params_of_keys.get(cls, {})
        out: dict[str, Any] = {}
        for verb, item in hint.items():
            takes = param_names(factories[verb])
            made: dict[str, Any] = {"label": self.label(item.get("label")),
                                    "without": [p for p in shown if params.get(p, p) not in takes]}
            for path, name in item.get("enums", {}).items():
                if path not in shown or name not in str(shown[path].get("enum", "")).split("|"):
                    raise UiError(t("records.ui.unknown_path", kind=code_, path=path))
                made.setdefault("enums", {})[path] = name
            out[verb] = made
        return out

    def person_path(self, where: str, path: object, persons: Sequence[str]) -> str:
        """`<person field>.<the person's own path>`: a path of a person an item holds, as the persona's fields name it."""
        fields = {f["path"] for f in self.hints.get("person", {}).get("fields", ())}
        field, _, rest = path.partition(".") if isinstance(path, str) else ("", "", "")
        if field not in persons or rest not in fields:
            raise UiError(t("records.ui.unknown_path", kind=where, path=path))
        return str(path)

    def column(self, where: str, path: object, item_fields: Sequence[Mapping[str, Any]],
               persons: Sequence[str]) -> str:
        """A column of a group's table: a field of the item, or of one of its persons (`person.<path>`)."""
        if isinstance(path, str) and path in {f["path"] for f in item_fields}:
            return path
        return self.person_path(where, path, persons)

    def check_rule(self, code_: str, rule: Mapping[str, Any], known: Callable[[object], str],
                   groups: Sequence[Mapping[str, Any]], events: Sequence[Mapping[str, Any]]) -> None:
        """Every path, group and event a rule names is the kind's: the page writes by them (a renumbering
        takes references along), so the build refuses rather than ships a rule pointing at nothing."""
        def unknown(path: object) -> UiError:
            return UiError(t("records.ui.unknown_path", kind=code_, path=path))

        name = rule["rule"]
        unread = [key for key in rule if key not in RULE_KEYS[name]]
        for (kind, key), keys in RULE_TABLES.items():
            if kind != name or key not in rule:
                continue
            table = rule[key]
            if not isinstance(table, Mapping):
                raise UiError(t("records.ui.rule_not_table", kind=code_, rule=name, key=key))
            if keys is None:                         # an open table: any key, whole numbers for values
                if any(not isinstance(v, int) or isinstance(v, bool) for v in table.values()):
                    raise UiError(t("records.ui.rule_bad_value", kind=code_, rule=name, key=key))
                continue
            unread += [f"{key}.{inner}" for inner in table if inner not in keys]
        if unread:
            raise UiError(t("records.ui.unknown_rule_key", kind=code_, rule=name, key=unread[0]))
        if name == "follows":
            known(rule.get("from"))
            known(rule.get("to"))
            for path in rule.get("advance", {}).values():
                known(path)
        elif name == "late":
            for key in ("after", "event"):
                at = rule.get(key)
                if not isinstance(at, int) or isinstance(at, bool) or not 0 <= at < len(events):
                    raise unknown(at)
            # The field the source's own word for it is written in («так в подлиннике»): the page says no warning
            # where the record writes it — `stand_down` for a late event, `stand_down_before` for one before the first.
            for key in ("stand_down", "stand_down_before"):
                if key in rule:
                    known(rule[key])
        else:   # a group's: ref_choices, shown_when, renumber, and the household hints
            group = next((g for g in groups if g["name"] == rule.get("group")), None)
            if group is None:
                raise unknown(rule.get("group"))
            item = {f["path"] for f in group["item"]["fields"]}
            if name in HINT_FIELDS:
                self.check_hint(code_, rule, group, item)
                return
            named = [rule.get("path")] if name in ("ref_choices", "shown_when") else [rule.get("number"),
                                                                                    *rule.get("refs", ())]
            # The item's field a rule reads besides: the one a member's gender is of. (`ref_choices`' `party` is a field
            # of the person a reference names, not of the group's item.)
            if name == "shown_when":
                if "when" not in rule:              # the page asks it of every member: a rule without it is no rule
                    raise UiError(t("records.ui.rule_not_table", kind=code_, rule=name, key="when"))
                named.append(rule["when"].get("gender_of"))
            for path in named:
                if not isinstance(path, str):
                    raise UiError(t("records.ui.rule_bad_value", kind=code_, rule=name,
                                    key="number" if path is named[0] and name == "renumber" else "refs"))
                if path not in item:
                    raise unknown(path)

    def check_hint(self, code_: str, rule: Mapping[str, Any], group: Mapping[str, Any], item: set[str]) -> None:
        """A household hint: the field it fills is the group's — an item field (`ref_hint`), a field of the item's
        person (`patronymic_hint`) — and so is every field it reads (`HINT_FIELDS`); its other keys hold values of
        their kind (`HINT_VALUES`), and `age_gap` has its table. A key missing is a wrong value: the page reads them
        all."""
        name = rule["rule"]

        def bad(key: str) -> UiError:
            return UiError(t("records.ui.rule_bad_value", kind=code_, rule=name, key=key))

        if name == "ref_hint":
            if not isinstance(rule.get("path"), str):
                raise bad("path")
            if rule["path"] not in item:
                raise UiError(t("records.ui.unknown_path", kind=code_, path=rule["path"]))
        if name == "patronymic_hint":
            self.person_path(code_, rule.get("path"), group["item"]["persons"])
        if name == "age_gap" and "gaps" not in rule:
            raise bad("gaps")
        for key in HINT_FIELDS[name]:
            if key not in rule:
                raise bad(key)
            if not isinstance(rule[key], str):          # a list or a table is no path (and unhashable)
                raise bad(key)
            if rule[key] not in item:
                raise UiError(t("records.ui.unknown_path", kind=code_, path=rule[key]))
        for key, kind in HINT_VALUES[name].items():
            value = rule.get(key)
            if kind == "codes":
                fits = isinstance(value, list) and bool(value) and all(isinstance(v, str) and v for v in value)
            elif kind == "code":
                fits = isinstance(value, str) and bool(value)
            elif kind == "flag":
                fits = isinstance(value, bool)
            else:
                fits = isinstance(value, int) and not isinstance(value, bool)
            if not fits:
                raise bad(key)

    def book(self, code_: str, cls: type, hint: Mapping[str, Any]) -> dict[str, Any]:
        spec = self.voc.specs[cls]
        keys = self.voc.json_keys[cls]
        taken: set[str] = set()
        flags: list[dict[str, Any]] = []
        for item in hint.get("flags", ()):
            path = item.get("field")
            f = next((f for f in spec.fields if keys[f.name] == path), None)
            if f is None or f.type != "bool":
                raise UiError(t("records.ui.unknown_path", kind=code_, path=path))
            if path in taken:
                raise UiError(t("records.ui.repeated", kind=code_, path=path))
            taken.add(path)
            flags.append({"field": path, "label": self.label(item.get("label"))})
        presets: list[dict[str, Any]] = []
        for item in hint.get("presets", ()):
            name = item.get("name")
            if not isinstance(name, str) or not name:
                raise UiError(t("records.ui.bad_preset", kind=code_, name=name))
            if any(p["name"] == name for p in presets):
                raise UiError(t("records.ui.repeated", kind=code_, path=name))
            presets.append({"name": name, "label": self.label(item.get("label"))})
        fields = self.placed(cls, code_, hint, taken=taken)
        known = {f.name: f for value in self._value_classes(cls) for f in self.voc.specs[value].fields}
        defaults: list[dict[str, Any]] = []
        seen: set[str] = set()
        for item in hint.get("fills", ()):
            name = item.get("field")
            if name not in known:
                raise UiError(t("records.ui.unknown_path", kind=code_, path=name))
            if name in seen:
                raise UiError(t("records.ui.repeated", kind=code_, path=name))
            seen.add(name)
            gender = item.get("gender")
            if gender is not None and gender not in GENDERS:
                raise UiError(t("records.ui.unknown_gender", kind=code_, path=name, gender=gender))
            default: dict[str, Any] = {"field": name, "label": self.label(item.get("label")), "gender": gender}
            # Typed as a record's field is: a page edits a default with the field's own widget.
            default.update(self.typed(known[name].type) or {})
            if "fallback" in item:
                default["fallback"] = item["fallback"]
            defaults.append(default)
        return {**self.labelled(hint.get("label"), hint.get("forms", ())), "fields": fields, "fills": defaults,
                "flags": flags, "presets": presets, "queue": bool(hint.get("queue", False))}

    def _value_classes(self, cls: type) -> list[type]:
        return [value for (owner, _), value in self.voc.written_only.items()
                if owner is cls and isinstance(value, type) and value in self.voc.value_classes]

    def enum_table(self) -> dict[str, list[dict[str, Any]]]:
        hints: Mapping[str, Any] = self.hints.get("enums", {})
        out: dict[str, list[dict[str, Any]]] = {}
        for name, classes in self.enums.items():
            hint = hints.get(name)
            if hint is None:
                raise UiError(t("records.ui.unplaced_enum", enum=name))
            prefix = hint.get("label")
            forms: Sequence[str] = hint.get("forms", ())
            genders: Mapping[str, str] = hint.get("gender", {})
            # A relation one person has at most one of (a father, a wife): every member of an enum that names some says
            # whether it is one (`single`), and a record's two people of one relation to one person contradict it.
            single: Any = hint.get("single")
            if single is not None and (not isinstance(single, list) or not all(isinstance(c, str) for c in single)):
                raise UiError(t("records.ui.bad_single", enum=name))
            named = list(single or ())
            for i, member_code in enumerate(named):
                if member_code in named[:i]:
                    raise UiError(t("records.ui.repeated", kind=name, path=member_code))
            members: list[dict[str, Any]] = []
            for cls in classes:
                for m in cls:
                    member_code = code(m) if len(classes) == 1 else f"{enum_code(cls)}.{code(m)}"
                    base = f"{prefix}.{member_code}"
                    gender = genders.get(member_code)
                    if gender is not None and gender not in GENDERS:
                        raise UiError(t("records.ui.unknown_gender", kind=name, path=member_code, gender=gender))
                    member: dict[str, Any] = {"code": member_code, **self.labelled(base, forms), "gender": gender}
                    if single is not None:
                        member["single"] = member_code in single
                    members.append(member)
            for member_code in single or ():
                if not any(m["code"] == member_code for m in members):
                    raise UiError(t("records.ui.unknown_member", enum=name, code=member_code))
            out[name] = members
        return out


def build_ui(vocabulary: Vocabulary, hints: Mapping[str, Any]) -> dict[str, Any]:
    """The `ui-v1` schema of `vocabulary` as `hints` place it."""
    build = _Build(vocabulary, hints)
    records = {c for codes in vocabulary.holds.values() for c in codes}
    kinds: dict[str, Any] = {}
    for code_, hint in hints.get("kinds", {}).items():
        cls = vocabulary.by_code.get(code_)
        if cls is None or code_ not in records:
            raise UiError(t("records.ui.unknown_kind", kind=code_))
        kinds[code_] = build.kind(code_, cls, hint)
    person_hint = hints.get("person")
    person = vocabulary.specs[vocabulary.person].code
    fields = build.placed(vocabulary.person, person, person_hint) if person_hint is not None else []
    books: dict[str, Any] = {}
    for code_, hint in hints.get("books", {}).items():
        cls = vocabulary.by_code.get(code_)
        if cls is None or vocabulary.specs[cls].records_attr is None:
            raise UiError(t("records.ui.unknown_kind", kind=code_))
        books[code_] = build.book(code_, cls, hint)
    # The catalog the labels are keys of: a page names a label `<package>:<key>`.
    return {"schema": UI_ID, "records": SCHEMA_ID, "package": hints.get("package"), "kinds": kinds,
            "persona": {"fields": fields}, "enums": build.enum_table(), "books": books}


def dumps(schema: Mapping[str, Any]) -> str:
    return json.dumps(schema, ensure_ascii=False, indent=1) + "\n"


def load_ui() -> dict[str, Any]:
    """The committed ui-v1.json: beside the workspace's DSL's vocabulary — read once per package, so a
    workspace of another plugin reads its own. Shared: read it, never write it."""
    from verso.core.records.fields import vocabulary
    return _committed(vocabulary().schema_package)


@cache
def _committed(package: str) -> dict[str, Any]:
    return json.loads(files(package).joinpath(UI_FILE).read_text(encoding="utf-8"))


def schema() -> dict[str, Any]:
    """The workspace's interface schema, built now from its plugin's vocabulary and hints."""
    from verso.core import plugins
    return build_ui(plugins.dsl().vocabulary, plugins.ui())


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="ui-v1.json: build, check")
    group = ap.add_mutually_exclusive_group(required=True)
    group.add_argument("--write", action="store_true", help="regenerate the committed schema")
    group.add_argument("--check", action="store_true", help="exit 1 if the committed schema is stale")
    args = ap.parse_args(argv)
    from verso.core import plugins
    from verso.core.records.fields import vocabulary
    built = schema()
    if args.write:
        target = Path(str(files(vocabulary().schema_package).joinpath(UI_FILE)))
        target.write_text(dumps(built), encoding="utf-8")
        print(t("records.ui.written", target=target))
        return 0
    try:
        committed = load_ui()
    except FileNotFoundError:
        if not plugins.ui():
            return 0  # a plugin that gives no hints has no schema to commit
        committed = None
    if committed != built:
        print(t("records.ui.stale", file=UI_FILE))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
