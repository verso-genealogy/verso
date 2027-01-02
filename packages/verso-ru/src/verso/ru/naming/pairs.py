"""A patronymic's spellings kept as one record: the son's and the daughter's side by side.

`patronymics.tsv` holds a row a pair (`PatronymicPair`; its columns are `layer_files.PAIR_COLUMNS`). The lookups ask by one
sex and one form, so a pair is read as its halves (`PatronymicPair.halves`), a `PatronymicEntry` each: what the lexicon
answers does not know how the spellings are kept.

A pair is of one of three kinds, said by the cells it has:

  * `father` — the short forms are read back to the father and the modern forms (a modern form may be missing);
  * `modern` — no father: each modern form is written by the short one beside it;
  * `unattached` — the short forms alone: known, and tied to nothing. Such a form is known for either sex, whichever
    half it stands in.

Either half may be empty: a son's spelling whose daughter's is another father's stands in a row without hers. A form of one
sex is in one pair of a kind at most; `edited` keeps it so. Pure: reads and writes no file.
"""
from __future__ import annotations

from collections.abc import Collection, Container, Iterable, Mapping, Sequence
from typing import Literal, NamedTuple

from verso.ru.gender import Gender
from verso.ru.messages import t
from verso.ru.naming.lexicon import PatronymicEntry

Kind = Literal["father", "modern", "unattached"]
Key = tuple[Gender | None, str]

#: Between the sources of two halves that name different ones: a pair has one cell for them.
SOURCES_BETWEEN = "; "

_SEXES = (Gender.MALE, Gender.FEMALE)


class PairError(ValueError):
    """Cells that make no pair: no short form, a modern form whose short one is missing, a modern form of no father."""


class PatronymicPair(NamedTuple):
    """The son's and the daughter's spelling of one patronymic (the module's text says what the cells mean)."""
    old_m: str | None = None
    old_f: str | None = None
    father: str | None = None
    modern_m: str | None = None
    modern_f: str | None = None
    source: str = ""

    @property
    def kind(self) -> Kind:
        if self.father is not None:
            return "father"
        return "modern" if self.modern_m is not None or self.modern_f is not None else "unattached"

    @property
    def sides(self) -> tuple[PatronymicEntry | None, PatronymicEntry | None]:
        """The son's half and the daughter's, None for an empty one."""
        return (self._half(0), self._half(1))

    @property
    def halves(self) -> tuple[PatronymicEntry, ...]:
        """The entries the lookups read, the son's first."""
        return tuple(half for half in self.sides if half is not None)

    @property
    def key(self) -> Key:
        """The pair's place among the others: the key of its first half."""
        return self.halves[0].key

    def _half(self, side: int) -> PatronymicEntry | None:
        old, modern = self[side], self[3 + side]
        if old is None:
            return None
        if self.father is not None:
            return PatronymicEntry(_SEXES[side], old, self.father, modern, self.source)
        if modern is not None:
            return PatronymicEntry(_SEXES[side], modern, source=self.source, old=old)
        return PatronymicEntry(_SEXES[side], old, source=self.source)

    def checked(self) -> PatronymicPair:
        """The pair itself, an empty cell None; a `PairError` saying what its cells lack."""
        if "" in self[:5]:
            return PatronymicPair(*(c or None for c in self[:5]), source=self.source).checked()
        if self.old_m is None and self.old_f is None:
            raise PairError(str(t("pairs.no_form", said=self.modern_m or self.modern_f or self.father or "—")))
        for side in (0, 1):
            old, modern = self[side], self[3 + side]
            if old is None and modern is not None:
                raise PairError(str(t("pairs.no_short", modern=modern)))
            if old is not None and modern is None and self.kind == "modern":
                raise PairError(str(t("pairs.no_modern", form=old)))
        return self

    def only(self, side: int) -> PatronymicPair | None:
        """The pair with its other half empty: the son's alone (0) or the daughter's (1); None when that half is."""
        if self[side] is None:
            return None
        cells = list(self)
        cells[1 - side] = cells[4 - side] = None
        return PatronymicPair(*cells)  # type: ignore[arg-type] — the cells of a pair


def of_entry(entry: PatronymicEntry) -> PatronymicPair:
    """The pair of one half that `entry` makes. Of a form tied to nothing and given no sex its ending says whose it is. A
    modern form tied to a short one is read by these two cells alone (a father written beside them no lookup reads, and no pair keeps); a
    modern form of no father, and a form tied to something with no sex, are `PairError`s."""
    sex, form, father, modern, source, old = entry
    entry = PatronymicEntry(sex, form, father or None, modern or None, source, old or None)
    if entry.sex is None and not entry.is_unattached:
        raise PairError(str(t("pairs.no_sex", form=entry.form)))
    side = _SEXES.index(entry.sex if entry.sex is not None else _sex_by_ending(entry.form))
    cells: list[str | None] = [None] * 5
    if entry.old is not None:
        cells[side], cells[3 + side] = entry.old, entry.form
    else:
        if entry.father is None and entry.modern is not None:
            raise PairError(str(t("pairs.no_father", form=entry.form, modern=entry.modern)))
        cells[side], cells[2], cells[3 + side] = entry.form, entry.father, entry.modern
    return PatronymicPair(*cells, source=entry.source).checked()  # type: ignore[arg-type] — the five cells of a pair


def _sex_by_ending(form: str) -> Gender:
    return Gender.FEMALE if form.endswith("а") else Gender.MALE  # i18n: content


def unsexed_key(form: str, held: Mapping[Key, object], unattached: Container[Key]) -> Key:
    """The key a form tied to nothing and given no sex has among those `held`: the half it stands in already (`unattached` —
    the keys of `held` that are tied to nothing), else a free one, its ending's first. It is known for either sex, so it
    never takes another pin's place; a `PairError` when both are another's."""
    first = _sex_by_ending(form)
    keys = [(sex, form) for sex in (first, *(s for s in _SEXES if s is not first))]
    found = next((k for k in keys if k in held and k in unattached), None) or next((k for k in keys if k not in held), None)
    if found is None:
        raise PairError(str(t("pairs.taken", form=form)))
    return found


def joined_sources(one: str, other: str) -> str:
    """Two halves' sources in the one cell a pair has: one the other holds already is not said again."""
    if not one or not other:
        return one or other
    within = f"{SOURCES_BETWEEN}{one}{SOURCES_BETWEEN}"
    return one if f"{SOURCES_BETWEEN}{other}{SOURCES_BETWEEN}" in within else f"{one}{SOURCES_BETWEEN}{other}"


def _stem(modern: str) -> str:
    """A modern patronymic less the ending that tells a son's from a daughter's: «Кузьмич» and «Кузьминична» → «Кузьм»."""
    for ending in ("инична", "ович", "евич", "овна", "евна", "ична", "ич"):  # i18n: content
        if modern.endswith(ending):
            return modern[:-len(ending)]
    return modern


def _nearness(son: PatronymicPair, daughter: PatronymicPair) -> int | None:
    """How a son's half alone and a daughter's are the two spellings of one patronymic: 0 — hers is his with «а», 1 — a
    father's two forms whose daughter's is written in full («Зюзеев» and «Зюзеевна»), None — they are not."""
    if son.kind != daughter.kind or son.father != daughter.father or son.old_m is None or daughter.old_f is None:
        return None
    if daughter.old_f == son.old_m + "а":  # i18n: content
        return 0 if son.kind != "modern" or _stem(son.modern_m or "") == _stem(daughter.modern_f or "") else None
    return 1 if son.kind == "father" and daughter.old_f == son.old_m + "на" else None  # i18n: content


def _join(one: PatronymicPair, other: PatronymicPair) -> PatronymicPair:
    """Two pairs of one half each, of one kind and one father, as one."""
    cells = [a if a is not None else b for a, b in zip(one[:5], other[:5], strict=True)]
    return PatronymicPair(*cells, source=joined_sources(one.source, other.source))


def order(pair: PatronymicPair) -> tuple[str, str]:
    """A pair's place in its file: the sex cell of its first half — the daughters' spellings with no son's beside them
    first —, then its form."""
    sex, form = pair.key
    return ("F" if sex is Gender.FEMALE else "M", form)


class _Table:
    """The pairs of one table while it is edited: each half's key → the pair that holds it, and the pairs of one half by
    what their other half is looked for by."""

    def __init__(self, pairs: Iterable[PatronymicPair] = ()) -> None:
        self.at: dict[Key, PatronymicPair] = {}
        self.lone: dict[tuple[str | None, str], list[PatronymicPair]] = {}   # (father, the son's short form) → the pairs
        for pair in pairs:
            self.add(pair)

    @staticmethod
    def _near(pair: PatronymicPair) -> list[tuple[str | None, str]]:
        """The places of `lone` a pair of one half stands at: a daughter's at each son's form hers may be made of."""
        if pair.old_m is not None:
            return [(pair.father, pair.old_m)]
        hers = pair.old_f or ""
        return [(pair.father, hers.removesuffix(end)) for end in ("а", "на") if hers.endswith(end)]  # i18n: content

    def add(self, pair: PatronymicPair) -> None:
        for half in pair.halves:
            if half.key in self.at:
                raise PairError(str(t("pairs.twice", form=half.form)))
            self.at[half.key] = pair
        if len(pair.halves) == 1:
            for near in self._near(pair):
                self.lone.setdefault(near, []).append(pair)

    def drop(self, pair: PatronymicPair) -> None:
        for half in pair.halves:
            del self.at[half.key]
        if len(pair.halves) == 1:
            for near in self._near(pair):
                self.lone[near].remove(pair)

    def unattached(self, form: str) -> list[Key]:
        """The keys `form` stands under tied to nothing."""
        return [(sex, form) for sex in _SEXES if (sex, form) in self.at and self.at[(sex, form)].kind == "unattached"]

    def take(self, key: Key) -> PatronymicPair | None:
        """The half of `key` taken out of its pair; what is left of the pair, which stays — None when nothing is."""
        pair = self.at[key]
        self.drop(pair)
        for side, half in enumerate(pair.sides):
            if half is not None and half.key == key:
                left = pair.only(1 - side)
                if left is not None:
                    self.add(left)
                return left
        raise KeyError(key)

    def place(self, half: PatronymicPair) -> None:
        """A pair of one half: back into the pair that held its key, else beside the lone half it is the other spelling of,
        else a row of its own."""
        key = half.key
        left = self.take(key) if key in self.at else None
        if left is None or left.kind != half.kind or left.father != half.father:
            near = [(n, other) for place in self._near(half) for other in self.lone.get(place, ())
                    if (n := _nearness(half, other) if half.old_m is not None else _nearness(other, half)) is not None]
            left = min(near, key=lambda found: (found[0], order(found[1])))[1] if near else None
        if left is not None:
            self.drop(left)
            half = _join(left, half)
        self.add(half)

    def pairs(self) -> list[PatronymicPair]:
        return sorted({id(p): p for p in self.at.values()}.values(), key=order)


def edited(pairs: Iterable[PatronymicPair], *, put: Sequence[PatronymicEntry | PatronymicPair] = (),
           remove: Collection[Key] = ()) -> list[PatronymicPair]:
    """`pairs` with the halves of `remove` taken out and each of `put` written, in the table's order.

    A pair of two halves is written as given: each half leaves the pair that held it. One half (an entry, or a pair with an
    empty side) goes back into the pair that held it while that is still the same father's, else joins the lone half it is
    the other spelling of — a daughter's spelling added later stands beside the son's —, else has a row of its own. A key
    of `remove` no pair holds is a KeyError. A pair has one source: a half written into one adds its own to it."""
    table = _Table(pairs)
    for key in remove:
        table.take(next(iter(table.unattached(key[1])), key) if key[0] is None else key)
    for given in put:
        if isinstance(given, PatronymicEntry):
            if given.sex is None and given.is_unattached:
                given = given._replace(sex=unsexed_key(given.form, table.at, table.unattached(given.form))[0])
            pair = of_entry(given)
        else:
            pair = given.checked()
        if len(pair.halves) == 1:
            table.place(pair)
            continue
        for half in pair.halves:
            if half.key in table.at:
                table.take(half.key)
        table.add(pair)
    return table.pairs()


def paired(entries: Iterable[PatronymicEntry]) -> list[PatronymicPair]:
    """The entries of a table that keeps a row a sex, as pairs, in the table's order: two spellings of one patronymic are one
    pair (`_nearness`), a spelling with no other has a pair of its own. The pairs' halves are the entries given, but for what
    no lookup reads: a source, which a pair has one of (`joined_sources`), and whose spelling a form tied to nothing is, where
    it was not said (`unsexed_key`)."""
    halves: dict[Key, PatronymicPair] = {}
    for entry in sorted(entries, key=lambda e: e.sex is None):      # a form with no sex takes what the others leave
        if entry.sex is None and entry.is_unattached:
            entry = entry._replace(sex=unsexed_key(entry.form, halves, {k for k, p in halves.items() if p.kind == "unattached"
                                                                        and k[1] == entry.form})[0])
        half = of_entry(entry)
        held = halves.get(half.key)
        if held is not None and not (held.kind == half.kind == "unattached"):
            raise PairError(str(t("pairs.twice", form=entry.form)))
        halves[half.key] = half if held is None else held._replace(source=joined_sources(held.source, half.source))
    table = _Table()
    for half in sorted(halves.values(), key=lambda p: (p.old_m is None, order(p))):       # the sons', then the daughters'
        table.place(half)
    return table.pairs()
