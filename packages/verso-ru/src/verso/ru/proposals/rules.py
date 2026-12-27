"""What a proposal must be to be offered, by the proposal and its record alone: no file, no export.

`form` holds one to its record's kind; `against` holds it to the record as it stands and to the refusals. Whoever takes
proposals in — the data's `check`, a server — asks these same two.
"""
from __future__ import annotations

import unicodedata
from collections.abc import Callable, Iterable, Mapping, Sequence

from verso.core.i18n import Message
from verso.core.proposals.spec import PARTS, Kept, Proposal, Set, Who, place
from verso.core.proposals.state import KEPT, standing
from verso.core.records.ids import parse
from verso.ru.messages import t
from verso.ru.naming import modernize_orthography
from verso.ru.naming.validation import validate_first_name, validate_old_patronymic
from verso.ru.proposals.fields import KINDS, bad_value, field_of, refusal, unlisted
from verso.ru.proposals.held import NodeHeld


def refused_nowhere(k: Kept) -> Message | None:
    """Why no proposal could have been refused at `k`: its record's id, or its path."""
    kind = _kind(k.record)
    return t("proposals.check.record_kind", record=k.record) if kind is None else refusal(kind, k.path)


def _kind(record: str) -> str | None:
    """The kind a record's id names; None for no id of a record a proposal may be about."""
    try:
        id_ = parse(record)
    except ValueError:
        return None
    return id_.kind if id_.token is not None and id_.persona is None and id_.kind in KINDS else None


def form(p: Proposal) -> Iterable[Message]:
    """What is wrong with a proposal whatever its record holds: the id's kind, a path, a value, whom it is about."""
    kind = _kind(p.record)
    if kind is None:
        yield t("proposals.check.record_kind", record=p.record)
        return
    for s in p.sets:
        why = refusal(kind, s.path)
        if why is not None:
            yield why
            continue
        about = field_of(kind, s.path)
        if about is not None:
            yield from (bad for value in (s.value, *s.others) if value is not None
                        and (bad := bad_value(about, value)) is not None)
        if s.others and (about is None or about.get("type") != "text"):
            yield t("proposals.check.others_of_text", path=s.path)
    if p.comment is not None and (place(p.comment[0]).field.rpartition("/")[2] != "comment"
                                  or refusal(kind, p.comment[0]) is not None):
        yield t("proposals.check.no_comment", path=p.comment[0])
    if place(p.sets[0].path).slot is not None and p.who is None:
        yield t("proposals.check.no_who", path=p.sets[0].path)


def _differ(held: NodeHeld, path: str, one: str, other: str) -> bool:
    def said(text: str) -> str:
        return held.plain(path, unicodedata.normalize("NFC", text).strip())
    return said(one) != said(other)


def against(p: Proposal, held: NodeHeld | None, kept: Sequence[Kept]) -> Iterable[Message]:
    """What keeps a proposal of good `form` from being sent: its record is not there, it misquotes the record, offers
    nothing new, or what the owner refused already. `held` — its record, None where there is none; `kept` — the
    refusals of any records."""
    kind = _kind(p.record)
    if held is None or kind is None:
        yield t("proposals.check.no_record", record=p.record)
        return
    if p.who is not None:
        now = held.who(p.sets[0].path)
        if now is None or _spelled(now) != _spelled(p.who):
            yield t("proposals.check.who", path=p.sets[0].path, said=who_text(p.who), found=who_text(now))
    for s in p.sets:
        found = held.value(s.path) or ""
        if _differ(held, s.path, found, s.was):
            yield t("proposals.check.was", path=s.path, said=s.was, found=found)
        if not _differ(held, s.path, s.value or "", s.was):
            yield t("proposals.check.same", path=s.path, value=s.value or "")
        about = field_of(kind, s.path)
        if about is not None:
            yield from (bad for value in (s.value, *s.others)
                        if value is not None and (bad := unlisted(about, value)) is not None)
        # Each field alone: a proposal with one field refused and another not still waits.
        alone = Proposal(p.sheet, p.id, p.record, p.who, p.why, (s,))
        if standing(alone, held, [k for k in kept if k.record == p.record]).state == KEPT:
            yield t("proposals.check.refused", path=s.path, value=s.value or "")
    if p.comment is not None:
        path, was = p.comment
        found = held.value(path) or ""
        if _differ(held, path, found, was):
            yield t("proposals.check.was", path=path, said=was, found=found)


def _spelled(who: Who) -> tuple[object, ...]:
    return who.number, *(unicodedata.normalize("NFC", getattr(who, part)).strip() for part in PARTS)


def who_text(who: Who | None) -> str:
    """«3 Иванъ Ефимовъ», «—» for nobody."""
    if who is None:
        return "—"
    parts = [str(getattr(who, part)) for part in ("number", "given", "patronymic", "surname")
             if getattr(who, part) not in (None, "")]
    return " ".join(parts) or "—"


_NAMES: Mapping[str, Callable[[str], bool]] = {
    "given.original": validate_first_name,
    "patronymic.original": lambda text: validate_old_patronymic(text, accept_full=True)}


def unknown_names(p: Proposal) -> Iterable[Message]:
    """The offered names the names base does not know: worth a look, no refusal."""
    for s in p.sets:
        yield from _unknown(s)


def _unknown(s: Set) -> Iterable[Message]:
    known = _NAMES.get(place(s.path).field.rpartition("/")[2])
    for value in (s.value, *s.others):
        if known is not None and value is not None and not known(modernize_orthography(value)):
            yield t("proposals.check.unknown_name", value=value)


__all__ = ["against", "form", "refused_nowhere", "unknown_names", "who_text"]
