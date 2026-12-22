"""Ids of records v1, rule r1: a record named as it is cited, not where it lies.

    r1:<village>/<fund>-<inventory>-<case>[;<part>][/<year>]/<kind>/<number>[~k][/<role><slot>]
    r1:<village>/card/<criminal|wwi|wwii>/<catalog address key>[~k][/person]

The village is the record set's — the book's parish, not the corpus directory; the
shelfmark the record's own where it states one (`page(case=…)`), else the book's; the
part a roll's `archive_suffix` less the shelfmark, which tells the rolls of one case and
year apart; the year the book's, left out where its set states none. The number is
cited with the sex where the book numbers the sexes apart (`m12`, `f23`). A key the
village has met already takes `~2`, `~3` in export order — a scribe repeats numbers —
and a record without a number always counts (`_1`, `m_2`). A record that states a tag (`tag=`) is cited by it
instead and counts nothing: `m1~февр`, `m_a`; so a group of repeats whose first record states none and the rest
each its own tag holds every id when a record that states its own is inserted (В3) — one inserted untagged takes
the first place's id if it stands first, and the record that stood there is counted `~2`: the record put in states
the tag (REP001 says so). A tag is named once in a group: a second is refused (FormatError). A tag is short text: none of `%`, `/`, `~`, `;`,
a space, not all digits (a count's `~2` is never a tag's), in NFC. A segment is in NFC and escapes `%`, `/`, `~` and `;`.

So an id moves when the reading of a number, a sex, a shelfmark or a book's year is
corrected, and never on a corrected name. What is counted rather than cited moves with
the order it is counted in — years, files by name, records in file order: a repeat's
`~k` when another repeat of its key comes to stand before it (inserted, moved in its
file, its file renamed), and a numberless record's `_k` when another numberless record
of its book does. A record inserted or moved anywhere else, or a file renamed, moves no
other id. `r1` is the version of this RULE, not of the schema; a new rule is `r2`.

A document — a record set — is named by its book, `~k` from the second set of one book on; a set that states a
tag is `<book>~<tag>`, and counts nothing. A village's sets of
cards state no year: each takes its file's directory (`card/1941/cards`), and is counted among its year's alone.

The records export (`verso.core.pipeline.records`) and the facts layer (`verso.ru.pipeline.facts`)
count with one walk (`walk`, `RecordIds`), so a persona of `facts.jsonl` is the persona
of the records JSON, byte for byte.

What a record is cited by is the plugin's: its `Citation` — the book (`book_key`), the
number (`entry_token`), the principal people and how a person is written — is
`plugins.dsl().cite`, the Russian books' `verso.ru.records.cite.R1`. The core spells, counts
and parses; `parse` reads a year where the third segment is all digits (a card's is its kind).
"""
from __future__ import annotations

import re
import unicodedata
from collections import Counter
from collections.abc import Iterator, Mapping
from dataclasses import dataclass, replace
from typing import Any, NamedTuple, Protocol

from verso.core import plugins
from verso.core.messages import t
from verso.core.records import FormatError

ID_SCHEME = "r1"
_YEAR_DIRECTORY = re.compile(r"[1-9][0-9]{3}")     # a year's directory, its digits the year itself (`1941`)

_ESCAPES = (("%", "%25"), ("/", "%2F"), ("~", "%7E"), (";", "%3B"))


def escape(segment: str) -> str:
    """A segment of an id: in NFC (Terraform reads its addresses' keys so, `verso.core.targets.geni.address`), with
    `%`, `/`, `~` and `;` escaped."""
    segment = unicodedata.normalize("NFC", segment)
    for raw, escaped in _ESCAPES:
        segment = segment.replace(raw, escaped)
    return segment


def unescape(segment: str) -> str:
    for raw, escaped in reversed(_ESCAPES):
        segment = segment.replace(escaped, raw)
    return segment


@dataclass(frozen=True)
class BookKey:
    village: str
    shelfmark: str
    part: str | None
    year: int | None
    kind: str

    def __str__(self) -> str:
        book = escape(self.shelfmark) + (f";{escape(self.part)}" if self.part else "")
        year = [] if self.year is None else [str(self.year)]
        return f"{ID_SCHEME}:" + "/".join([escape(self.village), book, *year, escape(self.kind)])


class Token(NamedTuple):
    prefix: str        # the sex where the book numbers the sexes apart, else ""
    number: str        # "" for a record without a number


_TAG_FORBIDDEN = re.compile(r"[%/~;\s]")


def check_tag(tag: object) -> str | None:
    """A record's or a set's tag as its id takes it, or FormatError: short text without `%`, `/`, `~`, `;`, a
    space or a character that shows nothing (a control, a format character: U+200B, U+00AD — two tags that read
    alike are one), not all digits (a counted repeat's `~2`), in NFC. None is no tag."""
    if tag is None:
        return None
    if (not isinstance(tag, str) or not tag or _TAG_FORBIDDEN.search(tag) or tag.isdigit()
            or any(unicodedata.category(ch)[0] in "CZ" for ch in tag)
            or unicodedata.normalize("NFC", tag) != tag):
        raise FormatError(t("records.ids.bad_tag", tag=repr(tag)))
    return tag


class Citation(Protocol):
    """What a plugin's records are cited by, for rule r1."""

    def book_key(self, record_set: Any, record: Any | None) -> BookKey:
        """The book a record (or, with None, a record set) is cited from."""
        ...

    def entry_token(self, record: Any) -> Token:
        """How the source numbers a record, and the tag it states among its repeats."""
        ...

    def principals(self, record: Any) -> list[Any]:
        """The record's principal people (a child, a couple), any of them None."""
        ...

    def person_label(self, person: Any) -> str:
        """A person as the record writes them."""
        ...


def _cite() -> Citation:
    return plugins.dsl().cite


def book_key(record_set: Any, record: Any = None) -> BookKey:
    """The book a record (or a record set) is cited from: the plugin's citation."""
    return _cite().book_key(record_set, record)


def entry_token(record: Any) -> Token:
    """How the source numbers a record: the plugin's citation."""
    return _cite().entry_token(record)


def entry_tag(record: Any) -> str | None:
    """The tag a record states among the repeats of its number (`tag=`), None where it states none: the plugin's
    citation, where it says (`Citation.entry_tag`; a plugin without the method tags no record). Apart from the
    token, which stays the pair a caller unpacks (`prefix, number = entry_token(record)`)."""
    ask = getattr(_cite(), "entry_tag", None)
    return check_tag(ask(record)) if ask is not None else None


def document_tag(record_set: Any) -> str | None:
    """The tag a record set states among the sets of its book (`tag=`), None where it states none: the plugin's
    citation, where it says (`Citation.document_tag`; a plugin without the method tags no set)."""
    ask = getattr(_cite(), "document_tag", None)
    return check_tag(ask(record_set)) if ask is not None else None


class Ids:
    """The ids of one village: counts each key in the order asked, so a repeat takes `~k`.

    `roles_by_sex` names a persona as the plugin's citation names its role where the village says so
    (`[records] r1_tags` of its village.toml: a godparent `godfather`, `godmother`), else by its slot
    (`godparent1`); the records JSON's `role` and `slot` stay the slot's either way."""

    def __init__(self, *, roles_by_sex: bool = False) -> None:
        self._seen: Counter[tuple[str, str, str]] = Counter()
        self._books: Counter[str] = Counter()
        self._tagged: set[str] = set()
        self._minted: set[str] = set()          # every record id given: two numbers spelled alike would meet
        self.roles_by_sex = roles_by_sex

    def _once(self, id_: str) -> str:
        """A tagged id, refused (FormatError) the second time it is asked: one tag twice in a group would cite two
        records alike."""
        if id_ in self._tagged:
            raise FormatError(t("records.ids.same_tag", id=id_))
        self._tagged.add(id_)
        return id_

    def persona(self, record: Any, record_id: str, role: str, slot: int | None) -> str:
        """A persona's id: the record's with its role (`persona_id`), named by sex where the village says so."""
        if self.roles_by_sex:
            role, slot = persona_role(record, role, slot)
        return persona_id(record_id, role, slot)

    def record_id(self, book: BookKey, token: tuple[str, str] | Token, tag: str | None = None) -> str:
        """A record's id: cited by its `tag` where it states one, else counted as the next of its key."""
        prefix, number = token
        tag = check_tag(tag)
        if tag is not None:                     # cited by its tag, counted not at all
            if not number:
                return self._mint(self._once(f"{book}/{escape(prefix)}_{escape(tag)}"))
            return self._mint(self._once(f"{book}/{escape(prefix + number)}~{escape(tag)}"))
        n = self._seen[(str(book), prefix, number)] = self._seen[(str(book), prefix, number)] + 1
        if not number:
            return self._mint(f"{book}/{escape(prefix)}_{n}")
        return self._mint(f"{book}/{escape(prefix + number)}" + ("" if n == 1 else f"~{n}"))

    def _mint(self, id_: str) -> str:
        """A record's id, refused (FormatError) when another record took it: the key counts a number as written,
        the id spells it — `_` is no escape (a number `_1`, the first numberless), a sex is folded into the number
        (`m` + `12`, `m12`), and a number is in NFC."""
        if id_ in self._minted:
            raise FormatError(t("records.ids.same_id", id=id_))
        self._minted.add(id_)
        return id_

    def of(self, record_set: Any, record: Any) -> str:
        """A record's id, counted as the next of its key."""
        return self.record_id(book_key(record_set, record), entry_token(record), entry_tag(record))

    def document_id(self, book: BookKey, file: str | None = None, tag: str | None = None) -> str:
        """A record set's id: its book's, `~k` from the second set of the book on. A book that states no year
        (a village's cards) takes the year of its file's directory (`file`, as the records JSON writes it:
        `1941/…py`), so a set is counted among the sets of its year alone, and an export of some of the years
        numbers a set as the export of the whole village does."""
        directory, _, name = (file or "").partition("/")
        # The file first: a caller that names none may hand a book it knows only by its id (verso-app's `_BookOf`).
        if name and _YEAR_DIRECTORY.fullmatch(directory) and book.year is None:
            book = replace(book, year=int(directory))
        stated = check_tag(tag)
        if stated is not None:                  # a set that states its tag counts nothing
            return self._once(f"{book}~{escape(stated)}")
        n = self._books[str(book)] = self._books[str(book)] + 1
        return str(book) + ("" if n == 1 else f"~{n}")


def records_of(record_set: Any) -> list[Any]:
    """A record set's records, in its book's order: the list its kind names (`RecordKind.records`)."""
    kind = plugins.kind_of(record_set)
    assert kind is not None, type(record_set).__name__
    return list(getattr(record_set, kind.records))


def walk(namespace: Mapping[str, object]) -> Iterator[tuple[Any, Any]]:
    """(record set, record) for every record one DSL file binds, in the records export's
    order: the record sets as the module binds them, an alias once, each one's records in
    its book's order. Whatever else the namespace holds is passed over."""
    seen: set[int] = set()
    for value in namespace.values():
        if plugins.kind_of(value) is None or id(value) in seen:
            continue
        seen.add(id(value))
        for record in records_of(value):
            yield value, record


class RecordIds:
    """The id of every record walked, asked by the record itself.

    One per village, given its files in the export's order (`verso.core.pipeline.load.
    village_modules`: years, then files by name) — so a repeated number takes the `~k` the
    records JSON gives it. Held records count as the export counts them: an id does not
    move when a draft is read. Fewer files walked (one file, as Verso reads) count their
    repeats among themselves alone."""

    def __init__(self, *, roles_by_sex: bool = False) -> None:
        self._ids = Ids(roles_by_sex=roles_by_sex)
        self._of: dict[int, tuple[object, str]] = {}
        # The record sets walked, in the export's order, with the file each was read from: a set's id
        # (`document`) is counted from them when first asked.
        self._sets: list[tuple[object, str | None]] = []
        self._names: dict[int, str] = {}         # a set → the name its file binds it to first
        self._documents: dict[int, tuple[object, str]] | None = None
        self._uncounted: dict[str, object] = {}  # a book's uncounted set id → the set that holds it
        self._first: dict[tuple[str, str, str], object] = {}    # a record's key → its first untagged record
        self._counted: list[tuple[object, object]] = []         # (a counted record, the first of its key)
        self._walked: dict[str | None, list[tuple[object, object]]] = {}   # a file → its (set, record), walked
        self._file_of: dict[int, str | None] = {}                           # a record → the file it was walked from

    @classmethod
    def for_village(cls, village_dir: Any) -> RecordIds:
        """The ids of the village at `village_dir`, its personas named as its village.toml says (`[records]
        r1_tags`); a directory without one names them by the slot."""
        from verso.core.corpus_data import village
        return cls(roles_by_sex=village(village_dir).r1_tags)

    @property
    def roles_by_sex(self) -> bool:
        return self._ids.roles_by_sex

    def reset(self) -> None:
        """Forget every record walked, as a new `RecordIds` of the same naming: a translation made again walks its
        files again (new records of the same files), and counts them from the start."""
        self.__init__(roles_by_sex=self.roles_by_sex)

    def persona(self, record: object, role: str, slot: int | None) -> str:
        """The id of a persona of a counted record: its id with the persona's role (`Ids.persona`)."""
        return self._ids.persona(record, self(record), role, slot)

    def walk(self, namespace: Mapping[str, object], file: str | None = None) -> None:
        """Count one DSL file's records (`walk`), after those walked before; `file` is the file's path in its
        village as the records JSON writes it (`1941/…py`), which a set's id may need (`document`)."""
        seen: set[int] = set()
        for name, value in namespace.items():     # the export's documents: every set, an alias once
            if plugins.kind_of(value) is not None and id(value) not in seen:
                seen.add(id(value))
                self._sets.append((value, file))
                self._names.setdefault(id(value), name)
        self._documents = None
        walked = self._walked.setdefault(file, [])
        for record_set, record in walk(namespace):
            self._of[id(record)] = (record, self._ids.of(record_set, record))
            walked.append((record_set, record))
            self._file_of[id(record)] = file
            if entry_tag(record) is None:
                prefix, number = entry_token(record)
                first = self._first.setdefault((str(book_key(record_set, record)), prefix, number), record)
                if first is not record:
                    self._counted.append((record, first))

    def document(self, record_set: object) -> str:
        """The id of a record set walked, as the records JSON names its document (`Ids.document_id`): counted among
        the sets of its book in the order walked. A set this walk did not see is a KeyError."""
        return self._document(record_set)[1]

    def _document(self, record_set: object) -> tuple[object, str]:
        if self._documents is None:
            ids = Ids()
            self._documents = {id(s): (s, ids.document_id(book_key(s), file, document_tag(s)))
                               for s, file in self._sets}
            self._uncounted = {}
            for s, _file in self._sets:
                if document_tag(s) is None:
                    self._uncounted.setdefault(self._documents[id(s)][1], s)
        held = self._documents.get(id(record_set))
        if held is None or held[0] is not record_set:
            raise KeyError(str(t("records.ids.not_counted", cls=type(record_set).__name__)))
        return held

    def counted_after(self, record_set: object) -> object | None:
        """The set whose id a set's counted id (`~k`: an untagged set of a book after its first) was counted after:
        the book's first untagged set, which holds the book's id; None for a tagged set and the first. A set this
        walk did not see is a KeyError."""
        _, id_ = self._document(record_set)
        if document_tag(record_set) is not None:
            return None
        first = self._uncounted.get(id_.rpartition("~")[0]) if "~" in id_ else None
        return first if first is not record_set else None

    def counted(self) -> list[tuple[object, object]]:
        """Every record walked whose id is counted — an untagged record after the first of its key (`~k`, a
        numberless record's `_k`, k ≥ 2), which moves when a record of its key is inserted before it — with the
        record that holds the first of its key, in the order walked."""
        return list(self._counted)

    def walked(self, record: object) -> tuple[str | None, list[tuple[object, object]]]:
        """The file a record was walked from (as `walk` was given it) and every (set, record) of that file, in the
        order walked; (None, []) for a record not walked."""
        held = self._of.get(id(record))
        if held is None or held[0] is not record or id(record) not in self._file_of:
            return None, []
        file = self._file_of[id(record)]
        return file, list(self._walked[file])

    def site(self, record_set: object) -> tuple[str | None, str | None]:
        """Where a walked set is written: its file in its village (as `walk` was given it) and the name the file binds
        it to; (None, None) for a set this walk did not see."""
        file = next((f for s, f in self._sets if s is record_set), None)
        return file, self._names.get(id(record_set))

    def records(self) -> list[tuple[object, str]]:
        """Every record walked, with its id, in the order walked."""
        return [held for held in self._of.values()]

    def __call__(self, record: object) -> str:
        held = self._of.get(id(record))
        if held is None or held[0] is not record:
            raise KeyError(str(t("records.ids.not_counted", cls=type(record).__name__)))
        return held[1]

    def __len__(self) -> int:
        return len(self._of)


def persona_id(record_id: str, role: str, slot: int | None) -> str:
    return f"{record_id}/{escape(role)}{'' if slot is None else slot}"


def persona_role(record: Any, role: str, slot: int | None) -> tuple[str, int | None]:
    """A persona's role and number as its id spells them where the village names roles by sex: the plugin's
    citation (`Citation.persona_role`; a plugin without the method, and a role it does not rename, keep the
    slot's)."""
    ask = getattr(_cite(), "persona_role", None)
    return ask(record, role, slot) if ask is not None else (role, slot)


@dataclass(frozen=True)
class ParsedId:
    scheme: str
    village: str
    shelfmark: str
    part: str | None
    year: int | None
    kind: str
    token: str | None
    repeat: str | None          # a counted repeat's number (`"2"`) or a record's tag (`"февр"`)
    persona: str | None


def parse(id_: str) -> ParsedId:
    """An id back into its parts; refuses another rule."""
    scheme, _, rest = id_.partition(":")
    if scheme != ID_SCHEME:
        raise ValueError(str(t("records.ids.unknown_scheme", scheme=scheme, known=ID_SCHEME)))
    segments = rest.split("/")
    malformed = ValueError(str(t("records.ids.malformed", id=id_, scheme=ID_SCHEME)))
    if len(segments) < 3:
        raise malformed
    village, book = segments[0], segments[1]
    shelfmark, _, part = book.partition(";")
    if re.fullmatch(r"[0-9]+", segments[2]):
        year, tail = int(segments[2]), segments[3:]
    else:                                 # a book whose set states no year (a card's is its kind)
        year, tail = None, segments[2:]
    if not 1 <= len(tail) <= 3 or not all(tail):
        raise malformed
    kind_seg, token_seg, persona = tail[0], (tail[1] if len(tail) > 1 else None), (tail[2] if len(tail) > 2 else None)
    kind, repeat = _repeat(kind_seg, malformed) if token_seg is None else (unescape(kind_seg), None)
    token = None
    if token_seg is not None:             # a record's: the kind is the book's, the repeat the token's
        token, repeat = _repeat(token_seg, malformed)
    return ParsedId(scheme, unescape(village), unescape(shelfmark), unescape(part) or None, year,
                    kind, token, repeat, None if persona is None else unescape(persona))


def _repeat(segment: str, malformed: ValueError) -> tuple[str, str | None]:
    """A segment's own text and the repeat after its `~` (a counted `2`, a tag), unescaped; an empty repeat is
    `malformed`. A record set's id takes its repeat on the kind (`Ids.document_id`), a record's on its token."""
    raw, tilde, k = segment.partition("~")
    if tilde and not k:
        raise malformed
    return unescape(raw), (unescape(k) if k else None)


def person_label(person: Any) -> str:
    """A person as the record writes them: the plugin's citation."""
    return _cite().person_label(person)


def record_label(record: Any) -> str:
    """The record's principal people (the plugin's: a child, a couple, the deceased, a
    household's head), each as the record writes them."""
    cite = _cite()
    return " + ".join(label for p in cite.principals(record) if p is not None
                      for label in [cite.person_label(p)] if label)
