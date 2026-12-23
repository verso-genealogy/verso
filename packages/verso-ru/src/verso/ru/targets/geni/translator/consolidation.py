"""Profile-consolidation dataclass (move/merge bookkeeping)."""
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any
if TYPE_CHECKING:
    pass
from verso.core.folds.index import persona_slots
from verso.core.records.ids import persona_id, records_of
from verso.ru.messages import t
from verso.ru.targets.geni.translator.keys import FoldRefused
from verso.ru.targets.geni.translator.res_names import _strip_last_name_token




@dataclass
class Consolidation:
    """Optional per-village consolidation config.

    Matches the subset of the earlier generator's names config currently exercised by the
    translator. A village without a config file gets the default empty instance, which
    makes `in_profile_move_list` always return False and causes profiles to flow to
    per-year files only.

    `union_move_list_v2` maps a per-record union's res_name to the target
    consolidated-union res_name (populated from `unions_to_consolidate`'s
    `union_names` lists in legacy).

    `unions_to_consolidate` maps the target consolidated-union res_name to
    hints (`undocumented_partner`, `undocumented_children`, `exclude_children`,
    `override`) applied after merging.

    `mentions` folds a village addressed by its records' ids (`[geni] addresses = "r1"`) whose `legacy` is all
    gone by its persons' mentions instead of `profile_move_list`: a persona's id (a household's implied head `<household>/head`) →
    the id of the person whose fold it is in. The move list is then the translation's own: the feed claims each
    record's personas (`claim_records`), the generator names each appearance's res_name as it mints it
    (`minted`), and a claimed appearance's res_name folds into its person — by that string alone, no spelling
    alias, no surname token stripped. A res_name minted for a folded and an unfolded appearance alike, or for two
    persons' appearances, is refused (`FoldRefused`).

    A lookup answers what the move list holds when it is asked. A res_name asked before the appearance it folds
    was minted (a union fold's `undocumented_children` naming a later record) was answered «not folded», which a
    move list known in advance would not answer: it is noted (`late`), and the translation is made again
    (`verso.ru.pipeline.translate.settle`) with `known`, the move list the first one completed. Such a second
    translation answers every lookup from the start, and holds every appearance it mints to the list (`minted`,
    `check_known`): it is the translation of a move list of the mentions' res_names, known in advance, as is a
    first translation nothing was asked early of.

    `keyed_unions` (a fold by mentions whose union side is written in keys): `union_move_list_v2` maps the key of a
    union a fold gathers (`<record>#<kind>`, the keys its sources take: `keys.union_source_keys`) to the fold, and the
    hints of `unions_to_consolidate` name profiles by key — a mention's id (`r1:…/<role><slot>`, an implied head
    `<record>/head`), a fold's person id, a managed source (`data.…`). A union is redirected by its own sources' keys
    (`union_redirect`), and a hint's key reads as the res_name minted for the appearance it names (`profile_name`), so
    the translation is the one its res_names made. A hint asked of before its appearance is minted is noted `late`, as
    a res_name is, and the translation made again with `known_names`, the res_name each key took the first time. A key
    no record of the village answers is refused after the walk (`check_mentions`).
    """
    profile_move_list: dict[str, Any] = field(default_factory=dict)
    union_move_list_v2: dict[str, Any] = field(default_factory=dict)
    unions_to_consolidate: dict[str, Any] = field(default_factory=dict)
    # Per-consolidation-target "preference" hints from the legacy
    # `profiles_to_consolidate[target]['preference']`. Keyed by target
    # res_name (e.g. 'domna_konstantinovna'); value is a dict with
    # optional 'first_name' / 'nicknames' / 'last_name' etc. Used by
    # `_merge_consolidated` to pin the canonical value when per-record
    # profiles disagree.
    profile_preferences: dict[str, Any] = field(default_factory=dict)
    # Per-consolidation-target "ignore" lists — legacy's
    # `profiles_to_consolidate[target]['ignore']`. List of dicts with
    # attr→value pairs (first_name / middle_name / last_name /
    # birth_last_name); when an incoming per-record profile attribute
    # matches an ignored value, the merge silently drops the variant
    # (no overwrite, no nicknames append).
    profile_ignores: dict[str, Any] = field(default_factory=dict)
    # Per-consolidation-target "override" hints — legacy's
    # `profiles_to_consolidate[target]['override']`. Unlike preference,
    # override UNCONDITIONALLY replaces the existing field value. Applied
    # during finalize after all merges. Values may include first_name,
    # middle_name, last_name, birth_last_name, nicknames, birth, death,
    # current_residence.
    profile_overrides: dict[str, Any] = field(default_factory=dict)

    # additional_info is a list of supplementary GeniProfile objects per
    # consolidation target. Each one carries fields legacy folds into
    # the consolidated profile (last_name, birth_last_name, precise
    # birth/death events) using the same fill-in-if-missing semantics as
    # per-record merges — overrides still win. Mirrors legacy
    # `profiles_to_consolidate[*]['additional_info']`.
    profile_additional_info: dict[str, Any] = field(default_factory=dict)

    # A village addressed by its records' ids: its folds by its persons' mentions (see the class's docstring);
    # None folds by `profile_move_list`.
    mentions: dict[str, str] | None = None
    # A fold by mentions made again: the move list the first translation completed (see the class's docstring).
    known: dict[str, str] | None = None
    # A fold by mentions whose union side names unions and profiles by key (see the class's docstring), and, made
    # again, the res_name each key took in the first translation.
    keyed_unions: bool = False
    known_names: dict[str, str] | None = None

    # Per-target terraform lifecycle ignore_changes attribute lists —
    # `profiles_to_consolidate[*]['lifecycle_ignore_changes']`. The escape
    # hatch for co-author location-derived `projects` drift: the ForceNew
    # replace can't delete such profiles ("Error deleting profile") and an
    # additional_info projects pin can't link them ("Error linking profile
    # to project" / access denied), so the only stable state is to ignore
    # the attribute's diffs entirely.
    profile_lifecycle_ignores: dict[str, Any] = field(default_factory=dict)

    # Known canonical-name substitutions applied by the translator (via
    # names.csv). Legacy `profile_move_list` keys were built with the older
    # spelling; translator emits the canonical spelling. Expand move_list
    # keys so lookups succeed for either spelling.
    _RES_NAME_SPELLING_ALIASES: tuple[tuple[str, str], ...] = (
        ("illarion", "ilarion"),        # Илларион (двойная Л) → Иларион (одна Л)
        ("illarionovna", "ilarionovna"),
        ("illarionovich", "ilarionovich"),
        # Patronymic canonical → orthographic (the new generator emits
        # union res_names using the partner profile's orthographic name
        # fields, while `union_move_list_v2` keys in
        # generate_config_names.py use the canonical spelling).
        ("terentievich", "terentevich"),
        ("terentievna", "terentevna"),
        ("savelievich", "savel'evich"),
        ("savelievna", "savel'evna"),
        ("kondratievich", "kondrat'evich"),
        ("kondratievna", "kondrat'evna"),
        ("zinovievich", "zinov'evich"),
        ("zinovievna", "zinov'evna"),
        ("ermolaevich", "ermilovich"),  # Ермолаевич ↔ Ермилович (variant)
        ("ermolaevna", "ermilovna"),
        # Имя basename: legacy orthographic → canonical. Used by
        # ascending-role census unions whose res_name is built from the
        # parent's canonical patronymic (e.g. Несторовна) while legacy
        # union_move_list_v2 keys still spell it Нестеровна. Direction:
        # `old_tok` must match the existing v2 key, `new_tok` is the
        # form we want to alias to it.
        ("nesterovna", "nestorovna"),
        ("nesterovich", "nestorovich"),
    )

    @property
    def by_mentions(self) -> bool:
        """Whether the folds are the persons' mentions (`mentions`), not the move list's res_names."""
        return self.mentions is not None

    def __post_init__(self):
        # Every union `union_redirect` was asked of, by identity: (the union, the fold it was sent to, or None).
        self.redirected: dict[int, tuple[object, str | None]] = {}
        if self.mentions is not None:
            self._post_init_by_mentions()
            return
        # Config keys that actually MATCHED a produced res_name during this
        # translation, reported as their ORIGINAL spelling (not the alias or
        # stripped form that did the matching). A config entry absent from
        # these sets named a record the corpus does not produce, so it folds
        # nothing — see `verso.ru.consolidation.stale_stubs` (CST001), which is the
        # only consumer. Recording is free and never influences behaviour.
        self.hit_profile_keys: set[str] = set()
        self.hit_union_keys: set[str] = set()
        # alias / stripped spelling -> the original config key it came from.
        self._profile_key_origin: dict[str, str] = {
            k: k for k in self.profile_move_list}
        self._union_key_origin: dict[str, str] = {
            k: k for k in self.union_move_list_v2}

        # Expand both move_lists with known canonical-name alias keys so
        # profile and union lookups succeed for either spelling.
        for old_tok, new_tok in self._RES_NAME_SPELLING_ALIASES:
            for key, target in list(self.profile_move_list.items()):
                if old_tok in key:
                    alias = key.replace(old_tok, new_tok)
                    if alias != key and alias not in self.profile_move_list:
                        self.profile_move_list[alias] = target
                        self._profile_key_origin[alias] = \
                            self._profile_key_origin.get(key, key)
            for key, target in list(self.union_move_list_v2.items()):
                if old_tok in key:
                    alias = key.replace(old_tok, new_tok)
                    if alias != key and alias not in self.union_move_list_v2:
                        self.union_move_list_v2[alias] = target
                        self._union_key_origin[alias] = \
                            self._union_key_origin.get(key, key)
        # Index of move_list keys with their last_name-like token stripped.
        # Value None marks an ambiguous stripped form (two different move_list
        # keys stripped to the same shape pointing to different targets).
        # Used as a fallback when the literal lookup misses.
        self._stripped_index: dict[str, str | None] = {}
        for key, target in self.profile_move_list.items():
            stripped = _strip_last_name_token(key)
            if stripped == key:
                continue
            if stripped in self._stripped_index:
                if self._stripped_index[stripped] != target:
                    self._stripped_index[stripped] = None  # ambiguous
            else:
                self._stripped_index[stripped] = target
                self._profile_key_origin.setdefault(
                    stripped, self._profile_key_origin.get(key, key))
        # Every canonical the config folds records into — whatever it is
        # called, a Заманиловка canonical keeping its first record's name
        # included.
        self._targets: frozenset[str] = frozenset(self.profile_move_list.values())

    def _post_init_by_mentions(self) -> None:
        """`__post_init__` of a fold by mentions: the move list starts empty and grows as the translation mints;
        the union names keep their spelling aliases (they are res_names still)."""
        assert self.mentions is not None
        self.hit_profile_keys = set()
        self.hit_union_keys = set()
        self._profile_key_origin = {}
        self._union_key_origin = {k: k for k in self.union_move_list_v2}
        for old_tok, new_tok in self._RES_NAME_SPELLING_ALIASES if not self.keyed_unions else ():
            for key, target in list(self.union_move_list_v2.items()):
                if old_tok in key:
                    alias = key.replace(old_tok, new_tok)
                    if alias != key and alias not in self.union_move_list_v2:
                        self.union_move_list_v2[alias] = target
                        self._union_key_origin[alias] = self._union_key_origin.get(key, key)
        # The union side by keys: every appearance of the records walked by its key (a DSL person by its persona's
        # id, a household by `<record>/head`), the res_name minted for each key, the keys a hint asked of before it.
        self._ids: Any = None
        self._keyed: dict[int, tuple[object, str]] = {}
        self._name_of_key: dict[str, str] = {}
        self._asked_keys: set[str] = set()
        self._stripped_index = {}
        self.profile_move_list = dict(self.known) if self.known is not None else {}
        self._profile_key_origin = {k: k for k in self.profile_move_list}
        self._targets = frozenset(self.mentions.values())
        # The appearances the feed claimed for a fold, by identity: (the object, the person's id).
        self._claimed: dict[int, tuple[object, str]] = {}
        # Every res_name a lookup missed, and every res_name minted for an appearance no fold claims.
        self._asked: set[str] = set()
        self._unfolded: set[str] = set()
        # The res_names a lookup missed before the appearance they fold was minted; those of `known` minted again.
        self.late: set[str] = set()
        self._minted_known: set[str] = set()

    def claim(self, appearance: object, persona: str) -> None:
        """A fold by mentions: `appearance` (a DSL person, or a household for its implied head) is the persona
        `persona`; the one a person mentions is its person's fold."""
        if self.mentions is None:
            return
        person = self.mentions.get(persona)
        if person is not None:
            self._claimed[id(appearance)] = (appearance, person)

    def claim_records(self, record_set: object, ids: Any) -> None:
        """`claim` every persona of a record set (and every record as a household, for its implied head) by the
        ids `ids` counted; a record it did not count is passed over. Nothing in a fold by `profile_move_list`."""
        if self.mentions is None:
            return
        self._ids = ids
        for record in records_of(record_set):
            try:
                record_id = ids(record)
            except KeyError:
                continue
            self.claim(record, f"{record_id}/head")
            if self.keyed_unions:
                self._keyed[id(record)] = (record, f"{record_id}/head")
            for role, slot, who in persona_slots(record):
                persona = ids.persona(record, role, slot)
                self.claim(who, persona)
                if self.keyed_unions:
                    self._keyed.setdefault(id(who), (who, persona))

    def minted(self, appearance: object, res_name: str) -> None:
        """A fold by mentions: the generator minted `res_name` for `appearance`. A claimed one's res_name joins
        the move list, to its person (one a lookup already missed is noted `late`); refused (`FoldRefused`)
        where an appearance of the other kind, or another person's, holds it — and, made again (`known`), where it
        is not what the first translation minted. Nothing in a fold by `profile_move_list`."""
        if self.mentions is None:
            return
        if self.keyed_unions:
            self._minted_key(appearance, res_name)
        held = self._claimed.get(id(appearance))
        folded = self.profile_move_list.get(res_name)
        if held is None or held[0] is not appearance:
            if folded is not None:
                raise FoldRefused(str(t("geni.keys.fold_shared", res_name=res_name, person=folded)))
            self._unfolded.add(res_name)
            return
        person = held[1]
        if folded is not None and folded != person:
            raise FoldRefused(str(t("geni.keys.fold_two_persons", res_name=res_name, first=folded,
                                        second=person)))
        if res_name in self._unfolded:
            raise FoldRefused(str(t("geni.keys.fold_shared", res_name=res_name, person=person)))
        if self.known is not None:
            if folded is None:
                raise FoldRefused(str(t("geni.keys.fold_unsettled", res_name=res_name, person=person)))
            self._minted_known.add(res_name)
            return
        if res_name in self._asked:
            self.late.add(res_name)
        self.profile_move_list[res_name] = person
        self._profile_key_origin[res_name] = res_name

    def _minted_key(self, appearance: object, res_name: str) -> None:
        """The union side by keys: `res_name` minted for `appearance` is the res_name of its key (the first minted for
        it, as the generator keeps); a key a hint asked of before is noted `late`, and one the first translation
        minted otherwise is refused (`FoldRefused`)."""
        held = self._keyed.get(id(appearance))
        if held is None or held[0] is not appearance:
            return
        key = held[1]
        if key in self._name_of_key:
            return
        self._name_of_key[key] = res_name
        if self.known_names is not None:
            if key in self.known_names and self.known_names[key] != res_name:
                raise FoldRefused(str(t("geni.keys.fold_unsettled", res_name=self.known_names[key], person=key)))
        elif key in self._asked_keys:
            self.late.add(key)

    def profile_name(self, name: str) -> str:
        """The res_name a union fold's hint names a profile by: `name` as written, but a key of the union side by keys
        (`r1:…`), which reads as the res_name minted for its appearance — the first translation's (`known_names`)
        before it is minted again, else the key itself, noted (`late`: the translation is made again)."""
        if not self.keyed_unions or not name.startswith("r1:"):
            return name
        found = self._name_of_key.get(name)
        if found is None and self.known_names is not None:
            found = self.known_names.get(name)
        if found is not None:
            return found
        if self.known_names is None:
            self._asked_keys.add(name)
        return name

    def names_of_keys(self) -> dict[str, str]:
        """The union side by keys: the res_name each appearance's key was minted as (a translation made again reads
        its hints by them: `known_names`)."""
        return dict(self._name_of_key)

    def minted_name(self, name: str) -> str | None:
        """`profile_name` after the translation, asking nothing: the res_name a hint's key was minted as, None for a
        key no appearance minted (a name not of the union side by keys: itself)."""
        if not self.keyed_unions or not name.startswith("r1:"):
            return name
        return self._name_of_key.get(name)

    def folded_names(self) -> dict[str, list[str]]:
        """{the fold's id: the res_names it gathers, sorted}, of a fold by mentions after its translation — what the
        config of a village that writes `legacy` lists as `profile_names`."""
        names: dict[str, list[str]] = {}
        for res_name, person in self.profile_move_list.items():
            names.setdefault(person, []).append(res_name)
        return {person: sorted(held) for person, held in names.items()}

    def hinted_names(self) -> frozenset[str]:
        """The res_names of the profiles the union folds' hints name by key, after the translation: a union side in
        res_names writes them in the config's text, one in keys does not."""
        if not self.keyed_unions:
            return frozenset()
        names: set[str] = set()
        for hint in self.unions_to_consolidate.values():
            partner = hint.get("undocumented_partner")
            for name in (*hint.get("undocumented_children", ()), *hint.get("exclude_children", ()),
                         *((partner,) if partner else ())):
                if name.startswith("r1:") and (minted := self.minted_name(name)) is not None:
                    names.add(minted)
        return frozenset(names)

    def union_redirect(self, union: object) -> str | None:
        """`union_redirect_target` of a union: by its res_name, or, the union side by keys, by the keys its sources take
        (the first a fold names, a hit recorded by that key). Every union asked of is remembered with the fold it was
        sent to (`redirected`): what the res_names of a union side are held to as keys."""
        if not self.keyed_unions:
            target = self.union_redirect_target(getattr(union, "res_name", ""))
        else:
            target = None
            for key in self._union_keys(union):
                if key in self.union_move_list_v2:
                    self.hit_union_keys.add(key)
                    target = self.union_move_list_v2[key]
                    break
        self.redirected.setdefault(id(union), (union, target))
        return target

    def _union_keys(self, union: object) -> list[str]:
        """The keys a union's sources take (`keys.union_source_keys`), none for one that cannot be keyed."""
        from verso.ru.targets.geni.translator.keys import GenerationError, union_source_keys
        if self._ids is None:
            return []
        try:
            return union_source_keys(union, self._ids, self._keyed)
        except (GenerationError, KeyError):
            return []

    def check_mentions(self, ids: Any) -> None:
        """A fold by mentions, after a walk of every record (`ids` counted them): each mention names a persona of a
        record walked, or the role a record implies (`<record>/head`) — refused (`FoldRefused`) otherwise: a stale id
        would fold nothing, in silence. A mention of a record the translation was not fed is dormant, not stale."""
        if self.mentions is None:
            return
        from verso.core import plugins
        rules = plugins.folds()
        implies = rules.implies if rules is not None else None
        held: set[str] = set()
        for record, record_id in ids.records():
            for role, slot, _ in persona_slots(record):
                held.add(ids.persona(record, role, slot))
            for role in (implies(record) if implies is not None else {}):
                held.add(persona_id(record_id, role, None))
        for mention in sorted(set(self.mentions) - held):
            raise FoldRefused(str(t("geni.keys.fold_stale", mention=mention, person=self.mentions[mention])))
        if self.keyed_unions:
            self._check_union_keys(ids, held)

    def _check_union_keys(self, ids: Any, held: set[str]) -> None:
        """The union side by keys, after a walk of every record: each union key names a record of the village, each
        hint's key a persona of one (or the role a record implies) — refused (`FoldRefused`) otherwise, as a stale
        mention is. A key of a record that holds no such union folds nothing: `check_geni_layer` says it."""
        records = {record_id for _, record_id in ids.records()}
        for key, fold in self.union_move_list_v2.items():
            if key.partition("#")[0] not in records:
                raise FoldRefused(str(t("geni.keys.union_key_stale", fold=fold, key=key)))
        for fold, hint in self.unions_to_consolidate.items():
            partner = hint.get("undocumented_partner")
            for name in (*hint.get("undocumented_children", ()), *hint.get("exclude_children", ()),
                         *((partner,) if partner else ())):
                if name.startswith("r1:") and name not in held:
                    raise FoldRefused(str(t("geni.keys.profile_key_stale", fold=fold, key=name)))

    def check_known(self) -> None:
        """A fold by mentions made again (`known`), after its translation: every res_name of the first one was
        minted again, for its person — refused (`FoldRefused`) otherwise."""
        if self.known is None:
            return
        for res_name in sorted(set(self.known) - self._minted_known):
            raise FoldRefused(str(t("geni.keys.fold_unsettled", res_name=res_name, person=self.known[res_name])))

    def _match(self, res_name: str) -> tuple[str, str] | None:
        """(the move-list key `res_name` matched, its consolidated target), or
        None if no unambiguous match. Tries, in order:
          1. literal profile_move_list;
          2. stripped res_name against literal profile_move_list;
          3. literal res_name against the stripped_index.
        Ambiguous stripped entries (value None) are treated as a miss so
        the profile stays in its per-year file. A fold by mentions: the
        literal lookup alone, a miss remembered (`minted`).
        """
        if res_name in self.profile_move_list:
            return res_name, self.profile_move_list[res_name]
        if self.mentions is not None:
            if self.known is None:
                self._asked.add(res_name)
            return None
        stripped = _strip_last_name_token(res_name)
        if stripped != res_name and stripped in self.profile_move_list:
            return stripped, self.profile_move_list[stripped]
        if res_name in self._stripped_index:
            target = self._stripped_index[res_name]
            if target is not None:
                return res_name, target
        return None

    def _resolve_target(self, res_name: str) -> str | None:
        """Return the consolidated target for `res_name`, or None — recording
        which config entry the match came from (`stale_stubs` reads that)."""
        found = self._match(res_name)
        if found is None:
            return None
        self._record_profile_hit(found[0])
        return found[1]

    def config_name_for(self, res_name: str) -> str | None:
        """The `profile_names` entry that folds `res_name`, as the config
        writes it, or None when nothing does. A rename of a name token
        (`illarion` → `ilarion`) leaves the config spelling behind the res_name
        the translator now mints; the fold still applies, and a reader holding
        the config's string needs this to find the record. Records no hit."""
        found = self._match(res_name)
        if found is None:
            return None
        return self._profile_key_origin.get(found[0], found[0])

    def _record_profile_hit(self, matched_key: str) -> None:
        self.hit_profile_keys.add(
            self._profile_key_origin.get(matched_key, matched_key))

    def union_name_written(self, res_name: str) -> str:
        """The name a fold of unions writes for a union's res_name: itself, or the spelling of `union_move_list_v2` it
        stands in for (a spelling alias)."""
        return self._union_key_origin.get(res_name, res_name)

    def union_redirect_target(self, res_name: str) -> str | None:
        """The `union_move_list_v2` target for a per-record union's res_name,
        or None. Records the hit so `stale_stubs` can tell a config entry that
        matched nothing from one that did — go through this rather than
        indexing `union_move_list_v2` directly."""
        if res_name not in self.union_move_list_v2:
            return None
        self.hit_union_keys.add(self._union_key_origin.get(res_name, res_name))
        return self.union_move_list_v2[res_name]

    def is_target(self, res_name: str) -> bool:
        """Whether `res_name` is a canonical the config folds records into."""
        return res_name in self._targets

    def in_profile_move_list(self, res_name: str) -> bool:
        return self._resolve_target(res_name) is not None

    def move_to_new_name(self, res_name: str) -> str:
        target = self._resolve_target(res_name)
        return target if target is not None else res_name
