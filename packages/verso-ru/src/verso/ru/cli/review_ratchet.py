#!/usr/bin/env python3
"""The review ratchet: `<village>/unreviewed_on_geni.tsv` (`verso.core.ratchet`).

The list names the unreviewed records already on Geni. Every other
`reviewed=False` record is held, and the list only shrinks.

    python3 -m verso.ru.cli.review_ratchet --village "Глуповы Горы"              # check
    python3 -m verso.ru.cli.review_ratchet --village "Глуповы Горы" --base REF   # + no new line (CI)
    python3 -m verso.ru.cli.review_ratchet --village "Глуповы Горы" --prune      # strike reviewed lines
    python3 -m verso.ru.cli.review_ratchet --village "Глуповы Горы" --drop FILE:FINGERPRINT
    python3 -m verso.ru.cli.review_ratchet --village "Глуповы Горы" --rebind FILE  # edited, kept unreviewed
    python3 -m verso.ru.cli.review_ratchet --village "Глуповы Горы" --seed [--state-file F]
    python3 -m verso.ru.cli.review_ratchet --village "Глуповы Горы" --extend [--state-file F] [--records TSV]

The check fails on every line that does not stand for an unreviewed record of
its file, as it reads now:

* `changed` — the record is gone and an unreviewed record not on the list
  stands in its file: edited without being reviewed. Held, its profiles would
  leave the tree and the next plan destroy them. Review it (Verso «Вычитано»)
  or revert the edit; a review made by hand is acknowledged with `--drop`.
  An edit made WITHOUT a review (a misreading corrected on the
  scan) keeps the record on Geni with `--rebind FILE`: each such line is
  repointed at the record with its own call, number, sex and лист, or refused.
* `missing` — the file is gone or no longer loads. A `git mv` keeps the
  fingerprints: correct the path in the list.
* `stale` — the record is reviewed now; `gone` — the record is gone and
  nothing unreviewed could be it (reviewed with an edit, or deleted). Both are
  the list lagging behind a review, and `--prune` strikes them.
* `added` (with `--base`) — a line the base commit did not have. A rebound line
  is not one: it stands in for a base line of its file that is gone, and the
  base source and this one give the two the same label (`ratchet.rebound`).

`--seed` writes the list once, for a village that has none: an unreviewed
record is listed when the geni_document it emits is in terraform state (read
with `state list` — no refresh, no Geni auth), so «already on Geni» is what
the state says, not what the DSL hopes. A card's document is its first scan's;
a name list's entries share the list's, so they are listed all or none — a held
entry would take its line out of the document's text.

`--extend` adds to a list that exists the records taken back: reviewed until
now, unreviewed from this commit, and on Geni by the same rule — the lines it
has are kept as they are. `--records TSV` narrows it to the records whose r1 id
opens a line of the file (the flip a maintainer was asked for); a village with
no Geni tree of its own (`terraform/geni`) needs it, and there every record it
names is listed: the list keeps on the translation what the other targets
publish from it (Familio) and what the folds name. `--report TSV` writes what
was decided for each record, `--dry-run` writes no list. `--base` accepts such
a line: the base commit's source of its file prints its record the same and
states it reviewed (`ratchet.taken_back`), so the line lets nothing new onto
Geni.
"""
from __future__ import annotations

import argparse
import subprocess
import sys
from collections import Counter
from pathlib import Path
from verso.core import ratchet
from verso.core.tools import tool
from verso.ru.messages import t
from verso.core.targets.geni import address


def list_path(village_dir: Path, held: ratchet.HeldList = ratchet.GENI) -> Path:
    return village_dir / held.file


def _new_header(path: Path, held: ratchet.HeldList) -> str:
    """The header to write `path` with: its own, else the list's (`HeldList.header`) for a new one."""
    header = ratchet.read_header(path)
    return held.header if header is None else header


def village_findings(village_dir: Path, held: ratchet.HeldList = ratchet.GENI) -> list[ratchet.Finding]:
    """The findings of every line of the village's list (Geni's, else `held`'s), file by file."""
    from verso.core.pipeline.load import load_module

    out: list[ratchet.Finding] = []
    for file, lines in ratchet.by_file(ratchet.read_list(list_path(village_dir, held))).items():
        path = village_dir / file
        if not path.is_file():
            out.extend(ratchet.Finding("missing", e, str(t("cli.review_ratchet.file_gone")))
                       for e in lines)
            continue
        try:
            pairs = ratchet.pair_listed(path.read_text(encoding="utf-8"), load_module(path), where=file)
        except Exception as exc:  # a file that does not load holds nobody to the list
            out.extend(ratchet.Finding("missing", e, str(t("cli.review_ratchet.file_unreadable", error=type(exc).__name__, detail=exc)))
                       for e in lines)
            continue
        out.extend(ratchet.check_file(lines, [(ratchet.unreviewed(r), p) for r, p in pairs]))
    return out


def _git_show(ref: str, path: Path) -> str | None:
    proc = subprocess.run(["git", "show", f"{ref}:{path.as_posix()}"], capture_output=True,
                          text=True, check=False)
    return proc.stdout if proc.returncode == 0 else None


def _labels(source: str | None, file: str) -> dict[tuple[str, str], str]:
    """(file, fingerprint) → label for every record call of one file's source."""
    if source is None:
        return {}
    try:
        prints = [*ratchet.record_prints(source), *ratchet.apart_prints(source)]
    except SyntaxError:
        return {}
    return {(file, p.fingerprint): p.label for p in prints}


def reviewed_at_base(ref: str, village_dir: Path, files: set[str]) -> dict[str, list[str]]:
    """file → the prints of the records `ref`'s source of the file states reviewed (`ratchet.stated_flags`)."""
    out: dict[str, list[str]] = {}
    for file in files:
        source = _git_show(ref, village_dir / file)
        if source is None:
            continue
        try:
            out[file] = [p.fingerprint for p, flag in ratchet.stated_flags(source) if flag is True]
        except SyntaxError:
            continue
    return out


def rebound_lines(village_dir: Path, ref: str, base: list[ratchet.Entry],
                  entries: list[ratchet.Entry]) -> list[ratchet.Entry]:
    """The lines `entries` adds over `base` that only repoint a line `--rebind`
    replaced: labelled from the files as they read now and as `ref` has them."""
    new = ratchet.added(base, entries)
    removed = ratchet.added(entries, base)
    label_now: dict[tuple[str, str], str] = {}
    for file in {e.file for e in new} | {e.file for e in removed}:
        path = village_dir / file
        label_now.update(_labels(path.read_text(encoding="utf-8") if path.is_file() else None, file))
    label_base: dict[tuple[str, str], str] = {}
    for file in {e.file for e in removed}:
        for key, label in _labels(_git_show(ref, village_dir / file), file).items():
            if key not in label_now:          # the print is gone from the file now
                label_base[key] = label
    return ratchet.rebound(new, removed, label_now, label_base)


def base_list(village_dir: Path, ref: str, held: ratchet.HeldList = ratchet.GENI) -> list[ratchet.Entry] | None:
    """The list as `ref` has it, or None when `ref` has none (the seeding commit)."""
    rel = list_path(village_dir, held).as_posix()
    proc = subprocess.run(["git", "show", f"{ref}:{rel}"], capture_output=True, text=True, check=False)
    if proc.returncode != 0:
        return None
    entries = []
    for raw in proc.stdout.splitlines():
        if raw.strip() and not raw.startswith("#"):
            file, fingerprint, label = (raw.split("\t") + ["", ""])[:3]
            entries.append(ratchet.Entry(file, fingerprint, label))
    return entries


def state_names(village_dir: Path, state_file: str | None, module: str = "geni",
                prefix: str = "geni_document.") -> set[str]:
    """The names of the resources of type `prefix` in the village's terraform state of `module`
    (`terraform/<module>`): read with `state list` there, or from a dump of it (`state_file`)."""
    if state_file:
        text = Path(state_file).read_text(encoding="utf-8")
    else:
        where = village_dir / "terraform" / module
        proc = subprocess.run([tool("terraform"), f"-chdir={where}", "state", "list"],
                              capture_output=True, text=True, check=False)
        if proc.returncode != 0:
            raise SystemExit(f"`terraform state list` failed in {where} — run it where the module "
                             f"is initialised and pass --state-file:\n{proc.stderr.strip()}")
        text = proc.stdout
    return {address.loose_name(ln.strip()) for ln in text.splitlines() if ln.strip().startswith(prefix)}


def state_documents(village_dir: Path, state_file: str | None) -> set[str]:
    """The geni_document res_names in the village's terraform state."""
    return state_names(village_dir, state_file)


def state_kin(village_dir: Path, state_file: str | None) -> set[str]:
    """The kin of the village's Familio module in its state: each `familio_person`'s name, the canonical it
    projects (`<village>/familio_kin.py`)."""
    return state_names(village_dir, state_file, "familio", "familio_person.")


def _people(value: object, seen: set[int], depth: int = 0) -> list[object]:
    """Every person a record names, however deep (a census member's relatives): its `Person`s, walked through
    lists and the DSL's own objects."""
    from verso.ru.domain import Person

    if id(value) in seen or depth > 4:
        return []
    seen.add(id(value))
    if isinstance(value, Person):
        return [value]
    if isinstance(value, (list, tuple)):
        return [p for item in value for p in _people(item, seen, depth + 1)]
    # The record itself, whatever its class; below it, the DSL's own objects only (not a book's whole set).
    if (depth == 0 or type(value).__module__.startswith("verso.ru.")) and hasattr(value, "__dict__"):
        return [p for item in vars(value).values() for p in _people(item, seen, depth + 1)]
    return []


def folded_into(gen: object, record: object) -> str | None:
    """The canonical of a fold a profile `record` mints belongs to (a person fold, `persons/` and `geni.py`) — folded
    into another, or the keeper others fold into — else None: the fold rests on the record, and holding it would
    leave the fold's legacy name without its profile."""
    minted = [gen.profile_minted_for(person) for person in _people(record, set())]  # type: ignore[attr-defined]
    for name in minted:
        if name is None:
            continue
        canonical = gen.resolve_canonical(name)  # type: ignore[attr-defined]
        if canonical != name or gen.fold_sources(canonical):  # type: ignore[attr-defined]
            return canonical
    return None


def kin_of(gen: object, record: object, kin: set[str]) -> str | None:
    """A kin on Familio (`kin`, `state_kin`) whom `record` names: a profile it mints — a person of it, or a
    household's head stub — that folds into a canonical Familio holds; else None."""
    minted = [gen.profile_minted_for(person) for person in _people(record, set())]  # type: ignore[attr-defined]
    minted.append(gen.stub_minted_for(record))  # type: ignore[attr-defined]
    for name in minted:
        if name is not None and (canonical := gen.resolve_canonical(name)) in kin:  # type: ignore[attr-defined]
            return canonical
    return None


def unpaired_cards(village_dir: Path) -> list[tuple[str, int]]:
    """(file, unreviewed cards) of each DSL file whose cards cannot be paired with their calls (built otherwise
    than one call each): `ratchet.pair_listed` leaves them out, so no list can name them — held, every one."""
    from verso.core.pipeline.load import dsl_files, load_module

    out = []
    for path in dsl_files(village_dir):
        source = path.read_text(encoding="utf-8")
        if not ratchet.apart_prints(source) and "_record(" not in source:
            continue
        try:
            cards = ratchet.runtime_apart(vars(load_module(path)))
        except Exception:  # a file that does not load is the loader's to report
            continue
        if len(cards) != len(ratchet.apart_prints(source)):
            held = sum(ratchet.unreviewed(c) for c in cards)
            if held:
                out.append((path.relative_to(village_dir).as_posix(), held))
    return out


def _say_unpaired(village_dir: Path) -> None:
    for file, n in unpaired_cards(village_dir):
        print(t("cli.review_ratchet.cards_unpaired", file=file, n=n), file=sys.stderr)


def document_key(gen: object, ids: object, record: object) -> str | None:
    """The key `record`'s document has in a village on r1 addresses (`geni_document.d["r1:…"]`): its own id
    (a card's first scan's alike), or the id of the record set whose one document it shares (a name list's) —
    each record's own, so two records whose documents share a res_name never answer for each other."""
    try:
        of = gen.document_set_for(record)  # type: ignore[attr-defined]
        return ids.document(of) if of is not None else ids(record)  # type: ignore[attr-defined,operator]
    except KeyError:
        return None


def seed(village_dir: Path, state_file: str | None, target: ratchet.HeldList = ratchet.GENI) -> int:
    from verso.core.records.ids import RecordIds
    from verso.ru.pipeline.translate import translate_village

    path = list_path(village_dir, target)
    if ratchet.read_list(path):
        print(t("cli.review_ratchet.seeded_already", path=path), file=sys.stderr)
        return 2
    on_familio = target is ratchet.FAMILIO
    documents = state_kin(village_dir, state_file) if on_familio else state_documents(village_dir, state_file)
    seen: list[tuple[str, object, ratchet.RecordPrint]] = []
    ids = RecordIds.for_village(village_dir)
    gen, _ = translate_village(village_dir, strict=True, admit_all_unreviewed=True, seen=seen, ids=ids)
    named = Counter(gen.document_minted_for(r) for _, r, _ in seen)
    entries: list[ratchet.Entry] = []
    held: Counter[str] = Counter()
    nameless = shared = 0
    for file, record, p in seen:
        doc = gen.document_minted_for(record)
        if on_familio:
            if kin_of(gen, record, documents) is not None:
                entries.append(ratchet.Entry(file, p.fingerprint, p.label))
            else:
                held[file] += 1
        elif doc is None:
            nameless += 1
            held[file] += 1
        elif document_key(gen, ids, record) in documents or doc in documents:
            entries.append(ratchet.Entry(file, p.fingerprint, p.label))
            shared += named[doc] > 1 and not gen.document_is_shared(doc)
        else:
            held[file] += 1
    if entries:
        path.write_text(ratchet.format_list(entries, _new_header(path, target)), encoding="utf-8")
    _say_unpaired(village_dir)
    said = dict(village=village_dir.name, unreviewed=len(seen), listed=len(entries), list_name=path.name,
                held=sum(held.values()))
    print(t("cli.review_ratchet.seeded_familio", **said) if on_familio else t("cli.review_ratchet.seeded", **said))
    if nameless:
        print(t("cli.review_ratchet.nameless", nameless=nameless))
    if shared:
        print(t("cli.review_ratchet.shared_name", count=shared))
    for file, n in sorted(held.items()):
        print(t("cli.review_ratchet.held_in_file", file=file, n=n))
    return 0


def _wanted(records_file: str) -> set[str]:
    """The r1 ids that open the lines of a TSV (a header and other lines are skipped), without `r1:`."""
    out = set()
    for raw in Path(records_file).read_text(encoding="utf-8").splitlines():
        first = raw.split("\t", 1)[0].strip()
        if first.startswith("r1:"):
            out.add(first.removeprefix("r1:"))
    return out


def extend(village_dir: Path, state_file: str | None, records_file: str | None,
           report_file: str | None, dry_run: bool, target: ratchet.HeldList = ratchet.GENI) -> int:
    """Add the records taken back to the village's list (`--extend`); keep the lines it has.

    A record is listed when state holds its document — under its r1 key, or under its res_name when no other
    record of the village mints a document of that name (a later one is renamed `…_2`, and which of the two
    state holds cannot be told: held, to be checked by hand). A name list's entries share one document, so
    they are listed together: naming some of them and not the others is refused where state is read. Nothing is written when an
    id named is not taken back (still reviewed) or a list would be split.

    Familio's list (`target`): a record is on Familio when a profile it mints folds into a kin Familio's state
    holds (`kin_of`); a village with no Familio module names its records as above."""
    from verso.core.records.ids import RecordIds
    from verso.ru.pipeline.translate import translate_village

    path = list_path(village_dir, target)
    entries = ratchet.read_list(path)
    on_familio = target is ratchet.FAMILIO
    has_tree = (village_dir / "terraform" / ("familio" if on_familio else "geni")).is_dir()
    if not has_tree and state_file is None and records_file is None:
        print(t("cli.review_ratchet.extend_needs_records", village=village_dir.name), file=sys.stderr)
        return 2
    wanted = _wanted(records_file) if records_file else None
    reader = state_kin if on_familio else state_documents
    documents = reader(village_dir, state_file) if (has_tree or state_file) else None
    ids = RecordIds.for_village(village_dir)
    seen: list[tuple[str, object, ratchet.RecordPrint]] = []
    gen, _ = translate_village(village_dir, strict=True, admit_all_unreviewed=True, seen=seen, ids=ids)
    minted = gen.document_counts()

    # The records a line already stands for: of two with one print, the one not named is it.
    def named(item: tuple[str, object, ratchet.RecordPrint]) -> bool:
        return wanted is not None and ids(item[1]).removeprefix("r1:") in wanted
    have = Counter((e.file, e.fingerprint) for e in entries)
    unlisted: list[tuple[str, object, ratchet.RecordPrint]] = []
    listed_already: set[str] = set()
    groups: dict[tuple[str, str], list[tuple[str, object, ratchet.RecordPrint]]] = {}
    for item in seen:
        groups.setdefault((item[0], item[2].fingerprint), []).append(item)
    for key, items in groups.items():
        n = have[key]
        for item in sorted(items, key=named):          # the unnamed ones take the lines first
            if n > 0:
                n -= 1
                listed_already.add(ids(item[1]).removeprefix("r1:"))
            else:
                unlisted.append(item)
    order = {id(item[1]): k for k, item in enumerate(seen)}
    unlisted.sort(key=lambda item: order[id(item[1])])

    added: list[ratchet.Entry] = []
    rows: list[tuple[str, str, str, str, str, str]] = []
    found: set[str] = set()
    shared: dict[str, list[str]] = {}           # a shared document → the unlisted entries it holds
    shared_listed: set[str] = set()
    for file, record, p in unlisted:
        rid = ids(record).removeprefix("r1:")
        doc = gen.document_minted_for(record)
        is_shared = not on_familio and doc is not None and gen.document_is_shared(doc)
        if is_shared and doc is not None:
            shared.setdefault(doc, []).append(rid)
        if wanted is not None and rid not in wanted:
            continue
        found.add(rid)
        if documents is None:
            decision = "listed"
        elif on_familio:
            doc = kin_of(gen, record, documents)
            decision = "listed" if doc is not None else "held: no kin on Familio"
            if doc is None and (doc := folded_into(gen, record)) is not None:
                # Not a kin's, but a fold of the projection's translation rests on it (`folds-check --translate`).
                decision = "listed: in a fold"
        elif doc is None:
            decision = "held: no document"
        elif document_key(gen, ids, record) in documents:
            decision = "listed"
        elif doc in documents and (is_shared or minted[doc] == 1):
            decision = "listed"
        elif doc in documents:
            decision = "held: document name shared with another record"
        else:
            decision = "held: not in state"
        if decision.startswith("listed"):
            added.append(ratchet.Entry(file, p.fingerprint, p.label))
            if is_shared and doc is not None:
                shared_listed.add(doc)
        rows.append((f"r1:{rid}", file, p.label, p.fingerprint, doc or "", decision))
    # An id the TSV names that is none of this village's records is another village's: the same TSV serves them all.
    mine = {rid.removeprefix("r1:") for _, rid in ids.records()}
    missing = sorted((wanted & mine) - found - listed_already) if wanted is not None else []
    elsewhere = len(wanted - mine) if wanted is not None else 0
    # Only a document on Geni has a text to keep: a village with no tree splits no list by it.
    split = [] if documents is None else sorted(doc for doc in shared_listed if len(shared[doc]) != sum(
        1 for r in rows if r[4] == doc and r[5] == "listed"))
    if report_file:
        Path(report_file).write_text(
            "r1_id\tfile\tlabel\tfingerprint\tdocument\tdecision\n"
            + "".join("\t".join(r) + "\n" for r in rows), encoding="utf-8")
    held = Counter(r[1] for r in rows if not r[5].startswith("listed"))
    _say_unpaired(village_dir)
    said = dict(village=village_dir.name, had=len(entries), listed=len(added), held=sum(held.values()),
                list_name=path.name)
    print(t("cli.review_ratchet.extended_familio", **said) if on_familio else t("cli.review_ratchet.extended", **said))
    for file, n in sorted(held.items()):
        print(t("cli.review_ratchet.held_in_file", file=file, n=n))
    if listed_already & (wanted or set()):
        print(t("cli.review_ratchet.listed_already", count=len(listed_already & (wanted or set()))))
    if elsewhere:
        print(t("cli.review_ratchet.not_of_village", count=elsewhere))
    for rid in missing:
        print(t("cli.review_ratchet.not_taken_back", rid=f"r1:{rid}"), file=sys.stderr)
    for doc in split:
        print(t("cli.review_ratchet.list_split", document=doc, entries=len(shared[doc])), file=sys.stderr)
    if missing or split:
        print(t("cli.review_ratchet.not_written", list_name=path.name), file=sys.stderr)
        return 1
    if dry_run:
        print(t("cli.review_ratchet.not_written", list_name=path.name))
    elif added:
        path.write_text(ratchet.format_list([*entries, *added], _new_header(path, target)), encoding="utf-8")
    return 0


def rebind(village_dir: Path, path: Path, entries: list[ratchet.Entry], files: list[str]) -> int:
    """Repoint each named file's `changed` lines (`ratchet.rebind`); write the
    list only when every one of them found its record."""
    from verso.core.pipeline.load import load_module

    lines = ratchet.by_file(entries)
    out = list(entries)
    refused: list[ratchet.Finding] = []
    moved = 0
    for file in files:
        dsl = village_dir / file
        if file not in lines or not dsl.is_file():
            print(t("cli.review_ratchet.no_lines_of_file", file=file), file=sys.stderr)
            return 2
        pairs = ratchet.pair_listed(dsl.read_text(encoding="utf-8"), load_module(dsl), where=file)
        mine, why = ratchet.rebind(lines[file], [(ratchet.unreviewed(r), p) for r, p in pairs])
        refused += why
        swap = iter(mine)
        out = [next(swap) if e.file == file else e for e in out]
        moved += sum(a.fingerprint != b.fingerprint for a, b in zip(lines[file], mine, strict=True))
    if refused:
        report(refused)
        print(t("cli.review_ratchet.nothing_rebound"), file=sys.stderr)
        return 1
    path.write_text(ratchet.format_list(out, ratchet.read_header(path)), encoding="utf-8")
    print(t("cli.review_ratchet.rebound", village=village_dir.name, moved=moved))
    return 0


def report(findings: list[ratchet.Finding]) -> None:
    for f in findings:
        e = f.entry
        print(f"{f.kind:8} {e.file}  {e.label}  [{e.fingerprint}] — {f.note}")


def check(village_dir: Path, held: ratchet.HeldList, args: argparse.Namespace) -> int:
    """One list's rebind, prune or drop, check and `--base` comparison (`main`)."""
    path = list_path(village_dir, held)
    entries = ratchet.read_list(path)
    if args.rebind:
        mine = [f for f in args.rebind if any(e.file == f for e in entries)]
        if mine:
            code = rebind(village_dir, path, entries, mine)
            if code:
                return code
            entries = ratchet.read_list(path)
    if args.prune or args.drop:
        gone: Counter[tuple[str, str]] = Counter()
        for spec in args.drop:
            file, _, fingerprint = spec.rpartition(":")
            if any(e.file == file and e.fingerprint == fingerprint for e in entries):
                gone[(file, fingerprint)] += 1
        if args.prune:
            for f in village_findings(village_dir, held):
                if f.prunable:
                    gone[(f.entry.file, f.entry.fingerprint)] += 1
        kept = ratchet.drop(entries, gone)
        if len(kept) != len(entries):
            path.write_text(ratchet.format_list(kept, ratchet.read_header(path)), encoding="utf-8")
        if path.exists():
            print(t("cli.review_ratchet.pruned", village=village_dir.name, struck=len(entries) - len(kept), left=len(kept)))
        entries = kept

    findings = village_findings(village_dir, held) if entries else []
    if args.base:
        base = base_list(village_dir, args.base, held)
        if base is None and held is not ratchet.GENI:
            # Familio's list has no seeding commit of its own: a line the base lacks is a record taken back,
            # or refused — from its first line (Geni's lists were seeded from state before the rule).
            base = []
        if base is not None:
            kept = Counter((e.file, e.fingerprint)
                           for e in rebound_lines(village_dir, args.base, base, entries))
            new = []
            for e in ratchet.added(base, entries):
                if kept[(e.file, e.fingerprint)] > 0:
                    kept[(e.file, e.fingerprint)] -= 1
                    continue
                new.append(e)
            back = Counter((e.file, e.fingerprint) for e in ratchet.taken_back(
                new, reviewed_at_base(args.base, village_dir, {e.file for e in new})))
            if back:
                print(t("cli.review_ratchet.taken_back", village=village_dir.name, count=sum(back.values()),
                        base=args.base))
            for e in new:
                if back[(e.file, e.fingerprint)] > 0:
                    back[(e.file, e.fingerprint)] -= 1
                    continue
                findings.append(ratchet.Finding("added", e, str(t("cli.review_ratchet.line_not_in_base", base=args.base))))
    if not findings:
        if held is ratchet.FAMILIO:
            print(t("cli.review_ratchet.ok_familio", village=village_dir.name, count=len(entries)))
        else:
            print(t("cli.review_ratchet.ok", village=village_dir.name, count=len(entries)))
        return 0
    report(findings)
    if all(f.prunable for f in findings):
        print(t("cli.review_ratchet.behind", village=village_dir.name))
    return 1


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").split("\n")[0])
    ap.add_argument("--village", required=True)
    ap.add_argument("--target", choices=sorted(ratchet.HELD_LISTS),
                    help="the list: Geni's (unreviewed_on_geni.tsv) or Familio's (unreviewed_on_familio.tsv); "
                         "--seed and --extend default to Geni's, the check and its writers take every list the "
                         "village has")
    ap.add_argument("--base", help="fail on a line this git ref's list does not have")
    ap.add_argument("--prune", action="store_true",
                    help="strike the lines whose record is reviewed or gone (stale, gone)")
    ap.add_argument("--drop", action="append", default=[], metavar="FILE:FINGERPRINT",
                    help="strike one line by hand — a record reviewed by hand with an edit")
    ap.add_argument("--rebind", action="append", default=[], metavar="FILE",
                    help="repoint the file's changed lines at the records edited without a review")
    ap.add_argument("--seed", action="store_true", help="write the list once, from terraform state")
    ap.add_argument("--state-file", help="a `terraform state list` dump for --seed and --extend")
    ap.add_argument("--extend", action="store_true",
                    help="add the records taken back (reviewed until now) that are on the target; keep the list's lines")
    ap.add_argument("--records", metavar="TSV", help="--extend: only the records whose r1 id opens a line of TSV")
    ap.add_argument("--report", metavar="TSV", help="--extend: write what was decided for each record")
    ap.add_argument("--dry-run", action="store_true", help="--extend: write no list")
    args = ap.parse_args(argv)

    village_dir = Path(args.village)
    target = ratchet.HELD_LISTS[args.target or "geni"]
    if target is ratchet.FAMILIO and (args.seed or (args.extend and not args.records)):
        # A record held for long may name a kin without being on Familio: only the records named — taken back
        # from reviewed, as CI's --base insists — are known to be in Familio's text.
        print(t("cli.review_ratchet.familio_needs_records"), file=sys.stderr)
        return 2
    if args.seed:
        return seed(village_dir, args.state_file, target)
    if args.extend:
        return extend(village_dir, args.state_file, args.records, args.report, args.dry_run, target)

    # Geni's list always (a village without one reads as holding nothing); Familio's where the village has one.
    scope = ([target] if args.target else
             [ratchet.GENI, *(h for h in ratchet.HELD_LISTS.values()
                              if h is not ratchet.GENI and list_path(village_dir, h).exists())])
    lines = {h.target: ratchet.read_list(list_path(village_dir, h)) for h in scope}
    for spec in args.drop:
        file, _, fingerprint = spec.rpartition(":")
        if not any(e.file == file and e.fingerprint == fingerprint for es in lines.values() for e in es):
            print(t("cli.review_ratchet.no_line", spec=spec), file=sys.stderr)
            return 2
    for file in args.rebind:
        if not any(e.file == file for es in lines.values() for e in es) or not (village_dir / file).is_file():
            print(t("cli.review_ratchet.no_lines_of_file", file=file), file=sys.stderr)
            return 2
    return max(check(village_dir, h, args) for h in scope)


if __name__ == "__main__":
    raise SystemExit(main())
