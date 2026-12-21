"""The Geni target layer of a village's folds: `<village>/geni.py`, never published.

What only Geni needs of a fold lives here, beside the neutral `persons/*.py`: the res_names a person's profiles
were addressed by (`legacy`, verbatim, until the addresses move to the person ids — a village addressed by its
records' ids folds by them while any stands, and by the person's mentions once none is left), which of them keeps
its profile (`keeper`; with no legacy, the id of a mention), the state blocks (`moved`, `adopt_external`), `lifecycle_ignore_changes`, the raw
`GeniProfile`s of the fields only Geni reads (`override=`'s `about`, `additional_info=`'s `projects` and
`about`), and the union folds (`geni_union`). A plugin's adapter rebuilds today's consolidation structures from
this layer and the persons' options (ru: `verso.ru.targets.geni.legacy_config`).

    from verso.core.targets.geni import GeniProfile
    from verso.core.targets.geni.layer import KNOWN, geni, geni_union

    geni("ivan_petrovich_brjukvin", legacy=["_1850_…_father", "_1858_…_deceased"], moved=True,
         additional_info=[GeniProfile(projects=["data.geni_project.x.id"]), KNOWN])

`KNOWN` places the person's `known=` groups among the raw items, where today's `additional_info` held them;
without it they come first.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path

from verso.core import places
from verso.core.folds.load import collecting, collector, fold_source, run_file, site
from verso.core.folds.model import FoldError, FoldErrors, Folds, Mention, Site
from verso.core.messages import t
from verso.core.targets.geni.profile import GeniProfile
from verso.core.targets.geni.union import GeniUnion

GENI_FILE = "geni.py"


class _Known:
    """Where a person's `known=` groups stand among `additional_info=`'s raw items."""

    def __repr__(self) -> str:
        return "KNOWN"


KNOWN = _Known()

# The fields of a raw `GeniProfile` that only Geni reads, by option: everything else of a person is the
# neutral layer's (`persons/*.py`), and a field no mode reads is refused there and here alike.
GENI_ONLY: dict[str, frozenset[str]] = {
    "override": frozenset({"about"}),
    "additional_info": frozenset({"projects", "about"}),
}
# The fields `GeniProfile` takes, as its keywords name them.
PROFILE_FIELDS = ("gender", "first_name", "middle_name", "last_name", "birth_last_name", "nicknames", "title", "alive",
                  "public", "birth", "baptism", "death", "burial", "cause_of_death", "current_residence", "occupation",
                  "projects", "about", "source_date", "source_date_error", "source", "sources")
# The neutral layer's: a raw profile that writes one is told where it belongs.
NEUTRAL_FIELDS = frozenset({"first_name", "middle_name", "last_name", "birth_last_name", "nicknames", "birth", "baptism",
                            "death", "burial", "cause_of_death", "current_residence", "occupation"})
_EMPTY = GeniProfile()


def set_fields(profile: GeniProfile) -> list[str]:
    """The fields a raw profile sets: those that differ from an empty `GeniProfile()`."""
    return [f for f in PROFILE_FIELDS if getattr(profile, f) != getattr(_EMPTY, f)]


@dataclass(frozen=True)
class GeniEntry:
    """One person's Geni side."""
    person: str
    legacy: tuple[str, ...] = ()
    keeper: str | None = None
    moved: bool = False
    adopt_external: bool = False
    lifecycle_ignore_changes: tuple[str, ...] = ()
    override: GeniProfile | None = None
    additional_info: tuple[GeniProfile | _Known, ...] = ()
    places: tuple[tuple[str, str], ...] = ()    # (event field, location body): a place not of the corpus
    site: Site | None = field(default=None, compare=False)


@dataclass(frozen=True)
class UnionEntry:
    """One union fold: the unions it gathers under `key` (their res_names, or their keys), and its options."""
    key: str
    union_names: tuple[str, ...] = ()
    exclude_children: tuple[str, ...] = ()
    undocumented_children: tuple[str, ...] = ()
    undocumented_partner: str | None = None
    override: GeniUnion | None = None
    site: Site | None = field(default=None, compare=False)


@dataclass(frozen=True)
class GeniLayer:
    """A village's `geni.py`: its entries and union folds in the order written, its text, and what its load
    warns of (a union name in two folds: the later wins, as `union_move_list_v2` lets it)."""
    entries: tuple[GeniEntry, ...] = ()
    unions: tuple[UnionEntry, ...] = ()
    text: str = ""
    warnings: tuple[str, ...] = ()


def _strings(value: object, what: str, where: Site | None) -> tuple[str, ...]:
    if isinstance(value, str) or not isinstance(value, list | tuple):
        raise FoldError(where, t("geni_layer.strings", what=what, value=repr(value)))
    items: list[object] = list(value)  # pyright: ignore[reportUnknownArgumentType] — checked item by item
    if not all(isinstance(i, str) and i for i in items):
        raise FoldError(where, t("geni_layer.strings", what=what, value=repr(value)))
    return tuple(str(i) for i in items)


def _check_raw(profile: object, option: str, where: Site | None) -> GeniProfile:
    if not isinstance(profile, GeniProfile):
        raise FoldError(where, t("geni_layer.not_a_profile", option=option, value=repr(profile)))
    for name in set_fields(profile):
        if name in GENI_ONLY[option]:
            continue
        if name in NEUTRAL_FIELDS:
            raise FoldError(where, t("geni_layer.neutral", option=option, field=name))
        raise FoldError(where, t("geni_layer.unread", option=option, field=name))
    return profile


EVENTS = ("birth", "baptism", "death", "burial")


def _corpus_key(body: str) -> str | None:
    return places.current().key_for_body(body)


def geni(person_id: str, *, legacy: Sequence[str] = (), keeper: str | None = None, moved: bool = False,
         adopt_external: bool = False, lifecycle_ignore_changes: Sequence[str] = (),
         override: GeniProfile | None = None,
         additional_info: Sequence[GeniProfile | _Known] = (),
         places: Mapping[str, str] | None = None) -> GeniEntry:
    """A person's Geni side: its legacy res_names (verbatim, in order), the keeper among them, the state blocks,
    and the raw profiles of the fields only Geni reads. `places` gives an event of the person's facts a location
    that is no place of the corpus, as a raw body (`{"death": '''city = …'''}`): the one `known=`/`fixed=` event
    of that kind without a place takes it on Geni, and the neutral layer keeps the event without it."""
    where = site()
    raw_places: list[tuple[str, str]] = []
    for event, body in (places or {}).items():
        if event not in EVENTS or not isinstance(body, str) or not body.strip():  # pyright: ignore[reportUnnecessaryIsInstance]
            raise FoldError(where, t("geni_layer.place_event", event=event))
        key = _corpus_key(body)
        if key is not None:
            raise FoldError(where, t("geni_layer.place_known", event=event, key=key))
        raw_places.append((event, body))
    items: list[GeniProfile | _Known] = []
    for item in additional_info:
        items.append(item if item is KNOWN else _check_raw(item, "additional_info", where))
    if items.count(KNOWN) > 1:
        raise FoldError(where, t("geni_layer.known_twice"))
    entry = GeniEntry(person_id, _strings(legacy, "legacy", where), keeper, bool(moved), bool(adopt_external),
                      _strings(lifecycle_ignore_changes, "lifecycle_ignore_changes", where),
                      None if override is None else _check_raw(override, "override", where), tuple(items),
                      tuple(raw_places), where)
    c = collector()
    if c is not None:
        c.target.append(entry)
    return entry


def geni_union(key: str, *, union_names: Sequence[str] = (), exclude_children: Sequence[str] = (),
               undocumented_children: Sequence[str] = (), undocumented_partner: str | None = None,
               override: GeniUnion | None = None) -> UnionEntry:
    """A union fold: the unions gathered under `key`, and its options as today's `unions_to_consolidate` — the unions
    and the hints' profiles by res_name, or, in a village addressed by its records' ids whose `legacy` is gone, by key
    (a union's `<record>#<kind>`, a mention's id); `key` is the fold's name either way."""
    where = site()
    if override is not None and not isinstance(override, GeniUnion):  # pyright: ignore[reportUnnecessaryIsInstance]
        raise FoldError(where, t("geni_layer.not_a_union", value=repr(override)))
    entry = UnionEntry(key, _strings(union_names, "union_names", where),
                       _strings(exclude_children, "exclude_children", where),
                       _strings(undocumented_children, "undocumented_children", where),
                       undocumented_partner, override, where)
    c = collector()
    if c is not None:
        c.target.append(entry)
    return entry


def location(name: str) -> str:
    """A corpus place's location body by its name, for a union's `marriage` (`places.toml`)."""
    body = places.current().bodies.get(name)
    if body is None:
        raise FoldError(site(), t("geni_layer.place", place=name))
    return body


def read_geni_layer(village_dir: Path) -> tuple[GeniLayer, list[FoldError]]:
    """The calls of a village's `geni.py`, unchecked, and what failed to run; an empty layer without the file."""
    root = Path(village_dir)
    path = root / GENI_FILE
    if not path.is_file():
        return GeniLayer(), []
    with collecting(root) as c:
        errors = run_file(path, c)
    entries = tuple(e for e in c.target if isinstance(e, GeniEntry))
    unions = tuple(e for e in c.target if isinstance(e, UnionEntry))
    return GeniLayer(entries, unions, fold_source(path)), errors


def check_layer(layer: GeniLayer, folds: Folds, *, keyed: bool = False) -> tuple[list[FoldError], list[str]]:
    """The layer against the folds: each entry names a person of the folds, once; a keeper is one of its legacy
    strings — or, in a village addressed by its records' ids (`keyed`), the id of one of the person's mentions; no
    legacy string sits in two entries; no union key twice. A union name in two folds is a warning."""
    errors: list[FoldError] = []
    persons = {p.id for p in folds.persons}
    mentioned = {p.id: {m.id if isinstance(m, Mention) else f"{m.record}/{m.role}" for m in p.mentions}
                 for p in folds.persons}
    seen: dict[str, Site | None] = {}
    strings: dict[str, str] = {}
    for e in layer.entries:
        if e.person not in persons:
            errors.append(FoldError(e.site, t("geni_layer.no_person", id=e.person)))
        if e.person in seen:
            errors.append(FoldError(e.site, t("geni_layer.twice", id=e.person, site=seen[e.person])))
        seen.setdefault(e.person, e.site)
        if e.keeper is not None and e.keeper not in e.legacy and not (
                keyed and e.keeper in mentioned.get(e.person, ())):
            # Keyed, an entry with no legacy keeps a mention alone.
            errors.append(FoldError(e.site, t("geni_layer.keeper_mention", keeper=e.keeper) if keyed and not e.legacy
                                    else t("geni_layer.keeper", keeper=e.keeper)))
        for s in e.legacy:
            if s in strings and strings[s] != e.person:
                errors.append(FoldError(e.site, t("geni_layer.legacy_twice", legacy=s, id=strings[s])))
            strings.setdefault(s, e.person)
    keys: dict[str, Site | None] = {}
    names: dict[str, str] = {}
    warnings: list[str] = []
    for u in layer.unions:
        if u.key in keys:
            errors.append(FoldError(u.site, t("geni_layer.union_twice", key=u.key, site=keys[u.key])))
        keys.setdefault(u.key, u.site)
        for name in u.union_names:
            if name in names and names[name] != u.key:
                warnings.append(str(t("geni_layer.union_name_twice", name=name, first=names[name], second=u.key)))
            names[name] = u.key
    return errors, warnings


def load_geni_layer(village_dir: Path, folds: Folds) -> GeniLayer:
    """A village's `geni.py`, checked against its folds; `FoldErrors` holds every error."""
    from verso.core.corpus_data import addresses_mode
    layer, errors = read_geni_layer(village_dir)
    more, warnings = check_layer(layer, folds, keyed=addresses_mode(village_dir) == "r1")
    errors += more
    if errors:
        raise FoldErrors(errors)
    return GeniLayer(layer.entries, layer.unions, layer.text, tuple(warnings))
