"""The sync reference: what the library makes of a set of invented records, written down case by case —
`packages/verso-ru/src/verso/ru/records/sync_reference/*.json`, shipped with `verso-ru`. Another
implementation of the same rules (Verso's stores count and write a record without the DSL) holds itself to it.

    python -m tools.sync_reference              # exit 1 if a case is not what the library makes (make sync-reference)
    python -m tools.sync_reference --base REV   # … and the set only grew since REV, what moved said in changelog.d/
    python -m tools.sync_reference --write      # write what the library makes (make sync-reference write=1)

A case is one village: its `files` (DSL text, a list of lines), whether it names its godparents by sex
(`roles_by_sex`), and `expected`, the library's own word — each book's record sets and records, their r1 ids and
what they write (`projected`). Its `steps` go on from there, each one act of a reader on one record or book (`op`),
the `files` it leaves changed (null: gone) and the `expected` after it. All but `expected` is written by hand.

Moving `expected` is a change of the rules two versions of the library sync by. With `--base` such a move is
refused until a fragment `changelog.d/<name>.sync.md`, written since that revision, says what changed
(`tools/release.py` writes the line of a release that has none: «Sync rules: unchanged.»); a case or a step taken away
is refused always. A rule no case held until now moves no `expected`: its fragment is the author's to remember.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import tempfile
from collections import Counter
from collections.abc import Iterator, Mapping, Sequence
from pathlib import Path
from typing import Any

from tools import release
from verso.core import workspace
from verso.core.pipeline.records import INDEX, export_village

REPO = Path(__file__).resolve().parent.parent
CASES = REPO / "packages/verso-ru/src/verso/ru/records/sync_reference"

#: What a step does, and the keys it says it by beside `op`, `files` and `expected`. `record` is an id: before the
#: step where it is taken from, after it where it is put in; `becomes` the id it has after.
OPS: dict[str, frozenset[str]] = {
    "insert": frozenset({"record"}),                # a record put in, as the export writes it
    "create": frozenset({"record", "fields"}),      # a record typed on a page: its fields by the schema's paths
    "edit": frozenset({"record", "becomes"}),       # what a record writes changed, where it stands
    "move": frozenset({"record", "becomes"}),       # a record moved within its record set
    "remove": frozenset({"record"}),                # a record taken out
    "rename": frozenset({"book", "becomes"}),       # a book's file given another name
}
_CASE = {"about", "village", "roles_by_sex", "files", "expected", "steps"}
#: What an export says of a record and neither a call wrote nor an id says: `projected` leaves it out.
_NODE = frozenset({"derived", "label", "key"})
_WRITTEN = frozenset({"context", "wrapper", "reviewed"})


# -- what the library makes of a village

def projected(node: Mapping[str, Any]) -> dict[str, Any]:
    """A record's node as the reference holds it: its id, kind, review, what it writes and its personas alike —
    without what is computed (`derived`, `label`), a store's own `key`, and what says how a value came to be written
    (`written.context`, `written.wrapper`) or repeats `review` (`written.reviewed`)."""
    out: dict[str, Any] = {k: v for k, v in node.items() if k not in _NODE}
    if "written" in out:
        out["written"] = {k: v for k, v in out["written"].items() if k not in _WRITTEN}
    if "link" in out:
        out["link"] = projected(out["link"])
    if "persons" in out:
        out["persons"] = [projected(p) for p in out["persons"]]
    return out


def _document(node: Mapping[str, Any]) -> dict[str, Any]:
    out = {k: v for k, v in node.items() if k not in ("derived", "pages")}
    if "pages" in node:
        out["records"] = [{"page": run["page"], **projected(r)} for run in node["pages"] for r in run["records"]]
    return out


def lay(root: Path, village: str, files: Mapping[str, Sequence[str]], *, roles_by_sex: bool) -> Path:
    """The village written into the empty workspace `root`, and its directory."""
    (root / "verso.toml").write_text(f'schema = 6\nvillages = ["{village}"]\nplugins = ["ru"]\n', encoding="utf-8")
    directory = root / village
    directory.mkdir()
    if roles_by_sex:
        (directory / "village.toml").write_text("schema = 1\n[records]\nr1_tags = true\n", encoding="utf-8")
    for name, lines in files.items():
        path = directory / name
        path.parent.mkdir(exist_ok=True)
        path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return directory


def made(village: str, files: Mapping[str, Sequence[str]], *, roles_by_sex: bool) -> dict[str, Any]:
    """Each book of the village as the library exports it: `{file: [record set, …]}`, in the export's order."""
    with tempfile.TemporaryDirectory(prefix="verso-sync-reference-") as tmp:
        root = Path(tmp).resolve() / "workspace"
        root.mkdir()
        directory = lay(root, village, files, roles_by_sex=roles_by_sex)
        with workspace.use(root):
            exported = export_village(directory, root.parent / "records")
        if exported.skipped:
            raise SystemExit("\n".join(f"{file}: {why}" for file, why in exported.skipped.items()))
        docs = [json.loads(path.read_text(encoding="utf-8")) for path in exported.files if path.name != INDEX]
    return {doc["file"]: [_document(d) for d in doc["documents"]] for doc in docs}


def ids_of(books: Mapping[str, Any]) -> list[str]:
    """Every record's id, in order."""
    return [r["id"] for documents in books.values() for d in documents for r in d.get("records", [])]


# -- a case

def states(case: Mapping[str, Any]) -> Iterator[tuple[dict[str, Any], dict[str, Sequence[str]]]]:
    """The case's states in order, each with the whole of its files: the case itself, then each step."""
    files: dict[str, Sequence[str]] = dict(case["files"])
    yield dict(case), dict(files)
    for step in case.get("steps", []):
        for name, lines in step.get("files", {}).items():
            if lines is None:
                files.pop(name)
            else:
                files[name] = lines
        yield step, dict(files)


def remade(case: Mapping[str, Any]) -> dict[str, Any]:
    """The case with every `expected` what the library makes now."""
    found = [made(case["village"], files, roles_by_sex=case.get("roles_by_sex", False)) for _, files in states(case)]
    out = {**case, "expected": found[0]}
    if case.get("steps"):
        out["steps"] = [{**step, "expected": books} for step, books in zip(case["steps"], found[1:], strict=True)]
    return {k: out[k] for k in ("about", "village", "roles_by_sex", "files", "expected", "steps") if k in out}


def text(case: Mapping[str, Any]) -> str:
    return json.dumps(case, ensure_ascii=False, indent=1) + "\n"


def _bare(node: Any) -> Any:
    """A node without its ids and its leaf: what a step leaves alone in every record it does not name."""
    if isinstance(node, Mapping):
        return {k: _bare(v) for k, v in node.items() if k not in ("id", "page")}
    return [_bare(v) for v in node] if isinstance(node, list) else node


def _bodies(books: Mapping[str, Any]) -> Counter[str]:
    return Counter(json.dumps(_bare(r), ensure_ascii=False, sort_keys=True)
                   for documents in books.values() for d in documents for r in d.get("records", []))


#: How many records a step takes away and how many it brings, by what they write.
_CHANGES = {"insert": (0, 1), "create": (0, 1), "edit": (1, 1), "move": (0, 0), "remove": (1, 0), "rename": (0, 0)}


def wrong(name: str, case: Mapping[str, Any]) -> list[str]:
    """What is wrong with a remade case: a key it does not know, a step that names a record or a book not there, or
    does another thing than it says."""
    out: list[str] = [f"{name}: ключ {key} — не из эталона" for key in sorted(set(case) - _CASE)]
    before = case["expected"]
    for i, step in enumerate(case.get("steps", []), 1):
        where, op = f"{name}, шаг {i}", step.get("op")
        said = frozenset(str(k) for k in step if k not in ("op", "about", "files", "expected"))
        if op not in OPS or said != OPS[op]:
            out.append(f"{where}: op {op} с ключами {', '.join(sorted(said))} — ждём один из: "
                       + "; ".join(f"{k} ({', '.join(sorted(v))})" for k, v in OPS.items()))
            continue
        after = step["expected"]
        had, has = ids_of(before), ids_of(after)
        was, are = _bodies(before), _bodies(after)
        changed = ((was - are).total(), (are - was).total())
        if op == "rename":
            fine = step["book"] in before and step["becomes"] in after and step["book"] not in after \
                and step["becomes"] not in before
        else:
            source, target = op in ("edit", "move", "remove"), op in ("insert", "create")
            fine = (not source or step["record"] in had) and (not target or step["record"] in has) \
                and ("becomes" not in step or step["becomes"] in has)
        if not fine or changed != _CHANGES[op]:
            out.append(f"{where}: {op} — записи до и после шага с ним не сходятся")
        before = after
    return out


# -- the set against a revision

def _at(rev: str, directory: Path, suffix: str) -> dict[str, str]:
    """The files of a directory of the repository at the revision `rev` whose names end in `suffix`: their texts by name."""
    rel = directory.relative_to(REPO).as_posix()

    def git(*args: str) -> str:
        return subprocess.run(["git", "-C", str(REPO), *args], check=True, capture_output=True, encoding="utf-8").stdout

    names = git("-c", "core.quotepath=off", "ls-tree", "--name-only", rev, f"{rel}/").splitlines()
    return {Path(n).name: git("show", f"{rev}:{n}") for n in names if n.endswith(suffix)}


def said_since(before: Mapping[str, str], found: Sequence[release.Fragment]) -> bool:
    """Whether a `sync` fragment was written or changed since the revision whose fragments are `before` (texts by name): one
    that waited there already says another change."""
    return any(f.section == release.SYNC and f.path.read_text(encoding="utf-8") != before.get(f.path.name) for f in found)


def _said(state: Mapping[str, Any]) -> dict[str, Any]:
    """What a case or a step says by hand."""
    return {k: v for k, v in state.items() if k not in ("expected", "steps", "about")}


def against(base: Mapping[str, Mapping[str, Any]], now: Mapping[str, Mapping[str, Any]]) -> tuple[list[str], list[str]]:
    """(what the set lost since `base`, the cases whose `expected` moved): a case taken away or one whose input or
    steps were rewritten is lost — the set only grows, a new input is a new case, a new step goes last."""
    lost: list[str] = []
    moved: list[str] = []
    for name, old in base.items():
        new = now.get(name)
        if new is None:
            lost.append(f"{name}: случая больше нет")
            continue
        was, are = [old, *old.get("steps", [])], [new, *new.get("steps", [])]
        if len(are) < len(was) or any(_said(a) != _said(b) for a, b in zip(was, are, strict=False)):
            lost.append(f"{name}: вход или шаги переписаны — новое пишется новым случаем или шагом в конце")
        elif any(a["expected"] != b["expected"] for a, b in zip(was, are, strict=False)):
            moved.append(name)
    return lost, moved


def committed() -> dict[str, dict[str, Any]]:
    """The cases as they lie in the tree, by name."""
    return {path.stem: json.loads(path.read_text(encoding="utf-8")) for path in sorted(CASES.glob("*.json"))}


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m tools.sync_reference", description=(__doc__ or "").split("\n\n")[0])
    parser.add_argument("--write", action="store_true", help="write what the library makes")
    parser.add_argument("--base", metavar="REV", help="the set only grew since this revision, and what moved is said")
    args = parser.parse_args(argv)
    cases = committed()
    now = {name: remade(case) for name, case in cases.items()}
    said = [line for name, case in now.items() for line in wrong(name, case)]
    stale = [name for name, case in now.items()
             if text(case) != (CASES / f"{name}.json").read_text(encoding="utf-8")]
    if args.write and not said:
        for name in stale:
            (CASES / f"{name}.json").write_text(text(now[name]), encoding="utf-8")
            print(f"{name}: записан")
    else:
        said += [f"{name}: библиотека делает другое — make sync-reference write=1 и посмотреть diff" for name in stale]
    if args.base:
        held = {Path(n).stem: json.loads(body) for n, body in _at(args.base, CASES, ".json").items()}
        lost, moved = against(held, now)
        said += lost
        waiting = _at(args.base, REPO / release.FRAGMENTS, f".{release.SYNC}.md") if moved else {}
        if moved and not said_since(waiting, release.fragments()[0]):
            said.append(f"правила синхронизации сдвинулись ({', '.join(moved)}): напишите, что изменилось, "
                        f"во фрагмент {release.FRAGMENTS}/<имя>.{release.SYNC}.md")
    print("\n".join(said) or f"эталон синхронизации: случаев {len(now)}, всё сходится")
    return 1 if said else 0


if __name__ == "__main__":
    sys.exit(main())
