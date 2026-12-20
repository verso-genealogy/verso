"""r1-migrate: one batch of `moved` that carries a village's state from its labels to its records' ids.

    verso r1-migrate --village DIR --state STATE.json [--write]

`STATE.json` is the village's state as `terraform state pull` prints it. The village is translated once: the
translation knows each resource's label as the state holds it (the res_name tree) and its key (`GeniKeys`, the tree
of `[geni] addresses = "r1"`). Every managed resource of the state is followed along the config's pending `moved`
(the `_moved_*.tf` of `<village>/terraform/geni/`: a `moved A → B` with A in the state moves A to B's key) to the
label the translation declares, and moves to its key: `geni_profile.p["<key>"]`, `geni_union.u["<key>"]`,
`geni_document.d["<key>"]`. A data source is not moved. A union of the hand-written `managed.tf` moves to
`geni_union.u["<label>#managed"]`, and `managed.tf` is written as the keyed tree reads it:
`locals { geni_union_managed = { "<label>#managed" = { … } } }`, its references keyed.

Every `moved` it writes is chained with those the keyed tree's generator writes (the folds' state blocks, the pinned
profiles' — `foreach.chain`): Terraform refuses two `moved` into one address, so one that would share its target with
the generator's points at the generator's source (a fold's canonical → its keeper's persona → the person).

Refused, exit 1, nothing written, each class listed: a state already keyed (the village is migrated); a state address
the translation has no pair for, a module's resource among them; two state addresses that move to one; a pending
`removed` of a state address (its plan would `forget` it: apply it first); a translation that cannot be keyed (a union
two records share by a coincidence of labels: its pin in `union_keys.tsv` is written by hand) or does not load; a
`_moved_*.tf` block it cannot read (a module's); a `managed.tf` that cannot be keyed; a pin of `union_keys.tsv` that
names a key other than the migration's for a union it moves; a migration written by half (`r1-map.tsv` without the
batch back, or the batch back without it); a migration already written whose map differs from this one's. The keeper-pin warnings of the folds (`verso generate-tf`'s) are said beside.

It prints the map, `old address<TAB>new address`, one a line, on stdout. With `--write` it writes, in
`<village>/terraform/geni/`:

- `_moved_r1.tf`, the batch (`moved` blocks alone, sorted), and removes every other `_moved_*.tf` (the generator writes
  its own for the keyed tree; in a village already keyed it keeps them);
- `r1-map.tsv`, the map; `_moved_r1_reverse.tf.off`, the batch back — the keyed state's addresses to the labels,
  chained with the config's `moved` it reverses to: renamed `.tf` beside the config's commit reverted, it carries the
  state back. Written once: the config it reverses to is gone with the first write, so a run after it whose map
  differs from `r1-map.tsv` is refused, and one whose map is the same keeps it;
- `union_keys.tsv`: every union built from more than one source (a fold of unions, a union pinned) pinned to the key
  its `moved` points to, `<key><TAB><source>;<source>…`, so that a source joining it later moves no key; a union a line
  already pins is left as it is, lines already there are kept;
- `managed.tf`, keyed; and `[geni] addresses = "r1"` in village.toml.

Run again over the same state, it writes the same bytes; over the state after the batch is applied (keyed), it refuses:
the village is migrated (a `geni_profile.pinned_<hash>` is the keyed tree's too). Then `verso generate-tf` writes the keyed tree, and the plan, `-refresh=false`,
is to be moves alone (`verso verify-plan --moves-only`).

Exit codes: 0 — done, 1 — refused.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import defaultdict
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from verso.core.corpus_data import VILLAGE_SCHEMA, addresses_mode
from verso.core.targets.geni import address
from verso.ru.messages import t

__all__ = ["MAP_FILE", "MOVED_FILE", "REVERSE_FILE", "KeyedTree", "Migration", "Refusal", "held", "keyed_tree", "main",
           "migrate", "pins", "render_batch", "switch_on", "write"]

#: The migration's batch, in `<village>/terraform/geni/`.
MOVED_FILE = "_moved_r1.tf"
#: The batch back, off until a rollback renames it `.tf`.
REVERSE_FILE = "_moved_r1_reverse.tf.off"
#: The map: old address, a tab, new address.
MAP_FILE = "r1-map.tsv"
_MANAGED_FILE = "managed.tf"
_UNION_KEYS_FILE = "union_keys.tsv"
#: The files the keyed tree's generator writes its state blocks to: a village already keyed keeps them.
_GENERATED_MOVED = ("_moved_consolidated_profiles.tf", "_moved_pinned_profiles.tf")
#: The classes of a refusal, in the order they are listed.
KINDS = ("already", "load", "keys", "config", "unpaired", "pending_removed", "two_into_one", "managed", "chain",
         "pin_conflict", "half_written", "map_changed")

_MOVED_BLOCK = re.compile(rf"\bmoved\s*\{{\s*from\s*=\s*(?P<frm>{address.ADDRESS_PATTERN})\s*"
                          rf"to\s*=\s*(?P<to>{address.ADDRESS_PATTERN})\s*\}}")
_REMOVED_BLOCK = re.compile(rf"\bremoved\s*\{{\s*from\s*=\s*(?P<frm>{address.ADDRESS_PATTERN})")
_COMMENT = re.compile(r"^\s*(#|//).*$", re.M)
_RESOURCE = re.compile(r'^resource "(geni_[a-z_]+)" "([^"]+)" \{$', re.M)
_MANAGED_KEY = re.compile(r'^    ("(?:[^"\\]|\\.)*") = \{$', re.M)
_HEADER = "# GENERATED by verso r1-migrate — the state's labels to the records' ids. DO NOT EDIT."
_REVERSE_HEADER = ("# GENERATED by verso r1-migrate — the batch back: renamed .tf with the config's commit reverted, "
                   "it carries the state back to the labels.")
_PINS_HEADER = "# The unions of more than one source, pinned to their keys by verso r1-migrate."


@dataclass(frozen=True)
class Refusal:
    """Why a migration is refused: its class (`KINDS`) and what it says."""
    kind: str
    text: str


@dataclass
class Migration:
    """A village's migration: the batch (`moved` (from, to), as written), the map (old address → the address it
    ends at in the keyed tree), the batch back (None: the one written is kept), the files to write, the refusals."""
    moves: list[tuple[str, str]] = field(default_factory=list)
    rows: list[tuple[str, str]] = field(default_factory=list)
    reverse: list[tuple[str, str]] | None = None
    managed: str | None = None
    union_keys: str | None = None
    refusals: list[Refusal] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


def _written(a: address.Address) -> str:
    """An address as HCL writes it, its key quoted (`address.hcl_string`)."""
    return f"{a.rtype}.{a.label}" if a.key is None else f"{a.rtype}.{a.label}[{address.hcl_string(a.key)}]"


def _normal(text: str) -> str:
    return _written(address.parse(text))


def _blocks(text: str, where: str = "") -> tuple[list[tuple[str, str]], list[str], list[Refusal]]:
    """The `moved` (from, to) and the `removed` (from) of a file's text, its comments aside, addresses as `_written`; a
    block of what is no managed resource of the root module (a module's, a data source's) refused."""
    text = _COMMENT.sub("", text)
    moved: list[tuple[str, str]] = []
    removed: list[str] = []
    refused: list[Refusal] = []
    for m in [*_MOVED_BLOCK.finditer(text), *_REMOVED_BLOCK.finditer(text)]:
        try:
            if "to" in m.groupdict():
                moved.append((_normal(m["frm"]), _normal(m["to"])))
            else:
                removed.append(_normal(m["frm"]))
        except ValueError:
            refused.append(Refusal("config", str(t("cli.r1_migrate.config", path=where,
                                                   block=" ".join(m.group(0).split())))))
    return moved, removed, refused


def _config_blocks(geni_dir: Path, *, ours: bool) -> tuple[list[tuple[str, str]], list[str], list[Refusal]]:
    """The `moved` and `removed` of the config's `_moved_*.tf` (with the batch, `ours`, or without it)."""
    moved: list[tuple[str, str]] = []
    removed: list[str] = []
    refused: list[Refusal] = []
    for path in sorted(geni_dir.glob("_moved_*.tf")) if geni_dir.is_dir() else []:
        if path.name == MOVED_FILE and not ours:
            continue
        more, gone, wrong = _blocks(path.read_text(encoding="utf-8"), str(path))
        moved += more
        removed += gone
        refused += wrong
    return moved, removed, refused


def _state_addresses(state: Mapping[str, Any]) -> tuple[list[str], list[Refusal]]:
    """Every managed instance of the state, as written; what is no managed resource of the root module (a module's: the
    state names it by `module`) refused, and a state already keyed — any instance of `geni_profile.p`, `geni_union.u`,
    `geni_document.d`, or of a profile held under its old address (`geni_profile.pinned_<hash>`, a form of the keyed
    tree alone) — refused as migrated."""
    out: list[str] = []
    refused: list[Refusal] = []
    keyed = 0
    for resource in state.get("resources") or []:
        if resource.get("mode") == "data":
            continue
        for instance in resource.get("instances") or []:
            try:
                if resource.get("module"):
                    raise ValueError(resource["module"])
                found = address.from_state(resource, instance)
            except ValueError:
                where = ".".join(str(p) for p in (resource.get("module"), resource.get("type"), resource.get("name"))
                                 if p)
                refused.append(Refusal("unpaired", str(t("cli.r1_migrate.unpaired", address=where))))
                continue
            if (found.key is not None and address.KIND_LABEL.get(found.rtype) == found.label) or found.form == "pinned":
                keyed += 1
            out.append(_written(found))
    if keyed:
        return out, [Refusal("already", str(t("cli.r1_migrate.already", count=keyed)))]
    return out, refused


def held(state: Mapping[str, Any]) -> set[str]:
    """Every instance of a managed resource of the root module the state (`terraform state pull`'s JSON) holds, as
    written (`geni_profile.p["<key>"]`, a label); a data source's, a module's, what is no address, none."""
    out: set[str] = set()
    for resource in state.get("resources") or []:
        if resource.get("mode") == "data" or resource.get("module"):
            continue
        for instance in resource.get("instances") or []:
            try:
                out.add(_written(address.from_state(resource, instance)))
            except ValueError:
                continue
    return out


class _ManagedKeys:
    """The keys of a hand-written `managed.tf`'s unions (`<label>#managed`), the translation's for its references."""

    def __init__(self, labels: list[str], keys: Any) -> None:
        self._labels = labels
        self._keys = keys

    def declared(self) -> list[tuple[str, str, str, str]]:
        return [(_MANAGED_FILE, "geni_union", label, f"{label}#managed") for label in self._labels]

    def ref(self, rtype: str, label: str) -> str:
        return str(self._keys.ref(rtype, label))


def _managed(geni_dir: Path, keys: Any, pinned: Iterable[str]) -> tuple[set[str], str | None, list[Refusal]]:
    """The labels of `managed.tf`'s unions, its keyed text (None: none to write), the refusals."""
    from verso.ru.targets.geni.translator import foreach
    from verso.ru.targets.geni.translator.keys import GenerationError
    path = geni_dir / _MANAGED_FILE
    if not path.is_file():
        return set(), None, []
    text = path.read_text(encoding="utf-8")
    if foreach.declares_managed_unions(path):                 # keyed already
        held = {address.parse(f"geni_union.u[{m.group(1)}]").key or "" for m in _MANAGED_KEY.finditer(text)}
        return {k.removesuffix("#managed") for k in held if k.endswith("#managed")}, None, []
    resources = _RESOURCE.findall(text)
    other = [f"{rtype}.{label}" for rtype, label in resources if rtype != "geni_union"]
    if other:
        return set(), None, [Refusal("managed", str(t("cli.r1_migrate.managed_type", path=path,
                                                         addresses=", ".join(other))))]
    labels = [label for _, label in resources]
    try:
        tree = foreach.render_files([(_MANAGED_FILE, text)], _ManagedKeys(labels, keys), pinned)
    except GenerationError as e:
        return set(), None, [Refusal("managed", str(t("cli.r1_migrate.managed", path=path, why=str(e))))]
    return set(labels), tree.files[_MANAGED_FILE], []


def pins(unions: Iterable[tuple[str, tuple[str, ...]]], existing: Mapping[str, tuple[str, ...]],
         text: str, header: str = _PINS_HEADER) -> tuple[str | None, list[Refusal]]:
    """`union_keys.tsv` with every union of more than one source (`unions`: its key, its sources' keys) pinned to its
    key: the file's `text` as it is (`header` a file that is not there yet), and a line for each union no line of it
    (`existing`, as read) touches — by its key or a source — the lines and their sources sorted. A line that touches a
    union and names another key is refused: a pin wins, and is never written over. None: nothing to add."""
    lines: list[str] = []
    refused: list[Refusal] = []
    for key, sources in sorted(unions):
        held = {key, *sources}
        touching = [k for k, s in existing.items() if k in held or held & set(s)]
        other = [k for k in touching if k != key]
        if other:
            refused.append(Refusal("pin_conflict", str(t("cli.r1_migrate.pin_conflict", key=key, pinned=other[0]))))
        elif not touching:
            lines.append(f"{key}\t{';'.join(sorted(sources))}")
    if refused or not lines:
        return None, refused
    head = text if text.endswith("\n") or not text else text + "\n"
    return (head or f"{header}\n") + "".join(f"{line}\n" for line in lines), []


@dataclass(frozen=True)
class KeyedTree:
    """A village translated and keyed as `[geni] addresses = "r1"` writes it: the translation (`gen`, its `ids`), its
    keys, its tree, the pins it was keyed with, and the `moved` (from, to) and `removed` (from) of the state blocks the
    keyed tree's generator writes (the folds', the pinned profiles'), with its keeper-pin warnings."""
    gen: Any
    ids: Any
    keys: Any
    tree: Any
    pins: Mapping[str, tuple[str, ...]]
    moved: list[tuple[str, str]]
    removed: list[str]
    warnings: list[str]


def keyed_tree(village: Path, pins: Mapping[str, tuple[str, ...]] | None = None, *,
               declared: bool = True) -> tuple[KeyedTree | None, list[Refusal]]:
    """The village's keyed tree, translated as `verso generate-tf` translates a keyed village (strict, its folds held
    to the translation), keyed with `pins` (None: its `union_keys.tsv`); None and the refusals (`load`, `keys`) where
    it cannot be built — a `moved` out of an address it declares among them, unless `declared` is False
    (`generate_tf.keyed_state_blocks`)."""
    from verso.core.pipeline.config import village_config
    from verso.core.pipeline.folds import village_identity
    from verso.core.records.ids import RecordIds
    from verso.ru.cli.generate_tf import keyed_state_blocks
    from verso.ru.pipeline.translate import translate_village
    from verso.ru.targets.geni.translator import foreach
    from verso.ru.targets.geni.translator.keys import GenerationError, GeniKeys, read_union_keys

    geni_dir = village / "terraform" / "geni"
    ids = RecordIds.for_village(village)
    try:
        gen, _ = translate_village(village, strict=True, ids=ids)
    except RuntimeError as e:
        return None, [Refusal("load", str(t("cli.r1_migrate.load", why=str(e))))]
    except GenerationError as e:                # a fold by mentions that cannot be made
        return None, [Refusal("keys", str(t("cli.r1_migrate.keys", why=str(e))))]
    from verso.ru.targets.geni.legacy_config import geni_layer_findings
    refused = geni_layer_findings(village, gen, ids, keyed=True)   # what the keyed tree's generate-tf refuses
    if refused:
        return None, [Refusal("keys", str(t("cli.r1_migrate.keys", why=str(e)))) for e in refused]
    try:
        held = read_union_keys(geni_dir / _UNION_KEYS_FILE) if pins is None else pins
        keys = GeniKeys.build(gen, ids, village_identity(village), held)
        tree = foreach.render_files(dict(gen.iter_outputs()).items(), keys)
        previous = geni_dir / "_moved_consolidated_profiles.tf"
        folds, pinned, warnings = keyed_state_blocks(village_config(village), keys, tree, geni_dir,
                                                     previous.read_text(encoding="utf-8") if previous.is_file()
                                                     else "", declared=declared)
    except GenerationError as e:
        return None, [Refusal("keys", str(t("cli.r1_migrate.keys", why=str(e))))]
    generated: list[tuple[str, str]] = []
    generated_removed: list[str] = []
    for text in (folds or "", pinned):
        more, gone, _ = _blocks(text)
        generated += more
        generated_removed += gone
    return KeyedTree(gen, ids, keys, tree, held, generated, generated_removed, warnings), []


def migrate(village: Path, state: Mapping[str, Any]) -> Migration:
    """The migration of `village` over its `state` (`terraform state pull`'s JSON): see the module's docstring."""
    from verso.ru.targets.geni.translator import foreach
    from verso.ru.targets.geni.translator.keys import GenerationError

    out = Migration()
    geni_dir = village / "terraform" / "geni"
    built, refused = keyed_tree(village)
    if built is None:
        out.refusals += refused
        return out
    keys, tree, existing, out.warnings = built.keys, built.tree, built.pins, built.warnings
    generated, generated_removed = built.moved, built.removed
    union_keys_path = geni_dir / _UNION_KEYS_FILE

    managed_labels, out.managed, refused = _managed(geni_dir, keys, tree.pinned)
    out.refusals += refused
    declared = {(rtype, key) for _, rtype, _, key in keys.declared()}
    declared |= {("geni_union", f"{label}#managed") for label in managed_labels}
    own = {address.pinned(key): key for key in tree.pinned}

    state_addresses, refused = _state_addresses(state)
    if any(r.kind == "already" for r in refused):
        out.refusals = refused
        return out
    out.refusals += refused
    config, config_removed, refused = _config_blocks(geni_dir, ours=True)
    out.refusals += refused
    follow = {frm: to for frm, to in [*config, *generated]}
    removed = {*config_removed, *generated_removed}

    def key_of(end: address.Address) -> str | None:
        if end.key is not None:
            return end.key if end.label == address.KIND_LABEL.get(end.rtype) and (end.rtype, end.key) in declared \
                else None
        if end.form == "pinned":
            return own.get(f"{end.rtype}.{end.label}")
        if end.form != "label":
            return None
        if end.rtype == "geni_union" and end.label in managed_labels:
            return f"{end.label}#managed"
        try:
            return str(keys.ref(end.rtype, end.label))
        except KeyError:
            return None

    news: dict[str, str] = {}
    for old in state_addresses:
        at, seen = old, {old}
        while at in follow and follow[at] not in seen:
            at = follow[at]
            seen.add(at)
        if old in removed or at in removed:
            out.refusals.append(Refusal("pending_removed", str(t("cli.r1_migrate.pending_removed", address=old))))
            continue
        end = address.parse(at)
        key = key_of(end) if end.rtype in address.KIND_LABEL else None
        if key is None:
            out.refusals.append(Refusal("unpaired", str(t("cli.r1_migrate.unpaired", address=old))))
            continue
        news[old] = address.render(end.rtype, key)
    into: dict[str, list[str]] = defaultdict(list)
    for old, new in news.items():
        into[new].append(old)
    for new, olds in sorted(into.items()):
        if len(olds) > 1:
            out.refusals.append(Refusal("two_into_one", str(t("cli.r1_migrate.two_into_one", new=new,
                                                               olds=", ".join(sorted(olds))))))

    unions = [(key, keys.union_sources(key)) for _, rtype, _, key in keys.declared() if rtype == "geni_union"]
    out.union_keys, refused = pins([(k, s) for k, s in unions if len(s) > 1], existing,
                                   union_keys_path.read_text(encoding="utf-8") if union_keys_path.is_file() else "")
    out.refusals += refused
    if out.refusals:
        return out

    try:
        out.moves = sorted(foreach.chain_after(generated, sorted(news.items())))
        after = {frm: to for frm, to in [*generated, *out.moves]}
        for old in sorted(news):
            at, seen = old, {old}
            while at in after and after[at] not in seen:
                at = after[at]
                seen.add(at)
            out.rows.append((old, at))
        written, reverse = geni_dir / MAP_FILE, geni_dir / REVERSE_FILE
        if written.is_file() != reverse.is_file():
            # The batch back is the first write's, against the res_name config it removed: rebuilt it cannot be.
            lost = reverse if written.is_file() else written
            out.refusals.append(Refusal("half_written", str(t("cli.r1_migrate.half_written", path=lost))))
        elif written.is_file():
            # A map of its own cannot be written beside that batch back.
            out.refusals += _map_changed(written, out.rows)
        else:
            back, _, _ = _config_blocks(geni_dir, ours=False)
            out.reverse = sorted(foreach.chain_after(back, [(new, old) for old, new in out.rows]))
    except GenerationError as e:
        out.refusals.append(Refusal("chain", str(t("cli.r1_migrate.chain", why=str(e)))))
    return out


def _map_changed(written: Path, rows: list[tuple[str, str]]) -> list[Refusal]:
    """The rows by which this map differs from the one written (`r1-map.tsv`; none written: every row)."""
    before = dict(line.split("\t", 1) for line in written.read_text(encoding="utf-8").splitlines()
                  if "\t" in line) if written.is_file() else {}
    now = dict(rows)
    return [Refusal("map_changed", str(t("cli.r1_migrate.map_changed", path=written, address=old,
                                         written=before.get(old, "—"), now=now.get(old, "—"))))
            for old in sorted(set(before) | set(now)) if before.get(old) != now.get(old)]


def _moved_tf(header: str, moves: Iterable[tuple[str, str]]) -> str:
    return "\n".join([header, "", *(f"moved {{\n  from = {frm}\n  to   = {to}\n}}\n" for frm, to in moves)])


def render_batch(moves: Iterable[tuple[str, str]]) -> str:
    """`_moved_r1.tf` of the moves given, as `write` writes it."""
    return _moved_tf(_HEADER, moves)


def switch_on(text: str) -> str:
    """village.toml's text with `[geni] addresses = "r1"`, the rest kept; a village with none gets one."""
    if not text.strip():
        return f'schema = {VILLAGE_SCHEMA}\n\n[geni]\naddresses = "r1"\n'
    if re.search(r'(?m)^[ \t]*addresses[ \t]*=[ \t]*"r1"[ \t]*$', text):
        return text
    if re.search(r"(?m)^[ \t]*addresses[ \t]*=", text):
        return re.sub(r'(?m)^([ \t]*addresses[ \t]*=[ \t]*)("[^"]*"|\S+)', r'\1"r1"', text, count=1)
    if re.search(r"(?m)^[ \t]*\[geni\][ \t]*(#.*)?$", text):
        return re.sub(r"(?m)^([ \t]*\[geni\][ \t]*(#.*)?)$", '\\1\naddresses = "r1"', text, count=1)
    return text + ("" if text.endswith("\n") or not text else "\n") + '\n[geni]\naddresses = "r1"\n'


def write(village: Path, migration: Migration) -> None:
    """Write a migration that is not refused: see the module's docstring."""
    geni_dir = village / "terraform" / "geni"
    geni_dir.mkdir(parents=True, exist_ok=True)
    keyed = addresses_mode(village) == "r1"
    for path in geni_dir.glob("_moved_*.tf"):
        if path.name != MOVED_FILE and not (keyed and path.name in _GENERATED_MOVED):
            path.unlink()
    (geni_dir / MOVED_FILE).write_text(_moved_tf(_HEADER, migration.moves), encoding="utf-8")
    (geni_dir / MAP_FILE).write_text("".join(f"{old}\t{new}\n" for old, new in migration.rows), encoding="utf-8")
    if migration.reverse is not None:
        (geni_dir / REVERSE_FILE).write_text(_moved_tf(_REVERSE_HEADER, migration.reverse), encoding="utf-8")
    if migration.union_keys is not None:
        (geni_dir / _UNION_KEYS_FILE).write_text(migration.union_keys, encoding="utf-8")
    if migration.managed is not None:
        (geni_dir / _MANAGED_FILE).write_text(migration.managed, encoding="utf-8")
    config = village / "village.toml"
    before = config.read_text(encoding="utf-8") if config.is_file() else ""
    after = switch_on(before)
    if after != before:
        config.write_text(after, encoding="utf-8")


def _title(kind: str) -> str:
    """The heading of a class of refusals."""
    titles = {"already": t("cli.r1_migrate.class.already"), "load": t("cli.r1_migrate.class.load"),
              "keys": t("cli.r1_migrate.class.keys"), "config": t("cli.r1_migrate.class.config"),
              "map_changed": t("cli.r1_migrate.class.map_changed"),
              "half_written": t("cli.r1_migrate.class.half_written"),
              "unpaired": t("cli.r1_migrate.class.unpaired"),
              "pending_removed": t("cli.r1_migrate.class.pending_removed"),
              "two_into_one": t("cli.r1_migrate.class.two_into_one"), "managed": t("cli.r1_migrate.class.managed"),
              "chain": t("cli.r1_migrate.class.chain"), "pin_conflict": t("cli.r1_migrate.class.pin_conflict")}
    return str(titles[kind])


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="verso r1-migrate", description=str(t("cli.r1_migrate.description")))
    ap.add_argument("--village", required=True, type=Path, help=str(t("cli.r1_migrate.help_village")))
    ap.add_argument("--state", required=True, type=Path, help=str(t("cli.r1_migrate.help_state")))
    ap.add_argument("--write", action="store_true", help=str(t("cli.r1_migrate.help_write")))
    args = ap.parse_args(argv)
    village: Path = args.village
    try:
        state = json.loads(args.state.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        print(t("cli.r1_migrate.no_state", path=args.state, why=str(e)), file=sys.stderr)
        return 1
    migration = migrate(village, state)
    for warning in migration.warnings:
        print(t("cli.r1_migrate.warning", warning=warning), file=sys.stderr)
    if migration.refusals:
        by_kind: dict[str, list[str]] = defaultdict(list)
        for refusal in migration.refusals:
            by_kind[refusal.kind].append(refusal.text)
        print(t("cli.r1_migrate.refused", village=village, count=len(migration.refusals)), file=sys.stderr)
        for kind in KINDS:
            if kind in by_kind:
                print(f"{_title(kind)}:", file=sys.stderr)
                for text in by_kind[kind]:
                    print(f"  {text}", file=sys.stderr)
        return 1
    for old, new in migration.rows:
        print(f"{old}\t{new}")
    pinned = 0 if migration.union_keys is None else sum(
        1 for line in migration.union_keys.splitlines() if line and not line.startswith("#"))
    print(t("cli.r1_migrate.planned", moves=len(migration.moves), pins=pinned), file=sys.stderr)
    if args.write:
        write(village, migration)
        print(t("cli.r1_migrate.written", path=village / "terraform" / "geni" / MOVED_FILE), file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
