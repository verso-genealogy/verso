#!/usr/bin/env python3
"""The Geni-side work a consolidation apply needs, read off a saved plan.

A fold is two halves of one operation: the config
releases a record's profile from terraform (`removed { destroy = false }`, the
plan's `forget`), and `geni profile merge` folds that still-live profile into
its canonical on Geni. Terraform does the first half and cannot do the second.
Until this module, the second half was worked out by hand from the plan JSON,
with throwaway Python: twelve merges, which eight of them go before the apply,
which four after, five detaches, and which unions Geni would fuse. This prints
that list.

What it reads, and the rules it applies:

1. **Every `geni_profile` the plan forgets is a merge** `keep ← dup`. The dup's
   id is the forgotten resource's `before.id`. The canonical comes from, in
   order: the config (`profiles_to_consolidate[*].profile_names`); an OLD
   res_name of a record the proofread renamed — the same date and record slot
   (`…_mk_births_19_god_parent_1`) as a record the config folds, the case of a
   hand-written `removed` in a `_moved_*_proofread.tf` (a village keyed by its
   records' ids has none: a key does not move with a re-reading); the unions the plan
   rebuilds around it (a partner or child swapped for another id of the same
   sex, or a union collapsing into the one its children join) — which is how a
   DISSOLVED canonical key is found, one the config no longer names
   (`canonical_a_1877` → `canonical_a_1874`); and, last, the config's
   own git history, for a dissolved key no union holds. `--into` names one by
   hand. When the config's answer and the unions' disagree the merge is a
   CONFLICT and is never run: the union may be bound to another couple
   (a union mis-binding).

   ⚠ The keeper's id is read under the CANONICAL address. In plan JSON
   `prior_state` and `resource_changes` already apply the `moved` blocks, so the
   keeper record's own res_name addresses nothing; its Geni id stands at the
   canonical's address (`previous_address` = the keeper).

2. **Before or after the apply.** A dup that is a partner or child of a union —
   one the plan re-keys, collapses or rebuilds, or one Geni lists on the
   profile and this state does not manage — is merged BEFORE the apply: state
   holds the union pointing at the stub, and Geni will not swap a partner in a
   full union («Marriage already has two partners»). A dup in no union (a
   godparent, a witness, a surety) is merged AFTER it: merging a profile
   terraform still manages turns its id into a redirect (the batch path:
   apply → merge → apply).

3. **Detaches after the apply.** A forgotten union stays on Geni. When the
   merges give it the same partners as a union the config keeps, Geni fuses the
   two itself; otherwise — a death record's father-only union, a census
   `_rsN_` single-parent union, a couple only one of whom folds — it stays
   beside the canonical marriage, and every child the plan also places in
   another union ends up with two parent unions: `geni profile detach-union`
   after the apply (Geni does not fuse a one-partner union into a parent's
   marriage — which union survives a fusion depends on the order of the merges).
   An update that drops a member from a union needs the same: the provider adds
   partners and children and never takes one out. Where the member's own
   merge, or that of a partner of the union or of the other union that holds the
   member, is UNRESOLVED or a CONFLICT, the detach is a note: that merge once
   settled may fuse the two, or show the union to be another couple's. So is
   the detach from a kept union that the merges make one couple with another
   kept union holding the member: Geni fuses the two.

   ⚠ A union that gets a member this plan CREATES shows none of that set: the
   member's id is known only after the apply, a set with an unknown element is
   unknown whole, and the plan JSON leaves `children` (or `partners`) out of
   `after` and says so in `after_unknown`. Nobody is read as dropped from such a
   set — its members are living people, and a detach is not undone —, and the
   report names the union: run this again on the second, refreshed plan, which
   lists a member really dropped.

4. **`--run-before` / `--run-after`** execute the two halves: each merge with a
   pause (default 1 s), every `X merged into Y` logged to a TSV, and a survivor
   that is not the intended keep reported as a FLIP (Geni picks its own; the
   refresh follows the redirect). Each id is re-read first and followed
   through `merged_into`, so a flip in the first half does not turn the second
   half's merges into the canonical into `403`s on a husk, and a merge already
   done is skipped. After the before-merges every union the plan collapses or
   re-keys is read with `geni union get` (`geni profile unions` returns only
   web ids) and a husk — no partners, no children — is reported: a union the
   config keeps that Geni emptied means the hand-written block points the wrong
   way. `--run-after` merges the godparents, then detaches — a member of
   several unions by the web id of the union (`geni profile unions`), which a
   short id cannot name there for go-geni. `--check-unions`
   is that union check alone, read-only.

Read-only by default: it reads the plan and the config and prints commands.

Usage (from the repo root):
    python3 -m verso.ru.consolidation.merge_plan --village "Глуповы Горы"
    python3 -m verso.ru.consolidation.merge_plan --village X --plan X/terraform/geni/.plan-fast
    verso merge-plan --village X [--plan PATH] [--json] [--run-before | --run-after | --check-unions]
"""
from __future__ import annotations

import argparse
import ast
import csv
import json
import re
import subprocess
import shlex
import sys
import time
from collections import defaultdict
from collections.abc import Callable, Collection, Iterable, Mapping, Sequence
from dataclasses import asdict, dataclass, field, replace
from datetime import datetime
from itertools import permutations
from pathlib import Path
from typing import Any, Protocol
from verso.core.records import ids
from verso.core.targets.geni import address
from verso.core.targets.geni.layer import GENI_FILE
from verso.core.tools import tool
from verso.ru.consolidation.plan import export_command, plan_command
from verso.ru.messages import t

BEFORE = "before"
AFTER = "after"
DONE = "done"
UNRESOLVED = "unresolved"
CONFLICT = "conflict"

_CHILD_KEYS = ("children", "adopted_children", "foster_children")


# ── The plan, as far as merges care ─────────────────────────────────────────


@dataclass(frozen=True)
class ProfileChange:
    """One `geni_profile` of the plan; `name` is the res_name."""

    name: str
    profile_id: str | None
    gender: str | None
    actions: tuple[str, ...]
    previous: str | None
    unions: tuple[str, ...]  # what Geni listed at the last refresh (managed or not)


@dataclass(frozen=True)
class UnionChange:
    """One `geni_union` of the plan. `after_*` is None when it leaves state."""

    address: str
    previous: str | None
    union_id: str | None
    actions: tuple[str, ...]
    before_partners: tuple[str, ...]
    before_children: tuple[str, ...]
    after_partners: tuple[str | None, ...] | None
    after_children: tuple[str | None, ...] | None
    # The whole set is known only after the apply (a member the plan creates): `after_*` holds none of it.
    partners_unknown: bool = False
    children_unknown: bool = False

    @property
    def fate(self) -> str:
        a = self.actions
        if a == ("forget",):
            return "collapsed"
        if a == ("delete",):
            return "deleted"
        if "delete" in a and "create" in a:
            return "replaced"
        if a == ("create",):
            return "new"
        if self.previous:
            return "re-keyed"
        if a == ("update",):
            return "updated"
        return "unchanged"

    @property
    def before_members(self) -> tuple[str, ...]:
        return self.before_partners + self.before_children

    def after_known(self) -> set[str]:
        return {m for m in (self.after_partners or ()) + (self.after_children or ()) if m}

    def label(self) -> str:
        return f"{self.union_id or '(new)'} {_name(self.address)}"


@dataclass
class PlanView:
    profiles: dict[str, ProfileChange]
    unions: list[UnionChange]
    genders: dict[str, str]          # profile id → "male" | "female"
    documents_replaced: int

    def gender(self, profile_id: str) -> str | None:
        return self.genders.get(profile_id)

    def name_of(self, profile_id: str) -> str | None:
        """The res_name that holds `profile_id` after the apply."""
        for p in self.profiles.values():
            if p.profile_id == profile_id and p.actions not in (("forget",), ("delete",)):
                return p.name
        return None


def _ids(value: Any) -> tuple[str, ...]:
    return tuple(v for v in (value or []) if isinstance(v, str))


def _after_ids(value: Any) -> tuple[str | None, ...]:
    return tuple(v if isinstance(v, str) else None for v in (value or []))


def read_plan(plan: Mapping[str, Any]) -> PlanView:
    profiles: dict[str, ProfileChange] = {}
    unions: list[UnionChange] = []
    documents_replaced = 0
    for rc in plan.get("resource_changes") or []:
        ch = rc.get("change") or {}
        actions: tuple[str, ...] = tuple(ch.get("actions") or [])
        if rc.get("type") == "geni_document" and "delete" in actions and "create" in actions:
            documents_replaced += 1
        before = ch.get("before") or {}
        after = ch.get("after")
        prev = rc.get("previous_address")
        if rc.get("type") == "geni_profile":
            pid = before.get("id") or (after or {}).get("id")
            name = address.change_name(rc)
            profiles[name] = ProfileChange(
                name=name,
                profile_id=pid if isinstance(pid, str) else None,
                gender=before.get("gender") or (after or {}).get("gender"),
                actions=actions,
                previous=_name(prev) if prev else None,
                unions=_ids(before.get("unions")),
            )
        elif rc.get("type") == "geni_union":
            leaves = actions in (("forget",), ("delete",))
            after = after or {}
            unknown = ch.get("after_unknown") or {}
            unions.append(UnionChange(
                address=rc.get("address", ""),
                previous=prev,
                union_id=before.get("id") or None,
                actions=actions,
                before_partners=_ids(before.get("partners")),
                before_children=tuple(c for k in _CHILD_KEYS for c in _ids(before.get(k))),
                after_partners=None if leaves else _after_ids(after.get("partners")),
                after_children=None if leaves else tuple(
                    c for k in _CHILD_KEYS for c in _after_ids(after.get(k))),
                partners_unknown=not leaves and unknown.get("partners") is True,
                children_unknown=not leaves and any(unknown.get(k) is True for k in _CHILD_KEYS),
            ))
    genders = {p.profile_id: p.gender for p in profiles.values() if p.profile_id and p.gender}
    return PlanView(profiles, unions, genders, documents_replaced)


# ── Who folds into whom ─────────────────────────────────────────────────────


def canonical_of(name: str, move_list: Mapping[str, str]) -> str | None:
    """Follow the move list to the canonical (CCN008 forbids chains; guard anyway)."""
    seen: set[str] = set()
    target = move_list.get(name)
    while target is not None and target in move_list and target not in seen:
        seen.add(target)
        target = move_list[target]
    return target


_DATE = re.compile(r"_\d{4}(?:_\d{1,2}){0,2}(?=_)")
_ANCHOR = re.compile(r"_(?:(?:mk|ext)_[a-z]+|rs|ir|list)_(?=\d)")


def record_slot(name: str) -> tuple[str, str] | None:
    """(date, record tail) of a per-record res_name — what a proofread rename keeps.

    `_1872_04_08_ivan_petrovich_sidorov_mk_births_19_god_parent_1` →
    (`_1872_04_08`, `_mk_births_19_god_parent_1`): the name between them is the
    reading, and a re-reading changes nothing else.

    A persona's key (`[geni] addresses = "r1"`) is (record id, role):
    `r1:<village>/<shelfmark>/<year>/birth/19/godfather` → (`r1:…/birth/19`, `godfather`). A person's id, a record's
    id alone, a union's key are no slot of a record (None)."""
    if name.startswith(f"{ids.ID_SCHEME}:"):
        return _persona_slot(name)
    date = _DATE.match(name)
    if not date:
        return None
    anchor = _ANCHOR.search(name, date.end())
    if not anchor or anchor.start() == date.end():
        return None
    return name[:date.end()], name[anchor.start():]


def _persona_slot(key: str) -> tuple[str, str] | None:
    if "#" in key:                              # a union's key: `<record id>#<role>`
        return None
    try:
        persona = ids.parse(key).persona
    except (ValueError, IndexError):
        return None
    if not persona:
        return None
    record, _, role = key.rpartition("/")
    return record, role


def renamed_record(name: str, move_list: Mapping[str, str]) -> tuple[str, str] | None:
    """(canonical, new res_name) when `name` is the old name of a folded record. A key (`r1:…`) is never one: a
    re-reading moves no key, it is an update of its profile."""
    if name.startswith(f"{ids.ID_SCHEME}:"):
        return None
    slot = record_slot(name)
    if slot is None:
        return None
    hits = [r for r in move_list if r != name and record_slot(r) == slot]
    canonicals = {canonical_of(r, move_list) for r in hits} - {None}
    if len(canonicals) != 1:
        return None
    canonical = canonicals.pop()
    assert canonical is not None
    return canonical, sorted(hits)[0]


def union_evidence(view: PlanView, dup_ids: set[str]) -> dict[str, set[str]]:
    """dup id → the ids the plan's unions put in its place.

    A union that stays: a partner (or child) leaves and exactly one of the same
    sex arrives. A union that leaves (forget/delete): its children join the
    union that keeps most of them, and each dup partner maps to that union's
    partner of the same sex."""
    def same_sex(a: str, b: str) -> bool:
        ga, gb = view.gender(a), view.gender(b)
        return ga is None or gb is None or ga == gb

    found: dict[str, set[str]] = defaultdict(set)
    staying = [u for u in view.unions if u.after_partners is not None]
    for u in view.unions:
        if u.after_partners is None or u.after_children is None:
            continue
        for before, after in ((u.before_partners, u.after_partners),
                              (u.before_children, u.after_children)):
            known = {a for a in after if a}
            arrived = [a for a in known if a not in before]
            for gone in (b for b in before if b in dup_ids and b not in known):
                cands = [a for a in arrived if same_sex(gone, a)]
                if len(cands) == 1:
                    found[gone].add(cands[0])
    for u in view.unions:
        if u.after_partners is not None or not u.before_children:
            continue
        overlap = sorted(
            ((len(set(u.before_children) & {c for c in s.after_children or () if c}), s)
             for s in staying),
            key=lambda pair: -pair[0])
        if not overlap or overlap[0][0] == 0 or (
                len(overlap) > 1 and overlap[1][0] == overlap[0][0]):
            continue
        joined = overlap[0][1]
        for p in u.before_partners:
            if p not in dup_ids:
                continue
            cands = [q for q in joined.after_partners or () if q and q != p and same_sex(p, q)]
            if len(cands) == 1:
                found[p].add(cands[0])
    return found


def unplaced_partners(view: PlanView, dup_ids: set[str]) -> set[str]:
    """The dups whose union leaves with a child that may stand in a union whose children are unknown — one the plan
    shows in no union, or one that stood there already —, so the union `union_evidence` found to hold most of the children may not be the one
    they join. Its evidence contradicts a merge still, and names none."""
    staying = [u for u in view.unions if u.after_children is not None]
    if not any(u.children_unknown for u in staying):
        return set()
    placed = ({c for u in staying for c in u.after_children or () if c}
              - {c for u in staying if u.children_unknown for c in u.before_children})
    return {p for u in view.unions if u.after_partners is None and set(u.before_children) - placed - dup_ids
            for p in u.before_partners if p in dup_ids}


def hidden_places(view: PlanView, dup_id: str) -> list[UnionChange]:
    """The staying unions that may say who takes a dup's place and do not, that set of theirs being unknown: those it
    is a member of itself, and — for a partner of a union that leaves — those a child of that union stands in."""
    children = {c for u in view.unions if u.after_partners is None and dup_id in u.before_partners
                for c in u.before_children}
    return [u for u in view.unions if (u.partners_unknown and (dup_id in u.before_partners or children & (
                set(u.before_children) | {c for c in u.after_children or () if c})))
            or (u.children_unknown and dup_id in u.before_children)]


def profile_names_in(source: str, key: str) -> list[str] | None:
    """`profile_names` of the entry `key` in a config's source, read without
    executing it (an old revision may import what no longer exists)."""
    for node in ast.walk(ast.parse(source)):
        if not isinstance(node, ast.Dict):
            continue
        for k, v in zip(node.keys, node.values, strict=True):
            if not (isinstance(k, ast.Constant) and k.value == key and isinstance(v, ast.Dict)):
                continue
            for k2, v2 in zip(v.keys, v.values, strict=True):
                if (isinstance(k2, ast.Constant) and k2.value == "profile_names"
                        and isinstance(v2, (ast.List, ast.Tuple))):
                    return [e.value for e in v2.elts
                            if isinstance(e, ast.Constant) and isinstance(e.value, str)]
    return None


def legacy_in(source: str, key: str) -> list[str] | None:
    """`legacy` of the call `geni(key, …)` in a `geni.py` source — the res_names its person folds on Geni — read
    without executing it; None when no call names `key`, or its call writes no `legacy=` list (the old config's
    history may still hold the records)."""
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return None
    for node in ast.walk(tree):
        if not (isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "geni"
                and node.args and isinstance(node.args[0], ast.Constant) and node.args[0].value == key):
            continue
        for keyword in node.keywords:
            if keyword.arg == "legacy" and isinstance(keyword.value, (ast.List, ast.Tuple)):
                return [e.value for e in keyword.value.elts
                        if isinstance(e, ast.Constant) and isinstance(e.value, str)]
        return None
    return None


def _git(cwd: Path, *args: str) -> str | None:
    proc = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, check=False)
    return proc.stdout if proc.returncode == 0 else None


def declared_in_history(config: Path, key: str, depth: int = 5, *,
                        layer: Path | None = None) -> tuple[list[str], str] | None:
    """(the records, revision) of the last commit that still declared the consolidation key `key`. A village that
    writes its folds in `persons/` declares it in its Geni layer — `geni(key, legacy=[…])` in `layer`, by default the
    `geni.py` beside `config` —, and did in `config` (`profile_names`) before the codemod: the layer's history is
    read first, then the config's, the file `config` names whether or not the working tree still holds it."""
    for path, read in ((layer or config.parent / GENI_FILE, legacy_in), (config, profile_names_in)):
        found = _declared_in(path, key, read, depth)
        if found is not None:
            return found
    return None


def _declared_in(path: Path, key: str, read: Callable[[str, str], list[str] | None],
                 depth: int) -> tuple[list[str], str] | None:
    """(what `read` finds of `key`, revision) in the last committed `path` that still declared it: HEAD when only the
    working tree dropped it, else the parent of each newest commit whose diff touches a line quoting the key."""
    found = _git(path.parent, "rev-parse", "--show-toplevel") if path.parent.is_dir() else None
    if found is None:
        return None
    top = Path(found.strip()).resolve()
    rel = path.resolve().relative_to(top).as_posix()   # a pathspec from the top
    quoted = f"[\"']{re.escape(key)}[\"']"   # the key quoted, either quote
    log = _git(top, "log", "--format=%H", f"-G{quoted}", "--", rel) or ""
    revs = ["HEAD"] + [f"{h}^" for h in log.split()[:depth]]
    for rev in revs:
        text = _git(top, "show", f"{rev}:{rel}")
        if text is None:
            continue
        names = read(text, key)
        if names is not None:
            return names, rev
    return None


# ── The plan of merges ──────────────────────────────────────────────────────


@dataclass(frozen=True)
class Merge:
    dup: str
    dup_id: str
    canonical: str | None
    keep_id: str | None
    via: str
    phase: str
    unions: tuple[str, ...] = ()
    note: str = ""
    key: str | None = None   # the key the dup had before the plan moved it to `dup`

    def command(self) -> str:
        return f"geni profile merge -yes {self.keep_id} {self.dup_id}"


@dataclass(frozen=True)
class Detach:
    profile_id: str   # as it stands after the merges (a dup's keep)
    union_id: str
    union: str        # the union's address
    reason: str       # why the union keeps the member on Geni
    also_in: str = ""  # the union the plan also puts the member in

    def command(self) -> str:
        return f"geni profile detach-union -yes {self.profile_id} {self.union_id}"


@dataclass(frozen=True)
class UnionWatch:
    """A union whose fate the merges decide — read with `geni union get` after them."""

    union_id: str
    union: str
    fate: str
    expect: str              # "fuses" | "absorbs" | "stays" | "kept"
    partner_union: str = ""  # the other side of a fusion
    partner_union_id: str = ""


@dataclass
class MergePlan:
    documents_replaced: int = 0
    merges: list[Merge] = field(default_factory=list[Merge])
    detaches: list[Detach] = field(default_factory=list[Detach])
    watches: list[UnionWatch] = field(default_factory=list[UnionWatch])
    notes: list[str] = field(default_factory=list[str])

    def phase(self, phase: str) -> list[Merge]:
        return [m for m in self.merges if m.phase == phase]

    def merged(self) -> dict[str, str]:
        """dup id → keep id, for every merge the plan will run (or ran)."""
        return {m.dup_id: m.keep_id for m in self.merges
                if m.keep_id and m.phase in (BEFORE, AFTER, DONE)}


History = Callable[[str], tuple[list[str], str] | None]


def _holder_id(view: PlanView, canonical: str) -> str | None:
    """The canonical's Geni id — under the CANONICAL address, where `moved`
    already put the keeper's (module docstring, caution), or under the label
    a keyed village holds a person's old address by (`pinned_<hash>`)."""
    p = view.profiles.get(canonical) or view.profiles.get(_name(address.pinned(canonical)))
    if p is None or p.actions == ("forget",):
        return None
    return p.profile_id


def build(plan: Mapping[str, Any], move_list: Mapping[str, str], *,
          into: Mapping[str, str] | None = None,
          history: History | None = None) -> MergePlan:
    """Turn a plan JSON and the config's move list into the Geni-side work.

    `into` maps a forgotten res_name to a canonical res_name or a `profile-N`
    (the `--into` escape hatch); `history` answers a dissolved key's old
    `profile_names` (git in the CLI, a dict in tests)."""
    view = read_plan(plan)
    into = into or {}
    forgotten = [p for p in view.profiles.values()
                 if p.actions == ("forget",) and p.profile_id]
    dup_ids = {p.profile_id for p in forgotten if p.profile_id}
    evidence = union_evidence(view, dup_ids)
    unplaced = unplaced_partners(view, dup_ids)
    holding: dict[str, list[UnionChange]] = defaultdict(list)
    for u in view.unions:
        for m in u.before_members:
            holding[m].append(u)
    managed = {u.union_id for u in view.unions if u.union_id}
    out = MergePlan(documents_replaced=view.documents_replaced)

    for p in sorted(forgotten, key=lambda p: p.name):
        assert p.profile_id is not None
        canonical, keep, via = _resolve(p, view, move_list, into, history, evidence, unplaced)
        unions = tuple(
            f"{u.label()} ({u.fate}: {'partner' if p.profile_id in u.before_partners else 'child'})"
            for u in holding.get(p.profile_id, []))
        unions += tuple(f"{uid} (not in this state)" for uid in p.unions if uid not in managed)
        seen = evidence.get(p.profile_id, set())
        hidden = hidden_places(view, p.profile_id)
        held = view.name_of(p.profile_id)       # an address the plan keeps has its id: merged on Geni already
        if held is not None and (canonical is None or via == "unions"):
            canonical, keep = held, p.profile_id
        if keep is None:
            phase, note = UNRESOLVED, _unresolved_note(
                canonical, seen, view, _listed(hidden) if hidden else
                "a union its children may join" if p.profile_id in unplaced else "")
        elif keep == p.profile_id:
            phase, note = DONE, "state already follows the survivor (merged on Geni before this plan)"
        elif held is not None:                  # --into too: it would merge a living man, whom the plan keeps, away
            phase, note = CONFLICT, (f"{p.profile_id} is {held}'s too, which the plan keeps, and not {canonical}'s — "
                                     f"merged on Geni into another person? If rightly, --into {shlex.quote(f'{p.name}={held}')}")
        elif seen and keep not in seen and via != "--into":
            phase, note = CONFLICT, (
                f"the unions put {', '.join(sorted(seen))} in its place, not {keep} — "
                "a union bound to another couple?")
        else:
            phase = BEFORE if unions else AFTER
            note = (f"the unions put {', '.join(sorted(seen))} in its place; --into overrides"
                    if seen and keep not in seen else "")
            confirmed = keep in seen and via != "unions"
            if not note and not confirmed and via != "--into" and (hidden or p.profile_id in unplaced):
                note = (f"check by hand that this is the same person: the unions cannot confirm it, for the plan creates "
                        f"a member of {_listed(hidden) if hidden else 'a union its children may join'}, and "
                        "terraform shows who stands there only after the apply")
        out.merges.append(Merge(p.name, p.profile_id, canonical, keep, via, phase, unions, note, p.previous))

    out.merges = _without_circles(out.merges)
    _plan_unions(view, out)
    return out


def _without_circles(merges: Sequence[Merge]) -> list[Merge]:
    """The merges, those that lead back to their own dup (two profiles named into each other) UNRESOLVED: each would
    take the other's place, and none stays."""
    into = {mg.dup_id: mg.keep_id for mg in merges
            if mg.keep_id and mg.phase in (BEFORE, AFTER) and mg.keep_id != mg.dup_id}

    def circle(dup: str) -> list[str]:
        path = [dup]
        while (after := into.get(path[-1])) is not None and after not in path:
            path.append(after)
        return path if after == dup else []
    return [replace(mg, keep_id=None, phase=UNRESOLVED, note=(
                f"the merges go round: {' → '.join([*path, path[0]])} — name with --into the one profile that stays"))
            if mg.phase in (BEFORE, AFTER) and (path := circle(mg.dup_id)) else mg for mg in merges]


def _unresolved_note(canonical: str | None, seen: set[str], view: PlanView, hidden: str) -> str:
    if len(seen) > 1:
        return f"the unions put {', '.join(sorted(seen))} in its place — name one with --into"
    if canonical is None and seen:
        return (f"the unions put {', '.join(sorted(seen))} in its place, but a child of its union may stand in one "
                "whose children are known only after the apply — name the canonical with --into")
    if canonical is None and hidden:
        return (f"the plan creates a member of {hidden}, and terraform shows who takes its place there only "
                "after the apply — name the canonical with --into")
    if canonical is None:
        return "no canonical — a record dropped from the DSL? Name it with --into DUP=CANONICAL"
    if canonical not in view.profiles and _name(address.pinned(canonical)) not in view.profiles:
        return f"{canonical} is not a resource of this plan"
    return (f"{canonical} has no Geni id before the apply (this plan creates it) — pin its "
            "keeper to a record already in state")


def _names(p: ProfileChange) -> tuple[str, ...]:
    """What a forgotten profile may be called: its name in the plan and, when a `moved` brought it there (the absorbed
    name of a keyed fold's), the key it had."""
    return (p.name,) if p.previous is None else (p.name, p.previous)


def unmatched_into(plan: dict[str, Any], into: Collection[str]) -> list[str]:
    """The names of `into` no profile the plan forgets is called by: a decision that would be lost in silence."""
    called = {n for p in read_plan(plan).profiles.values() if p.actions == ("forget",) for n in _names(p)}
    return sorted(set(into) - called)


def _resolve(p: ProfileChange, view: PlanView, move_list: Mapping[str, str],
             into: Mapping[str, str], history: History | None,
             evidence: Mapping[str, set[str]],
             unplaced: Collection[str]) -> tuple[str | None, str | None, str]:
    assert p.profile_id is not None
    named = next((n for n in _names(p) if n in into), None)
    if named is not None:
        target = into[named]
        if target.startswith("profile-"):
            return view.name_of(target), target, "--into"
        return target, _holder_id(view, target), "--into"
    canonical = canonical_of(p.name, move_list)
    if canonical is not None:
        return canonical, _holder_id(view, canonical), "config"
    renamed = renamed_record(p.name, move_list)
    if renamed is not None:
        return renamed[0], _holder_id(view, renamed[0]), f"renamed record → {renamed[1]}"
    seen = evidence.get(p.profile_id, set())
    if len(seen) == 1 and p.profile_id not in unplaced:
        keep = next(iter(seen))
        return view.name_of(keep), keep, "unions"
    if history is not None and not seen and record_slot(p.name) is None:
        declared = history(p.name)
        if declared is not None:
            names, rev = declared
            targets = {_folded_into(n, move_list, view) for n in names} - {None}
            if len(targets) == 1:
                canonical = targets.pop()
                assert canonical is not None
                return canonical, _holder_id(view, canonical), f"git {rev}: the key's records"
    return None, None, "—"


def _folded_into(name: str, move_list: Mapping[str, str], view: PlanView) -> str | None:
    """Where a record of an old config revision stands now: its canonical, its
    renamed self's canonical, or itself when it stands alone."""
    renamed = renamed_record(name, move_list)
    return (canonical_of(name, move_list) or (renamed[0] if renamed else None)
            or (name if name in view.profiles else None))


def _plan_unions(view: PlanView, out: MergePlan) -> None:
    """Fusions, detaches and the unions worth reading after the merges."""
    merged = out.merged()

    def m(x: str) -> str:
        while (into := merged.get(x, x)) != x:  # a dup may merge into another dup: follow to the last
            x = into
        return x

    post_children: dict[str, list[UnionChange]] = defaultdict(list)
    by_partners: dict[frozenset[str], UnionChange] = {}
    for u in view.unions:
        if u.after_children is None or u.after_partners is None:
            continue
        for c in u.after_children:
            if c:
                post_children[m(c)].append(u)
        partners = u.after_partners
        if partners and all(partners) and "delete" not in u.actions:
            by_partners[frozenset(m(q) for q in partners if q)] = u
    touched = set(merged)
    blocked = {mg.dup_id for mg in out.merges if mg.phase in (UNRESOLVED, CONFLICT)}
    detaches: dict[tuple[str, str], Detach] = {}
    undecided: set[tuple[str, str | None]] = set()
    fused_away: dict[tuple[str, str | None], str] = {}  # (a child, the union its own fuses with) → the note

    def members(of: Iterable[str | None]) -> frozenset[str]:
        return frozenset(m(q) for q in of if q)

    def twins(u: UnionChange) -> list[UnionChange]:
        """The kept unions the merges, which run before the apply, give the partners `u` stands with: Geni fuses each
        with `u`. Two of one couple no merge touches it has not fused, and nothing makes it."""
        return [o for us in kept_as.values() for o in us if o.union_id != u.union_id and u.before_partners
                and members(o.before_partners) == members(u.before_partners)
                and any(m(q) != q for q in (*o.before_partners, *u.before_partners))]

    def one(a: str, b: str) -> bool:
        """Whether two may be one person once the merges not decided are: a dup of such a merge may be anybody of the
        same sex, the others are who they are."""
        sexes = {view.gender(a), view.gender(b)} - {None}
        return a == b or (not blocked.isdisjoint((a, b)) and len(sexes) < 2)

    def open_twins(u: UnionChange) -> list[UnionChange]:
        """The kept unions that may be of `u`'s couple once the merges not decided are."""
        def may_be(theirs: frozenset[str]) -> bool:
            ours = members(u.before_partners)
            return bool(ours) and len(ours) == len(theirs) and ours != theirs and any(
                all(map(one, ours, order, strict=True)) for order in permutations(theirs))
        return [o for us in kept_as.values() for o in us if o.union_id != u.union_id
                and (may_be(members(o.before_partners)) or may_be(members(o.after_partners or ())))]

    def left_open(u: UnionChange, member: str, why: str, others: Sequence[UnionChange] = ()) -> bool:
        """Whether a merge no run makes leaves open whose union `u` is — of a partner of it, or of the unions `others`
        that hold `member` too or may be `u`'s twins, or of `member` itself — or of one a hand-written union names in
        its place: then its detach is a note, for the merge once named may fuse the two, or show `u` to be another
        couple's."""
        same = kept_as.get(u.union_id or "", [])
        doubted = sorted(blocked & {m(member), *(q for o in (u, *same, *others) for q in members(
                                        (*o.before_partners, *(o.after_partners or ())))),
                                    *(q for o in same for q in members(o.after_children or ()) if one(q, m(member)))})
        if doubted and (m(member), u.union_id) not in undecided:
            undecided.add((m(member), u.union_id))
            out.notes.append(
                f"{u.label()}: {why}, but the merge of {', '.join(doubted)} is not decided (UNRESOLVED or CONFLICT "
                "above), so nothing is detached. Settle it as its own line above says — a CONFLICT may mean another "
                "couple's union: read it on Geni first — and run merge-plan again BEFORE the apply. Only if the member "
                "is really to leave this union, detach it by hand after the apply (no later plan may list it): "
                f"geni profile detach-union -yes {m(member)} {u.union_id}")
        return bool(doubted)

    def watch(w: UnionWatch) -> None:
        if w not in out.watches:
            out.watches.append(w)

    kept_as: dict[str, list[UnionChange]] = defaultdict(list)   # a union's id → the addresses that keep it
    for u in view.unions:
        if u.union_id and u.after_partners is not None and "delete" not in u.actions:
            kept_as[u.union_id].append(u)

    for u in view.unions:
        if u.fate != "collapsed" or not u.union_id:
            continue
        if u.union_id in kept_as:
            continue  # one union under two addresses already: the other keeps it, its members with it
        partners = frozenset(m(q) for q in u.before_partners)
        joined = by_partners.get(partners)
        if joined is None and (fusing := twins(u)):
            joined = fusing[-1]
        if joined is not None and not joined.children_unknown:
            for c in u.before_children:
                third = [o for o in post_children.get(m(c), []) if o.address != joined.address]
                if third and m(c) not in members(joined.after_children or ()):
                    fused_away.setdefault((m(c), joined.union_id), (
                        f"{u.label()}: {m(c)} goes to {third[0].label()}, but this union becomes one with "
                        f"{joined.label()}, which then holds {m(c)} too. Run merge-plan on the second, refreshed "
                        "tf-plan: it lists the detach"))
        if joined is not None and joined.union_id is None:
            out.notes.append(
                f"{u.label()}: the plan creates {joined.address} with the same partners — the "
                "provider adopts an existing union of theirs («Found existing union»); check "
                "which one after the apply")
            continue
        if joined is not None and joined.union_id:
            watch(UnionWatch(u.union_id, u.address, u.fate, "fuses",
                             joined.address, joined.union_id))
            watch(UnionWatch(joined.union_id, joined.address, joined.fate, "absorbs",
                             u.address, u.union_id))
            continue
        watch(UnionWatch(u.union_id, u.address, u.fate, "stays"))
        why = ("terraform forgets it, Geni keeps it: one partner, and no union of that "
               "partner alone to fuse with" if len(u.before_partners) == 1 else
               "terraform forgets it, Geni keeps it: its partners do not merge into the "
               "partners of one union the plan keeps")
        maybe_twins = open_twins(u)
        for c in u.before_children:
            others = [o for o in post_children.get(m(c), []) if o.address != u.address]
            maybe = "" if others else _may_hold(view, partners, m)
            if others and left_open(u, c, f"{m(c)} also stands in {others[0].label()}",
                                    [*others, *maybe_twins]):
                continue
            if maybe and left_open(u, c, f"{m(c)} may also stand in {maybe}, whose children are known only after the "
                                         "apply", maybe_twins):
                continue
            if others:
                detaches.setdefault((m(c), u.union_id), Detach(
                    m(c), u.union_id, u.address, why, others[0].label()))
            elif maybe:
                out.notes.append(f"{u.label()}: {m(c)} may also stand in {maybe}, whose children are known only after "
                                 "the apply. If it does, detach it from this one then (no later plan lists it): "
                                 f"geni profile detach-union -yes {m(c)} {u.union_id}")
            else:
                out.notes.append(f"{u.label()}: {m(c)} keeps it as its only parent union, "
                                 "which terraform no longer manages")

    for u in view.unions:
        if (u.after_partners is None or not u.union_id or not u.before_members
                or "delete" in u.actions):
            continue
        same = kept_as[u.union_id]              # what one address lists, another need not
        kept = {m(x) for o in same for x in o.after_known()}   # a hand-written union may name a dup by its id
        for x in u.before_members:
            role = "partner" if x in u.before_partners else "child"
            if any(o.partners_unknown if role == "partner" else o.children_unknown for o in same):
                continue                        # not read as dropped: `after` holds none of the set
            if m(x) in kept:
                continue
            if x in blocked:                    # its own line above says it, but of a living man whose id the dup has
                if view.name_of(x) is not None:
                    left_open(u, x, f"the plan drops the {role} {x}")
                continue

            def holds(o: UnionChange, who: Collection[str], child: bool = role == "child") -> bool:
                shown = o.after_children if child else o.after_partners
                return (o.children_unknown if child else o.partners_unknown) or bool(members(shown or ()) & set(who))

            if fused := [o for o in twins(u) if holds(o, {m(x)})]:
                out.notes.append(
                    f"{u.label()}: the plan drops the {role} {m(x)}, but the merges give this union the partners of "
                    f"{_listed(fused)}, which has or may have that {role} too. Geni fuses the two, so nothing is detached: "
                    "one couple is kept under two addresses — read both unions after the merges, and only if they still "
                    f"stand apart: geni profile detach-union -yes {m(x)} {u.union_id}")
                continue
            others = [o for o in post_children.get(m(x), []) if o.union_id != u.union_id] if role == "child" else []
            others += [o for o in open_twins(u) if holds(o, {m(x), *blocked})]    # one not decided may be `x`
            if not left_open(u, x, f"the plan drops the {role} {m(x)}", others):
                detaches.setdefault((m(x), u.union_id), Detach(
                    m(x), u.union_id, u.address,
                    f"the plan drops a {role}, and the provider never takes a member "
                    "out of a union"))
        if u.fate in ("re-keyed", "updated") and touched & set(u.before_members):
            if not any(w.union_id == u.union_id for w in out.watches):
                watch(UnionWatch(u.union_id, u.address, u.fate, "kept"))
    out.detaches = list(detaches.values())
    out.notes += [note for at, note in fused_away.items() if at not in detaches]
    unread = [u for u in view.unions if u.union_id and ((u.partners_unknown and u.before_partners)
                                                        or (u.children_unknown and u.before_children))]
    if unread:
        out.notes.append(f"{len(unread)} union(s) get a member this plan creates, and terraform shows none of that "
                         f"set before the apply: {_listed(unread)}. Whether they also drop a member cannot be read "
                         "here — run merge-plan on the second, refreshed tf-plan")


def _may_hold(view: PlanView, partners: Collection[str], merged: Callable[[str], str]) -> str:
    """The unions that may hold a child of a union of `partners` (as they stand after the merges), for a note: every
    one whose children are unknown, those that share a partner by name; empty where there is none."""
    unknown = [u for u in view.unions if u.children_unknown]
    near = [u for u in unknown if set(partners) & {
        merged(q) for q in (u.before_partners if u.partners_unknown else u.after_partners or ()) if q}]
    far = len(unknown) - len(near)
    if not near or not far:
        return _listed(unknown)
    return f"{_listed(near)}, or in {far} more"


def _listed(unions: Sequence[UnionChange]) -> str:
    return ", ".join(u.label() for u in unions)


# ── Report ──────────────────────────────────────────────────────────────────


def _rule(title: str) -> str:
    return f"\n── {title} " + "─" * max(4, 76 - len(title))


def format_report(plan: MergePlan, *, village: str, source: str,
                  plan_json: str | None = None) -> str:
    lines = [f"merge-plan — {village} · {source}"]
    counts = {ph: len(plan.phase(ph)) for ph in (BEFORE, AFTER, DONE, UNRESOLVED, CONFLICT)}
    lines.append(
        f"{len(plan.merges)} profile(s) leave terraform alive (forget): "
        f"{counts[BEFORE]} merge before the apply, {counts[AFTER]} after, "
        f"{counts[DONE]} already merged, {counts[UNRESOLVED]} unresolved, "
        f"{counts[CONFLICT]} conflicting; {len(plan.detaches)} detach(es) after the apply.")
    if not plan.merges and not plan.detaches:
        lines.append("Nothing to do on Geni.")
        lines += [f"# note: {note}" for note in plan.notes]
        return "\n".join(lines)

    def merge_block(ms: Sequence[Merge]) -> None:
        for mg in ms:
            was = f" ({mg.key})" if mg.key else ""
            lines.append(f"# {mg.canonical or '?'} ← {mg.dup}{was}  [{mg.via}]")
            for u in mg.unions:
                lines.append(f"#   in {u}")
            if mg.note:
                lines.append(f"#   {mg.note}")
            if mg.phase in (BEFORE, AFTER):
                lines.append(mg.command())
            elif mg.keep_id:
                lines.append(f"#   {mg.command()}")

    for title, phase in (("CONFLICT — not run; read the union first", CONFLICT),
                         ("UNRESOLVED — name the canonical with --into DUP=CANONICAL", UNRESOLVED)):
        if plan.phase(phase):
            lines.append(_rule(title))
            merge_block(plan.phase(phase))
    lines.append(_rule("1. Merge on Geni BEFORE the apply (the dup is in a union)"))
    merge_block(plan.phase(BEFORE) or [])
    if not plan.phase(BEFORE):
        lines.append("(none)")
    if plan.watches:
        lines.append(_rule("2. Then read these unions (geni union get) — or --check-unions"))
        for w in plan.watches:
            lines.append(f"{w.union_id}  {_name(w.union)}  ({w.fate})  "
                         + _expectation(w))
    lines.append(_rule("3. Apply"))
    if plan.documents_replaced:
        lines.append(f"# {plan.documents_replaced} geni_document(s) replaced — push their text first "
                     "(verify-plan refuses a replace):")
        lines.append(f'verso document-sync --village "{village}" '
                     f'--plan "{plan_json or "<the plan JSON>"}"')
    module = shlex.quote(f"{village}/terraform/geni")
    lines.append(plan_command(village))
    lines.append(export_command(village))
    lines.append(f"verso verify-plan --village {shlex.quote(village)}")
    lines.append(f"terraform -chdir={module} apply .plan")
    lines.append(_rule("4. Merge on Geni AFTER the apply (no union: godparents, witnesses)"))
    merge_block(plan.phase(AFTER) or [])
    if not plan.phase(AFTER):
        lines.append("(none)")
    lines.append(_rule("5. Detach AFTER the apply"))
    last = None
    for d in plan.detaches:
        if (d.union_id, d.reason) != last:
            lines.append(f"# {d.union_id} {_name(d.union)} — {d.reason}")
            last = (d.union_id, d.reason)
        if d.also_in:
            lines.append(f"#   {d.profile_id} is also a child of {d.also_in}")
        lines.append(d.command())
    if not plan.detaches:
        lines.append("(none)")
    for note in plan.notes:
        lines.append(f"# note: {note}")
    keeps = sorted({mg.keep_id for mg in plan.merges if mg.keep_id and mg.phase in (BEFORE, AFTER)})
    lines.append(_rule("6. Second tf-plan + tf-apply, then the merge conflicts"))
    lines.append("# Geni glues each absorbed `about` onto the survivor; the second apply rewrites it.")
    lines.append("# It does not always clear the conflicts: show, then resolve.")
    for k in keeps:
        lines.append(f"geni conflicts show {k}")
    if plan.merges or plan.detaches:
        lines.append("# ids as planned — a survivor flip changes them; --run-before/--run-after "
                     "re-read each through merged_into")
    return "\n".join(lines)


def _expectation(w: UnionWatch) -> str:
    if w.expect == "fuses":
        return f"→ Geni should fuse it into {w.partner_union_id} (expect: husk)"
    if w.expect == "absorbs":
        return f"← absorbs {w.partner_union_id}; terraform keeps it (expect: live)"
    if w.expect == "stays":
        return "→ stays on Geni beside the canonical union (expect: live; detach after the apply)"
    return "terraform keeps it (expect: live)"


# ── Geni ────────────────────────────────────────────────────────────────────


class GeniClient(Protocol):
    def profile(self, profile_id: str) -> dict[str, Any]: ...
    def union(self, union_id: str) -> dict[str, Any]: ...
    def merge(self, keep: str, dup: str) -> str: ...
    def detach(self, profile_id: str, union_id: str) -> str: ...
    def web_unions(self, profile_id: str) -> list[dict[str, Any]]: ...


class GeniCli:
    """The go-geni CLI (`geni`), auth shared with the provider (~/.genealogy)."""

    def __init__(self, binary: str) -> None:
        self.binary = binary

    def _run(self, *args: str) -> str:
        proc = subprocess.run([self.binary, *args], capture_output=True, text=True, check=False)
        if proc.returncode != 0:
            raise RuntimeError((proc.stderr or proc.stdout).strip() or f"exit {proc.returncode}")
        return proc.stdout

    def profile(self, profile_id: str) -> dict[str, Any]:
        return json.loads(self._run("profile", "get", profile_id))

    def union(self, union_id: str) -> dict[str, Any]:
        return json.loads(self._run("union", "get", union_id))

    def merge(self, keep: str, dup: str) -> str:
        return self._run("profile", "merge", "-yes", keep, dup).strip()

    def detach(self, profile_id: str, union_id: str) -> str:
        return self._run("profile", "detach-union", "-yes", profile_id, union_id).strip()

    def web_unions(self, profile_id: str) -> list[dict[str, Any]]:
        """The profile's unions as Geni's tree view lists them, each with its web id (`geni profile unions`)."""
        return json.loads(self._run("profile", "unions", profile_id)).get("unions") or []


_MERGED = re.compile(r"(profile-\d+) merged into (profile-\d+)")


def survivor_of(result: str) -> str | None:
    """`{"result":"profile-B merged into profile-A with conflicts"}` → profile-A."""
    hit = _MERGED.search(result)
    return hit.group(2) if hit else None


def live_id(geni: GeniClient, profile_id: str, hops: int = 5) -> str:
    """Follow `merged_into` to the profile that stands now."""
    current = profile_id
    for _ in range(hops):
        nxt = geni.profile(current).get("merged_into")
        if not nxt or nxt == current:
            break
        current = nxt
    return current


LOG_FIELDS = ("when", "phase", "action", "canonical", "keep", "dup", "survivor", "status", "result")


class Log:
    """Append-only TSV of everything run on Geni — the survivor-flip report."""

    def __init__(self, path: Path | None) -> None:
        self.path = path

    def write(self, **row: str) -> None:
        if self.path is None:
            return
        new = not self.path.exists()
        with self.path.open("a", encoding="utf-8", newline="") as fh:
            w: csv.DictWriter[str] = csv.DictWriter(fh, list(LOG_FIELDS), delimiter="\t",
                                                    lineterminator="\n", extrasaction="ignore")
            if new:
                w.writeheader()
            w.writerow({"when": datetime.now().isoformat(timespec="seconds"), **row})


@dataclass(frozen=True)
class Outcome:
    merge: Merge
    keep: str
    status: str          # merged | flip | skipped | failed
    survivor: str = ""
    detail: str = ""


def run_merges(merges: Iterable[Merge], geni: GeniClient, log: Log, *,
               pause: float = 1.0, sleep: Callable[[float], None] = time.sleep,
               say: Callable[[str], None] = print) -> list[Outcome]:
    outcomes: list[Outcome] = []
    for mg in merges:
        if mg.phase not in (BEFORE, AFTER) or not mg.keep_id:
            continue
        try:
            keep = live_id(geni, mg.keep_id)
            dup_now = live_id(geni, mg.dup_id)
        except RuntimeError as e:
            outcomes.append(Outcome(mg, mg.keep_id, "failed", detail=str(e)))
            say(f"FAILED  {mg.canonical} ← {mg.dup}: {e}")
            continue
        if dup_now == keep:
            outcomes.append(Outcome(mg, keep, "skipped", keep, "already merged"))
            say(f"skip    {mg.canonical} ← {mg.dup}: already merged into {keep}")
            log.write(phase=mg.phase, action="merge", canonical=mg.canonical or "", keep=keep,
                      dup=mg.dup_id, survivor=keep, status="skipped", result="already merged")
            continue
        if dup_now != mg.dup_id:
            detail = f"{mg.dup_id} was merged into {dup_now}, not into {keep} — left alone"
            outcomes.append(Outcome(mg, keep, "skipped", dup_now, detail))
            say(f"skip    {mg.canonical} ← {mg.dup}: {detail}")
            continue
        try:
            result = geni.merge(keep, mg.dup_id)
        except RuntimeError as e:
            outcomes.append(Outcome(mg, keep, "failed", detail=str(e)))
            say(f"FAILED  {mg.canonical} ← {mg.dup}: {e}")
            log.write(phase=mg.phase, action="merge", canonical=mg.canonical or "", keep=keep,
                      dup=mg.dup_id, status="failed", result=str(e))
            sleep(pause)
            continue
        survivor = survivor_of(result) or ""
        status = "merged" if survivor == keep else "flip"
        outcomes.append(Outcome(mg, keep, status, survivor, result))
        say(f"{status:7} {mg.canonical} ← {mg.dup}: {result}")
        log.write(phase=mg.phase, action="merge", canonical=mg.canonical or "", keep=keep,
                  dup=mg.dup_id, survivor=survivor, status=status, result=result)
        sleep(pause)
    return outcomes


def format_flips(outcomes: Sequence[Outcome]) -> str:
    flips = [o for o in outcomes if o.status == "flip"]
    failed = [o for o in outcomes if o.status == "failed"]
    lines = [f"{sum(o.status in ('merged', 'flip') for o in outcomes)} merged, "
             f"{len(flips)} survivor flip(s), "
             f"{sum(o.status == 'skipped' for o in outcomes)} skipped, {len(failed)} failed."]
    for o in flips:
        lines.append(
            f"FLIP  {o.merge.canonical}: Geni kept {o.survivor} (the dup {o.merge.dup}), "
            f"not {o.keep}. No config change — the refresh follows the redirect; "
            "later merges and detaches into it follow merged_into.")
    for o in failed:
        lines.append(f"FAIL  {o.merge.canonical} ← {o.merge.dup}: {o.detail}")
    return "\n".join(lines)


def check_unions(watches: Sequence[UnionWatch], geni: GeniClient) -> list[str]:
    """Read each watched union; say which became a husk and whether that was the plan."""
    state: dict[str, bool | None] = {}
    lines: list[str] = []
    for w in watches:
        if w.union_id in state:
            continue
        try:
            u = geni.union(w.union_id)
            state[w.union_id] = bool(u.get("partners") or u.get("children"))
        except RuntimeError as e:
            state[w.union_id] = None
            lines.append(f"?     {w.union_id}  {e}")
    for w in watches:
        live = state.get(w.union_id)
        if live is None:
            continue
        name = _name(w.union)
        word = "live" if live else "HUSK"
        if w.expect == "fuses":
            other = state.get(w.partner_union_id)
            if not live and other:
                verdict = f"✓ fused into {w.partner_union_id}, as the blocks expect"
            elif live and other is False:
                verdict = (f"⚠ Geni kept THIS union and emptied {w.partner_union_id}, which "
                           f"{w.partner_union} holds: rewrite the blocks — moved {{ from = "
                           f"{w.union} to = {w.partner_union} }} and removed{{destroy=false}} "
                           "for the address that held the husk")
            elif live:
                verdict = "⚠ not fused (yet): its children stand in two unions — detach after the apply"
            else:
                verdict = "⚠ both unions are empty"
        elif w.expect in ("absorbs", "kept"):
            verdict = "✓" if live else (
                f"⚠ terraform keeps {w.union} and Geni emptied it — the union block points "
                "at a husk (a fusion went the other way?)")
        else:  # stays
            verdict = ("✓ stays — detach its children after the apply" if live
                       else "emptied — nothing left to detach")
        lines.append(f"{word:5} {w.union_id}  {name}  {verdict}")
    return lines


def _guid(member: str) -> str:
    """A tree view's member, or a profile's guid, as go-geni compares them: the number alone."""
    return member.removeprefix("profile-g").removeprefix("profile-")


def _short_union(url: str) -> str:
    """`https://www.geni.com/api/union-123` (what `profile get` lists) → `union-123`."""
    return url.rstrip("/").rsplit("/", 1)[-1]


def detach_id(geni: GeniClient, who: str, union_id: str, union: Mapping[str, Any]) -> str:
    """The union id `geni profile detach-union` is to get: `union_id` itself where `who` stands in one union;
    where in several, the web id of the one whose members are `union`'s.

    go-geni resolves a short id by the union's children and one shared partner — and a one-partner union a
    plan forgets is matched twice by that rule when the couple's union holds the same children (refused as
    ambiguous). Here the partners must be the same too, a tree view's placeholder partner (`-…`, a slot the
    API omits) aside, and nothing looser is tried: detaching from the wrong union takes a child from the family
    the plan keeps. A RuntimeError, naming the unions, where the tree view lacks one of the profile's unions
    or where not exactly one of them holds `union`'s members."""
    unions = {_short_union(u) for u in geni.profile(who).get("unions") or []}
    if len(unions) <= 1:
        return union_id
    by_hand = (f"read `geni profile unions {who}` and detach by the web id: "
               f"geni profile detach-union -yes {who} <web-id>")
    partners, children = (frozenset(_member_guid(geni, m) for m in union.get(k) or [])
                          for k in ("partners", "children"))
    listed = geni.web_unions(who)
    web_ids = sorted({str(w.get("web_id")) for w in listed})
    if len(web_ids) < len(unions):
        raise RuntimeError(f"the tree view lists {len(web_ids)} union(s) of {who} ({', '.join(web_ids) or 'none'}), "
                           f"the API {len(unions)}: the union to leave may be the one it lacks — {by_hand}")
    same = sorted({str(w.get("web_id")) for w in listed
                   if frozenset(map(_guid, w.get("children") or [])) == children
                   and frozenset(g for g in map(_guid, w.get("partners") or []) if not g.startswith("-")) == partners})
    if len(same) == 1:
        return same[0]
    if same:
        raise RuntimeError(f"{union_id}'s members are those of {len(same)} unions of {who} "
                           f"({', '.join(same)}) — refusing to guess; {by_hand}")
    raise RuntimeError(f"none of the {len(web_ids)} union(s) the tree view lists for {who} "
                       f"({', '.join(web_ids)}) holds {union_id}'s members — {by_hand}")


def _member_guid(geni: GeniClient, member: str) -> str:
    guid = geni.profile(member).get("guid")
    if not guid:
        raise RuntimeError(f"{member}, a member of the union, has no guid on Geni: the tree view cannot be read "
                           "against it")
    return _guid(str(guid))


def run_detaches(detaches: Iterable[Detach], geni: GeniClient, log: Log, *,
                 pause: float = 1.0, sleep: Callable[[float], None] = time.sleep,
                 say: Callable[[str], None] = print) -> int:
    """Detach each member (re-read through merged_into) — by the union's web id where the member stands in
    several unions (`detach_id`) —, then read every union detached from: one left with nothing is the husk
    the plan expects (an example run: a union emptied once its three children went)."""
    failures = 0
    emptied: list[str] = []
    for d in detaches:
        try:
            who = live_id(geni, d.profile_id)
            members = geni.union(d.union_id)
            if who not in (members.get("partners") or []) + (members.get("children") or []):
                say(f"skip    {who} is not in {d.union_id}")
                log.write(phase=AFTER, action="detach", keep=d.union_id, dup=who,
                          status="skipped", result="not a member")
                continue
            target = detach_id(geni, who, d.union_id, members)
            result = geni.detach(who, target)
        except RuntimeError as e:
            failures += 1
            say(f"FAILED  detach {d.profile_id} from {d.union_id}: {e}")
            log.write(phase=AFTER, action="detach", keep=d.union_id, dup=d.profile_id,
                      status="failed", result=str(e))
            sleep(pause)
            continue
        via = f" (web id {target})" if target != d.union_id else ""
        say(f"detach  {who} from {d.union_id}{via}: {result}")
        log.write(phase=AFTER, action="detach", keep=d.union_id, dup=who,
                  status="detached", result=result)
        if d.union_id not in emptied:
            emptied.append(d.union_id)
        sleep(pause)
    for uid in emptied:
        try:
            u = geni.union(uid)
        except RuntimeError as e:
            say(f"?       {uid}: {e}")
            continue
        left = (u.get("partners") or []) + (u.get("children") or [])
        say(f"{uid}: " + ("now an empty husk — terraform no longer manages it" if not left
                          else "still holds " + ", ".join(left)))
    return failures


# ── CLI ─────────────────────────────────────────────────────────────────────


def load_plan(path: Path) -> dict[str, Any]:
    """A plan JSON, or a binary plan (`.plan`, `.plan-fast`) shown through terraform."""
    if path.suffix == ".json":
        return json.loads(path.read_text(encoding="utf-8"))
    proc = subprocess.run([tool("terraform"), f"-chdir={path.parent}", "show", "-json", path.name],
                          capture_output=True, text=True, check=False)
    if proc.returncode != 0:
        raise SystemExit(f"terraform show -json {path} failed:\n{proc.stderr.strip()}")
    return json.loads(proc.stdout)


def _mentioned(village: Path, folded: Collection[str]) -> dict[str, str]:
    """What a keyed plan calls the profiles the folds `folded` (persons' ids) gather → the person: a mention's id, and
    the absorbed name its state block moves it to (`absorbed_<hash>`) before the plan forgets it."""
    from verso.core.folds.load import read_folds
    from verso.ru.targets.geni.legacy_config import mention_key
    out: dict[str, str] = {}
    for person in read_folds(village)[0].persons:
        if person.id in folded:
            for key in map(mention_key, person.mentions):
                out[key] = out[_name(address.absorbed("geni_profile", key))] = person.id
    return out


def load_move_list(village: Path, config: Path | None = None) -> dict[str, str]:
    """record res_name → canonical, as the generator folds them (`make_consolidation`): of `config` when given, else
    of the village's consolidation as the translator reads it — its folds (`persons/*.py` and `geni.py`) or its
    `generate_config_names.py`; a village with neither folds nothing. The plan of a village
    addressed by its records' ids names profiles by them: its persons' mentions are read too (`_mentioned`), beside
    the res_names while `legacy` stands and alone after. Such a village is translated first, and one the generator
    refuses is refused: a merge on Geni is not undone."""
    from verso.core.corpus_data import addresses_mode
    from verso.core.folds.model import FoldError, FoldErrors
    from verso.core.pipeline.config import folds_stand_in, has_folds, load_config, village_config
    from verso.core.pipeline.folds import village_identity
    from verso.core.records.ids import RecordIds
    from verso.ru.pipeline.translate import make_consolidation, translate_village
    from verso.ru.targets.geni.legacy_config import geni_layer_findings
    from verso.ru.targets.geni.translator.keys import GenerationError

    if config is not None and folds_stand_in(config) is None:
        if not config.is_file():
            raise SystemExit(f"cannot load {config}")
        if addresses_mode(village) == "r1":           # its res_names name no profile of a keyed plan
            raise SystemExit(str(t("cli.merge_plan.config_keyed", config=config, village=village)))
        loaded = load_config(config)
    else:
        village = village if config is None else config.parent
        if not village.is_dir():
            raise SystemExit(f"no village at {village}")
        try:
            loaded = village_config(village)
            keyed = has_folds(village) and addresses_mode(village) == "r1"
            if keyed and loaded is not None:          # a mention claimed twice, or against `legacy`, merges nobody
                record_ids = RecordIds.for_village(village)
                gen, _ = translate_village(village, ids=record_ids)
                if findings := geni_layer_findings(village, gen, record_ids):
                    raise FoldErrors(findings)
                village_identity(village)             # each mention its record's: a stale slug is another person's id
        except (FoldError, FoldErrors, GenerationError) as error:  # theirs to say: `verso folds-check`, `generate-tf`
            raise SystemExit(f"cannot load {village}: {error}") from None
        if loaded is None:
            return {}
        if keyed:
            return {**make_consolidation(loaded).profile_move_list, **_mentioned(village, loaded.profiles_to_consolidate)}
    return dict(make_consolidation(loaded).profile_move_list)


def _name(text: str) -> str:
    """A resource's name from its address in either form (`geni_union.x`, `geni_profile.p["k"]`); what is no
    address as the first dot leaves it, as before the keys."""
    return address.loose_name(text)


def _profile_name(text: str) -> str:
    """A profile named on the command line: its address in either form (`geni_profile.x`, `geni_profile.p["k"]`),
    its name, or a Geni id (`profile-N`), the last two as they are."""
    return _name(text) if text.startswith("geni_profile.") else text


def _parse_into(pairs: Sequence[str]) -> dict[str, str]:
    out: dict[str, str] = {}
    for pair in pairs:
        dup, sep, target = pair.partition("=")
        if not sep or not dup or not target:
            raise SystemExit(f"--into takes DUP=CANONICAL or DUP=profile-N, not {pair!r}")
        out[_profile_name(dup)] = _profile_name(target)
    return out


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").split("\n")[0])
    ap.add_argument("--village", required=True, help="village dir")
    ap.add_argument("--plan", help="plan JSON, or a binary .plan/.plan-fast "
                                   "(default: <village>/_plan.json)")
    ap.add_argument("--config", help="a consolidation config to read instead of the village's folds or config")
    ap.add_argument("--into", action="append", default=[], metavar="DUP=CANONICAL",
                    help="name the canonical (or profile-N) of a forgotten profile by hand")
    ap.add_argument("--json", action="store_true", help="machine-readable plan")
    run = ap.add_mutually_exclusive_group()
    run.add_argument("--run-before", action="store_true",
                     help="EXECUTE the before-apply merges, then read the unions")
    run.add_argument("--run-after", action="store_true",
                     help="EXECUTE the after-apply merges and the detaches")
    run.add_argument("--check-unions", action="store_true",
                     help="read the watched unions with `geni union get` (read-only)")
    ap.add_argument("--log", help="TSV log of what ran (default: <village>/_merge_plan_log.tsv)")
    ap.add_argument("--pause", type=float, default=1.0, help="seconds between Geni calls")
    ap.add_argument("--geni", default=None, help="path to the go-geni CLI")
    args = ap.parse_args(argv)

    village = Path(args.village)
    plan_path = Path(args.plan) if args.plan else village / "_plan.json"
    config = Path(args.config) if args.config else village / "generate_config_names.py"
    if not plan_path.exists():
        raise SystemExit(f"no plan at {plan_path} — {plan_command(village, fast=True)} (then --plan "
                         f"{shlex.quote(str(village / 'terraform' / 'geni' / '.plan-fast'))}), or "
                         f"{plan_command(village)} and {export_command(village)}")
    stamp = datetime.fromtimestamp(plan_path.stat().st_mtime).strftime("%Y-%m-%d %H:%M")
    if args.plan is None:
        newer = [p for p in (village / "terraform" / "geni" / n for n in (".plan", ".plan-fast"))
                 if p.exists() and p.stat().st_mtime > plan_path.stat().st_mtime]
        for p in newer:
            print(f"warning: {p} is newer than {plan_path} — pass --plan {p}", file=sys.stderr)

    move_list = load_move_list(village, Path(args.config) if args.config else None)

    def history(key: str) -> tuple[list[str], str] | None:
        return declared_in_history(config, key, layer=village / GENI_FILE)

    loaded, into = load_plan(plan_path), _parse_into(args.into)
    if lost := unmatched_into(loaded, into):
        raise SystemExit(str(t("cli.merge_plan.into_unmatched", names=", ".join(lost))))
    plan = build(loaded, move_list, into=into, history=history)

    if args.json:
        print(json.dumps({"documents_replaced": plan.documents_replaced,
                          "merges": [asdict(m) for m in plan.merges],
                          "detaches": [asdict(d) for d in plan.detaches],
                          "watches": [asdict(w) for w in plan.watches],
                          "notes": plan.notes}, ensure_ascii=False, indent=2))
    else:
        print(format_report(plan, village=str(village), source=f"{plan_path} ({stamp})",
                            plan_json=str(plan_path) if plan_path.suffix == ".json" else None))

    blocked = bool(plan.phase(UNRESOLVED) or plan.phase(CONFLICT))
    if not (args.run_before or args.run_after or args.check_unions):
        return 1 if blocked else 0

    geni: GeniClient = GeniCli(args.geni or tool("geni"))
    log = Log(Path(args.log) if args.log else village / "_merge_plan_log.tsv")
    print()
    if args.check_unions:
        print("\n".join(check_unions(plan.watches, geni)) or "no unions to read")
        return 0
    if args.run_before:
        outcomes = run_merges(plan.phase(BEFORE), geni, log, pause=args.pause)
        print(format_flips(outcomes))
        if plan.watches:
            print("\nUnions after the merges (geni union get):")
            print("\n".join(check_unions(plan.watches, geni)))
        return 1 if any(o.status == "failed" for o in outcomes) else 0
    outcomes = run_merges(plan.phase(AFTER), geni, log, pause=args.pause)
    print(format_flips(outcomes))
    failures = run_detaches(plan.detaches, geni, log, pause=args.pause)
    return 1 if failures or any(o.status == "failed" for o in outcomes) else 0


if __name__ == "__main__":
    sys.exit(main())
