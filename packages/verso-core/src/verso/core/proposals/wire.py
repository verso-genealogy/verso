"""Proposals and refusals as JSON: what a village's bundle carries to a server, and what a server stores of each.
A row read back is held to the format of the files (`spec.read`, `spec.read_kept`): ValueError on anything else."""
from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from typing import Any

from verso.core.proposals.spec import PARTS, SCHEMA, Finding, Kept, Proposal, Who, read, read_kept


def who_json(who: Who | None) -> dict[str, object] | None:
    if who is None:
        return None
    out: dict[str, object] = {part: getattr(who, part) for part in PARTS}
    return out if who.number is None else {"number": who.number, **out}


def _table(d: Mapping[str, Any]) -> dict[str, Any]:
    """A JSON row as the file's table: no `null`, an emptied field as `clear = true`."""
    out = {key: value for key, value in d.items() if value is not None}
    return {**out, "clear": True} if "value" in d and d["value"] is None else out


def _only[T](rows: Sequence[T], findings: Sequence[Finding]) -> T:
    if findings:
        raise ValueError(f"{findings[0].where}: {findings[0].message}")
    return rows[0]


def proposal_json(p: Proposal) -> dict[str, object]:
    return {"id": p.name, "record": p.record, "who": who_json(p.who), "why": p.why,
            "sets": [{"path": s.path, "was": s.was, "value": s.value, "or": list(s.others)} for s in p.sets],
            "comment": None if p.comment is None else {"path": p.comment[0], "was": p.comment[1]}}


def proposal_of(d: Mapping[str, Any]) -> Proposal:
    """A proposal out of `proposal_json`'s: its `id` is `<sheet>/<id>`, the sheet up to the first «/»."""
    try:
        sheet, _, id_ = d["id"].partition("/")
        row = {**_table(d), "id": id_, "set": [_table(s) for s in d["sets"]]}
        del row["sets"]
    except (KeyError, TypeError, AttributeError) as error:
        raise ValueError(f"not a proposal: {error!r}") from error
    if not sheet or not sheet.isprintable():
        raise ValueError("a proposal of no sheet")
    return _only(*read([row], sheet))


def kept_json(k: Kept) -> dict[str, object]:
    return {"record": k.record, "who": who_json(k.who), "path": k.path, "value": k.value, "from": k.source,
            "at": k.at}


def kept_of(d: Mapping[str, Any]) -> Kept:
    try:
        row = _table(d)
    except AttributeError as error:
        raise ValueError(f"not a refusal: {error!r}") from error
    return _only(*read_kept([row]))


def dump(village: str, proposals: Iterable[Proposal], kept: Iterable[Kept]) -> dict[str, object]:
    """A village's document. A row whose record is gone (`gone`) is not sent."""
    return {"schema": SCHEMA, "village": village, "proposals": [proposal_json(p) for p in proposals if not p.gone],
            "kept": [kept_json(k) for k in kept if not k.gone]}


def load(doc: Mapping[str, Any]) -> tuple[str, Sequence[Proposal], Sequence[Kept]]:
    """The village, its proposals and its refusals."""
    try:
        if doc["schema"] != SCHEMA:
            raise ValueError(f"schema {doc['schema']!r}, not {SCHEMA!r}")
        if not isinstance(doc["village"], str) or not doc["village"]:
            raise ValueError("a document of no village")
        return doc["village"], [proposal_of(p) for p in doc["proposals"]], [kept_of(k) for k in doc["kept"]]
    except (KeyError, TypeError, AttributeError) as error:
        raise ValueError(f"not a proposals document: {error!r}") from error


__all__ = ["dump", "kept_json", "kept_of", "load", "proposal_json", "proposal_of", "who_json"]
