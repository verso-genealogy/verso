"""The model of a village's person folds: which mentions of the records are one person.

A *mention* is a persona of the records JSON, named by its `r1` id (`r1:…/birth/m12/father`), with the
*slug* its author read off the record — the person's name as the plugin spells it (`ivan_petrovich_brjukvin`).
The slug guards the id: a record inserted before a folded one moves the counted part of an id (`m13` →
`m13~2`, `relative2` → `relative3`), and the id then names another persona, whose slug differs; the load
refuses that rather than follow the shift. An *implied* mention (`Implied`) is a person a record implies but
does not write — a household's head the roll leaves out —: its record, the role, and the slug of the
record's first written person, which guards it the same way.

A *person* is one or more mentions under an id its author chooses, unique in the village, with an opaque bag
of *options* — what the plugin's vocabulary says of the person (its name forms, researched facts) —, which the
core keeps and never reads. A person whose mentions are all implied is *derived*. *Different* says that some
mentions (or persons) are not one person, whatever a discovery channel later suggests.

Everything here is a frozen value; `verso.core.folds.load` builds it from a village's `persons/*.py`, checks it
against the records, and `verso.core.folds.identity` answers from it.
"""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from types import MappingProxyType

from verso.core.messages import t
from verso.core.records.ids import ID_SCHEME


@dataclass(frozen=True, slots=True, order=True)
class Site:
    """Where a call was written: a path as the author reads it (`persons/brjukvin.py`), and its line."""
    path: str
    line: int

    def __str__(self) -> str:
        return f"{self.path}:{self.line}"


class FoldError(ValueError):
    """What is wrong with a fold, and where it was written: `str()` is `<path>:<line>: <message>`."""

    def __init__(self, site: Site | None, message: object) -> None:
        super().__init__(site, message)
        self.site = site
        self.message = message

    def __str__(self) -> str:
        return f"{self.site}: {self.message}" if self.site is not None else str(self.message)


class FoldErrors(FoldError):
    """Every error of one load, sorted by site: a fold is checked whole, never stopped at its first error."""

    def __init__(self, errors: list[FoldError]) -> None:
        ordered = tuple(sorted(errors, key=_site_key))
        super().__init__(None, "\n".join(str(e) for e in ordered))
        self.errors = ordered


def _site_key(error: FoldError) -> tuple[str, int, str]:
    site = error.site
    return (site.path, site.line, str(error.message)) if site is not None else ("", 0, str(error.message))


def _check_id(value: object, site: Site | None, *, persona: bool) -> None:
    """An id of rule r1 naming a persona (`persona`) or a record: its segments counted as `ids.parse` reads them —
    a year where the third is all digits —, without parsing it, which a load of thousands of mentions pays for."""
    if not isinstance(value, str) or not value.startswith(f"{ID_SCHEME}:"):
        raise FoldError(site, t("folds.model.scheme", id=repr(value), scheme=ID_SCHEME))
    segments = value[len(ID_SCHEME) + 1:].split("/")
    if len(segments) < 4 or not all(segments):
        raise FoldError(site, t("folds.model.not_an_id", id=value))
    record_length = 5 if segments[2].isdigit() else 4
    if len(segments) != record_length + persona:
        raise FoldError(site, t("folds.model.not_a_persona", id=value) if persona
                        else t("folds.model.not_a_record", id=value))


def _is_word(value: object) -> bool:
    """A non-empty string without spaces — what a DSL file passed, checked as written."""
    return isinstance(value, str) and bool(value) and not any(c.isspace() for c in value)


def _check_slug(value: object, site: Site | None) -> None:
    if not _is_word(value):
        raise FoldError(site, t("folds.model.slug", slug=repr(value)))


@dataclass(frozen=True, slots=True)
class Mention:
    """A persona of the records, by its `r1` id, and the slug written beside it."""
    id: str
    slug: str
    site: Site | None = field(default=None, compare=False)

    def __post_init__(self) -> None:
        _check_id(self.id, self.site, persona=True)
        _check_slug(self.slug, self.site)


@dataclass(frozen=True, slots=True)
class Implied:
    """A person a record implies but does not write: the record's `r1` id, the role the plugin says the record
    implies (`head`), and `pin` — the slug of the record's first written person, which guards the id."""
    record: str
    role: str
    pin: str
    site: Site | None = field(default=None, compare=False)

    def __post_init__(self) -> None:
        _check_id(self.record, self.site, persona=False)
        if not (_is_word(self.role) and self.role.isidentifier()):
            raise FoldError(self.site, t("folds.model.role", role=repr(self.role)))
        _check_slug(self.pin, self.site)

    @property
    def key(self) -> tuple[str, str]:
        return (self.record, self.role)


@dataclass(frozen=True, slots=True)
class Person:
    """One person: an id unique in the village, one mention or more, and the plugin's options (opaque here)."""
    id: str
    mentions: tuple[Mention | Implied, ...]
    options: Mapping[str, object] = field(default_factory=lambda: MappingProxyType({}), compare=False)
    site: Site | None = field(default=None, compare=False)

    def __post_init__(self) -> None:
        if not _is_word(self.id):
            raise FoldError(self.site, t("folds.model.person_id", id=repr(self.id)))
        if not self.mentions:
            raise FoldError(self.site, t("folds.model.no_mentions", id=self.id))
        for m in self.mentions:
            if not isinstance(m, Mention | Implied):  # pyright: ignore[reportUnnecessaryIsInstance] — as written
                raise FoldError(self.site, t("folds.model.not_a_mention", id=self.id, value=repr(m)))
        object.__setattr__(self, "mentions", tuple(self.mentions))
        object.__setattr__(self, "options", MappingProxyType(dict(self.options)))

    @property
    def derived(self) -> bool:
        """Whether every mention is implied: a person no record writes."""
        return all(isinstance(m, Implied) for m in self.mentions)


@dataclass(frozen=True, slots=True)
class Different:
    """Mentions or persons (by id) that are not one person: no channel may suggest folding them."""
    items: tuple[Mention | str, ...]
    site: Site | None = field(default=None, compare=False)

    def __post_init__(self) -> None:
        if len(self.items) < 2:
            raise FoldError(self.site, t("folds.model.different_one"))
        for item in self.items:
            if not isinstance(item, Mention | str) or not item:  # pyright: ignore[reportUnnecessaryIsInstance]
                raise FoldError(self.site, t("folds.model.different_item", value=repr(item)))
        object.__setattr__(self, "items", tuple(self.items))


@dataclass(frozen=True, slots=True)
class Folds:
    """A village's folds, in the order they were written (files by name, calls in file order)."""
    village: str
    persons: tuple[Person, ...] = ()
    different: tuple[Different, ...] = ()
