"""A Geni resource's address, in either of its two forms, written and read in one place.

Until a village moves to its records' ids a resource is named by a label of its own (`geni_profile._1913_01_30_x`,
the res_name). After it, the resources of a kind are one block keyed by `for_each` (`geni_profile.p["r1:…"]`): the
key is the persona's, the union's or the document's id (`verso.core.records.ids`). Two more labels stand for what
the move leaves: `absorbed_<hash>` (a union merged into another, kept until its `moved` is applied) and
`pinned_<hash>` (a profile held under its old address); their key is the migration's map's, not the address's.

`render` writes an address as HCL source writes it — in a `moved` block, a reference (`ref`) — its key an HCL string
(`hcl_string`): quoted, `\\` and `"` escaped, `${` and `%{` doubled so that no template reads them. `parse` reads that
form back, and the label form. The plan's `resource_changes[]` and the state's `instances[]` say the key apart from
the address (`index`, `index_key`): `from_change` and `from_state` read it there, never off a rendered address.

A key is text in NFC (the ids normalize their segments, `verso.core.records.ids.escape`): Terraform reads a string
in NFC, so a key that is not would name another instance than the one it was written for — `hcl_string` refuses it,
and a control character, which a key never holds.
"""
from __future__ import annotations

import hashlib
import re
import unicodedata
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, Literal

__all__ = ["ADDRESS_PATTERN", "KIND_LABEL", "NAME_PATTERN", "Address", "absorbed", "change_name", "from_change", "from_state",
           "hcl_string", "instance_name", "is_identifier", "loose_name", "name", "name_of", "parse", "pinned",
           "render"]

#: The label of a kind's one `for_each` block.
KIND_LABEL: Mapping[str, str] = {"geni_profile": "p", "geni_union": "u", "geni_document": "d"}

# An HCL identifier: a letter of any script or `_` first, then letters, digits, `_`, `-` and the marks that join a
# letter (a res_name keeps a letter of the books: `Іоаннъ` → `іoann`, a number `12а`, a stress `Ива́н` → `iván`).
# Python's `\w` has no combining marks, so the run takes any character beyond ASCII that is no space.
# The two branches share no character: a run read two ways would make a text that is no address take exponential time.
_IDENT = r"[^\W\d](?:[A-Za-z0-9_-]|[^\x00-\x7f\s])*"
_LABEL = re.compile(rf"(?P<rtype>{_IDENT})\.(?P<label>{_IDENT})")
_IDENTIFIER = re.compile(_IDENT)
_KEYED = re.compile(rf'(?P<rtype>{_IDENT})\.(?P<label>{_IDENT})\[(?P<key>"(?:[^"\\]|\\.)*")\]')
# The escapes a key is read back from: `render`'s (`\\`, `\"`, `$${`, `%%{`) and those Terraform prints in a plan's
# address and in `state list` for a character it does not show (Go's quoting: `\u00a0`, `\U0001f600`, `\n`).
_ESCAPED = re.compile(r"\\(u[0-9A-Fa-f]{4}|U[0-9A-Fa-f]{8}|.)|\$\$\{|%%\{", re.S)
_UNESCAPE = {"\\": "\\", '"': '"', "n": "\n", "r": "\r", "t": "\t", "a": "\a", "b": "\b", "f": "\f", "v": "\v"}
_HASH = re.compile(r"(absorbed|pinned)_[0-9a-f]{12}")
#: A resource's address in either form, as a regular expression to find one in text (a `moved` block, a plan's
#: text): `<rtype>.<label>` and an optional `["<key>"]`.
NAME_PATTERN = rf'{_IDENT}(?:\["(?:[^"\\]|\\.)*"\])?'
ADDRESS_PATTERN = rf"{_IDENT}\.{NAME_PATTERN}"

Form = Literal["key", "label", "absorbed", "pinned"]


@dataclass(frozen=True)
class Address:
    """A resource's address: its type, its label, and its key where it is one of a `for_each` block (None: the
    label is the whole name, the res_name of the past)."""
    rtype: str
    label: str
    key: str | None

    @property
    def form(self) -> Form:
        """`key`, else what the label is: `absorbed`, `pinned`, or a `label` of the past."""
        if self.key is not None:
            return "key"
        hashed = _HASH.fullmatch(self.label)
        return "label" if hashed is None else hashed.group(1)  # pyright: ignore[reportReturnType]


def is_identifier(text: str) -> bool:
    """Whether `text` is an HCL identifier as a label is read here: a letter of any script or `_` first, then letters,
    digits, `_`, `-` and the marks that join a letter."""
    return _IDENTIFIER.fullmatch(text) is not None


def hcl_string(key: str) -> str:
    """`key` as an HCL string literal, read back as `key` exactly: no template, no escape left."""
    if not key or any(ord(ch) < 0x20 or ord(ch) == 0x7F for ch in key):
        raise ValueError(f"an address key holds a control character or nothing: {key!r}")
    if unicodedata.normalize("NFC", key) != key:
        raise ValueError(f"an address key is not in NFC: {key!r}")
    escaped = key.replace("\\", "\\\\").replace('"', '\\"').replace("${", "$${").replace("%{", "%%{")
    return f'"{escaped}"'


def _unquote(literal: str) -> str:
    def one(match: re.Match[str]) -> str:
        if match.group(0) == "$${":
            return "${"
        if match.group(0) == "%%{":
            return "%{"
        ch = match.group(1)
        if len(ch) > 1:                         # \uXXXX, \UXXXXXXXX
            return chr(int(ch[1:], 16))
        if ch not in _UNESCAPE:
            raise ValueError(f"an escape an address key never holds: \\{ch}")
        return _UNESCAPE[ch]
    return _ESCAPED.sub(one, literal[1:-1])


def render(rtype: str, key: str) -> str:
    """A keyed resource's address as HCL writes it: `geni_profile.p["…"]`."""
    return f"{rtype}.{KIND_LABEL[rtype]}[{hcl_string(key)}]"


def _hashed(prefix: str, rtype: str, key: str) -> str:
    return f"{rtype}.{prefix}_{hashlib.sha256(key.encode()).hexdigest()[:12]}"


def absorbed(rtype: str, key: str) -> str:
    """The label a resource merged into another keeps until its `moved` is applied: `<rtype>.absorbed_<12 hex>`."""
    return _hashed("absorbed", rtype, key)


def pinned(key: str, rtype: str = "geni_profile") -> str:
    """The label a resource held under its old address takes: `geni_profile.pinned_<12 hex>`."""
    return _hashed("pinned", rtype, key)


def parse(text: str) -> Address:
    """An address as HCL writes it, in either form; `ValueError` for anything else (a data source, a module's
    resource, an attribute after the address, a number for a key)."""
    keyed = _KEYED.fullmatch(text)
    if keyed is not None:
        return Address(keyed["rtype"], keyed["label"], _unquote(keyed["key"]))
    label = _LABEL.fullmatch(text)
    if label is not None and label["rtype"] not in ("data", "module"):
        return Address(label["rtype"], label["label"], None)
    raise ValueError(f"not a resource's address: {text!r}")


def is_keyed(text: str) -> bool:
    """Whether `text` is the address of an instance of a kind's one `for_each` block (`geni_profile.p["…"]`)."""
    keyed = _KEYED.fullmatch(text)
    return keyed is not None and KIND_LABEL.get(keyed["rtype"]) == keyed["label"]


def _managed(record: Mapping[str, Any]) -> None:
    if record.get("mode", "managed") != "managed" or record.get("module_address"):
        raise ValueError(f"not a managed resource of the root module: {record.get('address') or record}")


def _key(index: object) -> str | None:
    if index is None:
        return None
    if not isinstance(index, str):
        raise ValueError(f"an index that is no address key: {index!r}")
    return index


def from_change(change: Mapping[str, Any]) -> Address:
    """A plan's `resource_changes[]` entry: its type, its name and its index (the key, as Terraform holds it)."""
    _managed(change)
    return Address(str(change["type"]), str(change["name"]), _key(change.get("index")))


def from_state(resource: Mapping[str, Any], instance: Mapping[str, Any]) -> Address:
    """A state's `resources[]` entry and one of its `instances[]`: the key is the instance's `index_key`."""
    _managed(resource)
    return Address(str(resource["type"]), str(resource["name"]), _key(instance.get("index_key")))


def name_of(address: Address) -> str:
    """What the readers of a plan call a resource's name (the res_name): its key, else its label."""
    return address.key if address.key is not None else address.label


def name(text: str) -> str:
    """The name (`name_of`) of an address as HCL writes it: a plan's `address`, a line of `terraform state list`."""
    return name_of(parse(text))


def loose_name(text: str) -> str:
    """`name`, for a reader that met addresses before the keys and must read what it read then: what is no address
    of a managed resource (`data.x.y`, a bare name) is what follows the first dot, or the text itself."""
    try:
        return name(text)
    except ValueError:
        return text.split(".", 1)[1] if "." in text else text


def change_name(change: Mapping[str, Any]) -> str:
    """The name of a plan's `resource_changes[]` entry: a managed resource's key, else its label; a data source,
    which a reader meets beside the resources, by its label (the name its block gives it). An entry that carries
    its address alone (a reader's own record of a change) is read by it (`loose_name`)."""
    if "name" not in change or "type" not in change:
        return loose_name(str(change["address"]))
    if change.get("mode") == "data":
        return str(change["name"])
    try:
        return name_of(from_change(change))
    except ValueError:                          # a module's resource, a `count` index: as before the keys
        return loose_name(str(change["address"]))


def instance_name(resource: Mapping[str, Any], instance: Mapping[str, Any]) -> str:
    """The name of one instance of a state's `resources[]` entry: its key, else the resource's label; a data
    source's instance by its label (`change_name`)."""
    if resource.get("mode") == "data":
        return str(resource["name"])
    return name_of(from_state(resource, instance))
