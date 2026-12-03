"""The projection: records-v1 file nodes → the facts layer's assertions → a `Gedcom`.

`project` replays the nodes (`Index`), reads what they assert with `assertions_of` — always with the drafts, named
by the nodes' ids — keeps what the author has not withdrawn (`believed()`), and groups it by record, in the
export's order. A record `verso.core.ratchet.unreviewed` names is left out and counted (default), or kept with every
citation of it at quality 0 and the vocabulary's «draft» note (`drafts`). One persona is one individual, except the
clergy — the subjects of an `OfficiatedAt` — whom the event they performed names.

Each kept record is one `Source` (`sources`) and the individuals, events (`events`) and families (`families`) of its
personas; what joins them is here, per record (`_Record.build`):

- **Ages** — an `AgedYears` is the `AGE` of its subject's event in the same record, in the order `DEAT`, `BURI`,
  `CENS`, the `EVEN` of a list or a card (never a move's or an arrival's), `CHR`, then the partner's `AGE` under the family's `MARR` or `DIV` — when
  its date is the event's (or the event has none), one `AGE` an event. The previous figure a roll or a confession
  list carries is a note «возраст в YYYY году, по прежней записи: N» on the `CENS`, its year the one the facts layer
  gives that figure (its words name no revision, so they fit a list too); an age with no event to sit under, a note «возраст по записи: N» on the
  individual's citation.
- **A death's cause** — the death record's `cause_of_death`, read off the replayed record as its `comment` is, is the
  `CAUS` of its `DEAT`; a record that states none writes none.
- **Associations** (GEDCOM names the person pointed at): a godparent on the child's `CHR`; a surety on the pair's
  `MARR`, held in 5.5.1 by the partner they vouched for (both when the book does not say); the cleric as a void
  pointer on the event they performed — a christening, a burial, a wedding; with none of them in the record, on
  the person served, never on a birth or a death — named by a phrase («Совершал: …» in 5.5.1, which has no void
  pointer); a `KinOf` on the **anchor's** individual, its term the pointed member's role to the anchor.
- **Citations** — every individual, event and family cites its record by the basis it rests on; a member the book
  does not name (a roll's reconstructed one) at quality 1 with the vocabulary's note; a person's `comment=` is a note
  of their individual's citation.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field, replace
from typing import TYPE_CHECKING, Any, Literal, cast

from verso.core import places
from verso.core.targets.gedcom import (
    Age, Association, Checked, Citation, Event, Family, Gedcom, Individual, Note, Repository, SharedNote, Source, check,
    write_7, write_551,
)
from verso.core.targets.gedcom.layout import Layout
from verso.ru.facts.model import (
    AgedYears, Assertion, AssertionSet, GodparentOf, KinOf, NameClaim, OfficiatedAt, Persona, Stated, Titled,
    WitnessedAt,
)
from verso.ru.gedcom import vocabulary
from verso.ru.gedcom.events import age_text, age_word, events_of, fact_date, is_number
from verso.ru.gedcom.families import families_of
from verso.ru.gedcom.index import Index, InputRefused, record_id_of
from verso.ru.gedcom.individuals import individual_of
from verso.ru.gedcom.options import GedcomOptions, Standard
from verso.ru.gedcom.sources import (
    citation_of, entry_text, kind_of, page_of, repository_of, role_of, source_of, written_name, year_of,
)
from verso.ru.pipeline.facts import assertions_of

if TYPE_CHECKING:
    from verso.core.records.ids import RecordIds

#: Where the `_PATR` extension tag is documented (HEAD.SCHMA of a 7 file).
PATR_URI = "https://github.com/verso-genealogy/verso/blob/main/docs/gedcom.md#patr"

#: The events an age may be the `AGE` of, in the order it is looked for.
_AGED = ("DEAT", "BURI", "CENS", "EVEN", "CHR")
#: The events a cleric performed, in the order looked for on the person served (`MARR` is the family's). A birth or a
#: death is no one's office: with none of these the cleric is the person's own association.
_OFFICE = ("CHR", "BURI", "MARR")


class GedcomInvalid(ValueError):
    """A written file the structural check refuses: nothing is handed out."""

    def __init__(self, problems: Sequence[str]) -> None:
        self.problems = tuple(problems)
        super().__init__("\n".join(self.problems))


@dataclass(frozen=True)
class Projected:
    gedcom: Gedcom
    records: int  # records exported
    left_out: int  # unreviewed records left out (0 with `drafts`)
    clergy: int  # clergy personas named on their events, not individuals
    options: GedcomOptions  # what it was built by: `write` writes by them, so a file never mixes two choices

    @property
    def standard(self) -> Standard:
        return self.options.standard


@dataclass(frozen=True)
class _Built:
    """What one record becomes."""
    individuals: tuple[Individual, ...]
    families: tuple[Family, ...]
    source: Source
    repository: Repository | None
    clergy: int


@dataclass
class _Record:
    """One record mid-projection: what it asserts and what it becomes."""
    id: str
    draft: bool
    assertions: list[Assertion] = field(default_factory=list[Assertion])

    def personas(self, index: Index) -> list[Persona]:
        """The record's personas in its node's order, then any its node does not name, as first asserted."""
        _, _, _, node = index.record_of(self.id)
        order = {str(p["id"]): i for i, p in enumerate(node.get("persons", ()))}
        first = {p: i for i, p in enumerate(dict.fromkeys(a.subject for a in self.assertions))}
        return sorted(first, key=lambda p: (order.get(p.id, len(order)), first[p]))

    def build(self, index: Index, options: GedcomOptions, clergy: set[Persona], known: places.Places,
              shared: Sequence[str]) -> _Built:
        return _Build(self, index, options, clergy, known).built(shared)


class _Build:
    """The joins of one record: individuals with their events, families, ages, associations and citations."""

    def __init__(self, record: _Record, index: Index, options: GedcomOptions, clergy: set[Persona],
                 known: places.Places) -> None:
        self.record, self.index, self.options = record, index, options
        self.record_set, self.object, page, self.node = index.record_of(record.id)
        self.page = page_of(page, self.node)
        self.personas = record.personas(index)
        self.nodes = {p.id: index.person_node(p.id) or {} for p in self.personas}
        self.about = {p: [a for a in record.assertions if a.subject == p] for p in self.personas}
        self.clergy = [p for p in self.personas if p in clergy]
        self.keys = {p: p.id for p in self.personas if p not in clergy}
        self.reconstructed = {p for p in self.keys if not any(
            isinstance(a, NameClaim) and isinstance(a.basis, Stated) for a in self.about[p])}
        self.kind = kind_of(self.record_set, self.object, self.node)
        year = year_of(self.record_set, self.object)
        cause = str(getattr(self.object, "cause_of_death", None) or "").strip()
        self.events = {p: [replace(e, cause=cause) if e.tag == "DEAT" else e for e in events_of(
            self.about[p], cite=self.cite, year=year, kind=self.kind, known=known)] for p in self.keys}
        self.families = list(families_of(record.assertions, self.keys, cite=self.cite_link))
        self.associations: dict[Persona, list[Association]] = {p: [] for p in self.keys}
        self.notes: dict[Persona, list[str]] = {p: self._comments(p) for p in self.keys}
        self.named = {p: individual_of(p, [a for a in self.about[p] if isinstance(a, NameClaim)],
                                       index.person_node(p.id), options) for p in self.keys}

    # -- citations --------------------------------------------------------------------------

    def cite(self, a: Assertion) -> Citation:
        """A fact of a persona: by its basis; a member the book does not name at 1, with its note."""
        return citation_of(a.basis, source=self.record.id, page=self.page, draft=self.record.draft,
                           reconstructed=a.subject in self.reconstructed)

    def cite_link(self, a: Assertion) -> Citation:
        """A family: by the basis of its weakest link."""
        return citation_of(a.basis, source=self.record.id, page=self.page, draft=self.record.draft)

    def _comments(self, p: Persona) -> list[str]:
        person = self.index.person_of(p)
        link: Mapping[str, Any] = (self.nodes[p.id].get("link") or {}).get("written") or {}
        found = [str(c).strip() for c in (getattr(person, "comment", None), link.get("comment")) if c]
        return list(dict.fromkeys(c for c in found if c))

    # -- the record -------------------------------------------------------------------------

    def built(self, shared: Sequence[str]) -> _Built:
        layout = Layout({i.key: i.sex for i in self.named.values()}, {}, {})
        for p in self.keys:
            for a in self.about[p]:
                if isinstance(a, AgedYears):
                    self._age(p, a, layout)
        for a in self.record.assertions:
            if isinstance(a, GodparentOf) and a.subject in self.keys and a.other in self.keys:
                self._on_event(a.other, ("CHR", "BIRT"), Association(
                    "GODP", self.keys[a.subject], role_phrase=vocabulary.word("role.godparent")))
            elif isinstance(a, KinOf) and a.subject in self.keys and a.other in self.keys:
                self.associations[a.other].append(Association(
                    "OTHER", self.keys[a.subject], role_phrase=a.term or vocabulary.word("kin.unnamed")))
        self._witnesses()
        self._officiators()
        individuals = tuple(self._finished(p) for p in self.keys)
        text = entry_text(self.personas, self.record.assertions, self.nodes, reconstructed=self.reconstructed)
        notes = [str(getattr(self.object, "comment", None) or ""), *self.index.notes_of(self.record.id)]
        source = source_of(self.record.id, self.record_set, self.object, self.node, text=text, notes=notes,
                           shared=shared)
        return _Built(individuals, tuple(self.families), source, repository_of(self.record_set, self.object),
                      len(self.clergy))

    def _finished(self, p: Persona) -> Individual:
        name = next((a for a in self.about[p] if isinstance(a, NameClaim) and isinstance(a.basis, Stated)),
                    next((a for a in self.about[p] if isinstance(a, NameClaim)), None))
        citation = citation_of(name.basis if name is not None else None, source=self.record.id, page=self.page,
                               draft=self.record.draft, reconstructed=p in self.reconstructed, notes=self.notes[p])
        return replace(self.named[p], events=tuple(self.events[p]), associations=tuple(self.associations[p]),
                       citations=(citation,))

    # -- ages -------------------------------------------------------------------------------

    def _age(self, p: Persona, a: AgedYears, layout: Layout) -> None:
        events = self.events[p]
        for tag in _AGED:
            for i, e in enumerate(events):
                if e.tag == tag and not e.ages and self._ages_at(e) and _dated_as(a, e):
                    events[i] = replace(e, ages=(Age(age_text(a.age)),))
                    return
        key = self.keys[p]
        for fi, f in enumerate(self.families):
            if key not in f.partners:
                continue
            husband, _ = layout.slots(f)
            holder: Literal["HUSB", "WIFE"] = "HUSB" if husband == key else "WIFE"
            for ei, e in enumerate(f.events):
                if not any(x.holder == holder for x in e.ages) and _dated_as(a, e):
                    self.families[fi] = replace(f, events=(*f.events[:ei], replace(e, ages=(
                        *e.ages, self._partner_age(p, a, e.tag, holder))), *f.events[ei + 1:]))
                    return
        census = next((i for i, e in enumerate(events) if e.tag == "CENS"), None)
        age = age_word(a.age)
        if census is not None and a.as_of.year is not None:
            note = vocabulary.word("age.previous", year=a.as_of.year, age=age)
        else:
            note = vocabulary.word("age.record", age=age)
        if census is not None:
            events[census] = replace(events[census], notes=(*events[census].notes, Note(note)))
        else:
            self.notes[p].append(note)

    def _partner_age(self, p: Persona, a: AgedYears, tag: str, holder: Literal["HUSB", "WIFE"]) -> Age:
        """A partner's age under the family's event. A word, not a number, is a note in 5.5.1, which the
        vocabulary words by whose it is: the partner's role in the entry, else by the slot and the event."""
        text = age_text(a.age)
        if is_number(a.age):
            return Age(text, holder=holder)
        role = str(self.nodes[p.id].get("role") or "")
        if not vocabulary.known(f"age.of.{role}"):
            role = {("MARR", "HUSB"): "groom", ("MARR", "WIFE"): "bride"}.get((tag, holder),
                                                                            "husband" if holder == "HUSB" else "wife")
        return Age(text, holder=holder, note=vocabulary.word(f"age.of.{role}", age=age_word(a.age)))

    def _ages_at(self, e: Event) -> bool:
        """Whether an age may sit under `e`: of the `EVEN`s only a list's or a card's — the one typed by the entry's
        kind — never a move or an arrival, which an age of the roll does not date."""
        return e.tag != "EVEN" or e.type == self.kind

    # -- associations -----------------------------------------------------------------------

    def _on_event(self, p: Persona, tags: Sequence[str], association: Association) -> None:
        """`association` on the first of `p`'s events by `tags` (`MARR`: the family's), else on `p` itself."""
        events = self.events[p]
        for tag in tags:
            if tag == "MARR":
                for fi, f in enumerate(self.families):
                    marr = next((ei for ei, e in enumerate(f.events) if e.tag == "MARR"), None)
                    if self.keys[p] in f.partners and marr is not None:
                        self._on_family(fi, marr, association)
                        return
                continue
            i = next((i for i, e in enumerate(events) if e.tag == tag), None)
            if i is not None:
                events[i] = replace(events[i], associations=(*events[i].associations, association))
                return
        self.associations[p].append(association)

    def _on_family(self, fi: int, ei: int, association: Association) -> None:
        f = self.families[fi]
        e = f.events[ei]
        self.families[fi] = replace(f, events=(*f.events[:ei], replace(e, associations=(
            *e.associations, association)), *f.events[ei + 1:]))

    def _witnesses(self) -> None:
        """One `WITN` per surety under the `MARR` of the pair they vouched for. In 5.5.1 the partner the book says
        they vouched for holds it; a surety of no stated side vouched for both, and both hold it (`holders` empty).
        With no `MARR` (a wedding the book does not date) the surety is an association of each partner vouched
        for."""
        vouched: dict[Persona, list[Persona]] = {}
        for a in self.record.assertions:
            if isinstance(a, WitnessedAt) and a.subject in self.keys and a.other in self.keys:
                vouched.setdefault(a.subject, []).append(a.other)
        for witness, parties in vouched.items():
            held = {self.keys[p] for p in parties}
            target = next(((fi, ei) for fi, f in enumerate(self.families) if held <= set(f.partners)
                           for ei, e in enumerate(f.events) if e.tag == "MARR"), None)
            role = vocabulary.word("role.witness")
            if target is None:
                for party in dict.fromkeys(parties):
                    self.associations[party].append(Association("WITN", self.keys[witness], role_phrase=role))
                continue
            partners = self.families[target[0]].partners
            holders = () if held == set(partners) else tuple(k for k in partners if k in held)
            self._on_family(*target, Association("WITN", self.keys[witness], role_phrase=role, holders=holders))

    def _officiators(self) -> None:
        for a in self.record.assertions:
            if isinstance(a, OfficiatedAt) and a.other in self.keys:
                self._on_event(a.other, _OFFICE, Association("OFFICIATOR", None, phrase=self._cleric(a.subject)))

    def _cleric(self, cleric: Persona) -> str:
        """The cleric's name and title as the record writes them: «Василій Ивановъ, священник» (7); in 5.5.1, which
        has no void pointer and writes the phrase as the event's note, «Совершал: …»."""
        node = self.nodes.get(cleric.id) or {}
        name = written_name(node)
        title = next((a.status for a in self.record.assertions if a.subject == cleric and isinstance(a, Titled)),
                     "") or role_of(node)
        who = vocabulary.word("officiator.phrase", name=name, title=title) if name else title
        return vocabulary.word("officiator.note", who=who) if self.options.standard == "5.5.1" else who


def _dated_as(a: AgedYears, e: Event) -> bool:
    """Whether the age was taken on the event's day: the same date, or an event with none."""
    return e.date is None or (bool(a.as_of) and fact_date(a.as_of) == e.date)


def project(files: Sequence[tuple[str, Mapping[str, Any]]], *, village: str,
            options: GedcomOptions) -> Projected:
    """`files` — (relative path, records-v1 file node) pairs, in any order — as a `Gedcom`. Files of another village
    than `village` (or of several), or whose nodes do not match what they replay, are `InputRefused`; a file the
    codec cannot read is its `FormatError`."""
    index = Index.of(files)
    if files and index.village != village:
        raise InputRefused(f"the files are of {index.village!r}, not {village!r}")
    found = assertions_of(index.sources, village=village, slots=index.slots, drafts=True,
                          ids=cast("RecordIds", index.ids))
    believed = AssertionSet(found).believed()
    clergy = {a.subject for a in believed.of(OfficiatedAt)}
    known = places.current()

    grouped: dict[str, _Record] = {rid: _Record(rid, index.unreviewed(rid)) for rid in index.records()}
    for a in believed:
        grouped[record_id_of(a.subject.id)].assertions.append(a)

    individuals: list[Individual] = []
    families: list[Family] = []
    sources: list[Source] = []
    repositories: dict[str, Repository] = {}
    notes: dict[str, SharedNote] = {}
    left_out = officiating = 0
    for record in grouped.values():
        if record.draft and not options.drafts:
            left_out += 1
            continue
        path = index.file_of(record.id)
        shared = [f"{path}#{i}" for i, _ in enumerate(index.file_notes_of(path))]
        for key, text in zip(shared, index.file_notes_of(path), strict=True):
            notes.setdefault(key, SharedNote(key, text))
        built = record.build(index, options, clergy, known, shared)
        individuals += built.individuals
        families += built.families
        sources.append(built.source)
        if built.repository is not None:
            repositories.setdefault(built.repository.key, built.repository)
        officiating += built.clergy

    gedcom = Gedcom(submitter="", individuals=tuple(individuals), families=tuple(families), sources=tuple(sources),
                    repositories=tuple(repositories.values()), notes=tuple(notes.values()),
                    extensions={"_PATR": PATR_URI} if options.patronymic_tag else {})
    return Projected(gedcom, records=len(sources), left_out=left_out, clergy=officiating, options=options)


def write_checked(p: Projected) -> tuple[bytes, Checked]:
    """The file, by the options `p` was projected with, and what the structural check says of it (warnings too).
    The file is handed out whatever the check found: `write` refuses it."""
    options = p.options
    writer = write_7 if options.standard == "7" else write_551
    data = writer(p.gedcom, patronymic_tag=options.patronymic_tag)
    return data, check(data, options.standard)


def write(p: Projected) -> bytes:
    """The file, by the options `p` was projected with, checked: a file the structural check refuses is
    `GedcomInvalid`."""
    data, checked = write_checked(p)
    if not checked.valid:
        raise GedcomInvalid(checked.problems)
    return data
