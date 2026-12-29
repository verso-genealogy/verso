"""The Russian books' rules for person folds (`verso.core.plugins.FoldRules`).

- **The slug** of a persona is the name part of its res_name: `generate_res_name_2`'s given name, patronymic and
  surname, in the res_name's transliteration profile (frozen with it), lower case, `_`-joined — the given name in
  its canonical form (`Иев` → `Иов`), as the translator mints it; the surname a child's or a roll member's maiden
  one where no other is written. It is read off the DSL person, never off the records JSON's names. Where the
  translator writes another surname than the person's own (a bride who takes her groom's), the slug keeps the
  person's: it guards the id, it does not name the profile.
- **A person** is any persona of a translated record but an officiating clergyman's slot (`priest`, `deacon`,
  `dyachok`, `sexton`); a divorce's parties are no person, since the translator reads no divorce.
- **Implied**: a census household whose roll leaves out the ancestor its brothers and sisters share
  (`implies_head_of_family`) implies `head`, pinned by member 1's slug.
"""
from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
from typing import Any

from verso.core import plugins
from verso.core.plugins import FoldRules

CLERGY = frozenset({"priest", "deacon", "dyachok", "sexton"})
HEAD = "head"
# The roles whose maiden surname stands in the res_name where no other is written (the translator's
# `child` and `family_member`).
_MAIDEN_IN_NAME = frozenset({"child", "member"})


def name_part(given: str, patronymic: str, surname: str) -> str:
    """The name part of a res_name: `generate_res_name_2`'s, with no date, document or role."""
    from verso.ru.targets.geni.translator.res_names import generate_res_name_2
    return generate_res_name_2(None, None, None, given, patronymic, surname).strip("_")


def slug_of(record: Any, role: str, slot: int | None, person: Any) -> str:  # noqa: ARG001 — FoldRules' signature
    """A persona's slug: its res_name's name part."""
    given = person.get_canonical_name() or person.name_modern or ""
    patronymic = person.patr_modern or ""
    surname = person.last_name_modern or ""
    maiden = getattr(person, "birth_last_name_modern", None) or ""
    if surname and surname == maiden:
        surname = ""
    return name_part(given, patronymic, surname or (maiden if role in _MAIDEN_IN_NAME else ""))


def is_person(record: Any, role: str, slot: int | None) -> bool:  # noqa: ARG001 — FoldRules' signature
    """Not an officiant's slot, and of a kind the translator reads."""
    if role in CLERGY:
        return False
    kind = next((k for k in plugins.dsl().kinds if isinstance(record, k.record_types)), None)
    return kind is not None and kind.translated


def implies(record: Any) -> Mapping[str, str]:
    """The roles a record implies without writing them, each with its pin: a household's unrecorded head."""
    from verso.ru.dsl.records.census import CensusHousehold, implies_head_of_family
    if not isinstance(record, CensusHousehold) or not implies_head_of_family(record):
        return {}
    first = next(m for m in record.members if m.number == 1)
    return {HEAD: slug_of(record, "member", 1, first.person)}


def legacy_config(village_dir: Path) -> Any:
    """Today's consolidation structures from the village's folds (`verso.ru.targets.geni.legacy_config`)."""
    from verso.ru.targets.geni.legacy_config import legacy_config as build
    return build(village_dir)


def _vocabulary() -> tuple[type, ...]:
    from verso.ru.folds import vocabulary as v
    from verso.ru.gender import Gender
    return (v.Name, v.Date, v.Birth, v.Baptism, v.Death, v.Burial, v.Residence, v.Occupation, v.CauseOfDeath, v.Sex,
            v.Known, v.Reject, v.Accepted, Gender)


RULES = FoldRules(slug_of=slug_of, is_person=is_person, implies=implies, legacy_config=legacy_config,
                  vocabulary=_vocabulary())
