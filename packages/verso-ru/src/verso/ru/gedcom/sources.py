"""A record as a GEDCOM source, and how a fact of it cites it.

One `Source` per record entry, keyed and identified by the record's r1 id (the citation unit of records JSON):

- **title** — the vocabulary's words for the entry and its book, with the number and the year the record carries
  («Рождение № 1, 1900. Метрическая книга, Церковь»);
- **repository and call number** — the record set's archive as a `Repository`, the shelfmark («Ф. 47, оп. 9,
  д. 755», a card's shelf — `archive_location` — after it) as its `CALN`. A shelfmark with no archive has nowhere to
  be a `CALN` (5.5.1 and Gramps keep it only under a `REPO`), so it goes into the title instead; a field a hosted
  book left empty is left out, never invented;
- **text** — one line per persona, «роль: имя, сословие, место», in the forms the record wrote;
- **notes** — a card's address in its catalog (its bibliography and the link to the original), whether an archive
  keeps it or not; the record's `comment=` and its author's `#` notes; the file's `#` notes are shared notes, cited
  by every source of the file (`shared`).

A citation carries the leaf and the number («л. 12 об., № 34») and the `QUAY` of the basis it rests on: what the
record states 3, what was inferred from it 2, what was assumed 1; a draft 0, whatever its basis.
"""
from __future__ import annotations

from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from verso.core.records.fields import code
from verso.core.targets.gedcom import Citation, ExternalId, Note, Repository, Source
from verso.ru.dsl.records.census import CensusRole
from verso.ru.facts.model import Assertion, Basis, Derived, Persona, ResidedIn, Stated, Surety, Titled
from verso.ru.gedcom import vocabulary
from verso.ru.gedcom.individuals import ID_TYPE

_SHELFMARK = ("fund", "inventory", "case")
#: The book of a metric record by its node's kind; a roll, a list and a card name their own.
_METRIC = {"birth": "metric", "christening": "metric", "marriage": "metric", "death": "metric"}


def quality_of(basis: Basis) -> int:
    """The `QUAY` of a basis: stated 3, inferred 2, assumed 1."""
    if isinstance(basis, Stated):
        return 3
    if isinstance(basis, Derived):
        return 2 if basis.surety is Surety.INFERRED else 1
    return 1  # a withdrawn claim is never exported (`believed()`); were it, it would be the weakest


@dataclass(frozen=True)
class Header:
    """Where a record is kept, as its book (or a card its catalog) states it: each field "" when not stated."""
    archive: str = ""
    fund: str = ""
    inventory: str = ""
    case: str = ""
    part: str = ""
    location: str = ""  # a card's shelf in its archive, as written («Шкаф 2, ящик 9»)
    locator: str = ""  # a card's address in its catalog: its bibliography and the link to the original

    def shelfmark(self) -> str:
        """«Ф. 47, оп. 9, д. 755», a roll's part or a card's shelf after it — only the fields the book states."""
        pieces = [vocabulary.word(f"shelfmark.{name}", value=getattr(self, name))
                  for name in _SHELFMARK if getattr(self, name)]
        pieces += [t for t in (self.part, self.location) if t]
        return ", ".join(pieces)


def _text(value: object) -> str:
    return "" if value is None else str(value).strip()


def header_of(record_set: Any, record: Any) -> Header:
    """The record's archive and shelfmark: a card's from its catalog citation, any other's from its own shelfmark
    where it states one (`page(case=…)`), else its book's; a roll's part is the `archive_suffix` its citation reads
    (`verso.ru.records.cite.book_key`)."""
    citation = getattr(record, "citation", None)
    if citation is not None and hasattr(citation, "source_url"):
        locator = ", ".join(t for t in (_text(getattr(citation, "bibliography", None)),
                                        _text(getattr(citation, "source_url", None))) if t)
        return Header(archive=_text(getattr(citation, "archive", None)),
                      fund=_text(getattr(citation, "fund", None)),
                      inventory=_text(getattr(citation, "inventory", None)),
                      case=_text(getattr(citation, "case", None)),
                      location=_text(getattr(citation, "archive_location", None)), locator=locator)
    fund, inventory, case = (_text(getattr(record, name, None) or getattr(record_set, name, None))
                             for name in _SHELFMARK)
    suffix = _text(getattr(record_set, "archive_suffix", None))
    joined = f"{fund}-{inventory}-{case}"
    part = suffix.removeprefix(f"{joined}-") if suffix and suffix != joined else ""
    return Header(archive=_text(getattr(record_set, "archive", None)), fund=fund, inventory=inventory, case=case,
                  part=part)


def repository_of(record_set: Any, record: Any = None) -> Repository | None:
    """The archive that keeps the record, keyed by its name as written; None where the book names none."""
    archive = header_of(record_set, record).archive
    return Repository(key=archive, name=archive) if archive else None


def year_of(record_set: Any, record: Any) -> int | None:
    """The year the record is of: its own, its book's, a card's event's."""
    for value in (getattr(record, "year", None), getattr(record_set, "year", None),
                  getattr(record, "event_year", None)):
        if isinstance(value, int) and not isinstance(value, bool):
            return value
    return None


def number_of(node: Mapping[str, Any]) -> str:
    """The entry's number as its book writes it (a двор's, a list's), or "" for an entry with none (a card)."""
    written: Mapping[str, Any] = node.get("written") or {}
    for key in ("number", "family_id"):
        value = _text(written.get(key))
        if value and value != "none":
            return value
    return ""


def book_of(record_set: Any, record: Any, node: Mapping[str, Any]) -> str:
    """What the entry stands in: a metric book, a civil register, a roll or a list as it names itself, a card's
    catalog."""
    kind = str(node.get("kind") or "")
    if kind in _METRIC:
        return vocabulary.word("source.book.civil" if getattr(record_set, "civil", False) else "source.book.metric")
    if kind == "divorce":
        return vocabulary.word("source.book.divorce")
    if kind == "household":
        return _text(getattr(record_set, "document_type", None)) or vocabulary.word("source.book.census")
    if kind == "listed_person":
        return _text(getattr(record_set, "document_type", None)) or vocabulary.word("source.book.list")
    if kind == "external_record":
        catalog = _text(getattr(getattr(record, "citation", None), "catalog", None))
        return catalog or _card(record)
    return vocabulary.word("source.book.other")


def kind_of(record_set: Any, record: Any, node: Mapping[str, Any]) -> str:
    """What the entry is, as the `TYPE` of the `EVEN` it makes: a card's kind («Карточка участника …», never its
    catalog's name), any other entry's book (a list's own name)."""
    if str(node.get("kind") or "") == "external_record":
        return _card(record)
    return book_of(record_set, record, node)


def _card(record: Any) -> str:
    kind = getattr(record, "kind", None)
    key = f"source.book.card.{code(kind)}" if kind is not None else ""
    return vocabulary.word(key) if key and vocabulary.known(key) else vocabulary.word("source.entry.external_record")


def entry_of(record: Any, node: Mapping[str, Any]) -> str:
    """The entry's own word: «Рождение», «Двор», a card's kind."""
    kind = str(node.get("kind") or "")
    if kind == "external_record":
        return _card(record)
    key = f"source.entry.{kind}"
    return vocabulary.word(key if vocabulary.known(key) else "source.entry.other")


def title_of(record_set: Any, record: Any, node: Mapping[str, Any], header: Header, *, kept: bool) -> str:
    """«Рождение № 1, 1900. Метрическая книга, Церковь»; with no archive to keep it (`kept` false) the shelfmark
    after it, which has no `CALN` to be."""
    head = entry_of(record, node)
    number = number_of(node)
    if number:
        head = f"{head} {vocabulary.word('source.number', number=number)}"
    year = year_of(record_set, record)
    first = ", ".join([head, *([str(year)] if year is not None else [])])
    book = ", ".join(t for t in (book_of(record_set, record, node), _text(getattr(record_set, "church", None)))
                     if t)
    parts = [first, book]
    if not kept:
        parts.append(header.shelfmark())
    return ". ".join(p for p in parts if p)


def page_of(page: str | None, node: Mapping[str, Any]) -> str:
    """«л. 12об, № 34»: the leaf and the number the record carries, each left out where it has none."""
    pieces = []
    if _text(page):
        pieces.append(vocabulary.word("page.leaf", leaf=_text(page)))
    number = number_of(node)
    if number:
        pieces.append(vocabulary.word("page.number", number=number))
    return ", ".join(pieces)


def written_name(node: Mapping[str, Any] | None) -> str:
    """A persona's name as the record wrote it — never the modern form, which may hold what the DSL inherited;
    "" where the record wrote none."""
    written: Mapping[str, Any] = (node or {}).get("written") or {}
    pieces: list[str] = []
    for key in ("given", "patronymic", "surname"):
        group = written.get(key)
        if isinstance(group, Mapping) and not (key == "surname" and group.get("in_book") is False):
            pieces.append(_text(group.get("original")))
    return " ".join(p for p in pieces if p)


def role_of(node: Mapping[str, Any] | None) -> str:
    """A persona's role in the entry, for its text: the vocabulary's word, a roll's member by the roll's own."""
    node = node or {}
    if node.get("role") == "member":
        link: Mapping[str, Any] = (node.get("link") or {}).get("written") or {}
        member_role = _member_role(_text(link.get("role")))
        if member_role:
            return member_role
    key = f"role.{_text(node.get('role'))}"
    return vocabulary.word(key if vocabulary.known(key) else "role.other")


def _member_role(role_code: str) -> str:
    """A roll member's role as the roll writes it («хозяин», «внук»): the DSL's own word for the code."""
    member = CensusRole.__members__.get(role_code.upper()) if role_code else None
    return str(member.value) if member is not None else ""


def entry_text(personas: Sequence[Persona], assertions: Sequence[Assertion],
               nodes: Mapping[str, Mapping[str, Any]], *, reconstructed: Collection[Persona] = ()) -> str:
    """One line per persona of the entry, in its order: «роль: имя, сословие, место», in the forms the record
    wrote; a member the book does not name is marked so."""
    lines: list[str] = []
    for persona in personas:
        about = [a for a in assertions if a.subject == persona]
        node = nodes.get(persona.id)
        role = role_of(node)
        status = next((a.status for a in about if isinstance(a, Titled)), "")
        place = next((a.place for a in about if isinstance(a, ResidedIn)), "")
        name = written_name(node) or vocabulary.word("text.nameless")
        line = f"{role}: " + ", ".join(t for t in (name, "" if status == role else status, place) if t)
        if persona in reconstructed:
            line = f"{line} ({vocabulary.word('reconstructed')})"
        lines.append(line)
    return "\n".join(lines)


def source_of(record_id: str, record_set: Any, record: Any, node: Mapping[str, Any], *, text: str,
              notes: Sequence[str], shared: Sequence[str] = ()) -> Source:
    """The record as one source: title, repository and call number, text, notes (a card's catalog address first),
    its r1 id."""
    header = header_of(record_set, record)
    kept = bool(header.archive)
    return Source(key=record_id, title=title_of(record_set, record, node, header, kept=kept),
                  repository=header.archive if kept else None,
                  call_number=header.shelfmark() if kept else "",
                  text=text, notes=tuple(Note(n) for n in (header.locator, *notes) if n),
                  ids=(ExternalId(record_id, ID_TYPE),),
                  shared=tuple(shared))


def citation_of(basis: Basis | None, *, source: str, page: str, draft: bool, reconstructed: bool = False,
                notes: Sequence[str] = ()) -> Citation:
    """How a fact cites its record: the leaf, the `QUAY` of its basis — 0 for a draft and 1 for a member the book
    does not name, each with its note (a draft's member the book does not name: 0, with both) — and the notes the
    fact carries (a person's comment, an age)."""
    marks: list[str] = []
    if draft:
        marks.append(vocabulary.word("draft"))
    if reconstructed:
        marks.append(vocabulary.word("reconstructed"))
    if draft:
        quality = 0
    elif reconstructed:
        quality = 1
    else:
        quality = quality_of(basis) if basis is not None else 3
    return Citation(source=source, page=page, quality=quality,
                    notes=tuple(Note(n) for n in (*marks, *notes) if n))
