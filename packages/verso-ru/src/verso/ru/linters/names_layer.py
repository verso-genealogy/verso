"""What `verso names add`, `remove`, `pin` and `unpin` do to a writable layer, apart from printing it — as `names_csv` is for the old table.

A layer is written one row to a key and no row has a place: `FilesLayer.put` and `remove` keep its files sorted. What is
decided here is whether a row may be written — the layer's linter (`verso.ru.linters.checks.lexicon`) reads the new
rows over the layers under them, a hard finding refuses — and what a removal is: the layer's own row deleted, or, for a
name only a lower layer (the base) holds, a removal row (`-` in bases) that takes it out of the stack.

A pin (`patronymics.tsv`, `new_pin`) is one more spelling of a patronymic read back to its father — «Зюзеин» → Зюзей,
Зюзеевич — or, with `old`, a modern form's short one. It is a reverse lookup: what the father's forms give
(`derive_old_patronymic`) stays as it was, so a historical spelling is taught without moving any record's output. A pin
over a form the sum reads already is written, and said (`reading_change`): it changes what records writing that form
read.

Only a workspace of schema 6 has layers (`verso.ru.naming.layers`); the old `names.csv` is `verso.ru.naming.names_table`'s.
"""
from __future__ import annotations

import dataclasses
import tempfile
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

from verso.core import workspace
from verso.ru.gender import Gender
from verso.ru.linters.checks.lexicon import Finding, lint_layer
from verso.ru.messages import t
from verso.ru.naming import layers
from verso.ru.naming.layer_files import NO_FORM, FilesLayer, Table, keeps_pairs, row_of, write_table
from verso.ru.naming.lexicon import ABSENT, FormsEntry, Layer, Lexicon, NameEntry, PatronymicEntry
from verso.ru.naming.pairs import PatronymicPair, key_among, of_entry

#: The source a row written by hand carries unless one is given.
DEFAULT_SOURCE = "editor"

Key = tuple[Gender | None, str]


class EditError(Exception):
    """A request the layers cannot take: no writable layer, a layer that is none of the workspace's, a name no layer holds."""


@dataclass(frozen=True)
class Target:
    """The layer a row is written to, and the layers up to and including it, read (bottom to top); `above` — those over it."""
    layer: FilesLayer
    below: tuple[Layer, ...]
    here: Layer
    above: tuple[Layer, ...] = ()


def layer_index(ws: workspace.Workspace, directory: Path) -> int:
    """The place in the sources (`layers.sources`) of the layer `directory` names among the `[names] layers` of `ws`."""
    config = ws.names_layers
    if config is None:
        raise EditError(str(t("names_edit.no_layers", config=ws.root / workspace.CONFIG)))
    held = [d.resolve() for d in config.layers]
    if directory.resolve() not in held:
        raise EditError(str(t("names_edit.not_a_layer", path=directory, config=ws.root / workspace.CONFIG)))
    return held.index(directory.resolve()) + (1 if config.base is not None else 0)


def target(ws: workspace.Workspace, directory: Path | None) -> Target:
    """The layer a row is written to: the workspace's `writable` one. `directory` (`--layer`) may name that one alone —
    the `writable` key is what protects the other layers, and a layer that is not writable is edited by changing
    `[names]` of verso.toml on purpose."""
    config = ws.names_layers
    if config is None:
        raise EditError(str(t("names_edit.no_layers", config=ws.root / workspace.CONFIG)))
    if config.writable is None:
        raise EditError(str(t("names_edit.no_writable", config=ws.root / workspace.CONFIG)))
    if directory is not None and directory.resolve() != config.writable.resolve():
        raise EditError(str(t("names_edit.not_writable", path=directory, writable=config.writable,
                              config=ws.root / workspace.CONFIG)))
    stack = layers.sources(ws)
    index = layer_index(ws, config.writable)
    source = stack[index]
    if not isinstance(source, FilesLayer):
        raise EditError(str(t("names_edit.old_format", layer=source.name)))
    layer = FilesLayer(source.directory, name=source.name, writable=True)
    return Target(layer, tuple(s.load() for s in stack[:index]), layer.load(),
                  tuple(s.load() for s in stack[index + 1:]))


def summed_names(stack: Sequence[Layer]) -> dict[Key, NameEntry]:
    """The name entries of `stack` summed, a removal row taking its key out."""
    out: dict[Key, NameEntry] = {}
    for layer in stack:
        out.update(layer.names)
        for key, entry in layer.names.items():
            if entry.removes:
                del out[key]
    return out


def form_cell(value: str | None) -> str | None:
    """A forms option as the layer holds it: not given — the rule's (None); `-` — no such form ("")."""
    return None if value is None else "" if value == NO_FORM else value


def new_entries(at: Target, sex: Gender, name: str, base: str | None, forms: Mapping[str, str | None],
                source: str, *, replace: bool = False) -> list[NameEntry | FormsEntry]:
    """The entries `add` writes: the name's, unless forms are given for a name the layers hold already (and no base is
    said), and the forms'; a key the layer holds is `EditError`, unless `replace` — then its row is replaced whole."""
    entries: list[NameEntry | FormsEntry] = []
    known = (sex, name) in summed_names([*at.below, at.here])
    if base or not forms or not known:
        entries.append(NameEntry(sex, name, (base,) if base else (), None, source))
    if forms:
        genitive, modern_m, modern_f, old_m, old_f = (form_cell(forms.get(c)) for c in COLUMNS)
        entries.append(FormsEntry(sex, name, genitive, modern_m, modern_f, old_m, old_f, source))
    if not replace:
        for entry in entries:
            held = at.here.names if isinstance(entry, NameEntry) else at.here.forms
            if entry.key in held:
                raise EditError(str(t("names_edit.exists", name=name, sex=_cell(sex), layer=at.layer.name,
                                      table="names" if isinstance(entry, NameEntry) else "forms")))
    return entries


#: The forms options `add` takes, in the layer's columns' order.
COLUMNS = ("genitive", "patronymic_m", "patronymic_f", "old_patronymic_m", "old_patronymic_f")


def _cell(sex: Gender | None) -> str:
    return {Gender.MALE: "M", Gender.FEMALE: "F", None: ""}[sex]


def replaced(at: Target, entries: Sequence[NameEntry | FormsEntry]) -> list[NameEntry | FormsEntry]:
    """The entries of `entries` whose key the layer holds already: what a `replace` writes over."""
    return [e for e in entries if e.key in (at.here.names if isinstance(e, NameEntry) else at.here.forms)]


def findings_of(at: Target, entries: Sequence[NameEntry | FormsEntry | PatronymicEntry], *,
                replace: bool = False) -> list[Finding]:
    """What the layer's linter says of `entries` written over the layers under them — only the new rows are read, so a
    layer of a thousand pins costs no more than one of none. With `replace` the rows they replace are not among the
    layers under them: the new row is compared with the layers below, not with the row it takes the place of."""
    here = at.here
    if replace:
        gone = {e.key for e in entries if isinstance(e, NameEntry)}
        gone_forms = {e.key for e in entries if isinstance(e, FormsEntry)}
        gone_pins = {e.key for e in entries if isinstance(e, PatronymicEntry)}
        # The layer as it is but for the rows replaced: its `derives`, `derived` and the rest kept.
        here = dataclasses.replace(here, names={k: v for k, v in here.names.items() if k not in gone},
                                   forms={k: v for k, v in here.forms.items() if k not in gone_forms},
                                   patronymics={k: v for k, v in here.patronymics.items() if k not in gone_pins})
    with tempfile.TemporaryDirectory() as scratch:
        probe = FilesLayer(Path(scratch), name=at.layer.name, writable=True)
        # A row a spelling: the linter is shown each pin as it is given, a pin no pair can hold too.
        write_table(Path(scratch), "patronymics", [])
        probe.put_all(entries)
        return lint_layer(FilesLayer(Path(scratch), name=at.layer.name, writable=False), below=[*at.below, here])


@dataclass(frozen=True)
class Removal:
    """What `remove` did, or would: the tables whose rows of the layer it deleted, whether it wrote a removal row, the
    layers below that still hold the key, and the names left with the removed name as a base nothing holds."""
    deleted: tuple[Table, ...]
    removal_row: bool
    still_held: bool
    dangling: tuple[str, ...]


def remove(at: Target, sex: Gender | None, name: str, *, write: bool) -> Removal:
    """The key (`sex`, `name`) taken out of the layer; `write=False` says what would be done. `EditError` when no layer
    of the stack holds it."""
    key: Key = (sex, name)
    deleted: list[Table] = []
    if key in at.here.names:
        deleted.append("names")
    if key in at.here.forms:
        deleted.append("forms")
    held_below = key in summed_names(at.below)
    if not deleted and not held_below:
        raise EditError(str(t("names_edit.no_such_name", name=name, sex=_cell(sex) or "—")))
    removal_row = not deleted
    names = {k: e for k, e in at.here.names.items() if k != key}
    if removal_row:
        names[key] = NameEntry(sex, name, (ABSENT,), None, DEFAULT_SOURCE)
    if write:
        for table in deleted:
            at.layer.remove(table, key)
        if removal_row:
            at.layer.put(names[key])
    after = Layer(at.here.name, names, at.here.forms, at.here.patronymics)
    return Removal(tuple(deleted), removal_row, held_below and not removal_row,
                   _dangling(summed_names([*at.below, after]), key))


def _dangling(names: Mapping[Key, NameEntry], gone: Key) -> tuple[str, ...]:
    """The names of the sum whose one base is `gone`'s name and no entry holds it any more."""
    sex, name = gone
    if (sex, name) in names or (None, name) in names:
        return ()
    return tuple(sorted({e.name for e in names.values() if e.bases == (name,) and e.sex == sex}))


# -- pins: patronymics.tsv

def _value(text: str | None) -> str | None:
    """A pin's cell as given: spaces round it dropped, an empty one none."""
    cell = (text or "").strip()
    return cell or None


def new_pin(at: Target, sex: Gender | None, form: str, father: str | None, modern: str | None, old: str | None,
            source: str, *, replace: bool = False) -> PatronymicEntry:
    """The pin `pin` writes: (`sex`, `form`) read back to `father` and `modern`, or, with `old`, a modern form's short one;
    none of the three — a form the lexicon knows and ties to nothing. A key the layer holds is `EditError`, unless
    `replace` — then its row is replaced whole —, and so is one no pair can hold, where the layer keeps pairs
    (`verso.ru.naming.pairs`): the layer writes the pin into the pair it is the other half of. What the layers' linter says
    of it is `findings_of`'s."""
    entry = PatronymicEntry(sex, form.strip(), _value(father), _value(modern), source, _value(old))
    try:
        if keeps_pairs(at.layer.directory):
            if entry.is_unattached:
                entry = entry._replace(sex=_held_key(at, entry.key)[0])
            of_entry(entry)
        row_of(entry)
    except ValueError as error:         # what no pair holds (`PairError`), what no cell does
        raise EditError(str(error)) from None
    if not replace and entry.key in at.here.patronymics:
        raise EditError(str(t("names_edit.exists", name=entry.form, sex=_cell(sex) or "—", layer=at.layer.name,
                              table="patronymics")))
    return entry


def _held_key(at: Target, key: Key) -> Key:
    """The key a file of pairs holds `key` under: a form tied to nothing and given no sex stands in one of its halves."""
    pins = at.here.patronymics
    return key_among(pins, key, {k for k, p in pins.items() if p.is_unattached and k[1] == key[1]})


@dataclass(frozen=True)
class Reading:
    """What the sum answers for a pin's key: a short form's father and modern form, or a modern form's short one."""
    father: str | None = None
    modern: str | None = None
    old: str | None = None


def reading(stack: Sequence[Layer], sex: Gender | None, form: str, *, of_modern: bool) -> Reading | None:
    """What the sum of `stack` answers for (`sex`, `form`): read as a short form (its father and modern form —
    `canonicalize_patronymic`) or, `of_modern`, as a modern one (its short form — `find_old_patronymic_by_modern`);
    None where it answers nothing."""
    lexicon = Lexicon.of(list(stack))
    if of_modern:
        index = lexicon.modern_f if sex is Gender.FEMALE else lexicon.modern_m
        short = index.get(form)
        return Reading(old=short) if short else None
    index = lexicon.old_f if sex is Gender.FEMALE else lexicon.old_m
    found = index.get(form)
    return None if found is None else Reading(found.father, found.modern)


def reading_change(at: Target, pin: PatronymicEntry) -> tuple[Reading, Reading] | None:
    """(what the layers read the pin's form as now, what they would with the pin) where the pin changes an answer the sum
    gives already — the records writing that form read it otherwise after it; None where the form is new to the lexicon,
    or is read alike. The layer's own row of the key, which a `replace` writes over, counts as «now»."""
    if pin.is_unattached:
        return None
    of_modern = pin.old is not None
    before = reading([*at.below, at.here], pin.sex, pin.form, of_modern=of_modern)
    if before is None:
        return None
    after = Reading(old=pin.old) if of_modern else Reading(pin.father, pin.modern)
    return None if before == after else (before, after)


@dataclass(frozen=True)
class PinRemoval:
    """What `unpin` did, or would: whether a layer below still holds a pin of the key (it answers again)."""
    still_held: bool


def remove_pin(at: Target, sex: Gender | None, form: str, *, write: bool) -> PinRemoval:
    """The pin (`sex`, `form`) taken out of the layer; `write=False` says what would be done. `EditError` when the layer
    holds no such pin — a pin of a layer below is not the layer's to remove."""
    key: Key = (sex, form)
    if keeps_pairs(at.layer.directory):
        key = _held_key(at, key)
    if key not in at.here.patronymics:
        raise EditError(str(t("names_edit.no_such_pin", form=form, sex=_cell(sex) or "—", layer=at.layer.name)))
    if write:
        at.layer.remove("patronymics", key)
    return PinRemoval(any(key in layer.patronymics for layer in at.below))


@dataclass(frozen=True)
class Pairing:
    """What `pair_pins` did, or would: how many rows a spelling the layer kept, the pairs they make, and the forms tied to
    nothing left out, each a father's short form too (`pairs.paired`)."""
    rows: int
    pairs: tuple[PatronymicPair, ...]
    left_out: tuple[str, ...] = ()

    def count(self, *, son: bool, daughter: bool) -> int:
        """How many pairs hold a son's spelling, a daughter's, or both, as asked."""
        return sum((p.old_m is not None, p.old_f is not None) == (son, daughter) for p in self.pairs)


def pair_pins(at: Target, *, write: bool) -> Pairing | None:
    """The layer's `patronymics.tsv`, a row a spelling, rewritten as a row a pair; `write=False` says what would be done, None
    where the layer keeps pairs already. Every lookup of the workspace's layers, those above too, is asked before and after: an
    answer that moves is `EditError`, and nothing is written."""
    if keeps_pairs(at.layer.directory):
        return None
    pairs = at.layer.pairs()
    after = dataclasses.replace(at.here, patronymics={half.key: half for pair in pairs for half in pair.halves})
    moved = _moved(Lexicon.of([*at.below, at.here, *at.above]), Lexicon.of([*at.below, after, *at.above]))
    if moved:
        raise EditError(str(t("names_edit.pairs_move", layer=at.layer.name, forms=", ".join(moved))))
    if write:
        at.layer.keep_pairs()
    kept = {half.form for pair in pairs for half in pair.halves if half.is_unattached}
    return Pairing(len(at.here.patronymics), tuple(pairs),
                   tuple(sorted(p.form for p in at.here.patronymics.values() if p.is_unattached and p.form not in kept)))


def _moved(before: Lexicon, after: Lexicon) -> list[str]:
    """The patronymics the two sums answer otherwise, a source aside. A form tied to nothing counts where no father has it:
    every reader asks for the father first."""
    moved = set(before.unattached - before.old_m.keys() - before.old_f.keys())
    moved ^= after.unattached - after.old_m.keys() - after.old_f.keys()
    for index in ("old_m", "old_f", "modern_m", "modern_f"):
        was, now = getattr(before, index), getattr(after, index)
        for form in was.keys() | now.keys():
            a, b = was.get(form), now.get(form)
            if isinstance(a, PatronymicEntry) and isinstance(b, PatronymicEntry):
                a, b = (a.father, a.modern), (b.father, b.modern)
            if a != b:
                moved.add(form)
    return sorted(moved)
