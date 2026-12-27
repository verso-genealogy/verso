"""Proposals and refusals as JSON: what a village's bundle carries to a server, and what a server stores of each.
`load` reads its own `dump` alone (a tool writes it, never a person) and raises ValueError on anything else."""
from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from typing import Any

from verso.core.proposals.spec import PARTS, SCHEMA, Kept, Proposal, Set, Who


def who_json(who: Who | None) -> dict[str, object] | None:
    if who is None:
        return None
    out: dict[str, object] = {part: getattr(who, part) for part in PARTS}
    return out if who.number is None else {"number": who.number, **out}


def who_of(d: Mapping[str, Any] | None) -> Who | None:
    return None if d is None else Who(d["given"], d["patronymic"], d["surname"], d.get("number"))


def proposal_json(p: Proposal) -> dict[str, object]:
    return {"id": p.name, "record": p.record, "who": who_json(p.who), "why": p.why,
            "sets": [{"path": s.path, "was": s.was, "value": s.value, "or": list(s.others)} for s in p.sets],
            "comment": None if p.comment is None else {"path": p.comment[0], "was": p.comment[1]}}


def proposal_of(d: Mapping[str, Any]) -> Proposal:
    sheet, _, id_ = d["id"].partition("/")
    comment = d["comment"]
    return Proposal(sheet, id_, d["record"], who_of(d["who"]), d["why"],
                    tuple(Set(s["path"], s["was"], s["value"], tuple(s["or"])) for s in d["sets"]),
                    None if comment is None else (comment["path"], comment["was"]))


def kept_json(k: Kept) -> dict[str, object]:
    return {"record": k.record, "who": who_json(k.who), "path": k.path, "value": k.value, "from": k.source,
            "at": k.at}


def kept_of(d: Mapping[str, Any]) -> Kept:
    return Kept(d["record"], who_of(d["who"]), d["path"], d["value"], d["from"], d["at"])


def dump(village: str, proposals: Iterable[Proposal], kept: Iterable[Kept]) -> dict[str, object]:
    """A village's document. A row whose record is gone (`gone`) is not sent."""
    return {"schema": SCHEMA, "village": village, "proposals": [proposal_json(p) for p in proposals if not p.gone],
            "kept": [kept_json(k) for k in kept if not k.gone]}


def load(doc: Mapping[str, Any]) -> tuple[str, Sequence[Proposal], Sequence[Kept]]:
    """The village, its proposals and its refusals."""
    try:
        if doc["schema"] != SCHEMA:
            raise ValueError(f"schema {doc['schema']!r}, not {SCHEMA!r}")
        return doc["village"], [proposal_of(p) for p in doc["proposals"]], [kept_of(k) for k in doc["kept"]]
    except (KeyError, TypeError, AttributeError) as error:
        raise ValueError(f"not a proposals document: {error!r}") from error


__all__ = ["dump", "kept_json", "kept_of", "load", "proposal_json", "proposal_of", "who_json", "who_of"]
