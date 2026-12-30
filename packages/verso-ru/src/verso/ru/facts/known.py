"""The disagreements of a person's records that their folds say are known, as the checks hear them.

`accepted=[Accepted("born", "r1:…", "r1:…")]` in a `person(…)` answers a check: these records disagree in that point,
and it is one person all the same. A check that finds a disagreement asks here first (`Known`), and one that is
answered is no finding.

An answer is of the records it names. It holds for two of them, or for more, and not for a third record that says the
same thing against them: that one nobody has looked at. One case more: two fathers' names that were each answered
against a third record are known to differ from each other too, and so on from answer to answer (`_IN_A_CHAIN`): the page
tells each name against one of the others, and which one changes as records are read. It is not so of the other checks:
a death that comes before two births says nothing of the births.

An answer is of one person: two records may hold a father and his son, and what is known of the one says nothing of the
other. An answer may name a record the facts leave out, one that nobody has proofread: it is an answer all the same.
"""
from __future__ import annotations

from collections.abc import Collection, Iterable, Mapping, Sequence
from typing import Protocol

from verso.ru.facts.identity import Identity, IdentityKey
from verso.ru.facts.model import AssertionSet, Citation

__all__ = ["Answer", "Known", "answers_to", "known_of", "nothing_known"]

#: An answer: the check's code, the mentions it is of, and why, where that was written.
type Answer = tuple[str, Collection[str], str | None]


class Known(Protocol):
    def __call__(self, who: IdentityKey, one: Citation, other: Citation, /, *checks: str) -> str | None:
        """Why the disagreement of the two records about the person is known, by an answer to one of `checks`: its
        reason, empty where none was written; None where nobody has answered."""
        ...


def nothing_known(_who: IdentityKey, _one: Citation, _other: Citation, /, *_checks: str) -> str | None:
    return None


def _record(mention: str) -> str:
    return mention.rsplit("/", 1)[0]


#: The checks whose records differ in one value, so that answers with a record in common answer for each other.
_IN_A_CHAIN = frozenset({"father"})


def _covering[T](check: str, one: str, other: str, said: Iterable[tuple[frozenset[str], T]]) -> list[T]:
    """Which of the answers to `check` about one person, each the records it names, make the disagreement of two records
    known, the shortest chain of them; none where it is not."""
    left = list(said)
    chains: list[tuple[frozenset[str], list[T]]] = [(frozenset({one}), [])]
    while chains:
        longer: list[tuple[frozenset[str], list[T]]] = []
        for end, chain in chains:
            for records, answer in (met := [a for a in left if a[0] & end]):
                if other in records:
                    return [*chain, answer]
                longer.append((records, [*chain, answer]))
            left = [a for a in left if not any(a is m for m in met)]
        if check not in _IN_A_CHAIN:
            break
        chains = longer
    return []


def known_of(answers: Iterable[Answer], facts: AssertionSet, identity: Identity) -> Known:
    """What `answers` say to checks asked of `facts` with `identity`. An answer of mentions the facts do not hold says
    nothing."""
    said = [(check, frozenset(mentions), why or "") for check, mentions, why in answers]
    if not said:
        return nothing_known
    named = {m for _, mentions, _ in said for m in mentions}
    people: dict[str, IdentityKey] = {}
    ids: dict[tuple[object, ...], str] = {}
    for record in facts.records():
        key_of = identity(record)
        for a in record.assertions:
            who = a.subject.id
            ids.setdefault(a.cite.record_id, _record(who))
            if who in named and who not in people and (key := key_of(a.subject)) is not None:
                people[who] = key
    of: dict[tuple[str, IdentityKey], list[tuple[frozenset[str], str]]] = {}
    for check, mentions, why in said:
        for who in {people[m] for m in mentions if m in people}:
            of.setdefault((check, who), []).append((frozenset(_record(m) for m in mentions if people.get(m, who) == who), why))

    def known(who: IdentityKey, one: Citation, other: Citation, /, *checks: str) -> str | None:
        two = ids.get(one.record_id, ""), ids.get(other.record_id, "")
        for check in checks:
            if (answered := of.get((check, who))) and (whys := _covering(check, *two, answered)):
                return next(filter(None, whys), "")
        return None
    return known


def answers_to(check: str, person: str, mentions: Sequence[str], folds: Mapping[str, str], answers: Iterable[Answer]
               ) -> tuple[Answer, ...]:
    """The answers that cover one line of `verso.ru.facts.across` (its `check`, `person` and `mentions`, the first of
    them the line's own), none where it is not known: a line is known when each record it is told against is. The
    mentions of others it rests on beside the person's ask for no answer; a birth before the wedding is of both parents,
    and an answer about either covers it. Ask it of the lines before `told_once` joins two of them, for an age at death
    is answered in its record."""
    about = [a for a in answers if a[0] == check]
    if not about or not mentions:
        return ()
    of = {person, *(folds[m] for m in mentions if m in folds)} if check == "premarital" else {person}
    said = [[(frozenset(_record(m) for m in a[1] if folds.get(m) == who), a) for a in about]
            for who in sorted(of, key=lambda p: (p != person, p))]
    mine = _record(mentions[0])
    found: list[Answer] = []
    others = dict.fromkeys(_record(m) for m in mentions if folds.get(m) in of and _record(m) != mine)
    for other in others:
        covering = next(filter(None, (_covering(check, mine, other, his) for his in said)), [])
        if not covering:
            return ()
        found += [a for a in covering if a not in found]
    return tuple(a for a in about if a in found)
