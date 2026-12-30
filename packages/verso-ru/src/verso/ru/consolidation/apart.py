"""What the folds say of two people, or of one, as the discovery channels and the checks hear it.

`different(…)` in a village's `persons/*.py` records an answer already given: these mentions, or persons, are two
people. A channel that proposes them again asks the same question for ever, so each one asks here first
(`said_apart`), of the names it knows people by — the res_name an appearance is minted as, or a canonical's.

An answer reaches the whole fold: a mention kept apart from another keeps the persons they are folded into apart
(`verso.core.folds.identity.Identity.apart`). A village whose folds say no `different(…)` costs nothing and hears
nothing: its reports are what they were. The other answer, that the records of one person are known to disagree, is
heard by the checks of the facts (`said_known`).
"""
from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping
from itertools import combinations
from pathlib import Path
from typing import Any

from verso.core.folds.identity import Identity
from verso.core.folds.index import IdIndex
from verso.core.folds.load import fold_files, read_folds
from verso.core.folds.model import FoldErrors, Folds
from verso.core.pipeline import records
from verso.ru.facts.identity import IdentityKey
from verso.ru.facts.known import Known, known_of
from verso.ru.facts.model import AssertionSet
from verso.ru.folds.calls import options_of
from verso.ru.messages import t

#: Whether the folds keep two people apart, each by a res_name or a person's id.
Apart = Callable[[str, str], bool]


def nobody(_a: str, _b: str) -> bool:
    """Nothing said: no two people are kept apart."""
    return False


def village_folds(village: Path) -> Folds:
    """The village's folds, from its files or the records export, read and not checked against the records: the
    translation a channel stands on has checked them."""
    if records.root() is not None:
        return records.read_persons(village) or Folds(village.name)
    if not fold_files(village):
        return Folds(village.name)
    folds, errors = read_folds(village)
    if errors:
        raise FoldErrors(errors)
    return folds


def says_apart(village: Path) -> bool:
    """Whether the village's folds hold a `different(…)`."""
    return bool(village_folds(village).different)


def apart_by(identity: Identity, personas: Mapping[str, Iterable[str]]) -> Apart:
    """`identity`'s answer asked by res_name: `personas` are the ids of the appearances each res_name stands for; a
    person's id is asked as it is."""
    def keys(name: str) -> tuple[str, ...]:
        return (name,) if identity.person(name) is not None else tuple(personas.get(name, ()))

    def apart(a: str, b: str) -> bool:
        return any(identity.apart(x, y) for x in keys(a) for y in keys(b))
    return apart


def said_apart(village: Path, personas: Callable[[], Mapping[str, Iterable[str]]]) -> Apart:
    """What the village's folds keep apart; `personas` is asked only where they keep something."""
    folds = village_folds(village)
    if not folds.different:
        return nobody
    return apart_by(Identity(folds, IdIndex({})), personas())


def said_known(village: Path, facts: AssertionSet, identity: Any) -> Known:
    """The disagreements between records that the village's folds say are known (`accepted=[Accepted(…)]`), as the
    checks asked of `facts` hear them."""
    return known_of(((a.check, a.mentions, a.why) for p in village_folds(village).persons for a in options_of(p).accepted),
                    facts, identity)


def some_apart(names: Iterable[str], apart: Apart) -> str:
    """What a finding of three people or more, two of them kept apart, says of those two: the finding stands for the
    others. Empty where no two are kept apart."""
    told = [f"{a} ≠ {b}" for a, b in combinations(sorted(set(names)), 2) if apart(a, b)]
    return str(t("consolidation.some_apart", pairs=", ".join(told))) if told else ""


def apart_keys(apart: Apart) -> Callable[[IdentityKey, IdentityKey], bool]:
    """The same answer asked by the facts bridge's keys (`consolidated_identity`), as `checks.reconcile` asks it."""
    from verso.ru.facts.projection import canonical_name

    def keyed(a: IdentityKey, b: IdentityKey) -> bool:
        one, other = canonical_name(a), canonical_name(b)
        return one is not None and other is not None and apart(one, other)
    return keyed


def minted_personas(gen: Any, ids: Any) -> dict[str, list[str]]:
    """The appearances each res_name of a finished translation stands for (`fold_writer.minted_map`)."""
    from verso.ru.consolidation.fold_writer import minted_map
    return minted_map(gen, ids).personas


def canonical_personas(facts: AssertionSet, identity: Any) -> dict[str, list[str]]:
    """The appearances each canonical stands for, as the facts bridge places them (`consolidated_identity`)."""
    from verso.ru.facts.projection import canonical_name
    out: dict[str, list[str]] = {}
    for record in facts.records():
        key_of = identity(record)
        for persona in dict.fromkeys(a.subject for a in record.assertions):
            name = canonical_name(key_of(persona))
            if name is not None:
                out.setdefault(name, []).append(persona.id)
    return out
