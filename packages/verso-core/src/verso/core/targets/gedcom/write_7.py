"""The GEDCOM 7.0 writer.

File order: HEAD, SUBM (when a submitter is named), INDI…, FAM…, SOUR…, REPO…, SNOTE…, TRLR.
UTF-8, BOM first, LF line ends, no HEAD.DATE: the bytes depend on the model only.
"""
from __future__ import annotations

import re
from collections.abc import Iterable

from verso.core.targets.gedcom.layout import Layout, coordinate, extensions_used, patronymic_declared
from verso.core.targets.gedcom.lines import Lines
from verso.core.targets.gedcom.model import (
    Age, Association, Citation, Event, ExternalId, Family, Gedcom, Individual, Name, Note, Place, Source,
)
from verso.core.targets.gedcom.xref import Pointers

_VERSION = "7.0"
_SUBMITTER = "@U1@"
# The 7.0 ABNF: [bound D] duration, D a single space, at least one unit, units in y m w d order.
_AGE = re.compile(
    r"(?:[<>] )?(?:\d+y(?: \d+m)?(?: \d+w)?(?: \d+d)?|\d+m(?: \d+w)?(?: \d+d)?"
    r"|\d+w(?: \d+d)?|\d+d)")


def write_7(g: Gedcom, *, patronymic_tag: bool) -> bytes:
    return _Writer(g, patronymic_tag).write().encode("utf-8")


class _Writer:
    def __init__(self, g: Gedcom, patronymic_tag: bool) -> None:
        self.g = g
        self.ptr = Pointers.of(g)
        # one predicate: `_PATR` is written iff it is declared in HEAD.SCHMA
        self.patr = patronymic_declared(g, patronymic_tag)
        self.out = Lines()
        self.layout = Layout.of(g)

    # -- file -------------------------------------------------------------------------------

    def write(self) -> str:
        g, out = self.g, self.out
        used = extensions_used(g, self.patr)
        out.add(0, "HEAD")
        out.add(1, "GEDC")
        out.add(2, "VERS", _VERSION)
        out.add(1, "SOUR", "VERSO")
        if g.submitter:
            out.add(1, "SUBM", _SUBMITTER, raw=True)
        if used:
            out.add(1, "SCHMA")
            for tag in used:
                out.add(2, "TAG", f"{tag} {g.extensions[tag]}", raw=True)
        if g.submitter:
            out.add(0, "SUBM", xref=_SUBMITTER)
            out.add(1, "NAME", g.submitter)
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
            out.add(0, "SNOTE", n.text, xref=self.ptr.note(n.key))
        out.add(0, "TRLR")
        return "﻿" + out.render("7")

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
        for a in p.associations:
            self._association(1, a)
        for fkey, pedigree in self.layout.famc.get(p.key, ()):
            out.add(1, "FAMC", self.ptr.family(fkey), raw=True)
            if pedigree == "FOSTER":
                out.add(2, "PEDI", "FOSTER")
        for fkey in self.layout.fams.get(p.key, ()):
            out.add(1, "FAMS", self.ptr.family(fkey), raw=True)
        self._ids(1, p.ids)
        self._citations(1, p.citations)
        self._notes(1, p.notes)

    def _name(self, n: Name, *, birth: bool) -> None:
        out = self.out
        self._name_line(n.given, n.surname, n)
        if birth:
            out.add(1, "NAME", f"{n.given} /{n.birth_surname}/".lstrip())
            out.add(2, "TYPE", "BIRTH")
            if n.given:
                out.add(2, "GIVN", n.given)
            out.add(2, "SURN", n.birth_surname)

    def _name_line(self, given: str, surname: str, n: Name) -> None:
        out = self.out
        out.add(1, "NAME", f"{given} /{surname}/".lstrip())
        if not n.primary:
            out.add(2, "TYPE", "OTHER")
            if n.phrase:
                out.add(3, "PHRASE", n.phrase)
        if given:
            out.add(2, "GIVN", given)
        if surname:
            out.add(2, "SURN", surname)
        if n.patronymic and self.patr:
            out.add(2, "_PATR", n.patronymic)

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
        self._ids(1, s.ids)
        self._notes(1, s.notes)
        for k in s.shared:
            out.add(1, "SNOTE", self.ptr.note(k), raw=True)

    # -- structures -------------------------------------------------------------------------

    def _event(self, level: int, e: Event) -> None:
        out = self.out
        out.add(level, e.tag, e.value)
        if e.type:
            out.add(level + 1, "TYPE", e.type)
        if e.date is not None:
            out.add(level + 1, "DATE", e.date.render("7"), raw=True)
        if e.place is not None:
            self._place(level + 1, e.place)
        if e.cause:
            out.add(level + 1, "CAUS", e.cause)
        self._ages(level + 1, e.ages)
        for a in e.associations:
            self._association(level + 1, a)
        self._citations(level + 1, e.citations)
        self._notes(level + 1, e.notes)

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
        for holder in ("HUSB", "WIFE"):
            for a in (x for x in ages if x.holder == holder):
                out.add(level, holder)
                self._age(level + 1, a)
        for a in (x for x in ages if x.holder is None):
            self._age(level, a)

    def _age(self, level: int, a: Age) -> None:
        text = a.text.strip()
        if text and text == a.text and _AGE.fullmatch(text):
            self.out.add(level, "AGE", text, raw=True)
        else:
            self.out.add(level, "AGE")
            self.out.add(level + 1, "PHRASE", a.text)

    def _association(self, level: int, a: Association) -> None:
        out = self.out
        out.add(level, "ASSO", "@VOID@" if a.target is None else self.ptr.individual(a.target),
                raw=True)
        if a.phrase:
            out.add(level + 1, "PHRASE", a.phrase)
        out.add(level + 1, "ROLE", a.role)
        if a.role == "OTHER" and a.role_phrase:
            out.add(level + 2, "PHRASE", a.role_phrase)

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
                out.add(level + 1, "SNOTE", self.ptr.note(k), raw=True)

    def _notes(self, level: int, notes: Iterable[Note]) -> None:
        for n in notes:
            self.out.add(level, "NOTE", n.text)

    def _ids(self, level: int, ids: Iterable[ExternalId]) -> None:
        for i in ids:
            self.out.add(level, "EXID", i.value)
            self.out.add(level + 1, "TYPE", i.type_uri)
