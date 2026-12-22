"""The tree of a village addressed by its records' ids (`[geni] addresses = "r1"`): every resource one instance of a
`for_each` block, keyed by `GeniKeys`.

A generated file keeps its name and its resources' bodies; what changes is around them. Instead of
`resource "geni_<t>" "<label>" { <body> }` the file holds, per type it declares, one

    locals {
      geni_<t>_<file id> = {
        "<key>" = { <body> }
        …
      }
    }

the `<file id>` being the file's stem as it is (`geni_profile_mk_1850_birth`, `geni_union_rs_1811_99-9-999-Тридевятово_1`),
the name in NFC: what must be an HCL identifier is the local's name — letters of any script, digits, `_`, `-`, a stem's
leading digit behind the prefix (`address.is_identifier`); a stem that still makes none is refused, and so are two files
whose locals would be one name. A body's lines are indented to their new depth, a heredoc's left as
they are (`<<-` strips the indent it adds), and a reference to a profile of the module, `geni_profile.<label>.id`,
becomes `local.profile_id["<key>"]` (`PROFILE_IDS`); the comment above a profile names its key for its label. What
stays as it is: a data source (`data.geni_profile.<x>.id`), and in a union's lists a profile's id on Geni, exactly
`"profile-<digits>"` (`is_geni_id`) — any other quoted name there is a label the res_name translation wrote as it read
an id more loosely, and is referenced by its key.

`resources.tf` declares the three resources, `geni_profile.p`, `geni_union.u` and `geni_document.d`, always (a type no
file declares is a `for_each` over `{}`, so a reference to the resource stays valid): each over `local.all_<type>`, the
`merge` of its type's locals in file order, a village's hand-written unions (`local.geni_union_managed` of its
`managed.tf`) last,
with one `try(each.value.<attr>, null)` an attribute any body of its type can carry (`ATTRIBUTES`); a body
with another is refused (`GenerationError`), as the block would drop it without a word. A key two of the merged maps hold
would be one resource, the later map's: an output `<type>_keys_once` fails `terraform plan` on it.

Two locals keep a plan linear in the village's resources, where it would be quadratic. Terraform evaluates a block's
`for_each` again for every instance: a `merge` written there is built as many times as there are resources, a local
once. And a local that names one `geni_profile.p["<key>"]` has the value of the whole resource built for it, every
instance: `local.profile_id` (each profile's id by its key) has it built once. A hand-written `managed.tf` may still name
`geni_profile.p["<key>"].id`: the same id, at that price.

A profile whose body says `lifecycle { ignore_changes = … }` (a fold's `lifecycle_ignore_changes`) cannot be an
instance of a `for_each` block — the lifecycle is the block's. It is a resource of its own, in the file that declares it
and as today's translation writes it, labelled by its key: `resource "geni_profile" "pinned_<12 hex>"`
(`address.pinned`); every reference to it is `geni_profile.pinned_<12 hex>.id`. `_moved_pinned_profiles.tf`
(`moved_pinned_tf`) carries such a profile over: `moved { from = geni_profile.p["<key>"] to =
geni_profile.pinned_<12 hex> }` for a profile pinned now (a no-op where `from` is not in the state), and for one whose
pin is lifted — a key the previous file moved and no profile is pinned by now — the reverse, kept while the file keeps
it, so the profile goes back to `geni_profile.p["<key>"]` instead of being destroyed and created.

Terraform refuses two `moved` into one address. Every `moved` the generator writes — the folds' file, then the pinned
profiles' — is chained (`chain`, `chain_moved`): one that would share its `to` with an earlier one is pointed at the
earlier one's `from` instead, so a lifted pin of a folded profile goes `pinned_<12 hex>` → the keeper → the person.
They are chained after the hand batches beside them, which stay as written (`chain_moved(after=…)`: a person's id
renamed, `_moved_person_ids.tf`, goes before a fold into the new id: the keeper → the old id → the new). A fork (two
`moved` from one address) or a cycle is a `GenerationError`.
"""
from __future__ import annotations

import re
import unicodedata
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Protocol

from verso.core.targets.geni import address
from verso.core.targets.geni.union import is_geni_id
from verso.ru.messages import t
from verso.ru.targets.geni.translator.keys import GenerationError

__all__ = [
    "ATTRIBUTES",
    "MANAGED_UNIONS",
    "PINNED_MOVED_FILE",
    "PROFILE_IDS",
    "RESOURCES_FILE",
    "TYPES",
    "Tree",
    "chain",
    "chain_after",
    "chain_moved",
    "declares_managed_unions",
    "is_generated_resources",
    "keys_declared",
    "local_name",
    "locals_declared",
    "moved_pinned_tf",
    "profile_reference",
    "render_files",
    "resources_tf",
]

#: The file that declares the three keyed resources.
RESOURCES_FILE = "resources.tf"
#: The file of the `moved` blocks that carry a profile into its own resource and back (`moved_pinned_tf`).
PINNED_MOVED_FILE = "_moved_pinned_profiles.tf"
#: The local of a village's hand-written unions (its `managed.tf`), merged into `geni_union.u` after the generated ones.
MANAGED_UNIONS = "geni_union_managed"
#: The local of every keyed profile's id by its key: what a reference to a profile of the module reads.
PROFILE_IDS = "profile_id"
TYPES: tuple[str, ...] = ("geni_profile", "geni_union", "geni_document")

#: Every top-level attribute a body of a type can carry, as its writers write them: `GeniProfile.to_terraform` (the
#: `lifecycle` it may write is refused here), `GeniUnion.to_terraform`, the documents' `_document_resource` and the
#: census household's document (`add_census_records`). `tests/test_geni_foreach.py` holds the lists to the writers.
ATTRIBUTES: Mapping[str, tuple[str, ...]] = {
    "geni_profile": ("gender", "alive", "public", "names", "current_residence", "birth", "baptism", "death", "burial",
                     "cause_of_death", "occupation", "projects", "about"),
    "geni_union": ("partners", "children", "foster_children", "marriage"),
    "geni_document": ("title", "content_type", "file_name", "file", "source_url", "description", "text", "date",
                      "labels", "location", "profiles", "projects"),
}

_HEADER = re.compile(r'^resource "(geni_[a-z_]+)" "([^"]+)" \{$')
_HEREDOC = re.compile(r"<<-?([A-Za-z_][A-Za-z0-9_]*)\s*$")
_PROFILE_REF = re.compile(rf"(?<![\w.])geni_profile\.({address.NAME_PATTERN})\.id")
_QUOTED_ITEM = re.compile(r'^(\s*)"([^"\\]*)",$')
_ATTRIBUTE = re.compile(r"^  ([A-Za-z_][A-Za-z0-9_-]*)\s*[={]")
_PROFILE_COMMENT = re.compile(r"^# geni_profile\.\S+(?P<rest>( .*)?)$")
_LOCAL = re.compile(r"^  (geni_(?:profile|union|document)_\S+) = \{$", re.M)
_LOCAL_BODY = re.compile(r"^  (?P<name>geni_(?:profile|union|document)_\S+) = \{\n(?P<body>.*?)^  \}$", re.M | re.S)
_ENTRY = re.compile(r'^    ("(?:[^"\\]|\\.)*") = \{$', re.M)
_GENERATED = '# GENERATED by verso generate-tf ([geni] addresses = "r1") — DO NOT EDIT.'
_MANAGED = re.compile(rf"^\s*{MANAGED_UNIONS}\s*=", re.M)


class _Keys(Protocol):
    def declared(self) -> list[tuple[str, str, str, str]]: ...

    def ref(self, rtype: str, label: str) -> str: ...


@dataclass
class _Block:
    rtype: str
    label: str
    key: str
    comments: list[str]
    body: list[str]


@dataclass
class _File:
    name: str
    blocks: list[_Block] = field(default_factory=list)


def local_name(rtype: str, filename: str) -> str:
    """The local a generated file's resources of a type are: `geni_<t>_<stem>`, in NFC (as Terraform reads a name) —
    refused unless it is an HCL identifier (`address.is_identifier`: letters of any script, a stem's leading digit
    after the prefix)."""
    name = unicodedata.normalize("NFC", f"{rtype}_{filename.removesuffix('.tf')}")
    if not address.is_identifier(name):
        raise GenerationError(str(t("geni.keys.file_name", file=filename)))
    return name


def profile_reference(name: str, key_of: Callable[[str], str], pinned: frozenset[str] = frozenset()) -> str:
    """The reference to a partner or a child a union names (`name`, as the translator holds it): a data source's id,
    a profile's id on Geni as a string, else the keyed profile's id (`key_of` the name's key) — a pinned one's
    resource of its own (`pinned`: the keys of those)."""
    if name.startswith("data.geni_profile."):
        return f"{name}.id"
    if is_geni_id(name):
        return f'"{name}"'
    key = key_of(name)
    return f"{address.pinned(key)}.id" if key in pinned else f"local.{PROFILE_IDS}[{address.hcl_string(key)}]"


def _is_pinned(block: _Block) -> bool:
    """Whether a profile's body says `lifecycle` (outside its heredocs)."""
    marker: str | None = None
    for line in block.body:
        if marker is not None:
            if line.strip() == marker:
                marker = None
            continue
        if line.startswith("  lifecycle"):
            return block.rtype == "geni_profile"
        opened = _HEREDOC.search(line)
        marker = opened.group(1) if opened else None
    return False


def _blocks(name: str, content: str, declared: list[tuple[str, str]]) -> _File:
    """One file's resource blocks, each with the comments above it; `declared` (type, key) of each, in order."""
    out = _File(name)
    lines = content.split("\n")
    comments: list[str] = []
    i = 0
    while i < len(lines):
        line = lines[i]
        header = _HEADER.match(line)
        if header is None:
            if line.startswith("#"):
                comments.append(line)
            elif line.strip():
                raise GenerationError(str(t("geni.keys.stray", file=name, line=i + 1)))
            i += 1
            continue
        body: list[str] = []
        marker: str | None = None
        i += 1
        while i < len(lines) and (marker is not None or lines[i] != "}"):
            body.append(lines[i])
            if marker is not None:
                if lines[i].strip() == marker:
                    marker = None
            else:
                opened = _HEREDOC.search(lines[i])
                marker = opened.group(1) if opened else None
            i += 1
        i += 1                                            # the closing brace
        n = len(out.blocks)
        if n >= len(declared) or declared[n][0] != header.group(1):
            raise GenerationError(str(t("geni.keys.out_of_step", file=name, written=n + 1, recorded=len(declared))))
        out.blocks.append(_Block(header.group(1), header.group(2), declared[n][1], comments, body))
        comments = []
    if comments:
        raise GenerationError(str(t("geni.keys.stray", file=name, line=len(lines))))
    if len(out.blocks) != len(declared):
        raise GenerationError(str(t("geni.keys.out_of_step", file=name, written=len(out.blocks),
                                    recorded=len(declared))))
    return out


def _body(block: _Block, where: str, key_of: Callable[[str], str], pinned: frozenset[str],
          indent: str = "    ") -> list[str]:
    """A block's body at the depth of a local's entry (`indent` more), its references keyed."""
    out: list[str] = []
    marker: str | None = None
    for line in block.body:
        if marker is not None:                            # a heredoc's text: as it is
            out.append(line)
            if line.strip() == marker:
                marker = None
            continue
        if line.startswith("  lifecycle") and indent:
            raise GenerationError(str(t("geni.keys.lifecycle", where=where)))
        attribute = _ATTRIBUTE.match(line) if indent else None
        if attribute is not None and attribute.group(1) not in ATTRIBUTES[block.rtype]:
            # `resources.tf` reads a body by its type's attributes: another would be dropped without a word.
            raise GenerationError(str(t("geni.keys.attribute", where=where, attribute=attribute.group(1),
                                        rtype=block.rtype)))
        line = _PROFILE_REF.sub(lambda m: profile_reference(m.group(1), key_of, pinned), line)
        item = _QUOTED_ITEM.match(line) if block.rtype == "geni_union" else None
        if item is not None:
            line = f"{item.group(1)}{profile_reference(item.group(2), key_of, pinned)},"
        opened = _HEREDOC.search(line)
        marker = opened.group(1) if opened else None
        out.append(f"{indent}{line}" if line.strip() else "")
    return out


@dataclass(frozen=True)
class Tree:
    """The keyed tree: every generated file's text, and the keys of the profiles pinned to resources of their own."""
    files: dict[str, str]
    pinned: tuple[str, ...]


def render_files(outputs: Iterable[tuple[str, str]], keys: _Keys, pinned_elsewhere: Iterable[str] = ()) -> Tree:
    """The generated files of a finished translation (`gen.iter_outputs()`), each with its resources as the locals of
    their types — a pinned profile a resource of its own; `keys` the translation's (`GeniKeys`). `pinned_elsewhere`:
    the keys of profiles pinned in files not among `outputs` (a hand-written file rendered beside the tree)."""
    by_file: dict[str, list[tuple[str, str]]] = {}
    for filename, rtype, _label_written, key in keys.declared():
        by_file.setdefault(filename, []).append((rtype, key))
    files = [_blocks(filename, content, by_file.get(filename, [])) for filename, content in outputs]
    pinned_keys = tuple(b.key for f in files for b in f.blocks if _is_pinned(b))
    pinned = frozenset((*pinned_keys, *pinned_elsewhere))
    named: dict[str, str] = {}
    for parsed in files:
        for rtype in {b.rtype for b in parsed.blocks}:
            name = local_name(rtype, parsed.name)
            if named.setdefault(name, parsed.name) != parsed.name:
                raise GenerationError(str(t("geni.keys.file_twice", file=parsed.name, other=named[name], name=name)))
    rendered: dict[str, str] = {}
    for parsed in files:
        filename = parsed.name

        def key_of(label: str, *, file: str = filename) -> str:
            try:
                return keys.ref("geni_profile", label)
            except KeyError:
                raise GenerationError(str(t("geni.keys.no_label", where=file, label=label))) from None

        parts: list[str] = []
        for rtype in TYPES:
            blocks = [b for b in parsed.blocks if b.rtype == rtype and b.key not in pinned]
            if not blocks:
                continue
            entries: list[str] = []
            for b in blocks:
                lines = [f"    {_keyed_comment(c, b, address.render('geni_profile', b.key))}" for c in b.comments]
                lines.append(f"    {address.hcl_string(b.key)} = {{")
                lines += _body(b, f"{filename}: {b.label}", key_of, pinned)
                lines.append("    }")
                entries.append("\n".join(lines))
            parts.append(f"locals {{\n  {local_name(rtype, filename)} = {{\n" + "\n\n".join(entries) + "\n  }\n}\n")
        for b in parsed.blocks:
            if b.rtype == "geni_profile" and b.key in pinned:
                own = address.pinned(b.key)
                lines = [_keyed_comment(c, b, own) for c in b.comments]
                lines.append(f'resource "geni_profile" "{own.split(".", 1)[1]}" {{')
                lines += _body(b, f"{filename}: {b.label}", key_of, pinned, indent="")
                lines.append("}\n")
                parts.append("\n".join(lines))
        rendered[filename] = "\n".join(parts)
    return Tree(rendered, pinned_keys)


def _keyed_comment(comment: str, block: _Block, name: str) -> str:
    """The comment above a profile names its address (`name`): `# geni_profile.p["<key>"] <full name>`."""
    m = _PROFILE_COMMENT.match(comment) if block.rtype == "geni_profile" else None
    return comment if m is None else f"# {name}{m.group('rest')}"


_MOVED = re.compile(rf"moved\s*\{{\s*from\s*=\s*(?P<frm>{address.ADDRESS_PATTERN})\s*"
                    rf"to\s*=\s*(?P<to>{address.ADDRESS_PATTERN})\s*\}}")


def chain(moves: Iterable[tuple[str, str]]) -> list[tuple[str, str]]:
    """`moves` (from, to) as Terraform takes them all at once: a repeated move once; one whose `to` an earlier one
    already moves into points at that one's `from` instead (`a → c`, `b → c` is `a → c`, `b → a`: Terraform follows
    `b → a → c`). Two moves from one address, or a cycle, cannot be chained: `GenerationError`."""
    return list(dict.fromkeys(_chained(moves).values()))


def _chained(moves: Iterable[tuple[str, str]]) -> dict[tuple[str, str], tuple[str, str]]:
    """Each move of `moves` → the move it is chained as (`chain`)."""
    chained: dict[tuple[str, str], tuple[str, str]] = {}
    into: dict[str, str] = {}                     # an address moved into → the latest source moved into it
    for frm, written in dict.fromkeys(moves):
        to = written
        while to in into and into[to] != frm:
            to = into[to]
        chained[(frm, written)] = (frm, to)
        into[to] = frm
    onto: dict[str, str] = {}
    for frm, to in chained.values():
        if onto.setdefault(frm, to) != to:
            raise GenerationError(str(t("geni.keys.moved_fork", address=frm, first=onto[frm], second=to)))
    for start in onto:
        path, at = [start], onto[start]
        while at in onto and at != start and at not in path:
            path.append(at)
            at = onto[at]
        if at == start:
            raise GenerationError(str(t("geni.keys.moved_cycle", address=start, path=" → ".join([*path, start]))))
    return chained


def chain_after(fixed: Iterable[tuple[str, str]], moves: Iterable[tuple[str, str]]) -> list[tuple[str, str]]:
    """`moves` chained (`chain`) after the moves `fixed`, which stay as they are: each of `moves` as it is to be written
    beside them (a `moved` of another file, written before)."""
    fixed, moves = list(fixed), list(moves)
    chained = _chained([*fixed, *moves])
    return list(dict.fromkeys(chained[m] for m in moves))


def chain_moved(*texts: str, after: Iterable[tuple[str, str]] = ()) -> list[str]:
    """The files `texts` with every `moved` block chained (`chain`) with all the others, the files in the order
    given — after the moves `after` (from, to: another file's, as written), which stay as they are (`chain_after`)."""
    chained = _chained([*after, *((m.group("frm"), m.group("to")) for text in texts for m in _MOVED.finditer(text))])

    def rewrite(m: re.Match[str]) -> str:
        _, to = chained[(m.group("frm"), m.group("to"))]
        block = m.group(0)
        return block[:m.start("to") - m.start()] + to + block[m.end("to") - m.start():]
    return [_MOVED.sub(rewrite, text) for text in texts]


def moved_pinned_tf(pinned: Iterable[str], previous: str = "", known: Iterable[str] = ()) -> str:
    """`_moved_pinned_profiles.tf`: a `moved` into its own resource for every profile pinned now (`pinned`, its keys),
    and back to `geni_profile.p["<key>"]` for every key whose own resource the previous file (`previous`) moved either
    way that no profile is pinned by now — a key its blocks name, or one of `known` (the tree's profiles' keys: a
    carry back chained onto a keeper names the key by its resource alone). Nothing to carry: empty."""
    now = list(dict.fromkeys(pinned))
    held = set(now)
    sides = [side for m in _MOVED.finditer(previous) for side in (m.group("frm"), m.group("to"))]
    named = [key for side in sides if (key := address.parse(side).key) is not None]
    own = {address.pinned(key): key for key in (*named, *known)}
    lifted = list(dict.fromkeys(own[side] for side in sides if side in own and own[side] not in held))
    if not now and not lifted:
        return ""
    out = [_GENERATED,
           "# moved: a profile with lifecycle { ignore_changes } into a resource of its own, and back when its pin is",
           "# lifted.", ""]
    for key in now:
        out += [f"moved {{\n  from = {address.render('geni_profile', key)}\n  to   = {address.pinned(key)}\n}}", ""]
    for key in lifted:
        out += [f"moved {{\n  from = {address.pinned(key)}\n  to   = {address.render('geni_profile', key)}\n}}", ""]
    return "\n".join(out) + "\n"


def locals_declared(content: str) -> list[str]:
    """The locals of keyed resources a generated file declares (`render_files`' form)."""
    return _LOCAL.findall(content)


def keys_declared(geni_dir: Path, rtype: str = "geni_profile") -> set[str]:
    """The keys of `rtype` the keyed tree on disk in `geni_dir` declares (`render_files`' locals, every `.tf`): the tree
    as last generated — a pinned profile's own resource names no key, and is not among them."""
    out: set[str] = set()
    for path in sorted(geni_dir.glob("*.tf")) if geni_dir.is_dir() else []:
        for m in _LOCAL_BODY.finditer(path.read_text(encoding="utf-8")):
            if m["name"].startswith(f"{rtype}_"):
                for literal in _ENTRY.findall(m["body"]):
                    key = address.parse(f"{rtype}.x[{literal}]").key
                    if key is not None:
                        out.add(key)
    return out


def declares_managed_unions(managed_tf: Path) -> bool:
    """Whether a village's hand-written `managed.tf` declares its unions' local (`geni_union_managed`)."""
    return managed_tf.is_file() and _MANAGED.search(managed_tf.read_text(encoding="utf-8")) is not None


def is_generated_resources(content: str) -> bool:
    """Whether a file is one this module writes (`resources_tf`, `moved_pinned_tf`): its first line says so."""
    return content.startswith(_GENERATED)


def resources_tf(locals_by_file: Mapping[str, Iterable[str]], *, managed_unions: bool = False) -> str:
    """`resources.tf`: the three keyed resources over the locals `locals_by_file` names (file → its locals), the files
    in sorted order; `managed_unions` merges `local.geni_union_managed` into the unions last.

    `merge` lets a later map's key win without a word: a key two of the maps hold (a `--year` run's files beside a
    stale one, a hand-written union a generated one keys) would be one resource. So per type the keys of the maps are
    listed once (`local.keys_of_<type>`, those held twice `local.keys_twice_of_<type>`) and an output
    `<type>_keys_once = true` holds the precondition that none is held twice: `terraform plan` fails naming them and
    the maps that hold each (`local.held_twice_of_<type>`, over the keys held twice alone). A map that holds one key
    twice itself — HCL a person writes; `GeniKeys` refuses it in a generated one — Terraform keeps the last of
    silently, and `keys()` lists once: no precondition sees it."""
    names = [name for filename in sorted(locals_by_file) for name in locals_by_file[filename]]
    out = [_GENERATED,
           "# Every resource of the module, one instance a key; the bodies are the locals of the generated files.", ""]
    every: list[str] = []
    listed: list[str] = []
    for rtype in TYPES:
        merged = [f"local.{n}" for n in names if n.startswith(f"{rtype}_")]
        if rtype == "geni_union" and managed_unions:
            merged.append(f"local.{MANAGED_UNIONS}")
        source = f"local.all_{rtype}" if merged else "{}"
        out.append(f'resource "{rtype}" "{address.KIND_LABEL[rtype]}" {{')
        out.append(f"  for_each = {source}")
        out.append("")
        width = max(map(len, ATTRIBUTES[rtype]))
        out += [f"  {attr:<{width}} = try(each.value.{attr}, null)" for attr in ATTRIBUTES[rtype]]
        out += ["}", ""]
        keys = "concat(\n" + "".join(f"    keys({m}),\n" for m in merged) + "  )" if merged else "[]"
        wide = max((len(m) for m in merged), default=0) - len("local.")
        maps = "{\n" + "".join(f"    {m.removeprefix('local.'):<{wide}} = {m}\n" for m in merged) + "  }" if merged else "{}"
        if merged:
            every += [f"  all_{rtype} = merge(", *(f"    {m}," for m in merged), "  )"]
        listed += [f"  keys_of_{rtype} = {keys}",
                   f"  keys_twice_of_{rtype} = [for key, held in {{ for key in local.keys_of_{rtype} : key => key... }} :"
                   " key if length(held) > 1]",
                   f"  maps_of_{rtype} = {maps}",
                   f"  held_twice_of_{rtype} = [for key in local.keys_twice_of_{rtype} :"
                   f' "${{key}} (${{join(", ", [for name, map in local.maps_of_{rtype} : name if contains(keys(map), key)])}})"]']
    out += ["# Each map built once: Terraform evaluates a for_each again for every instance, and builds the whole",
            "# geni_profile.p for every local that names it.", "locals {", *every,
            f"  {PROFILE_IDS} = {{ for key, profile in geni_profile.p : key => profile.id }}", "}", ""]
    out += ["# A key two of the merged maps hold: one resource, the later map's. The plan fails on it.", "locals {",
            *listed, "}", ""]
    for rtype in TYPES:
        out += [f'output "{rtype}_keys_once" {{',
                "  value = true",
                "  precondition {",
                f"    condition     = length(local.keys_twice_of_{rtype}) == 0",
                f'    error_message = "{rtype}: keys held by two of the merged maps: '
                f'${{join("; ", local.held_twice_of_{rtype})}}"',
                "  }",
                "}", ""]
    return "\n".join(out)
