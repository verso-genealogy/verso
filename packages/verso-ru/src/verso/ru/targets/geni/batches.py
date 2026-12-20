"""The `moved` blocks of a keyed village's `terraform/geni/_moved_*.tf`: the keys a pending `moved` still leads out
of, which no new resource may be declared at (Terraform refuses a plan whose moved object still exists)."""
from __future__ import annotations

import re
from pathlib import Path

from verso.core.targets.geni import address

__all__ = ["left_keys", "moves"]

_MOVED = re.compile(rf"\bmoved\s*\{{\s*from\s*=\s*(?P<frm>{address.ADDRESS_PATTERN})\s*"
                    rf"to\s*=\s*(?P<to>{address.ADDRESS_PATTERN})\s*\}}")
_COMMENT = re.compile(r"^\s*(#|//).*$", re.M)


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
