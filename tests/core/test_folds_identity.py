"""`Identity`: who a persona is, after the folds — a fold's id, the persona's own, or None."""
from __future__ import annotations

import shutil
import time
from pathlib import Path

import pytest

from tests.core.test_folds_load import BOOK, FIXTURE
from verso.core.folds import Different, Folds, Implied, Mention, Person
from verso.core.folds.identity import Identity, emits_derived
from verso.core.folds.index import Entry, IdIndex, RecordEntry
from verso.core.folds.load import load_folds
from verso.core.pipeline.folds import village_identity, village_index


@pytest.fixture
def village(toy_workspace: Path) -> Path:
    target = toy_workspace / FIXTURE.name
    shutil.copytree(FIXTURE, target)
    return target


def test_village_without_folds_is_trivial(village: Path):
    shutil.rmtree(village / "persons")
    identity = village_identity(village)
    persona = f"{BOOK}/1850/note/13/who"
    assert identity.of(persona) == persona and not identity.is_folded(persona)
    assert identity.persons() == () and identity.members(persona) == (persona,)
    assert identity.of(f"{BOOK}/1851/note/6/who") is None          # unreviewed, not admitted


def test_unreviewed_mention_is_dormant(village: Path):
    identity = village_identity(village)
    unreviewed, other = f"{BOOK}/1851/note/6/who", f"{BOOK}/1850/note/12/who"
    assert identity.of(unreviewed) is None
    assert identity.of(other) == "agafja"
    assert identity.members("agafja") == (other, unreviewed)
    assert identity.is_folded(unreviewed)


def test_not_a_person_is_none(village: Path):
    assert village_identity(village).of(f"{BOOK}/1850/note/0/who") is None
    assert village_identity(village).of(f"{BOOK}/1850/note/99/who") is None


def test_apart_is_symmetric(village: Path):
    identity = village_identity(village)
    lone, folded = f"{BOOK}/1850/note/11/who", f"{BOOK}/1851/note/5/who"
    assert identity.apart(lone, "foma_lukich") and identity.apart("foma_lukich", lone)
    assert identity.apart(folded, lone) and identity.apart(lone, folded)     # a folded persona answers as its person
    assert not identity.apart(lone, f"{BOOK}/1850/note/14/who")
    assert not identity.apart("foma_lukich", folded)


def test_partition_joins_a_fold(village: Path):
    parts = village_identity(village).partition()
    assert parts["foma_lukich"] == (f"{BOOK}/1850/note/13/who", f"{BOOK}/1851/note/5/who")
    assert parts["agafja"] == (f"{BOOK}/1850/note/12/who",)


def test_derived_persons_by_target(village: Path):
    record = f"{BOOK}/1850/note/30"
    index = IdIndex({f"{record}/who": Entry("anna", True, True)},
                    {record: RecordEntry(admitted=True, implies={"head": "anna"})})
    head = Person("head", (Implied(record, "head", "anna"),))
    identity = Identity(Folds("v", (head,)), index)
    assert identity.derived("head") and identity.persons(include_derived=False) == ()
    assert identity.implied("head") == head.mentions and identity.members("head") == ()
    assert emits_derived(village, "geni") and emits_derived(village, "familio") and not emits_derived(village, "gedcom")
    (village / "village.toml").write_text('schema = 1\n[export]\nderived_persons = ["gedcom"]\n', encoding="utf-8")
    assert emits_derived(village, "gedcom") and not emits_derived(village, "geni")


def test_load_time_budget(tmp_path: Path):
    """3000 persons of 4 mentions — the largest village's size of today — load and answer within its budget of 91 ms
    (`load_config` + `make_consolidation`), the records' walk aside. The bound is the budget's tenfold: a
    shared runner's noise must not fail it, a load gone quadratic must."""
    personas = {f"{BOOK}/{1800 + i // 1000}/note/{i % 1000}/who": Entry(f"p{i}", True, True) for i in range(12_000)}
    index = IdIndex(personas)
    ids = list(personas)
    (tmp_path / "persons").mkdir()
    lines = ["from verso.core.folds.calls import mention, person", ""]
    for n in range(3000):
        mentions = ", ".join(f'mention("{ids[4 * n + k]}", "p{4 * n + k}")' for k in range(4))
        lines.append(f'person("person_{n}", {mentions})')
    (tmp_path / "persons" / "all.py").write_text("\n".join(lines) + "\n", encoding="utf-8")
    best = float("inf")
    identity = Identity.trivial(index)
    for _ in range(3):
        start = time.perf_counter()
        identity = Identity(load_folds(tmp_path, index), index)
        best = min(best, time.perf_counter() - start)
    assert identity.of(ids[5]) == "person_1"
    assert best < 0.91, f"{best * 1000:.0f} ms"


def test_index_once_for_identity(village: Path):
    index = village_index(village)
    assert village_identity(village, index=index).index is index


def test_different_keeps_persons_apart_by_id():
    index = IdIndex({"r1:V/1-1-1/1850/note/1/who": Entry("a", True, True),
                     "r1:V/1-1-1/1850/note/2/who": Entry("b", True, True)})
    a, b = (Mention(f"r1:V/1-1-1/1850/note/{i}/who", s) for i, s in ((1, "a"), (2, "b")))
    identity = Identity(Folds("v", (Person("pa", (a,)),), (Different((a, b.id)),)), index)
    assert identity.apart("pa", b.id) and identity.apart(b.id, a.id)
