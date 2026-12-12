"""The owner's answers: the block the page copies, and `answers.toml`.

`parse_block` reads the block out of whatever a chat made of it (a fence around it, curled quotes, CRLF, NBSP,
prose before and after); `check_block` holds it against the spec; `merge` makes it the sheet's answers (the page
is the whole state, so a block replaces the answers of its hash); `dump_answers` / `load_answers` write and read
`answers.toml` (schema `proofsheet-answers-v1`). Nothing here applies an answer to anything.
"""
from __future__ import annotations

import json
import re
import tomllib
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field, replace
from datetime import date, datetime
from pathlib import Path

from verso.core.i18n import Message
from verso.core.messages import t
from verso.core.proofsheet.spec import Spec

SCHEMA = "proofsheet-answers-v1"
# The two delimiters of an `own=` value: the page writes `"`; a chat may curl them.
_DELIMS = "“”«»„\""
_DASHES = frozenset({"—", "–", "-"})
_HEADER = re.compile(r"proofsheet-v1[ \t\u00a0]+([a-z0-9][a-z0-9-]{0,63})[ \t\u00a0]+([0-9]+)[ \t\u00a0]+([0-9a-f]+)")
_COPIED = re.compile(r"copied[ \t\u00a0]+(\S+)")
_ISO = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(?:\.[0-9]+)?(?:Z|[+-][0-9]{2}:[0-9]{2})")
_LINE = re.compile(r"(q[0-9]{1,3}(?:\.[a-z0-9][a-z0-9_-]{0,15})?):\s*(.*)", re.DOTALL)
_KEY = re.compile(r"[a-z0-9][a-z0-9_-]{0,15}")
_BARE = re.compile(r"[A-Za-z0-9_-]+")


class BlockError(Exception):
    """A block or an answers file that cannot be read; `message` is the catalog message."""

    def __init__(self, message: Message) -> None:
        super().__init__(str(message))
        self.message = message


@dataclass(frozen=True)
class Answer:
    key: str | None
    own: str | None


@dataclass(frozen=True)
class Block:
    id: str
    rev: int
    hash: str
    copied: str
    answers: Mapping[str, Answer]
    listed: tuple[str, ...] = ()  # every target the block names, `—` ones too


@dataclass(frozen=True)
class Answers:
    sheet: str
    rev: int
    hash: str
    copied: str
    answers: Mapping[str, Answer]
    previous: Mapping[str, Mapping[str, Answer]] = field(default_factory=dict[str, Mapping[str, Answer]])
    closed: Mapping[str, str] | None = None


# -- the block ---------------------------------------------------------------------------------------------

def _value(target: str, value: str) -> Answer | None:
    """The answer of one line's value; None when unanswered or withdrawn."""
    v = value.strip()
    if v in _DASHES or v == "clear":
        return None
    key: str | None = None
    rest = v
    if not v.startswith("own="):
        head, *tail = re.split(r"\s+", v, maxsplit=1)
        rest = tail[0] if tail else ""
        if not _KEY.fullmatch(head):
            raise BlockError(t("proofsheet.answers.bad_line", line=f"{target}: {value}"))
        key = head
        rest = rest.strip()
        if not rest:
            return Answer(key, None)
    if not rest.startswith("own=") or len(rest) < 6 or rest[4] not in _DELIMS or rest[-1] not in _DELIMS:
        raise BlockError(t("proofsheet.answers.bad_line", line=f"{target}: {value}"))
    # Only the two delimiters are the page's `"`; the closing one is the last on the line. The words inside
    # (guillemets included) are never touched: the page wrote every inner quote as ".
    try:
        own = json.loads('"' + rest[5:-1] + '"')
    except ValueError as e:
        raise BlockError(t("proofsheet.answers.bad_own", target=target, error=str(e))) from e
    try:
        own.encode("utf-8")  # a lone surrogate cannot be written
    except UnicodeEncodeError as e:
        raise BlockError(t("proofsheet.answers.bad_own", target=target, error=str(e))) from e
    return Answer(key, own)


def parse_block(text: str) -> Block:
    """The answers block in `text`: from its header line up to the first line that is not of its grammar."""
    # Not splitlines(): it splits on U+2028 and its kin, which an owner's word may carry.
    lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    heads = [i for i, ln in enumerate(lines) if _HEADER.fullmatch(ln.strip())]
    if not heads:
        raise BlockError(t("proofsheet.answers.no_header"))
    if len(heads) > 1:
        raise BlockError(t("proofsheet.answers.two_blocks"))
    start = heads[0]
    m = _HEADER.fullmatch(lines[start].strip())
    assert m is not None
    cm = _COPIED.fullmatch(lines[start + 1].strip()) if start + 1 < len(lines) else None
    if cm is None:
        raise BlockError(t("proofsheet.answers.no_copied"))
    try:
        if not _ISO.fullmatch(cm.group(1)):
            raise ValueError(cm.group(1))
        datetime.fromisoformat(cm.group(1))
    except ValueError as e:
        raise BlockError(t("proofsheet.answers.bad_copied", value=cm.group(1))) from e
    answers: dict[str, Answer] = {}
    seen: set[str] = set()
    seen_order: list[str] = []
    for ln in lines[start + 2:]:
        if not ln.strip():
            continue  # a chat may space the lines out; the block ends at the first other line not of its grammar
        lm = _LINE.fullmatch(ln.strip())
        if lm is None:
            break
        target = lm.group(1)
        if target in seen:
            raise BlockError(t("proofsheet.answers.dup_target", target=target))
        seen.add(target)
        seen_order.append(target)
        answer = _value(target, lm.group(2))
        if answer is not None:
            answers[target] = answer
    return Block(m.group(1), int(m.group(2)), m.group(3), cm.group(1), answers, tuple(seen_order))


def check_block(block: Block, spec: Spec) -> list[Message]:
    """What keeps the block from being taken: another sheet, rev or hash; an unknown target or option key."""
    out: list[Message] = []
    if block.id != spec.id:
        out.append(t("proofsheet.answers.other_id", found=block.id, wanted=spec.id))
    if block.rev != spec.rev:
        out.append(t("proofsheet.answers.other_rev", found=block.rev, wanted=spec.rev))
    if block.hash != spec.hash:
        out.append(t("proofsheet.answers.other_hash", found=block.hash, wanted=spec.hash))
    if out:
        return out  # the page is of another spec: its targets mean nothing here
    targets = set(spec.targets())
    plain = {q.id for q in spec.questions if not q.parts}
    parted = {q.id: q for q in spec.questions if q.parts}
    # the page writes every target (`—` for an unanswered one): a missing line is never read as withdrawn
    missing = [x for x in spec.targets() if x not in block.listed]
    if missing:
        out.append(t("proofsheet.answers.missing_targets", targets=", ".join(missing)))
    for target in block.listed:   # a `—` line names a target too, and the spec must have it
        if target not in targets and target not in block.answers:
            out.append(t("proofsheet.answers.unknown_target", target=target))
    for target, answer in block.answers.items():
        if target not in targets:
            if "." in target and target.partition(".")[0] in plain:
                out.append(t("proofsheet.answers.part_without_parts", target=target))
            elif target in parted:
                parts = ", ".join(f"{target}.{p.key}" for p in parted[target].parts)
                out.append(t("proofsheet.answers.answered_by_parts", target=target, parts=parts))
            else:
                out.append(t("proofsheet.answers.unknown_target", target=target))
            continue
        keys = [o.key for o in spec.options_for(target)]
        if answer.key is not None and answer.key not in keys:
            out.append(t("proofsheet.answers.unknown_key", target=target, key=answer.key, keys=", ".join(keys)))
    return out


# -- answers.toml -------------------------------------------------------------------------------------------

def _show(a: Answer | None) -> str:
    if a is None:
        return "—"
    parts = [a.key] if a.key else []
    if a.own is not None:
        parts.append("own=" + json.dumps(a.own, ensure_ascii=False))
    return " ".join(parts)


def merge(existing: Answers | None, block: Block) -> tuple[Answers, list[str]]:
    """The sheet's answers after `block`, and what changed.

    The block is the page's whole state: it replaces the answers of its hash. Answers of another hash move to
    `previous["r<rev>-<hash>"]` untouched, and the block starts the table afresh.
    """
    previous: dict[str, Mapping[str, Answer]] = dict(existing.previous) if existing else {}
    old: Mapping[str, Answer] = {}
    closed = None
    changes: list[str] = []
    if existing is not None:
        if existing.hash == block.hash and existing.rev == block.rev:
            old = existing.answers
            closed = existing.closed
        elif existing.answers:
            name = base = f"r{existing.rev}-{existing.hash}"
            n = 1
            while name in previous:  # never overwrite an earlier move: keep both
                n += 1
                name = f"{base}~{n}"
            previous[name] = dict(existing.answers)
            changes.append(str(t("proofsheet.answers.change_moved", name=name, n=len(existing.answers))))
    for target in [*block.answers, *(k for k in old if k not in block.answers)]:
        before, after = old.get(target), block.answers.get(target)
        if before == after:
            continue
        if before is None:
            changes.append(str(t("proofsheet.answers.change_added", target=target, new=_show(after))))
        elif after is None:
            changes.append(str(t("proofsheet.answers.change_withdrawn", target=target, old=_show(before))))
        else:
            changes.append(str(t("proofsheet.answers.change_changed", target=target, old=_show(before),
                                 new=_show(after))))
    if closed is not None and bool(changes):
        closed = None  # answered again after the close: what was applied is no longer the answers
    return Answers(block.id, block.rev, block.hash, block.copied, dict(block.answers), previous, closed), changes


def close(answers: Answers, note: str, today: date) -> Answers:
    """The answers marked as applied (`answers --close NOTE`); the answers themselves stay."""
    return replace(answers, closed={"date": today.isoformat(), "note": note})


def _str(s: str) -> str:
    """A TOML basic string."""
    out = ['"']
    for ch in s:
        o = ord(ch)
        if ch == '"':
            out.append('\\"')
        elif ch == "\\":
            out.append("\\\\")
        elif ch == "\n":
            out.append("\\n")
        elif ch == "\t":
            out.append("\\t")
        elif ch == "\r":
            out.append("\\r")
        elif o < 0x20 or o == 0x7F:
            out.append(f"\\u{o:04x}")
        else:
            out.append(ch)
    out.append('"')
    return "".join(out)


def _table(answers: Mapping[str, Answer], order: Sequence[str] | None) -> list[str]:
    keys = list(answers)
    if order is not None:
        rank = {k: i for i, k in enumerate(order)}
        keys.sort(key=lambda k: rank.get(k, len(rank)))
    lines: list[str] = []
    for k in keys:
        a = answers[k]
        fields = ([f"key = {_str(a.key)}"] if a.key is not None else []) + (
            [f"own = {_str(a.own)}"] if a.own is not None else [])
        name = k if _BARE.fullmatch(k) else _str(k)
        lines.append(f"{name} = {{ {', '.join(fields)} }}")
    return lines


def dump_answers(answers: Answers, order: Sequence[str] | None = None) -> str:
    """R7's TOML. Keys keep the answers' order, or follow `order` (the spec's `targets()`) when given."""
    lines = [
        f'schema = "{SCHEMA}"',
        f"sheet = {_str(answers.sheet)}",
        f"rev = {answers.rev}",
        f"hash = {_str(answers.hash)}",
        f"copied = {_str(answers.copied)}",
        "",
        "[answers]",
        *_table(answers.answers, order),
    ]
    for name, old in answers.previous.items():
        lines += ["", f"[previous.{_str(name)}.answers]", *_table(old, order)]
    if answers.closed:
        lines += ["", "[closed]"] + [
            f"{k if _BARE.fullmatch(k) else _str(k)} = {_str(v)}" for k, v in answers.closed.items()]
    return "\n".join(lines) + "\n"


def _answers_of(path: Path, raw: object) -> dict[str, Answer]:
    if not isinstance(raw, dict):
        raise BlockError(t("proofsheet.answers.bad_file", path=str(path), error="answers"))
    out: dict[str, Answer] = {}
    for k, v in raw.items():  # pyright: ignore[reportUnknownVariableType]
        if not isinstance(v, dict):
            raise BlockError(t("proofsheet.answers.bad_file", path=str(path), error=str(k)))  # pyright: ignore[reportUnknownArgumentType]
        key, own = v.get("key"), v.get("own")  # pyright: ignore[reportUnknownVariableType, reportUnknownMemberType]
        if not (key is None or isinstance(key, str)) or not (own is None or isinstance(own, str)):
            raise BlockError(t("proofsheet.answers.bad_file", path=str(path), error=str(k)))  # pyright: ignore[reportUnknownArgumentType]
        out[str(k)] = Answer(key, own)  # pyright: ignore[reportUnknownArgumentType]
    return out


def load_answers(path: Path) -> Answers | None:
    """The answers file, or None when there is none yet."""
    if not path.is_file():
        return None
    try:
        raw = tomllib.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        raise BlockError(t("proofsheet.answers.bad_file", path=str(path), error=str(e))) from e
    try:
        if raw.get("schema") != SCHEMA:
            raise BlockError(t("proofsheet.answers.bad_file", path=str(path), error=f"schema = {raw.get('schema')!r}"))
        rev = raw["rev"]
        if not isinstance(rev, int):
            raise KeyError("rev")
        previous = {
            str(name): _answers_of(path, body.get("answers", {}))
            for name, body in raw.get("previous", {}).items()
        }
        closed = raw.get("closed")
        return Answers(
            str(raw["sheet"]), rev, str(raw["hash"]), str(raw["copied"]),
            _answers_of(path, raw.get("answers", {})), previous,
            {str(k): str(v) for k, v in closed.items()} if isinstance(closed, dict) else None,  # pyright: ignore[reportUnknownVariableType, reportUnknownArgumentType, reportUnknownMemberType]
        )
    except (KeyError, AttributeError) as e:
        raise BlockError(t("proofsheet.answers.bad_file", path=str(path), error=str(e))) from e
