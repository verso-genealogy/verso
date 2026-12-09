"""The calls a fold file makes, in their neutral form: a plugin's facade gives them (ru: `verso.ru.dsl.persons`),
and may wrap `person` to check its options. Each call takes the line it was written on (`load.site`); `person`
and `different` register with the load running (`load.collector`), and outside a load only build the value.
"""
from __future__ import annotations

from verso.core.folds.load import collector, site
from verso.core.folds.model import Different, Implied, Mention, Person


def mention(id: str, slug: str) -> Mention:
    """A persona of the records by its `r1` id, and its slug as the record gives it."""
    return Mention(id, slug, site())


def implied(record: str, role: str, pin: str) -> Implied:
    """A person a record implies without writing: the record's `r1` id, the role, and the record's first
    written person's slug."""
    return Implied(record, role, pin, site())


def person(id: str, *mentions: Mention | Implied, **options: object) -> Person:
    """One person: its id, unique in the village, its mentions, and what the plugin's options say of it."""
    p = Person(id, tuple(mentions), options, site())
    c = collector()
    if c is not None:
        c.persons.append(p)
    return p


def different(*items: Mention | str) -> Different:
    """Mentions or persons (by id) that are not one person."""
    d = Different(tuple(items), site())
    c = collector()
    if c is not None:
        c.different.append(d)
    return d
