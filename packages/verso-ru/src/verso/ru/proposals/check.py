"""A village's proposals checked, twice over.

`structure` holds every file to its format — what the data's lint and a bundle ask: a file that reads, a path the
schema has and a proposal may name, whom a numbered slot's proposal is about. How a proposal stands is no error there:
one decided long ago must not stop a village's push.

`ready` holds one folder's proposals to the records, before they are first sent: each names a record that is there and
quotes it — its value, its person — and offers something new, once, that the owner has not refused.
"""
from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path

from verso.core.i18n import Message
from verso.core.proposals.spec import KEPT_FILE, Kept, Proposal, Sheet, folders, load, load_kept
from verso.core.proposals.state import Standing, standing
from verso.ru.messages import t
from verso.ru.proofsheet.records import RecordIndex
from verso.ru.proposals.held import NodeHeld
from verso.ru.proposals.rules import against, form, refused_nowhere, unknown_names

DIRECTORY = "proofsheets"


@dataclass(frozen=True)
class Found:
    """What is wrong, and where: `<sheet>/<proposal>`, or a file and the place in it."""
    where: str
    message: Message

    def __str__(self) -> str:
        return f"{self.where}: {self.message}"


@dataclass(frozen=True)
class Proposals:
    """A village's: its sheets by name, its refusals, and what is wrong with their form."""
    sheets: tuple[Sheet, ...]
    kept: tuple[Kept, ...]
    findings: tuple[Found, ...] = field(default=())

    def open(self) -> list[Proposal]:
        """The proposals of the sheets not closed, but those whose record is no more."""
        return [p for sheet in self.sheets if sheet.closed is None for p in sheet.proposals if not p.gone]


def structure(village: Path) -> Proposals:
    """The village's proposals and refusals, with every finding of their form."""
    findings: list[Found] = []
    sheets: list[Sheet] = []
    for folder in folders(village / DIRECTORY):
        sheet, bad = load(folder)
        findings += [Found("/".join(part for part in (folder.name, f.where) if part), f.message) for f in bad]
        if sheet is not None:
            sheets.append(sheet)
            findings += [Found(p.name, message) for p in sheet.proposals if not p.gone
                         for message in form(p)]
    kept, bad = load_kept(village / DIRECTORY / KEPT_FILE)
    findings += [Found("/".join(part for part in (KEPT_FILE, f.where) if part), f.message) for f in bad]
    findings += [Found(f"{KEPT_FILE}/{k.record}", message) for k in kept if not k.gone
                 and (message := refused_nowhere(k)) is not None]
    return Proposals(tuple(sheets), tuple(kept), tuple(findings))


def held_of(records: RecordIndex, record: str) -> NodeHeld | None:
    node = records.node(record)
    return None if node is None else NodeHeld(node)


def stands(p: Proposal, records: RecordIndex, kept: Sequence[Kept]) -> Standing:
    return standing(p, held_of(records, p.record), [k for k in kept if k.record == p.record])


def ready(found: Proposals, sheets: Sequence[str], records: RecordIndex) -> tuple[list[Found], list[Found]]:
    """What keeps the proposals of `sheets` from being sent, and what is only worth a look: a name the names base does
    not know. One field of one record asked about twice, in any open sheet of the village, is of the first kind."""
    refusals: list[Found] = []
    warnings: list[Found] = []
    first: dict[tuple[str, str], str] = {}
    doubles: dict[str, list[tuple[str, str]]] = {}
    for p in found.open():
        for s in p.sets:
            asked = first.setdefault((p.record, s.path), p.name)
            if asked != p.name:
                doubles.setdefault(p.name, []).append((s.path, asked))
                doubles.setdefault(asked, []).append((s.path, p.name))
    for p in found.open():
        if p.sheet not in sheets:
            continue
        refusals += [Found(p.name, message) for message in against(p, held_of(records, p.record), found.kept)]
        refusals += [Found(p.name, t("proposals.check.asked_twice", path=path, other=other))
                     for path, other in doubles.get(p.name, ())]
        warnings += [Found(p.name, message) for message in unknown_names(p)]
    return refusals, warnings


__all__ = ["DIRECTORY", "Found", "Proposals", "held_of", "ready", "stands", "structure"]
