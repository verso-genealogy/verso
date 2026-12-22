"""The `moved` blocks of a keyed village's `terraform/geni/_moved_*.tf`: the keys a pending `moved` still leads out
of, which no new resource may be declared at (Terraform refuses a plan whose moved object still exists)."""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

from verso.core.targets.geni import address
from verso.ru.messages import t
from verso.ru.targets.geni.hcl_text import Block, skeleton

__all__ = ["GENERATED", "Blocks", "UnreadBlock", "hand_files", "left_keys", "moves", "read", "read_file"]

#: The files of a keyed tree's own state blocks (`verso generate-tf` writes them, chained after every other).
GENERATED = ("_moved_consolidated_profiles.tf", "_moved_pinned_profiles.tf")

_KIND = re.compile(r"(?:\A|\n)[^\S\n]*\ufeff?(?P<kind>moved|removed)\s*\Z")
_NESTED = re.compile(r'(?:\A|\n)[^\S\n]*[\w-]+[^\S\n]*(?:"[^"\n]*"[^\S\n]*)*\Z')
_SIDE = re.compile(rf"(?<!\S)(?P<side>from|to)\s*=\s*(?P<address>{address.ADDRESS_PATTERN})(?!\S)")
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
    """The state blocks of a file's text, its comments aside, on whatever line they stand (`moved { # why`): none is
    passed over. A block whose sides are not the ones Terraform asks for, each an address a tool of ours could write
    (`_is_address`), is `unread`, and so is the rest of a file from what is never closed in it."""
    found = skeleton(text)
    text = found.text
    out, done = Blocks(), 0
    for block in found.blocks:
        header = _KIND.search(text[done:block.start])
        begins, done = done, block.end + 1
        if header is None:
            continue
        body = _outside(text, block) if header["kind"] == "removed" else text[block.start + 1:block.end]
        sides = [(m["side"], m["address"]) for m in _SIDE.finditer(body)]
        wanted = ["from", "to"] if header["kind"] == "moved" else ["from"]
        if (_SIDE.sub("", body).strip() or sorted(side for side, _ in sides) != wanted
                or not all(_is_address(written) for _, written in sides)):
            out.unread.append(_said(text[begins + header.start("kind"):done]))
        elif header["kind"] == "moved":
            out.moved.append((dict(sides)["from"], dict(sides)["to"]))
        else:
            out.removed.append(sides[0][1])
    if found.unclosed is not None:
        out.unread.append(_said(text[text.rfind("\n", 0, found.unclosed) + 1:]))
    return out


def _said(block: str) -> str:
    said = " ".join(block.split())
    return said if len(said) <= _SAID else f"{said[:_SAID]}…"


def _is_address(written: str) -> bool:
    """Whether a side is a resource's address as our tools write it back: of the root module, a key of ours
    (`geni_profile.p["…"]`: `address.KIND_LABEL`) whose text `address.hcl_string` writes."""
    try:
        a = address.parse(written)
        if a.key is None:
            return True
        address.hcl_string(a.key)
    except ValueError:
        return False
    return address.KIND_LABEL.get(a.rtype) == a.label


def _outside(text: str, block: Block) -> str:
    """A block's body without the blocks nested in it (a `removed`'s lifecycle, its provisioners), their headers too."""
    out, at = "", block.start + 1
    for inner in block.inner:
        before = text[at:inner.start]
        header = _NESTED.search(before)
        out += before if header is None else before[:header.start()]
        if header is None:                            # `x = { … }`: no block, left to be refused
            out += text[inner.start:inner.end + 1]
        at = inner.end + 1
    return out + text[at:block.end]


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
