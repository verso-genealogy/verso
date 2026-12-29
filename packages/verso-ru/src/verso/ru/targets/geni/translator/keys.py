"""The key of every Geni resource a translation declares, from the records' ids (rule r1): what a village whose
village.toml says `[geni] addresses = "r1"` addresses its resources by (`geni_profile.p["<key>"]`). Computed after
`finalize()` from what the translator recorded beside the HCL (`provenance`); `foreach` writes the tree by them. The
translation itself is the one of today — its labels, its unions merged by label — but for its folds, which in a keyed
village are its persons' mentions (`Consolidation.mentions`), not `legacy`.

A profile's key is a person's id only for a fold's canonical — the profile a fold with a `geni(…)` entry builds, with a
label of its own in the consolidated shards: the id of the one person whose mentions reach it. Every other profile keeps
its persona's id (`r1:…/birth/m3/child`; a household's implied head `<household's id>/head`) whether or not `persons/`
names it: its label moves only by a fold (a structural event, with its `moved`), and so does its key.

A union's key is `<record's id>#<kind>`: the record it was minted from and what it is there. The kind is a function
of what the union is a function of. A roll's union is what its label is: the kind is built from exactly the members
whose names the res_name label is built from, by their numbers, in the label's order — `family-<n>` for a label of
member n's name (`<n's names> rs<number> <year>`), `family-<n>-<w>` for a label of the head's and his wife's names —
so within a record one label is one key and two labels are two: the passes over one household that write one union
under one label (a man's family, his secondary marriage, his children, a wife appended) say one key whichever of them
wrote it. A man's own label is one wife's: his union with another is labelled, and keyed, by both. A fold of unions is
labelled by its partners (`<partner_1> and <partner_2>`): a roll source's kind there is built from the members they
are, in that order — so one man's folded unions with two wives are two. A union
`union_keys.tsv` pins (`<key>\\t<source>;<source>…`, a source being a key its sources would take) takes the pinned
key. Unpinned:

- a union one file merged from sources of different keys — several records whose unions met under one label by
  coincidence — is one Geni union today and must stay one: it is refused until a line of `union_keys.tsv` chooses its
  key (`geni.keys.coincidence`);
- a fold of unions (`consolidated_unions.tf`) takes the smallest of its sources' keys, numbers in them compared as
  numbers (`m3` before `m10`, fund `21` before `100`). A source joining an unpinned fold may still be smaller and move
  the key — which is why the migration pins every fold, and `stale-moved --prune` pins after each apply.

The kinds:

| kind | the union |
|---|---|
| `parents` | a birth's or christening's father and mother, the child |
| `couple` | a marriage's groom and bride |
| `groom_parents`, `bride_parents` | a marriage's groom's, bride's father, the groom, the bride |
| `deceased_relative` | a death's deceased and the relative the burial names |
| `<persona>` (`relative2`) | minted for a person of the record: a godparent's or a witness's kin, a bride's prior husband — the last segment of that person's persona id |
| `family-<n>` | a roll's union labelled by member n's name (in a fold, of partner n alone): the head's (with his wife when he has a record number), a sub-head's, a dead son's with his widow, a man's secondary marriage (by the husband), a parent's alone with his children, a hidden ancestor's, the head's mother or father n with the head and his brothers and sisters, a foster parent's with the foster children |
| `family-<n>-<w>` | a roll's union labelled by man n's and his wife w's names: the head's with his wife when he has no record number, a man's with each wife but the one his own label is kept for (`wives.HouseholdWives`); in a fold, a union of partners n and w. A fold that names such a union by `family-<n>` alone gathers it too, unless one names it by its own key |
| `father-<n>` | member n's father named outside the roll (`father_ref`): the label is the father's res_name and member n's number |
| `head_of_family` | the head the roll implies, the head and his brothers and sisters: the label is no member's name, the household's and the year |

A document's key is its record's id; a record set's document (a name list) the set's document id
(`RecordIds.document`); a card's further scans `<id>#scan-<n>`.

Two declarations of one type with one key, a profile with no persona, a union with no source, a canonical no person
reaches or two persons share, an appearance minted twice: each a `GenerationError`. So is a file whose declarations
the translator did not record as it wrote them (`check_declarations`): a site that writes a resource and records
nothing would leave it without a key.

No resource's key is built on a counted record id (`RecordIds.counted`: an untagged repeat's `~k`, a numberless
record's `_k`, k ≥ 2), which moves when a record of its number is inserted before it: a profile's persona, a union's
source, a record's document — every such record refused at once (`geni.keys.counted_record`). A fold's canonical is
keyed by its person's id, so a folded source's record is no key; the fold's state blocks still name the addresses its
sources had (`moved { from = geni_profile.p["…/7~2/person"] … }`), which no state holds, as no key was ever counted.
"""
from __future__ import annotations

import ast
import re
from collections import defaultdict
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType
from typing import TYPE_CHECKING, Any

from verso.core.folds.index import persona_slots
from verso.core.folds.model import FoldError, Mention
from verso.core.records.ids import ID_SCHEME, RecordIds, records_of
from verso.ru.messages import t
from verso.ru.targets.geni.translator.provenance import Declaration, DocumentOf, HeadOf, UnionSource

if TYPE_CHECKING:
    from verso.core.folds.identity import Identity

UNION_KEYS_FILE = "union_keys.tsv"
_HEADER = re.compile(r'^resource "(geni_[a-z_]+)" "([^"]+)" \{', re.M)
_NONE: Mapping[str, tuple[str, ...]] = MappingProxyType({})


class GenerationError(Exception):
    """A translation whose resources cannot all be keyed; the message says which."""


class FoldRefused(GenerationError, FoldError):
    """A fold by mentions the translation cannot make (`Consolidation.minted`): a `GenerationError` to the producers
    that key a translation, and a `FoldError` with no site to every other reader — `verso <command>` says it, as it
    says the folds that do not load."""

    def __init__(self, message: object) -> None:
        FoldError.__init__(self, None, message)


@dataclass(frozen=True)
class _Keyed:
    decl: Declaration
    label: str          # as written after the module's labels are made unique
    key: str


def unique_labels(declarations: list[Declaration]) -> list[str]:
    """Each declaration's label as the module writes it: the first of a type and label keeps it, a later one is
    `N_2`, `N_3`… — the translator's `_uniquify_resource_headers`, replayed in the same order."""
    used: set[tuple[str, str]] = set()
    out: list[str] = []
    for d in declarations:
        name = d.label
        if (d.rtype, name) in used:
            n = 2
            while (d.rtype, f"{d.label}_{n}") in used:
                n += 1
            name = f"{d.label}_{n}"
        used.add((d.rtype, name))
        out.append(name)
    return out


def check_declarations(gen: Any) -> list[Declaration]:
    """The translation's declarations (`gen.declarations()`), refused (`GenerationError`) unless they are, file by
    file, in order and type, the `resource` blocks its output holds."""
    declarations: list[Declaration] = gen.declarations()
    labels = unique_labels(declarations)
    recorded: dict[str, list[tuple[str, str]]] = defaultdict(list)
    for d, label in zip(declarations, labels, strict=True):
        recorded[d.file].append((d.rtype, label))
    written = {name: _HEADER.findall(content) for name, content in gen.iter_outputs()}
    for name in sorted(set(recorded) | set(written)):
        if recorded.get(name, []) != written.get(name, []):
            raise GenerationError(str(t("geni.keys.out_of_step", file=name, recorded=len(recorded.get(name, [])),
                                        written=len(written.get(name, [])))))
    return declarations


def read_union_keys(path: Path) -> dict[str, tuple[str, ...]]:
    """`union_keys.tsv`: a pinned key, a tab, the keys of the sources it holds, `;` between them; a blank line and a
    `#` comment are passed over. A file that is not there pins nothing."""
    if not path.is_file():
        return {}
    return parse_union_keys(path.read_text(encoding="utf-8"), path)


def pin_sources(field: str) -> list[str]:
    """The sources of a pin's line, `;` between them. A `;` an id holds is its book's, between the shelfmark and the
    part (`r1:<village>/<shelfmark>;<part>/…`): the piece before it has not reached the book's end."""
    out: list[str] = []
    for piece in field.split(";"):
        if out and out[-1].startswith(f"{ID_SCHEME}:") and out[-1].count("/") == 1:
            out[-1] += f";{piece}"
        else:
            out.append(piece)
    return [s for s in out if s]


def parse_union_keys(text: str, path: Path) -> dict[str, tuple[str, ...]]:
    """`read_union_keys` of a text (`path` names it in a refusal): a tool reads the pins as it will write them."""
    out: dict[str, tuple[str, ...]] = {}
    key_line: dict[str, int] = {}
    source_line: dict[str, int] = {}
    for n, line in enumerate(text.splitlines(), start=1):
        if not line.strip() or line.startswith("#"):
            continue
        key, tab, sources = line.partition("\t")
        held = tuple(pin_sources(sources))
        if not tab or not key or not held or "\t" in sources:
            raise GenerationError(str(t("geni.keys.union_keys_line", path=path, line=n)))
        if key in key_line:
            raise GenerationError(str(t("geni.keys.union_keys_twice", path=path, line=n, what=key,
                                        first=key_line[key])))
        key_line[key] = n
        for source in held:
            if source in source_line:
                raise GenerationError(str(t("geni.keys.union_keys_twice", path=path, line=n, what=source,
                                            first=source_line[source])))
            source_line[source] = n
        out[key] = held
    return out


class GeniKeys:
    """The keys of one finished translation's resources (`build`)."""

    def __init__(self, keyed: list[_Keyed], profiles: Mapping[int, tuple[object, str]],
                 canonicals: Mapping[str, str], gen: Any, minted: Mapping[str, str] | None = None,
                 sources: Mapping[str, tuple[str, ...]] | None = None,
                 minted_all: Mapping[str, tuple[str, ...]] | None = None) -> None:
        self._keyed = keyed
        self._sources = dict(sources or {})
        self._minted = dict(minted or {})
        self._minted_all = dict(minted_all or {k: (v,) for k, v in self._minted.items()})
        self._profiles = profiles
        self._produced: frozenset[str] | None = None
        self._canonicals = canonicals
        self._gen = gen
        self._ref: dict[tuple[str, str], str] = {}
        self._legacy: dict[tuple[str, str], str] = {}
        for k in keyed:
            # Terraform resolves `<rtype>.<label>` to the declaration written so (`_uniquify_resource_headers`).
            self._ref[(k.decl.rtype, k.label)] = k.key
            self._legacy[(k.decl.rtype, k.key)] = k.label

    @classmethod
    def build(cls, gen: Any, ids: RecordIds, identity: Identity,
              union_keys: Mapping[str, tuple[str, ...]] = _NONE, *, addressed: bool = True) -> GeniKeys:
        """Key every resource `gen` declared (after its `finalize()`): `ids` counted the records it was fed,
        `identity` is the village's (`village_identity`), `union_keys` the village's pins (`read_union_keys`).
        `addressed` false: a village with no Geni tree, whose keys address no resource, so a union of several
        records needs no pin and takes its first key."""
        twice = gen.minted_twice()
        if twice:
            first, second = twice[0]
            raise GenerationError(str(t("geni.keys.minted_twice", first=first, second=second)))
        declarations = check_declarations(gen)
        labels = unique_labels(declarations)
        personas, records = _personas(gen, ids)
        reach = _reach(gen, identity, personas, records)
        folds = _FoldPartners(gen, personas)
        _refuse_counted(gen, ids, declarations, personas)
        pins: dict[str, str] = {}
        for key, sources in union_keys.items():
            pins.setdefault(key, key)
            for source in sources:
                pins.setdefault(source, key)

        def where(i: int) -> str:
            return f"{declarations[i].file}: {labels[i]}"

        keys: list[str] = [""] * len(declarations)
        union_sources: dict[str, tuple[str, ...]] = {}
        for i, d in enumerate(declarations):
            try:
                if d.rtype == "geni_profile":
                    keys[i] = _profile_key(d, ids, personas, reach, where(i))
                elif d.rtype == "geni_union":
                    keys[i] = _union_key(d, ids, personas, pins, where(i), folds, addressed=addressed)
                    union_sources[keys[i]] = tuple(_union_sources(d, ids, personas, where(i), folds))
                elif d.rtype == "geni_document":
                    keys[i] = _document_key(d, ids, where(i), getattr(gen, "village_dir", None))
                else:
                    raise GenerationError(str(t("geni.keys.unknown_type", where=where(i), rtype=d.rtype)))
            except KeyError:
                raise GenerationError(str(t("geni.keys.no_record", where=where(i)))) from None
        seen: dict[tuple[str, str], int] = {}
        for i, d in enumerate(declarations):
            other = seen.setdefault((d.rtype, keys[i]), i)
            if other != i:
                raise GenerationError(str(t("geni.keys.duplicate", rtype=d.rtype, key=keys[i], first=where(other),
                                            second=where(i))))
        keyed = [_Keyed(d, label, key) for d, label, key in zip(declarations, labels, keys, strict=True)]
        profiles: dict[int, tuple[object, str]] = {}
        for k in keyed:
            minted_for = getattr(k.decl.obj, "minted_for", None) if not k.decl.canonical else None
            if k.decl.rtype == "geni_profile" and minted_for is not None:
                profiles[id(minted_for)] = (minted_for, k.key)
        canonicals = {k.decl.label: k.key for k in keyed if k.decl.canonical and k.decl.rtype == "geni_profile"}
        minted: dict[str, str] = {}
        every: dict[str, list[str]] = {}
        # A fold's config may spell a res_name as it was minted before a rename (the consolidation's spelling
        # aliases, a surname token stripped): its string reaches the appearance as the fold does.
        consolidation = getattr(gen, "consolidation", None)

        def mint(label: str, key: str) -> None:
            written = consolidation.config_name_for(label) if consolidation is not None else None
            for name in (label, *([written] if written is not None else [])):
                minted.setdefault(name, key)
                held = every.setdefault(name, [])
                if key not in held:
                    held.append(key)
        for who, persona in personas.values():
            label = gen.profile_minted_for(who)
            if label is not None:
                mint(label, persona)
        for record_id, record in records.items():
            label = gen.stub_minted_for(record)
            if label is not None:
                mint(label, f"{record_id}/head")
        return cls(keyed, profiles, canonicals, gen, minted, union_sources,
                   {name: tuple(held) for name, held in every.items()})

    def declared(self) -> list[tuple[str, str, str, str]]:
        """(file, type, label as written, key) of every declaration: files in sorted order, each in emission
        order."""
        return [(k.decl.file, k.decl.rtype, k.label, k.key) for k in self._keyed]

    def ref(self, rtype: str, label: str) -> str:
        """The key a reference `<rtype>.<label>.id` resolves to, as Terraform resolves it: the declaration written
        `<label>` (after the module's labels are made unique — a later one of a label is `<label>_2`…). A label
        nothing is written as is a KeyError."""
        return self._ref[(rtype, label)]

    def profile(self, person_obj: object) -> str | None:
        """The key of the profile minted for one appearance (a DSL person): its own, or the canonical's it was
        folded into; None for an appearance that minted nothing."""
        held = self._profiles.get(id(person_obj))
        if held is not None and held[0] is person_obj:
            return held[1]
        minted = self._gen.profile_minted_for(person_obj)
        return self._canonicals.get(self._gen.resolve_canonical(minted)) if minted is not None else None

    def minted_key(self, label: str) -> str:
        """The key of the profile a res_name was minted as for one appearance, folded or not: the persona's id (a
        household's implied head: `<household>/head`) — where a fold's source stood before the fold, which no
        declaration says once it is folded; the label as the fold's config spells it too, where the consolidation
        folds it by an older spelling. The first appearance of a label minted twice. A label minted for none is a
        KeyError."""
        return self._minted[label]

    def minted_labels(self) -> dict[str, tuple[str, ...]]:
        """Every label a profile was minted as for an appearance (and its spelling in the fold's config), with every
        key it was minted under, in order: `minted_key` answers the first; a label of two keys answers no one key."""
        return dict(self._minted_all)

    def produced(self, key: str) -> bool:
        """Whether a profile was minted for one appearance under the key `key` (a persona's id, a household's
        implied head `<household>/head`), folded or not: a mention the translation gave a profile."""
        if self._produced is None:
            self._produced = frozenset(self._minted.values())
        return key in self._produced

    def union_sources(self, key: str) -> tuple[str, ...]:
        """The keys the sources of the union keyed `key` would take (`<record>#<kind>`, each once, in the union's
        order): one for a union of one record, more for a fold of unions or a union `union_keys.tsv` pins. A key no
        union holds is a KeyError."""
        return self._sources[key]

    def legacy_name(self, rtype: str, key: str) -> str:
        """The label (as written) the key's resource has today: the map of the migration. A key nothing holds is a
        KeyError."""
        return self._legacy[(rtype, key)]


def personas_of(gen: Any, ids: RecordIds) -> dict[int, tuple[object, str]]:
    """id of a DSL person → (the person, its persona id), of every record the translation was fed and `ids` counted:
    what `union_source_keys` reads a union's mentions by."""
    return _personas(gen, ids)[0]


def _personas(gen: Any, ids: RecordIds) -> tuple[dict[int, tuple[object, str]], dict[str, object]]:
    """(id of a DSL person → (the person, its persona id), record id → record) of every record the translation was
    fed and `ids` counted."""
    personas: dict[int, tuple[object, str]] = {}
    records: dict[str, object] = {}
    for _, record_set in gen.fed_sources:
        for record in records_of(record_set):
            try:
                record_id = ids(record)
            except KeyError:
                continue
            records[record_id] = record
            for role, slot, who in persona_slots(record):
                personas.setdefault(id(who), (who, ids.persona(record, role, slot)))
    return personas, records


def _reach(gen: Any, identity: Identity, personas: Mapping[int, tuple[object, str]],
           records: Mapping[str, object]) -> dict[str, set[str]]:
    """The canonical each person's mentions reach (`resolve_canonical`), by canonical: the persons it holds."""
    by_persona = {persona: who for who, persona in personas.values()}
    reach: dict[str, set[str]] = defaultdict(set)
    for p in identity.persons():
        for m in p.mentions:
            if isinstance(m, Mention):
                who = by_persona.get(m.id)
                minted = gen.profile_minted_for(who) if who is not None else None
            else:
                record = records.get(m.record)
                minted = gen.stub_minted_for(record) if record is not None and m.role == "head" else None
            if minted is not None:
                reach[gen.resolve_canonical(minted)].add(p.id)
    return reach


def _profile_key(d: Declaration, ids: RecordIds, personas: Mapping[int, tuple[object, str]],
                 reach: Mapping[str, set[str]], where: str) -> str:
    """A profile's key: a fold's canonical the id of the person its mentions reach, every other its persona's id (a
    household's implied head `<household>/head`) whether or not `persons/` names it — as its label moves only by a
    fold."""
    if d.canonical:
        persons = sorted(reach.get(d.label, ()))
        if not persons:
            raise GenerationError(str(t("geni.keys.no_person", where=where)))
        if len(persons) > 1:
            raise GenerationError(str(t("geni.keys.two_persons", where=where, persons=", ".join(persons))))
        return persons[0]
    minted_for = getattr(d.obj, "minted_for", None)
    if isinstance(minted_for, HeadOf):
        return f"{ids(minted_for.household)}/head"
    held = personas.get(id(minted_for)) if minted_for is not None else None
    if held is None or held[0] is not minted_for:
        raise GenerationError(str(t("geni.keys.no_persona", where=where)))
    return held[1]


class _FoldPartners:
    """The members of a household a fold's partners are: a partner's label (as minted, or the canonical it was folded
    into) → the member's number, by the household's id. A fold of unions (`consolidated_unions.tf`) is labelled by its
    partners (`<partner_1> and <partner_2>`), so a roll source's kind there is built from them."""

    def __init__(self, gen: Any, personas: Mapping[int, tuple[object, str]]) -> None:
        self._members: dict[str, dict[str, int]] = defaultdict(dict)
        for who, persona in personas.values():
            record, _, slot = persona.rpartition("/")
            member = _MEMBER.fullmatch(slot)
            label = gen.profile_minted_for(who) if member is not None else None
            if member is None or label is None:
                continue
            for name in (label, gen.resolve_canonical(label)):
                self._members[record].setdefault(name, int(member.group(1)))

    def kind(self, record: str, union: object, emitted: str) -> str:
        """`family-<n>` or `family-<n>-<w>` of the members the fold's partners are, in its label's order; `emitted`
        where no partner is a member."""
        members = self._members.get(record, {})
        partners = [p for p in (getattr(union, "partner_1", None), getattr(union, "partner_2", None)) if p]
        numbers = [members[p] for p in partners if p in members]
        return "family-" + "-".join(map(str, numbers)) if numbers else emitted


_MEMBER = re.compile(r"member(\d+)")


def _union_key(d: Declaration, ids: RecordIds, personas: Mapping[int, tuple[object, str]],
               pins: Mapping[str, str], where: str, folds: _FoldPartners | None = None, *,
               addressed: bool = True) -> str:
    keys = _union_sources(d, ids, personas, where, folds)
    pinned = list(dict.fromkeys(pins[k] for k in keys if k in pins))
    if len(pinned) > 1:
        raise GenerationError(str(t("geni.keys.two_pins", where=where, first=pinned[0], second=pinned[1])))
    if pinned:
        return pinned[0]
    if len(keys) > 1 and not d.canonical and addressed:
        raise GenerationError(str(t("geni.keys.coincidence", where=where, sources=", ".join(keys),
                                    line=";".join(keys))))
    return min(keys, key=_natural)


def _union_sources(d: Declaration, ids: RecordIds, personas: Mapping[int, tuple[object, str]], where: str,
                   folds: _FoldPartners | None = None) -> list[str]:
    """The keys a union's sources would take, each once, in its order."""
    kinds = folds.kind if folds is not None and d.canonical else None
    return union_source_keys(d.obj, ids, personas, where, kinds)


def union_source_keys(union: object, ids: RecordIds, personas: Mapping[int, tuple[object, str]], where: str = "",
                      kinds: Any = None) -> list[str]:
    """The keys a union's sources (`key_sources`) would take, `<record>#<kind>`, each once, in its order: what a fold
    of unions names a union it gathers by, once its village is keyed and its `legacy` gone. `personas` maps a DSL
    person's id to (the person, its persona id); `kinds` (a fold's `_FoldPartners.kind`) builds a roll's kind from the
    fold's partners. A union with no source, or one of a person no persona is, is a `GenerationError`; one of a record
    `ids` did not count a KeyError."""
    sources: tuple[object, ...] = getattr(union, "key_sources", ())
    if not sources:
        raise GenerationError(str(t("geni.keys.no_source", where=where)))
    keys: list[str] = []
    for source in sources:
        if not isinstance(source, UnionSource):
            raise GenerationError(str(t("geni.keys.no_source", where=where)))
        if source.mention is not None:
            held = personas.get(id(source.mention))
            if held is None or held[0] is not source.mention:
                raise GenerationError(str(t("geni.keys.no_persona", where=where)))
            kind = held[1].rsplit("/", 1)[1]
        elif source.role is not None:
            kind = source.role
        else:
            raise GenerationError(str(t("geni.keys.no_source", where=where)))
        record = ids(source.record)
        if kinds is not None and kind.startswith("family-"):
            kind = kinds(record, union, kind)
        keys.append(f"{record}#{kind}")
    return list(dict.fromkeys(keys))


def _refuse_counted(gen: Any, ids: RecordIds, declarations: list[Declaration],
                    personas: Mapping[int, tuple[object, str]]) -> None:
    """Refuse, once for all of them, every record a declaration's key would be built on whose id is counted
    (`RecordIds.counted`): it moves when a record of its key is inserted before it, and the key with it."""
    counted = {ids(record): (record, first) for record, first in ids.counted()}
    if not counted:
        return
    records = {id(record) for record, _ in counted.values()}
    keyed: set[str] = set()
    for d in declarations:
        if d.canonical and d.rtype == "geni_profile":
            continue                                    # a person's id
        minted_for = getattr(d.obj, "minted_for", None)
        held = personas.get(id(minted_for)) if minted_for is not None else None
        if held is not None and held[0] is minted_for:
            keyed.add(held[1].rpartition("/")[0])
        for source in getattr(d.obj, "key_sources", ()):
            record = getattr(source, "record", None)
            if id(record) in records:
                keyed.add(ids(record))
        if isinstance(d.obj, DocumentOf) and not d.obj.of_set:
            keyed.add(ids(d.obj.subject))
    found = [record_id for record_id in counted if record_id in keyed]
    if not found:
        return
    site = _RecordSites(ids, getattr(gen, "village_dir", None))
    lines = [str(t("geni.keys.counted_record_one", site=site(counted[r][0]), id=r, first=site(counted[r][1]),
                   first_id=ids(counted[r][1])))
             for r in found]
    raise GenerationError(str(t("geni.keys.counted_record", records="\n".join(lines))))


class _RecordSites:
    """`<file>:<line>` of walked records — the line of the call that built each, paired as the ratchet pairs a file's
    calls with its records (`ratchet.record_prints`), each file read once; its file alone where they cannot be
    paired."""

    def __init__(self, ids: RecordIds, village_dir: object) -> None:
        self._ids = ids
        self._village_dir = village_dir
        self._lines: dict[str | None, dict[int, int]] = {}

    def __call__(self, record: object) -> str:
        file, walked = self._ids.walked(record)
        if file is None:
            return "?"
        if file not in self._lines:
            self._lines[file] = self._read(file, walked)
        line = self._lines[file].get(id(record))
        return file if line is None else f"{file}:{line}"

    def _read(self, file: str, walked: list[tuple[object, object]]) -> dict[int, int]:
        from verso.core import plugins, ratchet
        ratcheted = tuple(k.set_type for k in plugins.dsl().kinds if k.ratcheted)
        records = [r for s, r in walked if isinstance(s, ratcheted)]
        try:
            prints = ratchet.record_prints((Path(str(self._village_dir)) / file).read_text(encoding="utf-8"))
        except (OSError, SyntaxError, TypeError):
            return {}
        if len(prints) != len(records):
            return {}
        return {id(r): p.line for r, p in zip(records, prints, strict=True)}


def _set_site(ids: RecordIds, record_set: object, village_dir: object) -> str:
    """`<file>:<line>` of a record set — the line of the statement that binds it in its file; its name where the file
    cannot be read."""
    file, name = ids.site(record_set)
    if file is None or name is None:
        return f"{file or '?'}: {name or type(record_set).__name__}"
    try:
        tree = ast.parse((Path(str(village_dir)) / file).read_text(encoding="utf-8"))
    except (OSError, SyntaxError, TypeError):
        return f"{file}: {name}"
    for node in tree.body:
        targets = node.targets if isinstance(node, ast.Assign) else [node.target] if isinstance(node, ast.AnnAssign) \
            else []
        if any(isinstance(target, ast.Name) and target.id == name for target in targets):
            return f"{file}:{node.lineno}"
    return f"{file}: {name}"


def _natural(key: str) -> tuple[tuple[int, int | str], ...]:
    """A key's order with its numbers compared as numbers: `m3` before `m10`, fund `21` before `100`."""
    return tuple((0, int(part)) if part.isdigit() else (1, part) for part in re.split(r"(\d+)", key) if part)


def _document_key(d: Declaration, ids: RecordIds, where: str, village_dir: object = None) -> str:
    of = d.obj
    if not isinstance(of, DocumentOf):
        raise GenerationError(str(t("geni.keys.no_source", where=where)))
    first = ids.counted_after(of.subject) if of.of_set else None
    if first is not None:
        # A counted set id (`~k`) moves when a set of its book is inserted before it: never a key.
        raise GenerationError(str(t("geni.keys.counted_list", first=_set_site(ids, first, village_dir),
                                    second=_set_site(ids, of.subject, village_dir), key=ids.document(of.subject))))
    key = ids.document(of.subject) if of.of_set else ids(of.subject)
    return key if of.scan == 1 else f"{key}#scan-{of.scan}"
