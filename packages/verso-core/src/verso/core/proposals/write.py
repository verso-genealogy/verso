"""What is written to a village's proposals and refusals: refusals added, both files carried over a corrected record
id, a proposal's `who` filled in. Every edit touches its own lines alone — the rest of a file, its comments too, is
kept byte for byte — and is held to the tables it was meant to give: a file whose layout it cannot follow is refused
(`ProposalsError`), unwritten. A file is replaced whole, through a temporary one beside it."""
from __future__ import annotations

import os
import re
import tomllib
import unicodedata
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Any

from verso.core.i18n import Message
from verso.core.messages import t
from verso.core.proposals.spec import FILE, KEPT_FILE, KEPT_SCHEMA, PARTS, Kept, Who, folders, load_kept

_RECORD = re.compile(r"[ \t]*record[ \t]*=[ \t]*(?:\"(?:[^\"\\\n]|\\.)*\"|'[^'\n]*')[ \t]*(?:#[^\n]*)?\r?\n?")
_STRING = re.compile(r"\"(?:[^\"\\\n]|\\.)*\"|'[^'\n]*'")
_ESCAPES = {"\\": "\\\\", '"': '\\"', "\n": "\\n", "\r": "\\r", "\t": "\\t"}


class ProposalsError(Exception):
    """A file that cannot be read, or not edited in place; `message` is the catalog's."""

    def __init__(self, message: Message) -> None:
        super().__init__(str(message))
        self.message = message


def _quoted(text: str) -> str:
    """`text` as a TOML basic string."""
    return '"' + "".join(_ESCAPES.get(ch) or (f"\\u{ord(ch):04x}" if ord(ch) < 32 or ord(ch) == 127 else ch)
                         for ch in text) + '"'


def _who(who: Who) -> str:
    fields = [f"number = {who.number}"] if who.number is not None else []
    return "{ " + ", ".join([*fields, *(f"{part} = {_quoted(getattr(who, part))}" for part in PARTS)]) + " }"


def _replace(path: Path, text: str) -> None:
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_bytes(text.encode("utf-8"))
    os.replace(tmp, path)


def _read(path: Path) -> tuple[str, dict[str, Any]]:
    try:
        text = path.read_bytes().decode("utf-8")
        return text, tomllib.loads(text)
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError) as error:
        raise ProposalsError(t("proposals.file_unreadable", path=str(path), error=str(error))) from error


# -- refusals ----------------------------------------------------------------------------------------------

def _key(k: Kept) -> tuple[object, ...]:
    def nfc(text: str) -> str:
        return unicodedata.normalize("NFC", text)
    who = None if k.who is None else (k.who.number, *(nfc(getattr(k.who, part)) for part in PARTS))
    return nfc(k.record), who, k.path, None if k.value is None else nfc(k.value)


def _row(k: Kept) -> str:
    lines = ["[[kept]]", f"record = {_quoted(k.record)}"]
    if k.gone:
        lines.append("gone = true")
    if k.who is not None:
        lines.append(f"who = {_who(k.who)}")
    lines += [f"path = {_quoted(k.path)}", "clear = true" if k.value is None else f"value = {_quoted(k.value)}",
              f"from = {_quoted(k.source)}", f"at = {_quoted(k.at)}"]
    return "\n".join(lines) + "\n"


def add_kept(path: Path, add: Sequence[Kept]) -> int:
    """Append to `kept.toml` the refusals it lacks — a refusal is its record, person, field and value —, how many it
    took. Nothing lacking, the file is not touched; a file with a finding is refused, for its rows cannot be told, and so
    is a refusal the file could not be read back with."""
    held, findings = load_kept(path)
    if findings:
        raise ProposalsError(t("proposals.file_unreadable", path=str(path), error=str(findings[0].message)))
    seen = {_key(k) for k in held if not k.gone}
    new: list[Kept] = []
    for k in add:
        if _key(k) not in seen:
            seen.add(_key(k))
            new.append(k)
    if not new:
        return 0
    if path.exists():
        text = path.read_bytes().decode("utf-8")
        text += "" if text.endswith("\n") else "\n"
    else:
        path.parent.mkdir(parents=True, exist_ok=True)
        text = f"schema = {_quoted(KEPT_SCHEMA)}\n"
    tmp = path.with_name(path.name + ".tmp")
    try:
        tmp.write_bytes((text + "".join("\n" + _row(k) for k in new)).encode("utf-8"))
        after, findings = load_kept(tmp)
        if findings or after != [*held, *new]:
            why = findings[0].message if findings else t("proposals.layout", path=str(path))
            raise ProposalsError(t("proposals.file_unreadable", path=str(path), error=str(why)))
        os.replace(tmp, path)
    except UnicodeEncodeError as error:
        raise ProposalsError(t("proposals.file_unreadable", path=str(path), error=str(error))) from error
    finally:
        tmp.unlink(missing_ok=True)
    return len(new)


# -- edits in place ----------------------------------------------------------------------------------------

def _edited(path: Path, table: str, row: Callable[[dict[str, Any]], tuple[dict[str, Any], str | None, str | None]]
            ) -> tuple[str, int]:
    """The file's text with rows of its array `table` edited at their `record` line, and how many were: `row` is
    handed a row's table and says what it is to be, the new record (None: as it is) and a line to put under it. The
    text is read back: anything but the tables `row` named is a refusal."""
    text, raw = _read(path)
    rows = raw.get(table, [])
    if not isinstance(rows, list) or not all(isinstance(r, dict) for r in rows):  # pyright: ignore[reportUnknownVariableType]
        raise ProposalsError(t("proposals.layout", path=str(path)))
    edits = [row(dict(old)) for old in rows]  # pyright: ignore[reportUnknownArgumentType, reportUnknownVariableType]
    if all(record is None and under is None for _, record, under in edits):
        return text, 0                              # nothing to edit: its layout is nobody's business
    lines = re.split(r"(?<=\n)", text)               # TOML's lines: no other character ends one
    at = [i for i, line in enumerate(lines) if _RECORD.fullmatch(line)]
    if len(at) != len(rows):  # pyright: ignore[reportUnknownArgumentType]
        raise ProposalsError(t("proposals.layout", path=str(path)))
    meant: list[dict[str, Any]] = []
    changed = 0
    for i, (now, record, under) in zip(at, edits, strict=True):
        meant.append(now)
        if record is None and under is None:
            continue
        changed += 1
        line = lines[i]
        if record is not None:
            said = _STRING.search(line)
            assert said is not None                     # `_RECORD` matched the line by it
            line = line[:said.start()] + _quoted(record) + line[said.end():]
        if under is not None:
            end = "\r\n" if line.endswith("\r\n") else "\n"
            indent = line[:len(line) - len(line.lstrip())]
            line = line.rstrip("\r\n") + end + indent + under + end
        lines[i] = line
    after = "".join(lines)
    try:
        held = tomllib.loads(after)
    except tomllib.TOMLDecodeError:
        held = {}
    if held != {**raw, table: meant}:
        raise ProposalsError(t("proposals.layout", path=str(path)))
    return after, changed


def plan_rename(proofsheets: Path, moved: Mapping[str, str | None]) -> dict[Path, tuple[str, int]]:
    """The files of `proofsheets` that name a record of `moved`, as they are to be (`rename_records`), and how many
    rows of each change. Nothing is written."""
    def row(d: dict[str, Any]) -> tuple[dict[str, Any], str | None, str | None]:
        record = d.get("record")
        if d.get("gone") or not isinstance(record, str) or record not in moved:
            return d, None, None
        now = moved[record]
        if now is None:
            return {**d, "gone": True}, None, "gone = true"
        return {**d, "record": now}, (now if now != record else None), None

    files = [(folder / FILE, "proposal") for folder in folders(proofsheets)]
    if (proofsheets / KEPT_FILE).is_file():
        files.append((proofsheets / KEPT_FILE, "kept"))
    planned = {path: _edited(path, table, row) for path, table in files}
    return {path: edit for path, edit in planned.items() if edit[1]}


def rename_records(proofsheets: Path, moved: Mapping[str, str | None]) -> int:
    """Carry every `record` of a village's proposals and refusals over `moved` (the old id → the new one), all at once
    — a swap is no chain; None says the record is no more, and its rows take `gone = true` and are never sent again. A
    row already gone names no living record and stays. How many rows changed; one file refused, none is written.

    `moved` is said once: a swap said again is undone, and a record that took a removed one's id would be gone."""
    planned = plan_rename(proofsheets, moved)
    for path, (text, _) in planned.items():
        _replace(path, text)
    return sum(rows for _, rows in planned.values())


def add_who(path: Path, who: Mapping[str, Who]) -> int:
    """Write `who` into the proposals of `path` (by their `id`) that say none; how many. One that says it is left as
    its author wrote it: taken again after the people moved, it would name another."""
    def row(d: dict[str, Any]) -> tuple[dict[str, Any], str | None, str | None]:
        found = who.get(str(d.get("id")))
        if found is None or "who" in d:
            return d, None, None
        table = {part: getattr(found, part) for part in PARTS}
        if found.number is not None:
            table["number"] = found.number
        return {**d, "who": table}, None, f"who = {_who(found)}"

    text, rows = _edited(path, "proposal", row)
    if rows:
        _replace(path, text)
    return rows


__all__ = ["ProposalsError", "add_kept", "add_who", "plan_rename", "rename_records"]
