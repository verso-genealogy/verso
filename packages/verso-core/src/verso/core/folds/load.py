"""A village's `persons/*.py`, loaded into `Folds` and checked against the records' index.

Each file is run, in name order, in a namespace of its own; its `person(…)` and `different(…)` calls
(`verso.core.folds.calls`, which a plugin's facade wraps) go to the collector of the load, each with the
line it was written on. Then every call is checked against the index (`check_folds`), in this order: the
id's scheme (the model), that the persona or record exists, that the slug written is the record's, that no
mention sits in two persons and no person id twice, and that `different` names no one person twice. Every
error of every file is collected and raised as one `FoldErrors`, sorted by site. A load suggests (the
nearest ids of the book), never picks: a fold that no longer resolves is the author's to correct.

A tool that rewrites the folds (and `geni.py`) loads them as it will write them before it writes a byte: inside
`reading({path: text})` a load reads each file given as its text (`fold_source`), every other from the disk.
"""
from __future__ import annotations

import bisect
import sys
from collections.abc import Generator, Mapping
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field
from pathlib import Path
from types import CodeType

from verso.core.folds.index import IdIndex
from verso.core.folds.model import Different, FoldError, FoldErrors, Folds, Implied, Mention, Person, Site
from verso.core.messages import t

PERSONS_DIR = "persons"


@dataclass
class Collector:
    """The calls of one load, and the file it is running (its path as run, and as the author reads it)."""
    root: Path
    persons: list[Person] = field(default_factory=list[Person])
    different: list[Different] = field(default_factory=list[Different])
    # What a target layer's calls register (`verso.core.targets.geni.layer`: `geni(…)`, `geni_union(…)`).
    target: list[object] = field(default_factory=list[object])
    file: str = ""
    shown: str = ""
    # The sites of the file running, their lines not yet read: (site, code, offset). A frame's line costs a walk
    # of its code's line table, so a file of thousands of calls reads every line in one walk after it has run.
    pending: list[tuple[Site, CodeType, int]] = field(default_factory=list[tuple[Site, CodeType, int]])


_current: ContextVar[Collector | None] = ContextVar("verso_folds_collector", default=None)


_texts: ContextVar[Mapping[str, str] | None] = ContextVar("verso_folds_texts", default=None)


@contextmanager
def reading(texts: Mapping[Path, str]) -> Generator[None]:
    """For the block, each file of `texts` is read as the text given (`fold_source`), not as the disk holds it."""
    token = _texts.set({str(Path(path).resolve()): text for path, text in texts.items()})
    try:
        yield
    finally:
        _texts.reset(token)


def _given(path: Path) -> str | None:
    given = _texts.get()
    return None if given is None else given.get(str(Path(path).resolve()))


def fold_source(path: Path) -> str:
    """A fold file's text (or `geni.py`'s): the one `reading` gives for it, else the file's."""
    given = _given(path)
    return given if given is not None else Path(path).read_text(encoding="utf-8")


def collector() -> Collector | None:
    """The collector of the load running now, None outside a load: a facade's call registers with it."""
    return _current.get()


@contextmanager
def collecting(root: Path) -> Generator[Collector]:
    """A collector for the block: the calls of the files run in it are its."""
    c = Collector(Path(root))
    token = _current.set(c)
    try:
        yield c
    finally:
        _current.reset(token)


def site() -> Site | None:
    """Where the call being made was written: the innermost frame of the file the load is running."""
    c = _current.get()
    if c is None or not c.file:
        return None
    frame = sys._getframe(1)  # pyright: ignore[reportPrivateUsage] — the cheapest walk up the stack
    while frame is not None:
        if frame.f_code.co_filename == c.file:
            where = Site(c.shown, 0)
            c.pending.append((where, frame.f_code, frame.f_lasti))
            return where
        frame = frame.f_back
    return None


def _resolve(pending: list[tuple[Site, CodeType, int]]) -> None:
    """Give the sites of a file their lines: one walk of each code's line table."""
    tables: dict[int, tuple[list[int], list[int]]] = {}     # by id(): a code object hashes its whole bytecode
    for where, code, offset in pending:
        if id(code) not in tables:
            starts: list[int] = []
            lines: list[int] = []
            for start, _, line in code.co_lines():
                starts.append(start)
                lines.append(line or 0)
            tables[id(code)] = (starts, lines)
        starts, lines = tables[id(code)]
        i = bisect.bisect_right(starts, offset) - 1
        object.__setattr__(where, "line", lines[i] if i >= 0 else 0)
    pending.clear()


def shown_path(path: Path, root: Path) -> str:
    """A file as the author reads it: its path under the village's directory."""
    try:
        return path.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        return path.as_posix()


def run_file(path: Path, c: Collector) -> list[FoldError]:
    """Run one fold file under the collector; what failed in it, as errors with a site."""
    c.file, c.shown = str(path), shown_path(path, c.root)
    namespace: dict[str, object] = {"__name__": f"folds_{path.stem}", "__file__": str(path)}
    try:
        given = _given(path)
        exec(compile(path.read_bytes() if given is None else given, str(path), "exec"), namespace)
    except FoldError as error:
        return [error if error.site is not None else FoldError(Site(c.shown, _line_in(error, c.file)), error.message)]
    except SyntaxError as error:
        return [FoldError(Site(c.shown, error.lineno or 0), t("folds.load.syntax", error=error.msg))]
    except Exception as error:
        return [FoldError(Site(c.shown, _line_in(error, c.file)),
                          t("folds.load.syntax", error=f"{type(error).__name__}: {error}"))]
    finally:
        _resolve(c.pending)
        c.file = c.shown = ""
    return []


def _line_in(error: BaseException, file: str) -> int:
    line, tb = 0, error.__traceback__
    while tb is not None:
        if tb.tb_frame.f_code.co_filename == file:
            line = tb.tb_lineno
        tb = tb.tb_next
    return line


def fold_files(village_dir: Path) -> list[Path]:
    """A village's fold files, in name order."""
    directory = Path(village_dir) / PERSONS_DIR
    return sorted(p for p in directory.glob("*.py") if p.is_file()) if directory.is_dir() else []


def read_folds(village_dir: Path) -> tuple[Folds, list[FoldError]]:
    """The calls of a village's fold files, unchecked, and what failed to run."""
    root = Path(village_dir)
    errors: list[FoldError] = []
    with collecting(root) as c:
        for path in fold_files(root):
            errors += run_file(path, c)
    return Folds(root.name, tuple(c.persons), tuple(c.different)), errors


def load_folds(village_dir: Path, index: IdIndex) -> Folds:
    """A village's folds, checked against its records' index; `FoldErrors` holds every error found."""
    folds, errors = read_folds(village_dir)
    errors += check_folds(folds, index)
    if errors:
        raise FoldErrors(errors)
    return folds


def _unknown(index: IdIndex, id_: str, message: object, where: Site | None, *, record: bool = False) -> FoldError:
    near = index.nearest(id_, record=record)
    return FoldError(where, t("folds.load.nearest", message=message, ids=", ".join(near)) if near else message)


def check_mention(m: Mention, index: IdIndex) -> FoldError | None:
    """Whether one mention resolves and its slug is the record's."""
    entry = index.get(m.id)
    if entry is None:
        return _unknown(index, m.id, t("folds.load.unknown", id=m.id), m.site)
    if entry.slug != m.slug:
        return FoldError(m.site, t("folds.load.stale", id=m.id, written=m.slug, found=entry.slug))
    return None


def check_implied(m: Implied, index: IdIndex) -> FoldError | None:
    """Whether a record exists, implies the role, and its pin is the record's."""
    record = index.records.get(m.record)
    if record is None:
        return _unknown(index, m.record, t("folds.load.no_record", id=m.record), m.site, record=True)
    if m.role not in record.implies:
        return FoldError(m.site, t("folds.load.not_implied", id=m.record, role=m.role))
    if record.implies[m.role] != m.pin:
        return FoldError(m.site, t("folds.load.stale_pin", id=m.record, written=m.pin, found=record.implies[m.role]))
    return None


def check_folds(folds: Folds, index: IdIndex) -> list[FoldError]:
    """Every error of a village's folds against its records' index (`load_folds`' checks)."""
    errors: list[FoldError] = []
    persons: dict[str, Person] = {}
    owner: dict[str | tuple[str, str], tuple[Person, Site | None]] = {}
    for person in folds.persons:
        if person.id in persons:
            errors.append(FoldError(person.site, t("folds.load.person_twice", id=person.id,
                                                   site=persons[person.id].site)))
        else:
            persons[person.id] = person
        for m in person.mentions:
            error = check_mention(m, index) if isinstance(m, Mention) else check_implied(m, index)
            if error is not None:
                errors.append(error)
            key = m.id if isinstance(m, Mention) else m.key
            if key in owner:
                first, where = owner[key]
                shown = m.id if isinstance(m, Mention) else f"{m.record} {m.role}"
                errors.append(FoldError(m.site, t("folds.load.twice", id=shown, person=first.id, site=where)))
            else:
                owner[key] = (person, m.site)
    for different in folds.different:
        keys: list[tuple[str, str]] = []
        for item in different.items:
            if isinstance(item, Mention):
                error = check_mention(item, index)
                if error is not None:
                    errors.append(error)
                    continue
                held = owner.get(item.id)
                keys.append((item.id, held[0].id if held is not None else item.id))
            elif item not in persons:
                errors.append(FoldError(different.site, t("folds.load.unknown_person", id=item)))
            else:
                keys.append((item, item))
        for i, (first, a) in enumerate(keys):
            for second, b in keys[i + 1:]:
                if a == b:
                    errors.append(FoldError(different.site, t("folds.load.different_same", first=first,
                                                              second=second, person=a)))
    return errors
