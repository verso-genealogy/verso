"""The `proofsheet-v1` spec: parse, structural check (C1, C8, C9), hash.

`parse_spec` never raises on a bad spec: it returns the findings. A spec with a C1 finding is not returned
(it could not be built); with only C8/C9 findings (the question's own rules) it is, beside them.
The core names no crop kind: `kinds` (kind → its own keys) comes from the caller.
"""
from __future__ import annotations

import datetime
import hashlib
import json
import re
import tomllib
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from verso.core.i18n import Message
from verso.core.messages import t

SCHEMA = "proofsheet-v1"
COMMON_CROP_KEYS = frozenset({"kind", "caption", "scale", "zoom", "role", "collapsed", "group", "colour"})
QUESTION_KINDS = ("reading", "fold", "value", "free")
SCALES = ("overview", "reading")
ROLES = ("current", "proposed")
_ID = re.compile(r"[a-z0-9][a-z0-9-]{0,63}")
_QID = re.compile(r"q[0-9]{1,3}")
_KEY = re.compile(r"[a-z0-9][a-z0-9_-]{0,15}")


class SpecError(Exception):
    """A spec file that cannot be read at all: missing, not UTF-8, not TOML."""


@dataclass(frozen=True)
class Crop:
    kind: str
    caption: str
    scale: str = "overview"
    zoom: float | None = None
    role: str | None = None
    collapsed: bool = False
    group: str | None = None
    colour: bool = False
    params: Mapping[str, object] = field(default_factory=dict[str, object])


@dataclass(frozen=True)
class Fact:
    label: str
    text: str | None = None
    quote: tuple[str, ...] = ()
    roles: tuple[str, ...] = ()
    role: str | None = None


@dataclass(frozen=True)
class More:
    summary: str
    text: str | None
    crops: tuple[Crop, ...]


@dataclass(frozen=True)
class Option:
    key: str
    text: str
    recommended: bool = False


@dataclass(frozen=True)
class Part:
    key: str
    text: str
    options: tuple[Option, ...]


@dataclass(frozen=True)
class Question:
    id: str
    kind: str
    title: str
    ask: str
    text: str | None
    pro: str | None
    con: str | None
    none_found: bool
    own: bool
    facts: tuple[Fact, ...]
    options: tuple[Option, ...]
    parts: tuple[Part, ...]
    crops: tuple[Crop, ...]
    more: tuple[More, ...]


@dataclass(frozen=True)
class Note:
    title: str
    text: str
    crops: tuple[Crop, ...]


@dataclass(frozen=True)
class Finding:
    """A check's finding: `code` C1…C9, `where` like `q2`, `q2.crop[1]`, `date`, `n1.crop[1]`."""
    code: str
    where: str
    message: Message


@dataclass(frozen=True)
class Spec:
    id: str
    rev: int
    title: str
    date: str
    intro: str | None
    outro: str | None
    album: str | None
    case: str | None
    notes: tuple[Note, ...]
    questions: tuple[Question, ...]
    hash: str
    raw: Mapping[str, object]

    def targets(self) -> tuple[str, ...]:
        """What the owner answers, in page order: `q1`, `q2.a`, `q2.b` …"""
        out: list[str] = []
        for q in self.questions:
            if q.parts:
                out.extend(f"{q.id}.{p.key}" for p in q.parts)
            else:
                out.append(q.id)
        return tuple(out)

    def options_for(self, target: str) -> tuple[Option, ...]:
        """The options of a target; KeyError for a target the spec does not have."""
        qid, _, part_key = target.partition(".")
        for q in self.questions:
            if q.id != qid:
                continue
            if not part_key and not q.parts:
                return q.options
            for p in q.parts:
                if part_key and p.key == part_key:
                    return p.options
        raise KeyError(target)


def spec_hash(raw: Mapping[str, object]) -> str:
    """R4: the first 12 hex digits of SHA-256 of the spec's canonical JSON."""
    text = json.dumps(raw, sort_keys=True, ensure_ascii=False, separators=(",", ":"), default=str)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:12]


def load_spec(path: Path, kinds: Mapping[str, frozenset[str]]) -> tuple[Spec | None, list[Finding]]:
    try:
        raw = tomllib.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError) as e:
        raise SpecError(str(t("proofsheet.check.unreadable", path=str(path), error=str(e)))) from e
    return parse_spec(raw, kinds)


# ---------------------------------------------------------------------------------------------------- checking

class _Reader:
    """Reads the tables of a spec, collecting findings instead of raising."""

    def __init__(self, kinds: Mapping[str, frozenset[str]]) -> None:
        self.kinds = kinds
        self.findings: list[Finding] = []

    def bad(self, where: str, message: Message, code: str = "C1") -> None:
        self.findings.append(Finding(code, where, message))

    def at(self, where: str, name: str) -> str:
        return f"{where}.{name}" if where else name

    def table(self, value: object, where: str, allowed: frozenset[str] | None) -> dict[str, Any] | None:
        if not isinstance(value, dict):
            self.bad(where, t("proofsheet.check.not_table"))
            return None
        for k in value:  # pyright: ignore[reportUnknownVariableType]
            if allowed is not None and k not in allowed:
                self.bad(where, t("proofsheet.check.unknown_key", key=str(k)))  # pyright: ignore[reportUnknownArgumentType]
        return value  # pyright: ignore[reportUnknownVariableType]

    def tables(self, d: Mapping[str, Any], name: str, where: str, allowed: frozenset[str] | None) -> list[tuple[str, dict[str, Any]]]:
        """The array of tables `name` of `d`, as (where, table)."""
        value = d.get(name)
        if value is None:
            return []
        if not isinstance(value, list):
            self.bad(self.at(where, name), t("proofsheet.check.not_array"))
            return []
        out: list[tuple[str, dict[str, Any]]] = []
        for i, item in enumerate(value, 1):  # pyright: ignore[reportUnknownVariableType, reportUnknownArgumentType]
            w = f"{self.at(where, name)}[{i}]"
            tbl = self.table(item, w, allowed)
            if tbl is not None:
                out.append((w, tbl))
        return out

    def string(self, d: Mapping[str, Any], key: str, where: str, *, required: bool = False) -> str | None:
        value = d.get(key)
        if value is None:
            if required:
                self.bad(self.at(where, key), t("proofsheet.check.missing", key=key))
            return None
        if not isinstance(value, str) or (required and not value.strip()):
            self.bad(self.at(where, key), t("proofsheet.check.not_string", key=key))
            return None
        return value

    def boolean(self, d: Mapping[str, Any], key: str, where: str, default: bool) -> bool:
        value = d.get(key, default)
        if not isinstance(value, bool):
            self.bad(self.at(where, key), t("proofsheet.check.not_bool", key=key))
            return default
        return value

    def strings(self, d: Mapping[str, Any], key: str, where: str) -> tuple[str, ...]:
        value = d.get(key)
        if value is None:
            return ()
        if not isinstance(value, list) or not all(isinstance(x, str) and x for x in value):  # pyright: ignore[reportUnknownVariableType]
            self.bad(self.at(where, key), t("proofsheet.check.not_string_list", key=key))
            return ()
        return tuple(value)  # pyright: ignore[reportUnknownArgumentType]

    # ------------------------------------------------------------------------------------------ pieces

    def crop(self, tbl: Mapping[str, Any], where: str) -> Crop | None:
        n = len(self.findings)
        kind = tbl.get("kind")
        own_keys: frozenset[str] = frozenset()
        if not isinstance(kind, str) or kind not in self.kinds:
            self.bad(where, t("proofsheet.check.crop_kind", kind=str(kind), kinds=", ".join(sorted(self.kinds))))
        else:
            own_keys = self.kinds[kind]
            for k in tbl:
                if k not in COMMON_CROP_KEYS and k not in own_keys:
                    self.bad(where, t("proofsheet.check.crop_key", key=str(k), kind=kind))
        caption = self.string(tbl, "caption", where, required=True)
        scale = tbl.get("scale", "overview")
        if scale not in SCALES:
            self.bad(self.at(where, "scale"), t("proofsheet.check.bad_choice", key="scale", choices=", ".join(SCALES)))
            scale = "overview"
        zoom = tbl.get("zoom")
        if zoom is not None and (isinstance(zoom, bool) or not isinstance(zoom, (int, float)) or not 1 <= zoom <= 9):
            self.bad(self.at(where, "zoom"), t("proofsheet.check.bad_zoom"))
            zoom = None
        role = tbl.get("role")
        if role is not None and role not in ROLES:
            self.bad(self.at(where, "role"), t("proofsheet.check.bad_choice", key="role", choices=", ".join(ROLES)))
            role = None
        collapsed = self.boolean(tbl, "collapsed", where, False)
        colour = self.boolean(tbl, "colour", where, False)
        group = self.string(tbl, "group", where)
        if len(self.findings) > n or not isinstance(kind, str) or caption is None:
            return None
        return Crop(kind, caption, str(scale), None if zoom is None else float(zoom), role, collapsed, group, colour,
                    {k: v for k, v in tbl.items() if k not in COMMON_CROP_KEYS})

    def crops(self, d: Mapping[str, Any], where: str, name: str = "crop") -> tuple[Crop, ...]:
        out = [self.crop(tbl, w) for w, tbl in self.tables(d, name, where, None)]
        return tuple(c for c in out if c is not None)

    def options(self, d: Mapping[str, Any], where: str) -> tuple[Option, ...]:
        out: list[Option] = []
        seen: set[str] = set()
        for w, tbl in self.tables(d, "option", where, _OPTION_KEYS):
            key = self.key(tbl, w)
            text = self.string(tbl, "text", w, required=True)
            rec = self.boolean(tbl, "recommended", w, False)
            if key is not None and key in seen:
                self.bad(w, t("proofsheet.check.dup_key", key=key))
            elif key is not None:
                seen.add(key)
            if key is not None and text is not None:
                out.append(Option(key, text, rec))
        return tuple(out)

    def key(self, tbl: Mapping[str, Any], where: str) -> str | None:
        key = tbl.get("key")
        if not isinstance(key, str) or not _KEY.fullmatch(key):
            self.bad(self.at(where, "key"), t("proofsheet.check.bad_key", key=str(key)))
            return None
        if key == "clear":  # the block's word for a withdrawn answer
            self.bad(self.at(where, "key"), t("proofsheet.check.reserved_key", key=key))
            return None
        return key

    def fact(self, tbl: Mapping[str, Any], where: str) -> Fact | None:
        n = len(self.findings)
        label = self.string(tbl, "label", where, required=True)
        text = self.string(tbl, "text", where)
        quote = self.strings(tbl, "quote", where)
        roles = self.strings(tbl, "roles", where)
        if (text is not None and "quote" in tbl) or (text is None and "quote" not in tbl):
            self.bad(where, t("proofsheet.check.fact_text_or_quote"))
        if roles and not quote:
            self.bad(where, t("proofsheet.check.fact_roles"))
        role = tbl.get("role")
        if role is not None and role not in ROLES:
            self.bad(self.at(where, "role"), t("proofsheet.check.bad_choice", key="role", choices=", ".join(ROLES)))
            role = None
        if len(self.findings) > n or label is None:
            return None
        return Fact(label, text, quote, roles, role)

    def more(self, tbl: Mapping[str, Any], where: str) -> More | None:
        n = len(self.findings)
        summary = self.string(tbl, "summary", where, required=True)
        text = self.string(tbl, "text", where)
        crops = self.crops(tbl, where)
        if len(self.findings) > n or summary is None:
            return None
        return More(summary, text, crops)

    def question(self, tbl: Mapping[str, Any], pos: int, seen: set[str]) -> Question | None:
        n = len(self.findings)
        qid = tbl.get("id")
        where = f"q{pos}"
        if not isinstance(qid, str) or not _QID.fullmatch(qid):
            self.bad(where, t("proofsheet.check.bad_qid", id=str(qid)))
        elif qid in seen:
            self.bad(where, t("proofsheet.check.dup_question", id=qid))
        else:
            seen.add(qid)
            where = qid
        kind = tbl.get("kind")
        if kind not in QUESTION_KINDS:
            self.bad(where, t("proofsheet.check.bad_choice", key="kind", choices=", ".join(QUESTION_KINDS)))
        title = self.string(tbl, "title", where, required=True)
        ask = self.string(tbl, "ask", where, required=True)
        text = self.string(tbl, "text", where)
        pro = self.string(tbl, "pro", where)
        con = self.string(tbl, "con", where)
        none_found = self.boolean(tbl, "none_found", where, False)
        own = self.boolean(tbl, "own", where, True)
        facts = [self.fact(f, w) for w, f in self.tables(tbl, "fact", where, _FACT_KEYS)]
        crops = self.crops(tbl, where)
        more = [self.more(m, w) for w, m in self.tables(tbl, "more", where, _MORE_KEYS)]
        options = self.options(tbl, where)
        parts: list[Part] = []
        seen_parts: set[str] = set()
        optionless: list[str] = []   # where of the parts that carry no options
        for w, p in self.tables(tbl, "part", where, _PART_KEYS):
            key = self.key(p, w)
            ptext = self.string(p, "text", w, required=True)
            popts = self.options(p, w)
            if not popts:
                optionless.append(w)
            if key is not None and key in seen_parts:
                self.bad(w, t("proofsheet.check.dup_key", key=key))
            elif key is not None:
                seen_parts.add(key)
            if key is not None and ptext is not None:
                parts.append(Part(key, ptext, popts))
        if options and "part" in tbl:
            self.bad(where, t("proofsheet.check.options_and_parts"))
        if kind == "free":
            if not own:
                self.bad(where, t("proofsheet.check.free_own"))
            if options or any(p.options for p in parts):
                self.bad(where, t("proofsheet.check.free_options"))
        elif kind in ("reading", "value") and not own:
            if "part" in tbl:   # every part needs a control of its own: its target is answered nowhere else
                for w in optionless:
                    self.bad(w, t("proofsheet.check.no_control"))
            elif not options:
                self.bad(where, t("proofsheet.check.no_control"))
        if none_found and con is not None:
            self.bad(where, t("proofsheet.check.none_found_and_con"))
        if len(self.findings) > n or not isinstance(kind, str) or title is None or ask is None:
            return None
        if kind == "fold":
            options, parts = self._fold_defaults(options, parts)
        return Question(where, kind, title, ask, text, pro, con, none_found, own,
                        tuple(f for f in facts if f), options, tuple(parts), crops,
                        tuple(m for m in more if m))

    def _fold_defaults(self, options: tuple[Option, ...], parts: list[Part]) -> tuple[tuple[Option, ...], list[Part]]:
        yes_no = (Option("yes", str(t("proofsheet.option.yes"))), Option("no", str(t("proofsheet.option.no"))))
        if parts:
            return options, [p if p.options else Part(p.key, p.text, yes_no) for p in parts]
        return options or yes_no, parts


_OPTION_KEYS = frozenset({"key", "text", "recommended"})
_FACT_KEYS = frozenset({"label", "text", "quote", "roles", "role"})
_MORE_KEYS = frozenset({"summary", "text", "crop"})
_PART_KEYS = frozenset({"key", "text", "option"})
_QUESTION_KEYS = frozenset({"id", "kind", "title", "text", "ask", "pro", "con", "none_found", "own", "fact",
                            "option", "part", "crop", "more"})
_NOTE_KEYS = frozenset({"title", "text", "crop"})
_TOP_KEYS = frozenset({"schema", "id", "rev", "title", "date", "intro", "outro", "source", "note", "question"})


def parse_spec(raw: Mapping[str, object], kinds: Mapping[str, frozenset[str]]) -> tuple[Spec | None, list[Finding]]:
    """The spec of a TOML table as `tomllib` read it, and the findings (C1 structure, C8 reading facts, C9 con).

    The spec is None when a C1 finding stands; C8 and C9 are the question's own rules, and the spec is returned
    beside them.
    """
    r = _Reader(kinds)
    top = r.table(raw, "", _TOP_KEYS)
    if top is None:
        return None, r.findings
    if top.get("schema") != SCHEMA:
        r.bad("schema", t("proofsheet.check.schema", found=str(top.get("schema")), wanted=SCHEMA))
    sid = top.get("id")
    if not isinstance(sid, str) or not _ID.fullmatch(sid):
        r.bad("id", t("proofsheet.check.bad_id", id=str(sid)))
    rev = top.get("rev")
    if isinstance(rev, bool) or not isinstance(rev, int) or rev < 1:
        r.bad("rev", t("proofsheet.check.bad_rev", rev=str(rev)))
    title = r.string(top, "title", "", required=True)
    date = top.get("date")
    if isinstance(date, str):
        try:
            datetime.date.fromisoformat(date)
        except ValueError:
            r.bad("date", t("proofsheet.check.bad_date", date=date))
    elif date is None:
        r.bad("date", t("proofsheet.check.missing", key="date"))
    else:
        r.bad("date", t("proofsheet.check.date_not_string", date=str(date)))
    intro = r.string(top, "intro", "")
    outro = r.string(top, "outro", "")
    album = case = None
    if "source" in top:
        src = r.table(top["source"], "source", frozenset({"album", "case"}))
        if src is not None:
            album = r.string(src, "album", "source")
            case = r.string(src, "case", "source")
    notes: list[Note] = []
    for i, (w, tbl) in enumerate(r.tables(top, "note", "", _NOTE_KEYS), 1):
        n = len(r.findings)
        w = f"n{i}"
        ntitle = r.string(tbl, "title", w, required=True)
        ntext = r.string(tbl, "text", w, required=True)
        ncrops = r.crops(tbl, w)
        if len(r.findings) == n and ntitle is not None and ntext is not None:
            notes.append(Note(ntitle, ntext, ncrops))
    questions: list[Question] = []
    seen: set[str] = set()
    for i, (_, tbl) in enumerate(r.tables(top, "question", "", _QUESTION_KEYS), 1):
        q = r.question(tbl, i, seen)
        if q is not None:
            questions.append(q)
    if "question" not in top or (isinstance(top["question"], list) and not top["question"]):
        r.bad("question", t("proofsheet.check.no_questions"))
    if any(f.code == "C1" for f in r.findings):
        return None, r.findings
    for q in questions:
        _own_rules(q, r)
    if not isinstance(sid, str) or not isinstance(rev, int) or title is None or not isinstance(date, str):
        return None, r.findings
    spec = Spec(sid, rev, title, date, intro, outro, album, case, tuple(notes), tuple(questions),
                spec_hash(raw), raw)
    return spec, r.findings


def _own_rules(q: Question, r: _Reader) -> None:
    """C8 (a `reading` shows what stands and what is proposed) and C9 (a question the owner can decide on
    weighs for and against, or says nothing was found against)."""
    if q.kind == "reading":
        roles = {f.role for f in q.facts}
        if "current" not in roles:
            r.bad(q.id, t("proofsheet.check.reading_current"), code="C8")
        if "proposed" not in roles:
            r.bad(q.id, t("proofsheet.check.reading_proposed"), code="C8")
    if q.kind != "free" and (not q.pro or not (q.con or q.none_found)):
        r.bad(q.id, t("proofsheet.check.pro_con"), code="C9")
