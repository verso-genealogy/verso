"""The `moved` blocks of a keyed village's `terraform/geni/_moved_*.tf`: the keys a pending `moved` still leads out
of, which no new resource may be declared at (Terraform refuses a plan whose moved object still exists)."""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

from verso.core.targets.geni import address
from verso.ru.messages import t

__all__ = ["GENERATED", "Blocks", "UnreadBlock", "hand_files", "left_keys", "moves", "read", "read_file"]

#: The files of a keyed tree's own state blocks (`verso generate-tf` writes them, chained after every other).
GENERATED = ("_moved_consolidated_profiles.tf", "_moved_pinned_profiles.tf")

_STRING = r'"(?:[^"\\\n]|\\.)*"'
_COMMENT = re.compile(rf"(?P<string>{_STRING})|(?:#|//)[^\n]*|/\*.*?(?:\*/|\Z)", re.S)
_OPENING = re.compile(r"(?<![\w.\-])(?P<kind>moved|removed)\s*\{")
_SIDE = re.compile(rf"(?<!\S)(?P<side>from|to)\s*=\s*(?P<address>{address.ADDRESS_PATTERN})(?!\S)")
_NESTED = re.compile(r"(?<!\S)[a-z_]+\s*\{[^{}]*\}")
#: How much of a block a refusal quotes: one never closed runs to the file's end.
_SAID = 300


class UnreadBlock(ValueError):
    """A `moved` or `removed` that cannot be read: the catalog's text, naming the file and the block."""


@dataclass
class Blocks:
    """A file's state blocks: every `moved` (from, to) and `removed` (from), as written, in the file's order, and each
    block of the two kinds that cannot be read, on one line."""
    moved: list[tuple[str, str]] = field(default_factory=list[tuple[str, str]])
    removed: list[str] = field(default_factory=list[str])
    unread: list[str] = field(default_factory=list[str])


def read(text: str) -> Blocks:
    """The state blocks of a file's text, its comments aside, wherever they stand (`moved { # why`): none is passed
    over. A block whose sides are not the ones Terraform asks for, each a resource's address (`address.parse`: no
    module's, no data source's, no number for a key), is `unread`."""
    text = _COMMENT.sub(lambda m: m["string"] or " ", text)
    # The same text with its strings blanked, a character for a character: a brace or a word of a key is none of HCL's.
    bare = re.sub(_STRING, lambda m: '"' + "_" * (len(m[0]) - 2) + '"', text)
    out, at = Blocks(), 0
    while (opening := _OPENING.search(bare, at)) is not None:
        depth, end = 1, opening.end()
        while depth and end < len(bare):
            depth += {"{": 1, "}": -1}.get(bare[end], 0)
            end += 1
        at = opening.end() if depth else end          # one never closed hides none after it
        body = text[opening.end():end - 1]
        kind = opening["kind"]
        if kind == "removed":                         # its lifecycle, its provisioners
            body = _outside(body, bare[opening.end():end - 1])
        sides = [(m["side"], m["address"]) for m in _SIDE.finditer(body)]
        rest = _SIDE.sub("", body).strip()
        if (depth or rest or not all(_is_address(written) for _, written in sides)
                or sorted(side for side, _ in sides) != (["from", "to"] if kind == "moved" else ["from"])):
            said = " ".join(text[opening.start():end].split())
            out.unread.append(said if len(said) <= _SAID else f"{said[:_SAID]}…")
        elif kind == "moved":
            out.moved.append((dict(sides)["from"], dict(sides)["to"]))
        else:
            out.removed.append(sides[0][1])
    return out


def _is_address(written: str) -> bool:
    try:
        address.parse(written)
    except ValueError:
        return False
    return True


def _outside(body: str, bare: str) -> str:
    """`body` without the blocks nested in it, found in `bare`, its strings blanked."""
    while (m := _NESTED.search(bare)) is not None:
        body, bare = body[:m.start()] + body[m.end():], bare[:m.start()] + bare[m.end():]
    return body


def read_file(path: Path) -> Blocks:
    """The state blocks of a file; `UnreadBlock` for one it cannot read."""
    found = read(path.read_text(encoding="utf-8"))
    if found.unread:
        raise UnreadBlock(str(t("cli.r1_migrate.config", path=path, block=found.unread[0])))
    return found


def hand_files(geni_dir: Path) -> list[Path]:
    """The hand batches of `geni_dir`, sorted: every `_moved_*.tf` but the tree's own (`GENERATED`) — the migration's,
    the recipes', a person's id renamed, and any written by hand (`_moved_manual_profiles.tf`). What `verso
    generate-tf` chains the tree's state blocks after, `verso r1-move` chains its own after, and `verso stale-moved`
    follows the state along."""
    return [path for path in sorted(geni_dir.glob("_moved_*.tf")) if path.name not in GENERATED] if geni_dir.is_dir() \
        else []


def moves(geni_dir: Path) -> list[tuple[Path, address.Address, address.Address]]:
    """Every `moved` of the `_moved_*.tf` of `geni_dir` (the file, its from, its to), files sorted; `UnreadBlock` for a
    block that cannot be read."""
    return [(path, address.parse(frm), address.parse(to))
            for path in (sorted(geni_dir.glob("_moved_*.tf")) if geni_dir.is_dir() else [])
            for frm, to in read_file(path).moved]


def left_keys(geni_dir: Path, rtype: str = "geni_profile") -> set[str]:
    """The keys of `rtype`'s instances a `moved` of `geni_dir` leads out of (`<rtype>.<label>["<key>"]`)."""
    return {frm.key for _, frm, _ in moves(geni_dir) if frm.rtype == rtype and frm.key is not None}
