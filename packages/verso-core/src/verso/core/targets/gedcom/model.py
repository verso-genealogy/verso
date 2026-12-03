"""The GEDCOM file as data: language-neutral, standard-neutral, frozen.

Objects refer to each other by *key* (any string the caller chooses, unique per kind); the
pointers (`@I1@`…) are numbered by `xref.Pointers` in the order of the `Gedcom`'s tuples.
"""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Literal

from verso.core.targets.gedcom.date import Date


@dataclass(frozen=True)
class ExternalId:
    value: str
    type_uri: str


@dataclass(frozen=True)
class Place:
    name: str
    lat: float | None = None
    lon: float | None = None


@dataclass(frozen=True)
class Note:
    text: str


@dataclass(frozen=True)
class SharedNote:
    key: str
    text: str


@dataclass(frozen=True)
class Citation:
    source: str  # a Source.key
    page: str = ""
    quality: int | None = None
    notes: tuple[Note, ...] = ()
    shared: tuple[str, ...] = ()  # keys of SharedNote


@dataclass(frozen=True)
class Association:
    role: Literal["GODP", "WITN", "OFFICIATOR", "OTHER"]
    target: str | None  # an Individual.key; None = a void pointer (`phrase` names it)
    phrase: str = ""
    role_phrase: str = ""  # the word under `ROLE OTHER` (7) and the `RELA` value (5.5.1)
    # 5.5.1 only: the individuals whose INDI carries the association when it sits on a family
    # event (empty = each partner). Ignored by 7, where it stays under the event once.
    holders: tuple[str, ...] = ()


@dataclass(frozen=True)
class Age:
    text: str  # "45y"-style, or a phrase
    holder: Literal["HUSB", "WIFE"] | None = None
    # 5.5.1 only: the note that stands for an age its grammar cannot state, in the caller's words (whose age it is);
    # "" = the text itself. 7 keeps the text as the age's PHRASE under its holder.
    note: str = ""


@dataclass(frozen=True)
class Event:
    tag: str  # BIRT CHR DEAT BURI CENS RESI EVEN CAST MARR DIV
    type: str = ""
    date: Date | None = None
    place: Place | None = None
    value: str = ""
    cause: str = ""  # CAUS: what the event was caused by (a death's cause)
    ages: tuple[Age, ...] = ()
    associations: tuple[Association, ...] = ()
    citations: tuple[Citation, ...] = ()
    notes: tuple[Note, ...] = ()


@dataclass(frozen=True)
class Name:
    given: str
    surname: str
    patronymic: str = ""
    birth_surname: str = ""
    primary: bool = True
    phrase: str = ""


@dataclass(frozen=True)
class Individual:
    key: str
    names: tuple[Name, ...]
    sex: Literal["M", "F", "U"]
    events: tuple[Event, ...] = ()
    associations: tuple[Association, ...] = ()
    citations: tuple[Citation, ...] = ()
    notes: tuple[Note, ...] = ()
    ids: tuple[ExternalId, ...] = ()


@dataclass(frozen=True)
class Child:
    key: str
    pedigree: Literal["BIRTH", "FOSTER"] = "BIRTH"


@dataclass(frozen=True)
class Family:
    key: str
    partners: tuple[str, ...]
    children: tuple[Child, ...] = ()
    events: tuple[Event, ...] = ()
    citations: tuple[Citation, ...] = ()


@dataclass(frozen=True)
class Repository:
    key: str
    name: str


@dataclass(frozen=True)
class Source:
    key: str
    title: str
    repository: str | None = None
    call_number: str = ""
    text: str = ""
    notes: tuple[Note, ...] = ()
    ids: tuple[ExternalId, ...] = ()
    shared: tuple[str, ...] = ()  # keys of SharedNote


@dataclass(frozen=True)
class Gedcom:
    submitter: str
    individuals: tuple[Individual, ...]
    families: tuple[Family, ...]
    sources: tuple[Source, ...]
    repositories: tuple[Repository, ...]
    notes: tuple[SharedNote, ...]
    extensions: Mapping[str, str]  # tag -> URI, for HEAD.SCHMA
