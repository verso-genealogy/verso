"""SMB001 — consolidation entries whose `moved` / `removed` blocks no longer address anything in terraform state.

    verso stale-moved --village DIR [--state-file LIST] [--json] [--strict] [--prune]

The command: a village of labels is `verso.ru.consolidation.stale_moved`'s (its docstring says how a fold's blocks
are judged against the state). A village keyed by its records' ids (`[geni] addresses = "r1"`) is held to the state by
its keys here. Its tree is built as `verso generate-tf` builds it (`r1_migrate.keyed_tree`, a batch leading out of an
address it declares again let be: that is what a prune clears).

What the state still needs is what it reaches (`reached`): the addresses it holds (`stale_moved.state_addresses`, read
whole: `geni_profile.p["a"]` and `geni_profile.p["b"]` are two), closed along every `moved` — of every hand batch
(`batches.hand_files`: each `_moved_*.tf` but the tree's own, a `_moved_manual_profiles.tf` written by hand among
them: the set `verso generate-tf` chains) and of the tree's own state blocks, together. A block whose source (a `removed`: its label) is reached is load-bearing, though
the state does not hold it: a link of a chain of corrections not applied (`r1-move 3 4` then `4 5`, a person renamed
twice), a fold whose keeper a pending move carries. Only what nothing in the state reaches is inert:

- the folds' blocks are the keyed tree's (`generate_tf.keyed_consolidation_blocks`: a keeper's `moved` from
  `geni_profile.p["<mention>"]`, an absorbed source's `moved` out and its `removed` of
  `geni_profile.absorbed_<12 hex>`). A fold none of whose addresses is reached is inert, and `--prune` takes `moved=`
  and `keeper=` off its `geni(…)` (a fold no longer pending needs no keeper);
- the hand batches — the migration's `_moved_r1.tf`, `verso r1-move`'s and `verso r1-forget`'s `_moved_r1_fix.tf`,
  `verso folds-repin --person`'s `_moved_person_ids.tf` — block by block, an absorbed pair (a `moved` to a label the
  file's `removed` lets go of) going with its source. `--prune` drops the inert blocks, the file written again as its
  tool writes it, and deletes a file it empties; a hand batch no tool of ours writes it reads for reach and never
  rewrites, and `_moved_r1_reverse.tf.off` and `r1-map.tsv` (the way back, the map) it never touches;
- the unions of more than one source whose key the state holds and no line of `union_keys.tsv` pins yet
  (`GeniKeys.union_sources`): `--prune` pins them (`r1_migrate.pins`, as the migration pins), so a source joining one
  later with a smaller key moves no key. A pin already there wins; a line naming another key for a union is refused,
  exit 1, nothing written.

A plain run lists the three and writes nothing; `--json` prints them (`inert`, `live`, `batches`, `pins`); `--strict`
exits 1 on an inert fold or block. A keyed tree that cannot be built is said, exit 2.
"""
from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Iterable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from verso.core.corpus_data import addresses_mode
from verso.core.pipeline.config import CONFIG_FILE
from verso.core.targets.geni import address
from verso.ru.consolidation import stale_moved as smb
from verso.ru.consolidation.fold_writer import folds_village, prune_moved, report
from verso.ru.consolidation.stale_moved import EntryStatus, find_inert, prune_source, state_addresses
from verso.ru.messages import t

__all__ = ["BATCHES", "Batch", "batches", "main", "reached"]

#: The hand batches a tool of ours writes, which `--prune` writes again: the migration's, the recipes', a person's id
#: renamed. Any other (`batches.hand_files`: `_moved_manual_profiles.tf`, by hand) is read for what the state reaches,
#: never rewritten.
BATCHES = ("_moved_r1.tf", "_moved_r1_fix.tf", "_moved_person_ids.tf")


@dataclass
class Batch:
    """A hand batch held to the state: its `moved` (from, to) and `removed` (from) that stay, and those inert."""
    name: str
    moves: list[tuple[str, str]] = field(default_factory=list[tuple[str, str]])
    removed: list[str] = field(default_factory=list[str])
    inert_moves: list[tuple[str, str]] = field(default_factory=list[tuple[str, str]])
    inert_removed: list[str] = field(default_factory=list[str])

    @property
    def inert(self) -> int:
        return len(self.inert_moves) + len(self.inert_removed)

    def lines(self) -> list[str]:
        return ([f"  moved {frm} → {to}" for frm, to in self.inert_moves]
                + [f"  removed {frm}" for frm in self.inert_removed])

    def render(self) -> str:
        """The file with its inert blocks dropped, as the tool that writes it writes it."""
        from verso.ru.cli import r1_migrate, r1_move
        from verso.ru.targets.geni import person_ids
        if self.name == r1_migrate.MOVED_FILE:
            return r1_migrate.render_batch(self.moves)
        if self.name == r1_move.FIX_FILE:
            return r1_move.render_fix(self.moves, self.removed)
        return person_ids.render(self.moves)


def _read(geni_dir: Path) -> list[tuple[str, list[tuple[str, str]], list[str]]]:
    """Every hand batch of `geni_dir` (`batches.hand_files`, as `verso generate-tf` chains them): each file's name, its
    `moved` (from, to) and `removed`."""
    from verso.ru.cli.r1_migrate import MOVED_FILE, _blocks
    from verso.ru.targets.geni.batches import hand_files
    from verso.ru.targets.geni.person_ids import PERSON_IDS_FILE
    out: list[tuple[str, list[tuple[str, str]], list[str]]] = []
    for path in hand_files(geni_dir):
        moved, removed, refused = _blocks(path.read_text(encoding="utf-8"), str(path))
        if refused:
            raise SystemExit(refused[0].text)
        if removed and path.name in (MOVED_FILE, PERSON_IDS_FILE):    # `Batch.render` writes their moved alone
            raise SystemExit(str(t("stale_moved.foreign_removed", path=path)))
        out.append((path.name, moved, removed))
    return out


def reached(state: Iterable[str], moves: Iterable[tuple[str, str]]) -> set[str]:
    """Every address the state's resources are at or are taken to along `moves` (from, to: all of the config's, the
    hand batches' and the tree's own state blocks, as written) — what a plan still reads a block of."""
    onward: dict[str, list[str]] = {}
    for frm, to in moves:
        onward.setdefault(frm, []).append(to)
    out = set(state)
    todo = list(out)
    while todo:
        for to in onward.get(todo.pop(), ()):
            if to not in out:
                out.add(to)
                todo.append(to)
    return out


def batches(read: list[tuple[str, list[tuple[str, str]], list[str]]], reach: set[str]) -> list[Batch]:
    """The hand batches `read` (`_read`), each split into the blocks that stay and the inert, by what the state
    reaches (`reached`): a `moved` is needed while its source is reached, a `removed` while its label is — an absorbed
    pair goes with its source; a link of a chain not applied stays while the state reaches its start. Only the files a
    tool of ours writes (`BATCHES`) are judged: another is read for reach alone."""
    out: list[Batch] = []
    for name, moved, removed in read:
        if name not in BATCHES:
            continue
        batch = Batch(name)
        for frm, to in moved:
            (batch.moves if frm in reach else batch.inert_moves).append((frm, to))
        for frm in removed:
            (batch.removed if frm in reach else batch.inert_removed).append(frm)
        out.append(batch)
    return out


def _pins(built: Any, geni_dir: Path, state: set[str]) -> tuple[str | None, list[str], list[str]]:
    """`union_keys.tsv` with the unions of several sources the state holds pinned (`r1_migrate.pins`), None where
    nothing is added; the lines added; the refusals."""
    from verso.ru.cli.r1_migrate import pins
    from verso.ru.targets.geni.translator.keys import UNION_KEYS_FILE
    path = geni_dir / UNION_KEYS_FILE
    unions = [(key, built.keys.union_sources(key)) for _, rtype, _, key in built.keys.declared()
              if rtype == "geni_union" and address.render("geni_union", key) in state]
    before = path.read_text(encoding="utf-8") if path.is_file() else ""
    text, refused = pins([(k, s) for k, s in unions if len(s) > 1], built.pins, before,
                         str(t("stale_moved.pins_header")))
    added = [] if text is None else [line for line in text[len(before):].splitlines()
                                     if line and not line.startswith("#")]
    return text, added, [r.text for r in refused]


def keyed(args: argparse.Namespace) -> int:
    """`main` on a village keyed by its records' ids (the module's docstring)."""
    from verso.core.pipeline.config import village_config
    from verso.ru.cli.generate_tf import keyed_consolidation_blocks
    from verso.ru.cli.r1_migrate import keyed_tree
    from verso.ru.targets.geni.translator.keys import UNION_KEYS_FILE
    village = Path(args.village)
    geni_dir = village / "terraform" / "geni"
    lines = (Path(args.state_file).read_text(encoding="utf-8").splitlines() if args.state_file
             else smb.state_list(args.village))
    state = state_addresses(lines)
    built, refused = keyed_tree(village, declared=False)   # a block it prunes may lead out of a key declared again
    if built is None:
        print(t("stale_moved.no_tree", village=args.village), file=sys.stderr)
        for r in refused:
            print(f"  {r.text}", file=sys.stderr)
        return 2
    read = _read(geni_dir)
    reach = reached(state, [*built.moved, *(m for _, moved, _ in read for m in moved)])
    inert, live = find_inert(keyed_consolidation_blocks(village_config(village), built.keys), reach)
    held = batches(read, reach)
    pinned_text, pinned, pin_refused = _pins(built, geni_dir, state)
    stale = [b for b in held if b.inert]
    pins_path = Path("terraform") / "geni" / UNION_KEYS_FILE
    if pin_refused:
        print(t("stale_moved.refused", village=args.village), file=sys.stderr)
        for why in pin_refused:
            print(f"  {why}", file=sys.stderr)
        return 1

    if args.json:
        print(json.dumps({
            "village": args.village, "entries": len(inert) + len(live),
            "inert": [e._asdict() for e in inert], "live": [e._asdict() for e in live],
            "batches": {b.name: {"moved": b.inert_moves, "removed": b.inert_removed} for b in stale},
            "pins": pinned,
        }, ensure_ascii=False))
        return 1 if (args.strict and (inert or stale)) else 0

    if live:
        print(t("stale_moved.live", village=args.village, count=len(live)))
        for e in live:
            print(t("stale_moved.live_line", canonical=e.canonical, addresses=", ".join(e.live_addresses)))
    if args.prune:
        return _prune(args.village, village, inert, stale, pinned_text, pinned, pins_path)
    if inert:
        print(t("stale_moved.inert", village=args.village, count=len(inert), total=len(inert) + len(live),
                blocks=sum(e.blocks for e in inert)))
        for e in inert:
            print(f"  {e.line()}")
    for b in stale:
        print(t("stale_moved.batch", path=Path("terraform") / "geni" / b.name, count=b.inert))
        for line in b.lines():
            print(line)
    if pinned:
        print(t("stale_moved.pins", path=pins_path, count=len(pinned)))
        for line in pinned:
            print(f"  {line}")
    if not inert and not stale and not pinned:
        print(t("stale_moved.nothing", village=args.village))
        return 0
    print(t("stale_moved.ask"))
    return 1 if (args.strict and (inert or stale)) else 0


def _prune(shown: str, village: Path, inert: list[EntryStatus], stale: list[Batch], pinned_text: str | None,
           pinned: list[str], pins_path: Path) -> int:
    """`--prune` of a keyed village: the inert folds, then the batches' inert blocks, then the pins."""
    if not inert and not stale and pinned_text is None:
        print(t("stale_moved.nothing", village=shown))
        return 0
    if inert:
        cfg = village / CONFIG_FILE
        fold_dir = folds_village(cfg)
        if fold_dir is not None:
            written = prune_moved(fold_dir, {e.canonical for e in inert})
            print(t("stale_moved.pruned", village=shown, count=len(written.status),
                    blocks=sum(e.blocks for e in inert)))
            print(report(written, what="fold"))
            if written.errors:
                return 1
        else:
            before = cfg.read_text(encoding="utf-8")
            after, notes = prune_source(before, {e.canonical for e in inert})
            cfg.write_text(after, encoding="utf-8")
            print(t("stale_moved.pruned", village=shown, count=len(inert), blocks=sum(e.blocks for e in inert)))
            for n in notes:
                print(f"  {n}")
    geni_dir = village / "terraform" / "geni"
    for b in stale:
        path = geni_dir / b.name
        if b.moves or b.removed:
            path.write_text(b.render(), encoding="utf-8")
            print(t("stale_moved.batch_pruned", path=Path("terraform") / "geni" / b.name, count=b.inert))
        else:
            path.unlink()
            print(t("stale_moved.batch_deleted", path=Path("terraform") / "geni" / b.name, count=b.inert))
    if pinned_text is not None:
        (village / pins_path).write_text(pinned_text, encoding="utf-8")
        print(t("stale_moved.pinned", path=pins_path, count=len(pinned)))
    print(t("stale_moved.next"))
    return 0



def main(argv: list[str] | None = None) -> int:
    args = smb.parser().parse_args(argv)
    if addresses_mode(Path(args.village)) != "r1":
        return smb.main(argv)
    return keyed(args)


if __name__ == "__main__":
    sys.exit(main())
