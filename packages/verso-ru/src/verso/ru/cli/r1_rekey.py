"""r1-rekey: a village's repeats tagged, its godparents' sexes written, and the ids that move with them.

    verso r1-rekey --village DIR [--write]

Reads the village (`verso.ru.records.repeats.plan`): every repeat of a number but the first of its group is to
state a tag (`tag="февр"`, `tag="b"`), every godparent the record holds as of the other sex than the slot's its
`gender=`, and the village is to name its godparents by sex (`[records] r1_tags = true`). Prints the map of every
id that moves, `old_id<TAB>new_id`, one a line, on stdout — what a corpus rewrites its ratchets by — and what it
plans on stderr.

With `--write` it writes it all: the DSL by its calls (`verso.ru.dsl.source.apply_batch`, the file's formatting
kept elsewhere), the mentions of `persons/*.py` by the map (a string that is an old id, exactly), and the switch in
village.toml. A file whose records the command cannot match call for call (a record built outside its set, a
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

from verso.core.records.ids import entry_token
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


def write_dsl(found: Plan) -> tuple[dict[Path, str], list[tuple[Path, str]]]:
    """The DSL files' new texts, and the files refused with why: each record edited by its ordinal among the
    file's calls, once the file's records and its calls are seen to be the same ones (by number, in order)."""
    texts: dict[Path, str] = {}
    refused: list[tuple[Path, str]] = []
    for file, by_record in _ops(found).items():
        source = file.read_text(encoding="utf-8")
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


def rewrite_ids(text: str, renames: dict[str, str]) -> str:
    """`text` (Python) with every string literal that is an old id written as its new one, its quotes kept."""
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
        if match is None or "\\" in match.group(2) or match.group(2) not in renames:
            continue
        start = offsets[tok.start[0] - 1] + tok.start[1]
        end = offsets[tok.end[0] - 1] + tok.end[1]
        quote = match.group(1)
        out.append(text[last:start])
        out.append(f"{quote}{renames[match.group(2)]}{quote}")
        last = end
    out.append(text[last:])
    return "".join(out)


def switch_on(text: str) -> str:
    """village.toml's text with `[records] r1_tags = true`, the rest kept."""
    if re.search(r"(?m)^\s*r1_tags\s*=\s*true\s*$", text):
        return text
    if re.search(r"(?m)^\s*r1_tags\s*=", text):
        return re.sub(r"(?m)^(\s*r1_tags\s*=\s*)\S+", r"\1true", text, count=1)
    if re.search(r"(?m)^\[records\]\s*$", text):
        return re.sub(r"(?m)^\[records\]\s*$", "[records]\nr1_tags = true", text, count=1)
    return text + ("" if text.endswith("\n") or not text else "\n") + "\n[records]\nr1_tags = true\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="verso r1-rekey", description=str(t("cli.r1_rekey.description")))
    ap.add_argument("--village", required=True, type=Path, help=str(t("cli.r1_rekey.help_village")))
    ap.add_argument("--write", action="store_true", help=str(t("cli.r1_rekey.help_write")))
    args = ap.parse_args(argv)
    village: Path = args.village
    found = plan(village)
    for old, new in found.renames.items():
        print(f"{old}\t{new}")
    print(t("cli.r1_rekey.planned", tags=len(found.tags), genders=len(found.genders), ids=len(found.renames)),
          file=sys.stderr)
    texts, refused = write_dsl(found)
    refused[:0] = [(file, str(t("cli.r1_rekey.why_load", error=f"{type(exc).__name__}: {exc}")))
                   for file, exc in found.skipped]
    for file, why in refused:
        print(t("cli.r1_rekey.refused", path=file, why=why), file=sys.stderr)
    if refused:
        return 2
    if not args.write:
        return 0
    persons = sorted((village / "persons").glob("*.py")) if (village / "persons").is_dir() else []
    folds = {p: rewrite_ids(p.read_text(encoding="utf-8"), found.renames) for p in persons}
    for file, text in texts.items():
        file.write_text(text, encoding="utf-8")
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
