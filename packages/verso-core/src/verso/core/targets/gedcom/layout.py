"""What both writers need to know about the shape of a `Gedcom`: who is whose partner and
child, which slot a partner takes, which extension tags a file declares."""
from __future__ import annotations

from dataclasses import dataclass

from verso.core.targets.gedcom.model import Family, Gedcom


@dataclass(frozen=True)
class Layout:
    sex: dict[str, str]
    famc: dict[str, list[tuple[str, str]]]  # individual key -> [(family key, pedigree)]
    fams: dict[str, list[str]]  # individual key -> [family key]

    @staticmethod
    def of(g: Gedcom) -> Layout:
        famc: dict[str, list[tuple[str, str]]] = {}
        fams: dict[str, list[str]] = {}
        for f in g.families:
            for c in f.children:
                famc.setdefault(c.key, []).append((f.key, c.pedigree))
            for k in f.partners:
                fams.setdefault(k, []).append(f.key)
        return Layout({p.key: p.sex for p in g.individuals}, famc, fams)

    def slots(self, f: Family) -> tuple[str | None, str | None]:
        """HUSB and WIFE: a man takes HUSB, a woman WIFE, anyone else (or a second of one sex)
        the free slot, in order, so that a family never has two of either."""
        if len(f.partners) > 2:
            raise ValueError(f"family {f.key!r} has {len(f.partners)} partners")
        slots: dict[str, str] = {}
        for k in f.partners:
            order = ("WIFE", "HUSB") if self.sex[k] == "F" else ("HUSB", "WIFE")
            slots[next(s for s in order if s not in slots)] = k
        return slots.get("HUSB"), slots.get("WIFE")


def patronymic_declared(g: Gedcom, patronymic_tag: bool) -> bool:
    """One predicate for `_PATR`: it is written iff the caller wants it and declared it."""
    return patronymic_tag and "_PATR" in g.extensions


def extensions_used(g: Gedcom, patr: bool) -> list[str]:
    """The extension tags a file actually uses (those HEAD.SCHMA of 7 declares)."""
    used = []
    if patr and any(n.patronymic for p in g.individuals for n in p.names):
        used.append("_PATR")
    return used


def coordinate(value: float, plus: str, minus: str) -> str:
    digits = f"{abs(value):.6f}".rstrip("0").rstrip(".")
    return f"{plus if value >= 0 else minus}{digits}"
