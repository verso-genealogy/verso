"""A village's record sets fed to a `TerraformGenerator`: the DSL→domain translation.

Moved verbatim out of `verso.ru.cli.generate_tf` before 0.1.0. The generator's own entry point
(`verso.ru.cli.generate_tf.main`) writes the tree; everything else that asks what a
village translates to — the consolidation checks, the facts loader, the familio and
timeline generators, the review ratchet — calls `translate_village`. It sits beside
`make_consolidation`, which builds the translator's `Consolidation` from a village's
config (verbatim from `verso.core.pipeline.config`).
"""

from __future__ import annotations

import copy
from pathlib import Path
from typing import Any

from verso.ru import corpus_data
from verso.core import ratchet
from verso.ru.dsl.records.births import BirthRecords
from verso.ru.dsl.records.census import CensusRecords
from verso.ru.dsl.records.deaths import DeathRecords
from verso.ru.dsl.records.external_sources import ExternalSourceRecords
from verso.ru.dsl.records.marriages import MarriageRecords
from verso.ru.dsl.records.name_lists import NameListRecords
from verso.core.pipeline.config import village_config
from verso.core.pipeline.load import discover_records
from verso.core.records.ids import RecordIds


def _ignore_event_date(profile, event_name: str):
    """The GeniDate of `profile`'s named event for an `ignore` entry, or None
    when that event isn't set on the ignore GeniProfile."""
    event = getattr(profile, event_name, None)
    return event.date if event is not None else None


def make_consolidation(gcn, *, known: dict[str, str] | None = None, known_names: dict[str, str] | None = None):
    """Build a `Consolidation` from a village's `generate_config_names` module.

    Extracts the per-target preference / override / additional_info / ignore
    hints from `profiles_to_consolidate` plus the three move lists. Shared by
    the geni and familio generation entry points so both observe identical
    consolidation behaviour (the familio projection keys on the SAME canonical
    res_names the geni consolidation produces).

    A village addressed by its records' ids folds by its persons' mentions (`gcn.fold_mentions`,
    `Consolidation.mentions`) once its `legacy` is gone; `known`, the move list a first translation of them completed
    (`settle`), and `known_names` the res_name each key of a union side written in keys (`gcn.keyed_unions`) took
    in it."""
    from verso.ru.targets.geni.translator import Consolidation

    profile_preferences: dict[str, Any] = {}
    profile_overrides: dict[str, Any] = {}
    profile_additional_info: dict[str, Any] = {}
    profile_lifecycle_ignores: dict[str, Any] = {}
    profile_ignores: dict[str, Any] = {}
    profile_move_from_names: dict[str, str] = {}
    for target, cfg_entry in getattr(gcn, "profiles_to_consolidate", {}).items():
        if not isinstance(cfg_entry, dict):
            continue
        for stub in cfg_entry.get("profile_names", []) or []:
            if isinstance(stub, str):
                profile_move_from_names[stub] = target
        pref = cfg_entry.get("preference")
        if pref is not None:
            profile_preferences[target] = {
                "first_name": getattr(pref, "first_name", None),
                "middle_name": getattr(pref, "middle_name", None),
                "last_name": getattr(pref, "last_name", None),
                "birth_last_name": getattr(pref, "birth_last_name", None),
                "nicknames": list(getattr(pref, "nicknames", []) or []),
            }
        override = cfg_entry.get("override")
        if override is not None:
            # Pass the raw GeniProfile object through; translator
            # selectively copies fields it supports.
            profile_overrides[target] = override
        add_infos = cfg_entry.get("additional_info")
        if add_infos:
            profile_additional_info[target] = list(add_infos)
        lifecycle_ignores = cfg_entry.get("lifecycle_ignore_changes")
        if lifecycle_ignores:
            profile_lifecycle_ignores[target] = list(lifecycle_ignores)
        ignores = cfg_entry.get("ignore")
        if ignores:
            profile_ignores[target] = [
                {
                    "first_name": getattr(p, "first_name", None),
                    "middle_name": getattr(p, "middle_name", None),
                    "last_name": getattr(p, "last_name", None),
                    "birth_last_name": getattr(p, "birth_last_name", None),
                    "title": getattr(p, "title", None),
                    # Event-date ignores (suppress a known-spurious
                    # birth/death/baptism/burial date conflict during
                    # consolidation-conflict validation). `GeniProfile`
                    # wraps each in a `GeniEvent`; we pass the `GeniDate`.
                    "birth.date": _ignore_event_date(p, "birth"),
                    "death.date": _ignore_event_date(p, "death"),
                    "baptism.date": _ignore_event_date(p, "baptism"),
                    "burial.date": _ignore_event_date(p, "burial"),
                }
                for p in ignores
            ]
    mentions = getattr(gcn, "fold_mentions", None)
    if mentions is not None:
        # A village addressed by its records' ids with no `legacy` left: its folds are its persons' mentions, the
        # move list the translation's own (`Consolidation.mentions`).
        merged_move_list: dict[str, Any] = {}
    else:
        merged_move_list = dict(gcn.profile_move_list)
        for stub, target in profile_move_from_names.items():
            merged_move_list.setdefault(stub, target)
    return Consolidation(
        mentions=dict(mentions) if mentions is not None else None,
        known=known if mentions is not None else None,
        keyed_unions=mentions is not None and bool(getattr(gcn, "keyed_unions", False)),
        known_names=known_names if mentions is not None else None,
        profile_move_list=merged_move_list,
        union_move_list_v2=dict(getattr(gcn, "union_move_list_v2", {})),
        unions_to_consolidate=dict(getattr(gcn, "unions_to_consolidate", {})),
        profile_preferences=profile_preferences,
        profile_overrides=profile_overrides,
        profile_additional_info=profile_additional_info,
        profile_lifecycle_ignores=profile_lifecycle_ignores,
        profile_ignores=profile_ignores,
    )


def settle(gen, village_dir, config: Any = None):
    """The consolidation a fold by mentions is translated again with, or None: a first translation a lookup asked a
    res_name of before the appearance it folds was minted (`Consolidation.late`) answered it otherwise than its
    finished move list does, and the second, made with that list (`known`), answers as it from the start. Its config
    is `config` — one no translation was made with — or the village's, read again: a translation mutates objects of
    the config it was made with (an override's events)."""
    c = gen.consolidation
    if not c.by_mentions or c.known is not None or not c.late:
        return None
    return make_consolidation(config if config is not None else village_config(Path(village_dir)),
                              known=dict(c.profile_move_list),
                              known_names=c.names_of_keys() if c.keyed_unions else None)


def feed_all_records(gen, village_dir, years: list[int] | None,
                     skipped: list[tuple[Path, Exception]], *,
                     admit_all_unreviewed: bool = False,
                     seen: list[tuple[str, Any, ratchet.RecordPrint]] | None = None,
                     ids: RecordIds | None = None,
                     untranslated: list[tuple[str, Any]] | None = None,
                     warn: bool = True, lists: tuple[str, ...] = ("geni",)) -> None:
    """Discover every DSL record container under `village_dir` and route it to
    the matching `gen.add_*_records` method, in legacy iteration order. `years`
    restricts discovery; `skipped` collects files that failed to import; `ids`
    counts the records' ids as they are discovered (`discover_records`);
    `untranslated` takes the record sets the translator does not read (a
    divorce) as (source file, record set), fed to nothing; `warn` false, a file
    skipped is not said (a translation made again: its first said it)."""
    beside: list[tuple[Path, str, object]] = []
    if gen.consolidation.by_mentions and ids is None:
        ids = RecordIds.for_village(village_dir)    # a fold by mentions claims its personas by their ids
    for dsl_path, _, records in discover_records(
            str(village_dir), year=years or None, skipped=skipped,
            admit_all_unreviewed=admit_all_unreviewed, seen=seen, ids=ids,
            untranslated=beside if untranslated is not None else None, warn=warn, lists=lists):
        # Cat A1: DSL files whose basename starts with `other_` carry
        # records from a secondary parish (Неелово / Ябедные Пепелищи) that
        # appeared in the main village's residents' lives; route them to
        # `mk_YEAR_other_{type}.tf` matching legacy's 10 files.
        if dsl_path.name.startswith("other_"):
            records._other_parish = True  # type: ignore[attr-defined]  # dynamic routing flag
        gen.fed_sources.append((dsl_path.name, records))
        gen.consolidation.claim_records(records, ids)
        if isinstance(records, BirthRecords):
            gen.add_birth_records(records)
        elif isinstance(records, MarriageRecords):
            gen.add_marriage_records(records)
        elif isinstance(records, DeathRecords):
            gen.add_death_records(records)
        elif isinstance(records, CensusRecords):
            # Covers исповедные росписи too: an ИР re-labels the same
            # emitter through `CONFESSION_LIST` (file_prefix /
            # household_label / …), it is not a separate record type.
            gen.add_census_records(records)
        elif isinstance(records, ExternalSourceRecords):
            gen.add_external_source_records(records)
        elif isinstance(records, NameListRecords):
            gen.add_name_list_records(records)
    if untranslated is not None:
        untranslated += [(dsl_path.name, records) for dsl_path, _, records in beside]
    if not years:                                   # every record walked: a mention none holds is stale
        gen.consolidation.check_mentions(ids)


def translate_village(village_dir, years: list[int] | None = None, *,
                      strict: bool = False, use_consolidation: bool = True,
                      admit_all_unreviewed: bool = False,
                      seen: list[tuple[str, Any, ratchet.RecordPrint]] | None = None,
                      ids: RecordIds | None = None,
                      untranslated: list[tuple[str, Any]] | None = None,
                      config: Any = None, lists: tuple[str, ...] = ("geni",)):
    """Run the full DSL→domain translation for a village and `finalize()`.

    `config`: the consolidation config to translate with in place of the village's own (`village_config`) — the
    codemod of the folds translates with the old file it is converting. A fold by mentions translated again (`settle`)
    is translated with a copy of it as it was given.

    Loads `generate_config_names.py` (when present) into a `Consolidation`,
    discovers + feeds all DSL records, and finalizes the generator. Returns
    `(gen, skipped)`. This is the reusable translation core: `main()` inlines
    an equivalent flow (with geni-specific moved-block + output handling),
    while `generate_familio_tf` calls this to obtain the consolidated
    `GeniProfile` / `GeniUnion` domain model via `gen.canonical_profiles()` /
    `gen.canonical_unions()`.

    `use_consolidation=False` ignores the village's config entirely, so
    `canonical_profiles()` returns the RAW per-record res_names the DSL emits
    before any folding. That is the corpus you want when asking "what did this
    name become" (`verso.ru.consolidation.stale_stubs --suggest`): a stale entry's
    counterpart is usually itself folded, so it is absent from the consolidated
    set and the question looks unanswerable.

    Raises `RuntimeError` when `strict` and any DSL file was skipped (a skipped
    file silently drops its records — callers project a partial tree otherwise).

    `admit_all_unreviewed` / `seen`: the ratchet's seeding pass (`discover_records`).
    `ids`: every record's id, counted as the records are discovered.
    `untranslated`: takes the record sets the translation does not read (`feed_all_records`).
    `lists`: the village's lists that admit an unreviewed record (`village_modules`): Geni's, and Familio's
    for Familio's translation.
    """
    from verso.ru.targets.geni.translator import TerraformGenerator

    village_dir = Path(village_dir)
    consolidation = None
    gcn = (config if config is not None else village_config(village_dir)) if use_consolidation else None
    # A given config of a fold by mentions, as it was given, for a translation made again (`settle`).
    pristine = copy.deepcopy(gcn) if config is not None and getattr(gcn, "fold_mentions", None) is not None else None
    if gcn is not None:
        consolidation = make_consolidation(gcn)
    settings = corpus_data.village(village_dir)

    def once(consolidation, warn=True):
        gen = TerraformGenerator(
            village_dir=str(village_dir),
            consolidation=consolidation,
            projects=list(settings.projects),
            extra_project_rules=dict(settings.project_rules),
            prev_revision=settings.prev_revision,
        )
        skipped: list[tuple[Path, Exception]] = []
        feed_all_records(gen, village_dir, years, skipped,
                         admit_all_unreviewed=admit_all_unreviewed, seen=seen, ids=ids,
                         untranslated=untranslated, warn=warn, lists=lists)
        if strict and skipped:
            raise RuntimeError(
                f"{len(skipped)} DSL file(s) skipped due to import failure: "
                + ", ".join(str(p) for p, _ in skipped)
            )
        gen.finalize()
        return gen, skipped

    gen, skipped = once(consolidation)
    again = settle(gen, village_dir, pristine) if gcn is not None else None
    if again is not None:
        # A fold by mentions made again (`settle`): the caller's lists and ids are of the records walked now.
        for held in (seen, untranslated):
            if held is not None:
                held.clear()
        if ids is not None:
            ids.reset()
        gen, skipped = once(again, warn=False)
        gen.consolidation.check_known()
    return gen, skipped
