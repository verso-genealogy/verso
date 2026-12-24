"""The GEDCOM 5.5.1 writer.

File order: HEAD, SUBM, INDI…, FAM…, SOUR…, REPO…, NOTE…, TRLR. UTF-8, BOM first, LF line ends,
no HEAD.DATE: the bytes depend on the model only.

What 5.5.1 lacks, and what stands in for it: no `ASSO` under an event, so an association sits on
an `INDI` (`ASSO` + `RELA`); a void association is a `NOTE` on its event; no `EXID`, so `REFN` +
`TYPE` and, on an `INDI`, `_UID`; no `SNOTE`, so a shared note is a `NOTE` record; an age that
is not in the 5.5.1 grammar is a `NOTE`, and its weeks, a unit of 7 alone, are days. Left out, though the
standard allows both, since Gramps reports each as an error: the `TYPE` of a `CAST`, whose tag says it, and the
`TYPE` of a source's `REFN`.
"""
from __future__ import annotations

import re
from collections.abc import Iterable

from verso.core.targets.gedcom.layout import Layout, coordinate, patronymic_declared
from verso.core.targets.gedcom.lines import Lines
from verso.core.targets.gedcom.model import (
    Age, Association, Citation, Event, ExternalId, Family, Gedcom, Individual, Name, Note, Place, Source,
)
from verso.core.targets.gedcom.xref import Pointers, uid_of

_SUBMITTER = "@U1@"
_DEFAULT_SUBMITTER = "VERSO"
# AGE_AT_EVENT: [< | >] {nnny | nnny nnm | nnny nnnd | nnny nnm nnnd | nnm | nnm nnnd | nnnd}, or a word.
_AGE = re.compile(
    r"(?:[<>]?(?:\d{1,3}y(?: \d{1,2}m)?(?: \d{1,3}d)?|\d{1,2}m(?: \d{1,3}d)?|\d{1,3}d)"
    r"|CHILD|INFANT|STILLBORN)")
# A duration of 7 with weeks in it (`1m 2w`, `6w 3d`).
_WEEKS = re.compile(r"(?P<before>(?:.* )?)(?P<weeks>\d+)w(?: (?P<days>\d+)d)?")
# The RELA value when the caller gave no role phrase (the projection always does).
_ROLE_WORD = {"GODP": "Godparent", "WITN": "Witness", "OFFICIATOR": "Officiator", "OTHER": "Associate"}


def write_551(g: Gedcom, *, patronymic_tag: bool) -> bytes:
    return _Writer(g, patronymic_tag).write().encode("utf-8")


def _rela(a: Association) -> str:
    return a.role_phrase or _ROLE_WORD[a.role]


class _Writer:
    def __init__(self, g: Gedcom, patronymic_tag: bool) -> None:
        self.g = g
        self.ptr = Pointers.of(g)
        self.patr = patronymic_declared(g, patronymic_tag)
        self.out = Lines()
        self.layout = Layout.of(g)
        self.held = self._held()

    def _held(self) -> dict[str, list[tuple[str, str]]]:
        """individual key -> its (target pointer, RELA) pairs: the associations of its own
        events and of its own `associations`, and those of the family events it holds."""
        held: dict[str, list[tuple[str, str]]] = {}

        def put(key: str, a: Association) -> None:
            if a.target is None:
                return  # a void association is a NOTE, written where it stands
            pair = (self.ptr.individual(a.target), _rela(a))
            if pair not in held.setdefault(key, []):
                held[key].append(pair)

        for p in self.g.individuals:
            for e in p.events:
                for a in e.associations:
                    put(p.key, a)
            for a in p.associations:
                put(p.key, a)
        for f in self.g.families:
            for e in f.events:
                for a in e.associations:
                    for key in a.holders or f.partners:
                        put(key, a)
        return held

    # -- file -------------------------------------------------------------------------------

    def write(self) -> str:
        g, out = self.g, self.out
        out.add(0, "HEAD")
        out.add(1, "SOUR", "VERSO")
        out.add(1, "GEDC")
        out.add(2, "VERS", "5.5.1")
        out.add(2, "FORM", "LINEAGE-LINKED")
        out.add(1, "CHAR", "UTF-8")
        out.add(1, "SUBM", _SUBMITTER, raw=True)
        out.add(0, "SUBM", xref=_SUBMITTER)
        out.add(1, "NAME", g.submitter or _DEFAULT_SUBMITTER)
        for p in g.individuals:
            self._individual(p)
        for f in g.families:
            self._family(f)
        for s in g.sources:
            self._source(s)
        for r in g.repositories:
            out.add(0, "REPO", xref=self.ptr.repository(r.key))
            out.add(1, "NAME", r.name)
        for n in g.notes:
            out.add(0, "NOTE", n.text, xref=self.ptr.note(n.key))
        out.add(0, "TRLR")
        return "﻿" + out.render("5.5.1")

    # -- records ----------------------------------------------------------------------------

    def _individual(self, p: Individual) -> None:
        out = self.out
        out.add(0, "INDI", xref=self.ptr.individual(p.key))
        names = sorted(p.names, key=lambda n: not n.primary)  # stable: primary first
        birth = next((n for n in names if n.birth_surname), None)  # whichever name carries it, once
        for n in names:
            self._name(n, birth=n is birth)
        out.add(1, "SEX", p.sex)
        for e in p.events:
            self._event(1, e)
        for target, rela in self.held.get(p.key, ()):
            out.add(1, "ASSO", target, raw=True)
            out.add(2, "RELA", rela)
        for a in p.associations:
            if a.target is None:
                out.add(1, "NOTE", a.phrase or _rela(a))
        for fkey, pedigree in self.layout.famc.get(p.key, ()):
            out.add(1, "FAMC", self.ptr.family(fkey), raw=True)
            if pedigree == "FOSTER":
                out.add(2, "PEDI", "foster")
        for fkey in self.layout.fams.get(p.key, ()):
            out.add(1, "FAMS", self.ptr.family(fkey), raw=True)
        self._ids(1, p.ids, typed=True)
        if p.ids:  # the first id is the person's `_UID`: the only custom tag directly under INDI
            out.add(1, "_UID", uid_of(p.ids[0].value), raw=True)
        self._citations(1, p.citations)
        self._notes(1, p.notes)

    def _name(self, n: Name, *, birth: bool) -> None:
        out = self.out
        out.add(1, "NAME", f"{n.given} /{n.surname}/".lstrip())
        if not n.primary:
            out.add(2, "TYPE", "aka")
            if n.phrase:
                out.add(2, "NOTE", n.phrase)
        if n.given:
            out.add(2, "GIVN", n.given)
        if n.surname:
            out.add(2, "SURN", n.surname)
        if n.patronymic and self.patr:
            out.add(2, "_PATR", n.patronymic)
        if birth:
            out.add(1, "NAME", f"{n.given} /{n.birth_surname}/".lstrip())
            out.add(2, "TYPE", "birth")
            if n.given:
                out.add(2, "GIVN", n.given)
            out.add(2, "SURN", n.birth_surname)

    def _family(self, f: Family) -> None:
        out = self.out
        out.add(0, "FAM", xref=self.ptr.family(f.key))
        husb, wife = self.layout.slots(f)
        if husb:
            out.add(1, "HUSB", self.ptr.individual(husb), raw=True)
        if wife:
            out.add(1, "WIFE", self.ptr.individual(wife), raw=True)
        for c in f.children:
            out.add(1, "CHIL", self.ptr.individual(c.key), raw=True)
        for e in f.events:
            self._event(1, e)
        self._citations(1, f.citations)

    def _source(self, s: Source) -> None:
        out = self.out
        out.add(0, "SOUR", xref=self.ptr.source(s.key))
        out.add(1, "TITL", s.title)
        if s.text:
            out.add(1, "TEXT", s.text)
        if s.repository is not None:
            out.add(1, "REPO", self.ptr.repository(s.repository), raw=True)
            if s.call_number:
                out.add(2, "CALN", s.call_number)
        self._ids(1, s.ids, typed=False)
        self._notes(1, s.notes)
        for k in s.shared:
            out.add(1, "NOTE", self.ptr.note(k), raw=True)

    # -- structures -------------------------------------------------------------------------

    def _event(self, level: int, e: Event) -> None:
        out = self.out
        out.add(level, e.tag, e.value)
        if e.type and e.tag != "CAST":
            out.add(level + 1, "TYPE", e.type)
        if e.date is not None:
            out.add(level + 1, "DATE", e.date.render("5.5.1"), raw=True)
        if e.place is not None:
            self._place(level + 1, e.place)
        if e.cause:
            out.add(level + 1, "CAUS", e.cause)
        self._ages(level + 1, e.ages)
        self._citations(level + 1, e.citations)
        self._notes(level + 1, e.notes)
        for a in e.associations:
            if a.target is None:
                out.add(level + 1, "NOTE", a.phrase or _rela(a))

    def _place(self, level: int, p: Place) -> None:
        out = self.out
        out.add(level, "PLAC", p.name)
        if p.lat is not None and p.lon is not None:
            out.add(level + 1, "MAP")
            out.add(level + 2, "LATI", coordinate(p.lat, "N", "S"), raw=True)
            out.add(level + 2, "LONG", coordinate(p.lon, "E", "W"), raw=True)

    def _ages(self, level: int, ages: Iterable[Age]) -> None:
        out = self.out
        ages = tuple(ages)
        phrases: list[str] = []
        for holder in ("HUSB", "WIFE"):
            for a in (x for x in ages if x.holder == holder):
                if _valid_age(_in_days(a.text)):
                    out.add(level, holder)
                    out.add(level + 1, "AGE", _in_days(a.text), raw=True)
                else:
                    phrases.append(a.note or a.text)
        for a in (x for x in ages if x.holder is None):
            if _valid_age(_in_days(a.text)):
                out.add(level, "AGE", _in_days(a.text), raw=True)
            else:
                phrases.append(a.note or a.text)
        for text in phrases:  # an age 5.5.1 cannot state is a note on the event, in the caller's words
            out.add(level, "NOTE", text)

    def _citations(self, level: int, citations: Iterable[Citation]) -> None:
        out = self.out
        for c in citations:
            out.add(level, "SOUR", self.ptr.source(c.source), raw=True)
            if c.page:
                out.add(level + 1, "PAGE", c.page)
            if c.quality is not None:
                out.add(level + 1, "QUAY", str(c.quality))
            self._notes(level + 1, c.notes)
            for k in c.shared:
                out.add(level + 1, "NOTE", self.ptr.note(k), raw=True)

    def _notes(self, level: int, notes: Iterable[Note]) -> None:
        for n in notes:
            self.out.add(level, "NOTE", n.text)

    def _ids(self, level: int, ids: Iterable[ExternalId], *, typed: bool) -> None:
        for i in ids:
            self.out.add(level, "REFN", i.value)
            if typed:
                self.out.add(level + 1, "TYPE", i.value.partition(":")[0] if ":" in i.value else "id")


def _in_days(text: str) -> str:
    """An age with its weeks as days (`1m 2w 3d` → `1m 17d`); any other as it is."""
    m = _WEEKS.fullmatch(text)
    return f"{m['before']}{int(m['weeks']) * 7 + int(m['days'] or 0)}d" if m else text


def _valid_age(text: str) -> bool:
    return bool(text) and _AGE.fullmatch(text) is not None
