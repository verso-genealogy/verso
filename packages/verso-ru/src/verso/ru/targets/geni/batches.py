"""The `moved` blocks of a keyed village's `terraform/geni/_moved_*.tf`: the keys a pending `moved` still leads out
of, which no new resource may be declared at (Terraform refuses a plan whose moved object still exists)."""
from __future__ import annotations

import re
from pathlib import Path

from verso.core.targets.geni import address

__all__ = ["GENERATED", "hand_files", "left_keys", "moves"]

#: The files of a keyed tree's own state blocks (`verso generate-tf` writes them, chained after every other).
GENERATED = ("_moved_consolidated_profiles.tf", "_moved_pinned_profiles.tf")

_MOVED = re.compile(rf"\bmoved\s*\{{\s*from\s*=\s*(?P<frm>{address.ADDRESS_PATTERN})\s*"
                    rf"to\s*=\s*(?P<to>{address.ADDRESS_PATTERN})\s*\}}")
_COMMENT = re.compile(r"^\s*(#|//).*$", re.M)


def hand_files(geni_dir: Path) -> list[Path]:
    """The hand batches of `geni_dir`, sorted: every `_moved_*.tf` but the tree's own (`GENERATED`) — the migration's,
    the recipes', a person's id renamed, and any written by hand (`_moved_manual_profiles.tf`). What `verso
    generate-tf` chains the tree's state blocks after, `verso r1-move` chains its own after, and `verso stale-moved`
    follows the state along."""
    return [path for path in sorted(geni_dir.glob("_moved_*.tf")) if path.name not in GENERATED] if geni_dir.is_dir() \
        else []


def moves(geni_dir: Path) -> list[tuple[Path, address.Address, address.Address]]:
    """Every `moved` of the `_moved_*.tf` of `geni_dir` (the file, its from, its to), files sorted, comments aside; a
    side that is no managed resource's address is left out."""
    out: list[tuple[Path, address.Address, address.Address]] = []
    for path in sorted(geni_dir.glob("_moved_*.tf")) if geni_dir.is_dir() else []:
        for m in _MOVED.finditer(_COMMENT.sub("", path.read_text(encoding="utf-8"))):
            try:
                out.append((path, address.parse(m["frm"]), address.parse(m["to"])))
            except ValueError:
                continue
    return out


def left_keys(geni_dir: Path, rtype: str = "geni_profile") -> set[str]:
    """The keys of `rtype`'s instances a `moved` of `geni_dir` leads out of (`<rtype>.<label>["<key>"]`)."""
    return {frm.key for _, frm, _ in moves(geni_dir) if frm.rtype == rtype and frm.key is not None}
