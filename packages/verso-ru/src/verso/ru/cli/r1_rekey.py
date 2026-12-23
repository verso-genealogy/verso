"""r1-rekey: a village's repeats tagged, its godparents' sexes written, and the ids that move with them.

    verso r1-rekey --village DIR [--write]

Reads the village (`verso.ru.records.repeats.plan`): every repeat of a number but the first of its group is to
state a tag (`tag="февр"`, `tag="b"`), every godparent the record holds as of the other sex than the slot's its
`gender=`, and the village is to name its godparents by sex (`[records] r1_tags = true`). Prints the map of every
id that moves, `old_id<TAB>new_id`, one a line, on stdout — what a corpus rewrites its ratchets by — and what it
plans on stderr.

With `--write` it writes it all: the DSL by its calls (`verso.ru.dsl.source.apply_batch`, the file's formatting
kept elsewhere), the mentions of `persons/*.py` and the ids of `geni.py` by the map (a string that is an old id, or
grew from one: `moved_id`), the lines of the review ratchet's list on their records' new fingerprints (`unreviewed_on_geni.tsv`: an edited record that is on Geni
stays on it), and the switch in village.toml. A file whose records the command cannot match call for call (a record built outside its set, a
divorce's or a card's repeat, which `find_records` does not read) is refused, and so is a file that does not load, whose repeats are unread; then nothing is written. Run
again, it plans nothing.

Exit codes: 0 — done (or nothing to do), 2 — a file refused.
"""
from __future__ import annotations

import argparse
import io
import re
import sys
import tokenize
from collections import defaultdict
from pathlib import Path
from typing import Any

import libcst as cst

from verso.core import ratchet
from verso.core.folds.load import fold_files
from verso.core.records import FormatError
from verso.core.records.ids import entry_token
from verso.core.targets.geni.held import LIST_FILE
from verso.core.targets.geni.layer import GENI_FILE
from verso.ru.dsl import source as dsl_source
from verso.ru.dsl.records.births import Birth
from verso.ru.dsl.records.census import CensusHousehold
from verso.ru.dsl.records.deaths import Death
from verso.ru.dsl.records.marriages import Marriage
from verso.ru.dsl.records.name_lists import ListedPerson
from verso.ru.messages import t
from verso.ru.records.repeats import Plan, plan

__all__ = ["main", "plan", "rewrite_ids", "switch_on", "write_dsl"]

#: The records `find_records` reads, one a call: the ones a file's edit is addressed to by its ordinal.
_CALLED = (Birth, Death, Marriage, CensusHousehold, ListedPerson)


def _ops(found: Plan) -> dict[Path, dict[int, list[dict[str, Any]]]]:
    """record → its ops, by file and the record's object id (resolved to an ordinal by `write_dsl`)."""
    out: dict[Path, dict[int, list[dict[str, Any]]]] = defaultdict(lambda: defaultdict(list))
    for tag in found.tags:
        out[tag.file][id(tag.record)].append(
            {"path": ["tag"], "op": "set", "value": {"kind": "str", "value": tag.tag}, "keyword": True})
    for sex in found.genders:
        out[sex.file][id(sex.record)].append(
            {"path": [f"god_parent{sex.slot}", "gender"], "op": "set",
             "value": {"kind": "const", "value": f"Gender.{sex.sex}"}, "keyword": True})
    return out


def _number(value: object) -> str:
    return "" if value is None else str(value)


#: The record sets' calls, by the class each one builds.
_SET_FUNCS = {"birth_records": "BirthRecords", "marriage_records": "MarriageRecords", "death_records": "DeathRecords",
              "divorce_records": "DivorceRecords", "census_records": "CensusRecords",
              "name_list_records": "NameListRecords", "external_source_records": "ExternalSourceRecords"}


class _SetTagger(cst.CSTTransformer):
    """Writes `tag=` into the record sets' calls at the given places among them (in source order)."""

    def __init__(self, tags: dict[int, str]) -> None:
        self.tags = tags
        self.funcs: list[str] = []

    def leave_Call(self, original_node: cst.Call, updated_node: cst.Call) -> cst.Call:
        func = original_node.func
        if not isinstance(func, cst.Name) or func.value not in _SET_FUNCS:
            return updated_node
        at = len(self.funcs)
        self.funcs.append(func.value)
        if at not in self.tags:
            return updated_node
        return dsl_source.set_param(updated_node, "tag", cst.SimpleString(f'"{self.tags[at]}"'), keyword=True)


def tag_sets(source: str, sets: list[Any], tags: dict[int, str]) -> str | None:
    """`source` with `tag=` on the record sets the plan tags, `sets` being the file's sets in the order the module
    binds them; None where the file's set calls are not those sets, one for one and in order."""
    module = cst.parse_module(source)
    tagger = _SetTagger({i: tag for i, tag in tags.items()})
    new = module.visit(tagger)
    if tagger.funcs != [next((f for f, c in _SET_FUNCS.items() if c == type(s).__name__), "?") for s in sets]:
        return None
    return new.code


def write_dsl(found: Plan) -> tuple[dict[Path, str], list[tuple[Path, str]]]:
    """The DSL files' new texts, and the files refused with why: each record edited by its ordinal among the
    file's calls, once the file's records and its calls are seen to be the same ones (by number, in order), and each
    record set by its place among the file's sets."""
    texts: dict[Path, str] = {}
    refused: list[tuple[Path, str]] = []
    set_tags: dict[Path, dict[int, str]] = defaultdict(dict)
    for st in found.set_tags:
        sets = [s for f, s in found.sets if f == st.file]
        set_tags[st.file][next(i for i, s in enumerate(sets) if s is st.record_set)] = st.tag
    by_file = _ops(found)
    for file in dict.fromkeys([*by_file, *set_tags]):
        by_record = by_file.get(file, {})
        source = file.read_text(encoding="utf-8")
        if file in set_tags:
            tagged = tag_sets(source, [s for f, s in found.sets if f == file], set_tags[file])
            if tagged is None:
                refused.append((file, str(t("cli.r1_rekey.why_sets"))))
                continue
            if not by_record:
                texts[file] = tagged
                continue
            source = tagged
        calls = dsl_source.find_records(source)
        records = [r for f, _, r in found.walked if f == file and isinstance(r, _CALLED)]
        if len(calls) != len(records) or any(_number(c.record_num) != entry_token(r).number
                                             for c, r in zip(calls, records, strict=False)):
            refused.append((file, str(t("cli.r1_rekey.why_order"))))
            continue
        ordinal = {id(r): i for i, r in enumerate(records)}
        missing = [key for key in by_record if key not in ordinal]
        if missing:
            refused.append((file, str(t("cli.r1_rekey.why_kind"))))
            continue
        try:
            texts[file] = dsl_source.apply_batch(source, {ordinal[key]: ops for key, ops in by_record.items()})
        except dsl_source.EditError as exc:
            refused.append((file, str(exc)))
    return texts, refused


def moved_id(key: str, renames: dict[str, str]) -> str | None:
    """What the map makes of `key`: an old id its new one, and what grew from an old id — a union's key
    (`<record>#<kind>`, `<record>#<role>` of one kept by a persona), a household's implied head (`<record>/head`) — the
    same of the new; None for a key the map does not move."""
    if key in renames:
        return renames[key]
    record, mark, kind = key.partition("#")
    if mark:
        persona = renames.get(f"{record}/{kind}")
        if persona is not None:
            return "#".join(persona.rsplit("/", 1))
    else:
        record, mark, kind = key.rpartition("/")
    return f"{renames[record]}{mark}{kind}" if record in renames else None


def rewrite_ids(text: str, renames: dict[str, str]) -> str:
    """`text` (Python) with every string literal the map moves (`moved_id`) written anew, its quotes kept."""
    if not renames:
        return text
    out: list[str] = []
    lines = text.splitlines(keepends=True)
    offsets = [0]
    for line in lines:
        offsets.append(offsets[-1] + len(line))
    last = 0
    for tok in tokenize.generate_tokens(io.StringIO(text).readline):
        if tok.type != tokenize.STRING:
            continue
        match = re.fullmatch(r"([\"'])(.*)\1", tok.string, re.S)
        now = moved_id(match.group(2), renames) if match is not None and "\\" not in match.group(2) else None
        if match is None or now is None:
            continue
        start = offsets[tok.start[0] - 1] + tok.start[1]
        end = offsets[tok.end[0] - 1] + tok.end[1]
        quote = match.group(1)
        out.append(text[last:start])
        out.append(f"{quote}{now}{quote}")
        last = end
    out.append(text[last:])
    return "".join(out)


def rebind_ratchet(village: Path, texts: dict[Path, str], held: dict[Path, list[bool]],
                   list_file: str = LIST_FILE) -> str | None:
    """The village's list of the unreviewed records on Geni (`unreviewed_on_geni.tsv`) with each line of an edited
    file on its record's new fingerprint — a tag and a godparent's sex change the call, and a listed record whose
    print no longer matched would leave Geni. A file's calls are the same before and after, one for one, so a
    line goes to the record `admit` gives it: the first unused UNREVIEWED record of its old print (`held`, the
    file's records in the ratchet's order) — a reviewed record of the same print takes no line. None where the
    village lists none of the files. `list_file`: Familio's list is rebound alike (`ratchet.HELD_LISTS`)."""
    path = village / list_file
    entries = ratchet.read_list(path)
    rels = {file.relative_to(village).as_posix(): file for file in texts}
    if not any(e.file in rels for e in entries):
        return None
    new: dict[str, tuple[list[str], list[str], set[int]]] = {}
    for rel, file in rels.items():
        before = [p.fingerprint for p in ratchet.record_prints(file.read_text(encoding="utf-8"))]
        after = [p.fingerprint for p in ratchet.record_prints(texts[file])]
        unreviewed = held.get(file)
        if unreviewed is None or not len(before) == len(after) == len(unreviewed):
            raise ValueError(str(t("cli.r1_rekey.why_order")))
        new[rel] = (before, after, {i for i, u in enumerate(unreviewed) if not u})
    out: list[ratchet.Entry] = []
    for entry in entries:
        if entry.file not in new:
            out.append(entry)
            continue
        before, after, used = new[entry.file]
        at = next((i for i, fp in enumerate(before) if fp == entry.fingerprint and i not in used), None)
        if at is None:
            out.append(entry)
            continue
        used.add(at)
        out.append(ratchet.Entry(entry.file, after[at], entry.label))
    return ratchet.format_list(out, ratchet.read_header(path))


def switch_on(text: str) -> str:
    """village.toml's text with `[records] r1_tags = true`, the rest kept."""
    if re.search(r"(?m)^[ \t]*r1_tags[ \t]*=[ \t]*true[ \t]*$", text):
        return text
    if re.search(r"(?m)^[ \t]*r1_tags[ \t]*=", text):
        return re.sub(r"(?m)^([ \t]*r1_tags[ \t]*=[ \t]*)\S+", r"\1true", text, count=1)
    if re.search(r"(?m)^[ \t]*\[records\][ \t]*(#.*)?$", text):
        return re.sub(r"(?m)^([ \t]*\[records\][ \t]*(#.*)?)$", "\\1\nr1_tags = true", text, count=1)
    return text + ("" if text.endswith("\n") or not text else "\n") + "\n[records]\nr1_tags = true\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="verso r1-rekey", description=str(t("cli.r1_rekey.description")))
    ap.add_argument("--village", required=True, type=Path, help=str(t("cli.r1_rekey.help_village")))
    ap.add_argument("--write", action="store_true", help=str(t("cli.r1_rekey.help_write")))
    args = ap.parse_args(argv)
    village: Path = args.village
    try:
        found = plan(village)
    except FormatError as exc:              # a tag named twice, a tag the ids refuse: the village is read no further
        print(t("cli.r1_rekey.refused", path=village, why=str(exc)), file=sys.stderr)
        return 2
    for old, new in found.renames.items():
        print(f"{old}\t{new}")
    print(t("cli.r1_rekey.planned", tags=len(found.tags), sets=len(found.set_tags), genders=len(found.genders),
            ids=len(found.renames)), file=sys.stderr)
    texts, refused = write_dsl(found)
    refused[:0] = [(file, str(t("cli.r1_rekey.why_load", error=f"{type(exc).__name__}: {exc}")))
                   for file, exc in found.skipped]
    for file, why in refused:
        print(t("cli.r1_rekey.refused", path=file, why=why), file=sys.stderr)
    if refused:
        return 2
    if not args.write:
        return 0
    held = [*fold_files(village), *(p for p in [village / GENI_FILE] if p.is_file())]
    folds = {p: rewrite_ids(p.read_text(encoding="utf-8"), found.renames) for p in held}
    lists: dict[str, str] = {}
    for held_list in ratchet.HELD_LISTS.values():
        try:
            listed = rebind_ratchet(village, texts, found.held, held_list.file)
        except ValueError as exc:
            print(t("cli.r1_rekey.refused", path=village / held_list.file, why=str(exc)), file=sys.stderr)
            return 2
        if listed is not None:
            lists[held_list.file] = listed
    for file, text in texts.items():
        file.write_text(text, encoding="utf-8")
    for name, listed in lists.items():
        (village / name).write_text(listed, encoding="utf-8")
    moved = 0
    for path, text in folds.items():
        if text != path.read_text(encoding="utf-8"):
            path.write_text(text, encoding="utf-8")
            moved += 1
    config = village / "village.toml"
    before = config.read_text(encoding="utf-8") if config.exists() else ""
    after = switch_on(before)
    if after != before:
        config.write_text(after, encoding="utf-8")
    print(t("cli.r1_rekey.written", files=len(texts), folds=moved), file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
