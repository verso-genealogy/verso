"""The calls of a fold file (`persons/*.py`), as the facade gives them: the core's `mention`, `implied` and
`different`, and `person` with the four modes of the vocabulary checked when it is called."""
from __future__ import annotations

from collections.abc import Sequence

from verso.core.folds import calls as core
from verso.core.folds.calls import different, implied, mention
from verso.core.folds.load import site
from verso.core.folds.model import FoldError, Implied, Mention, Person
from verso.ru.folds.vocabulary import Accepted, Fact, Known, Name, Options, Reject, options
from verso.ru.messages import t

__all__ = ["different", "implied", "mention", "options_of", "person"]


def person(id: str, *mentions: Mention | Implied, name: Name | None = None,
           reject: Sequence[Reject] = (), known: Sequence[Known] = (), fixed: Sequence[Fact] = (),
           accepted: Sequence[Accepted] = ()) -> Person:
    """One person: its id (unique in the village), its mentions, and what is known of it — `name=` its name
    forms, `reject=` values not its own, `known=` researched facts merged with the records', `fixed=` facts that
    stand above them, `accepted=` the disagreements of its records that are known, each on mentions of this person."""
    checked = options(name, reject, known, fixed, accepted)
    own = {m.id for m in mentions if isinstance(m, Mention)}
    for a in checked.accepted:
        for m in a.mentions:
            if m not in own:
                raise FoldError(site(), t("folds.vocabulary.accepted_elsewhere", id=m, person=id))
    said: dict[str, object] = {"name": checked.name, "reject": checked.reject, "known": checked.known,
                               "fixed": checked.fixed}
    if checked.accepted:
        said["accepted"] = checked.accepted
    return core.person(id, *mentions, **said)


def options_of(p: Person) -> Options:
    """What a person's `person(…)` call said beyond its mentions."""
    o = p.options
    return Options(o.get("name"), o.get("reject", ()), o.get("known", ()), o.get("fixed", ()),  # pyright: ignore[reportArgumentType]
                   o.get("accepted", ()))  # pyright: ignore[reportArgumentType]
