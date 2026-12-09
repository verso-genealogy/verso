"""persons-v1 — a village's folds as JSON, beside its records JSON: `<root>/<village>/persons.json`.

    {"schema": "persons-v1", "village": …,
     "inputs": {"code": …, "index": <sha256 of index.json>, "files": {"persons/a.py": <sha256>, …}},
     "persons": [{"id", "file", "line", "mentions": [{"id", "slug"} | {"record", "role", "pin"}],
                  "written"?: {mode: value}, "note"?}],
     "different": [{"file", "line", "items": [{"id", "slug"} | {"person"}], "note"?}],
     "notes"?: [{"file", "note"}]}

`written` holds what a `person(…)` call says beyond its mentions, as the plugin's vocabulary writes it — each value
a `{"kind": <class>, <field>: …}` object (an enum `{"enum": <class>, "value": …}`) —, and `note` the `#` comments
written above the call and inside it; comments bound to no call stay as the file's `notes`. The document has its
own `inputs` — the fold files, the records export's `index.json` and the library's code —, so `index.json` does not
change when a fold does, and a `persons.json` that is not the folds' any more is refused (`StaleRecords`).

    python -m verso.core.folds.codec --write          # regenerate persons-v1.json
    python -m verso.core.folds.codec --check          # exit 1 if the committed file is stale
    python -m verso.core.folds.codec --validate DIR   # every persons.json under DIR
"""
from __future__ import annotations

import argparse
import ast
import dataclasses
import hashlib
import io
import json
import sys
import tokenize
from collections.abc import Mapping, Sequence
from enum import Enum
from importlib.resources import files as package_files
from pathlib import Path
from typing import Any

from verso.core import plugins
from verso.core.folds.load import fold_files, shown_path
from verso.core.folds.model import Different, Folds, Implied, Mention, Person, Site
from verso.core.messages import t
from verso.core.records import PERSONS_FILE

SCHEMA = "persons-v1"
SCHEMA_FILE = "persons-v1.json"
PERSONS = PERSONS_FILE


# --- the `#` notes of a fold file

def fold_notes(text: str, starts: Sequence[int]) -> tuple[dict[int, str], list[str]]:
    """The comments of a fold file bound to its calls. A comment belongs to the top-level statement it lies in, else
    to the next one; a call (by the line it starts on, `starts`) takes its statement's comments, and the rest — those
    above an import or a helper, those after the last statement — are the file's. Each note is its lines' text,
    `#` and one space stripped."""
    try:
        statements = [(node.lineno, node.end_lineno or node.lineno) for node in ast.parse(text).body]
    except SyntaxError:
        return {}, []
    comments: list[tuple[int, str]] = []
    for token in tokenize.generate_tokens(io.StringIO(text).readline):
        if token.type == tokenize.COMMENT:
            body = token.string[1:]
            comments.append((token.start[0], body[1:] if body.startswith(" ") else body))
    calls = set(starts)
    bound: dict[int, list[str]] = {}
    left: list[str] = []
    for line, body in comments:
        owner = next((first for first, last in statements if first <= line <= last or first > line), None)
        if owner is not None and owner in calls:
            bound.setdefault(owner, []).append(body)
        else:
            left.append(body)
    return {k: "\n".join(v) for k, v in bound.items()}, left


# --- values of the plugin's vocabulary

def encode_value(value: object) -> object:
    """A value of a `person(…)` call's options as JSON."""
    if value is None or (isinstance(value, str | int | float | bool) and not isinstance(value, Enum)):
        return value
    if isinstance(value, Enum):
        return {"enum": type(value).__name__, "value": value.value}
    if isinstance(value, list | tuple):
        return [encode_value(v) for v in value]  # pyright: ignore[reportUnknownVariableType]
    if dataclasses.is_dataclass(value) and not isinstance(value, type):
        out: dict[str, object] = {"kind": type(value).__name__}
        for f in dataclasses.fields(value):
            item = getattr(value, f.name)
            if item is None or item is False or item == ():
                continue
            out[f.name] = encode_value(item)
        return out
    raise TypeError(str(t("folds.codec.value", value=repr(value))))


def decode_value(value: object, vocabulary: Mapping[str, type]) -> object:
    """A value back from JSON: the plugin's classes by name, built as written (`encode_value`'s inverse) — the
    fields set as stored, a field left out at its default (None where it has none)."""
    if isinstance(value, list):
        return tuple(decode_value(v, vocabulary) for v in value)  # pyright: ignore[reportUnknownVariableType]
    if not isinstance(value, dict):
        return value
    node: dict[str, Any] = value  # pyright: ignore[reportUnknownVariableType]
    if "enum" in node:
        return vocabulary[node["enum"]](node["value"])
    cls = vocabulary[node["kind"]]
    obj = object.__new__(cls)
    for f in dataclasses.fields(cls):
        if f.name in node:
            item = decode_value(node[f.name], vocabulary)
        elif f.default is not dataclasses.MISSING:
            item = f.default
        elif f.default_factory is not dataclasses.MISSING:
            item = f.default_factory()
        else:
            item = None
        object.__setattr__(obj, f.name, item)
    return obj


def _vocabulary() -> dict[str, type]:
    rules = plugins.folds()
    return {cls.__name__: cls for cls in (rules.vocabulary if rules is not None else ())}


# --- the document

def _mention(m: Mention | Implied) -> dict[str, str]:
    return {"id": m.id, "slug": m.slug} if isinstance(m, Mention) else {"record": m.record, "role": m.role, "pin": m.pin}


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def encode(folds: Folds, village_dir: Path, inputs_: Mapping[str, object]) -> dict[str, object]:
    """A village's folds as a persons-v1 document, the `#` notes of its fold files bound to their calls."""
    root = Path(village_dir)
    notes: dict[str, tuple[dict[int, str], list[str]]] = {}
    starts: dict[str, list[int]] = {}
    for item in (*folds.persons, *folds.different):
        if item.site is not None:
            starts.setdefault(item.site.path, []).append(item.site.line)
    for path in fold_files(root):
        shown = shown_path(path, root)
        notes[shown] = fold_notes(path.read_text(encoding="utf-8"), starts.get(shown, []))

    def note_of(site: Site | None) -> dict[str, str]:
        if site is None or site.path not in notes or site.line not in notes[site.path][0]:
            return {}
        return {"note": notes[site.path][0][site.line]}

    def where(site: Site | None) -> dict[str, object]:
        return {} if site is None else {"file": site.path, "line": site.line}

    persons: list[dict[str, object]] = []
    for p in folds.persons:
        node: dict[str, object] = {"id": p.id, **where(p.site), "mentions": [_mention(m) for m in p.mentions]}
        written = {k: encode_value(v) for k, v in p.options.items() if v is not None and v != ()}
        if written:
            node["written"] = written
        persons.append({**node, **note_of(p.site)})
    different = [{**where(d.site), "items": [_mention(i) if isinstance(i, Mention) else {"person": i} for i in d.items],
                  **note_of(d.site)} for d in folds.different]
    doc: dict[str, object] = {"schema": SCHEMA, "village": folds.village,
                              "inputs": dict(inputs_),
                              "persons": persons, "different": different}
    left = [{"file": file, "note": "\n".join(found[1])} for file, found in notes.items() if found[1]]
    if left:
        doc["notes"] = left
    return doc


def _site(node: Mapping[str, Any]) -> Site | None:
    return Site(node["file"], node["line"]) if "file" in node else None


def _mention_of(node: Mapping[str, Any], site: Site | None) -> Mention | Implied:
    if "record" in node:
        return Implied(node["record"], node["role"], node["pin"], site)
    return Mention(node["id"], node["slug"], site)


def decode(doc: Mapping[str, Any]) -> Folds:
    """A persons-v1 document back into the folds; the options as the plugin's classes, as written."""
    if doc.get("schema") != SCHEMA:
        raise ValueError(str(t("folds.codec.schema", found=doc.get("schema"), wanted=SCHEMA)))
    vocabulary = _vocabulary()
    persons = []
    for node in doc["persons"]:
        site = _site(node)
        options = {k: decode_value(v, vocabulary) for k, v in node.get("written", {}).items()}
        persons.append(Person(node["id"], tuple(_mention_of(m, site) for m in node["mentions"]), options, site))
    different = []
    for node in doc["different"]:
        site = _site(node)
        items: list[Mention | str] = []
        for item in node["items"]:
            items.append(item["person"] if "person" in item else Mention(item["id"], item["slug"], site))
        different.append(Different(tuple(items), site))
    return Folds(doc["village"], tuple(persons), tuple(different))


def dumps(doc: Mapping[str, object]) -> str:
    return json.dumps(doc, ensure_ascii=False, indent=1) + "\n"


# --- the schema

def build_schema() -> dict[str, Any]:
    """The JSON Schema of a persons-v1 document."""
    id_ = {"type": "string", "pattern": r"^r1:[^/]+(?:/[^/]+)+$"}
    site = {"file": {"type": "string"}, "line": {"type": "integer"}}
    mention = {"oneOf": [
        {"type": "object", "required": ["id", "slug"], "additionalProperties": False,
         "properties": {"id": id_, "slug": {"type": "string", "minLength": 1}}},
        {"type": "object", "required": ["record", "role", "pin"], "additionalProperties": False,
         "properties": {"record": id_, "role": {"type": "string"}, "pin": {"type": "string", "minLength": 1}}}]}
    note = {"type": "string"}
    return {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "$id": SCHEMA, "title": "persons-v1: a village's person folds", "type": "object",
        "required": ["schema", "village", "inputs", "persons", "different"], "additionalProperties": False,
        "properties": {
            "schema": {"const": SCHEMA}, "village": {"type": "string"},
            "inputs": {"type": "object", "required": ["code", "index", "files"], "additionalProperties": False,
                       "properties": {"code": {"type": "string"}, "index": {"type": "string"},
                                      "files": {"type": "object", "additionalProperties": {"type": "string"}}}},
            "persons": {"type": "array", "items": {
                "type": "object", "required": ["id", "mentions"], "additionalProperties": False,
                "properties": {"id": {"type": "string", "minLength": 1}, **site,
                               "mentions": {"type": "array", "minItems": 1, "items": mention},
                               "written": {"type": "object"}, "note": note}}},
            "different": {"type": "array", "items": {
                "type": "object", "required": ["items"], "additionalProperties": False,
                "properties": {**site, "note": note, "items": {"type": "array", "minItems": 2, "items": {"oneOf": [
                    mention["oneOf"][0],
                    {"type": "object", "required": ["person"], "additionalProperties": False,
                     "properties": {"person": {"type": "string"}}}]}}}}},
            "notes": {"type": "array", "items": {"type": "object", "required": ["file", "note"],
                                                 "additionalProperties": False,
                                                 "properties": {"file": {"type": "string"}, "note": note}}},
        },
    }


def schema_path() -> Path:
    return Path(str(package_files("verso.core.folds").joinpath(SCHEMA_FILE)))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m verso.core.folds.codec", description=str(t("folds.codec.help")))
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--write", action="store_true")
    group.add_argument("--check", action="store_true")
    group.add_argument("--validate", metavar="DIR")
    args = parser.parse_args(argv)
    text = dumps(build_schema())
    if args.write:
        schema_path().write_text(text, encoding="utf-8")
        print(t("folds.codec.written", target=schema_path()))
        return 0
    if args.check:
        if not schema_path().is_file() or schema_path().read_text(encoding="utf-8") != text:
            print(t("folds.codec.stale", file=schema_path()))
            return 1
        return 0
    try:
        from jsonschema import Draft202012Validator
    except ImportError:
        print(t("folds.codec.needs_jsonschema"))
        return 2
    validator = Draft202012Validator(build_schema())
    bad = 0
    for path in sorted(Path(args.validate).rglob(PERSONS)):
        for error in validator.iter_errors(json.loads(path.read_text(encoding="utf-8"))):
            bad += 1
            print(f"{path}: {error.message}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
