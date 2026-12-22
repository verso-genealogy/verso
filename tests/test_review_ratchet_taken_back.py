"""Records taken back: reviewed until now, unreviewed from this commit, and kept on Geni.

A record a maintainer marks unreviewed after the fact is already on its way to Geni: the base commit
held it reviewed. `--extend` lists those terraform state holds, beside the lines a list has, and
`--base` accepts such a line, since the base source prints its record the same and states it
reviewed (`ratchet.taken_back`). A card is no row of Verso's, and the ratchet lists it apart
(`CallDialect.apart`): the rows' prints stay as they were. A name list's entries share one document,
so they go onto a list all or none.
"""
from __future__ import annotations

import subprocess
import textwrap
from collections.abc import Callable
from pathlib import Path

import pytest

from verso.core import ratchet
from verso.core.pipeline.load import discover_records
from verso.ru.cli import review_ratchet
from verso.ru.dsl.calls import CALLS
from verso.ru.dsl.records.births import BirthRecords
from verso.ru.dsl.records.reviewed import admitted

BIRTHS = '''\
from calendar import Month

from verso.ru.dsl import Gender, birth, birth_month, birth_records, page, person

births = birth_records(
    "ГАВО", "999", "1", "3", "Тестовка", "Покровская", 1887,
    *page("341об",
          *birth_month(Month.JANUARY,
                       birth(1, Gender.FEMALE, 9, 10, child=person("Агафья"),
                             father=person("Петр", "Ивановъ")),
                       birth(2, Gender.MALE, 17, 18, child=person("Иванъ"),
                             father=person("Петр", "Ивановъ")),
                       birth(3, Gender.MALE, 20, 21, child=person("Семенъ"),
                             father=person("Петр", "Ивановъ")),
                       ),
          ),
)
'''

CARDS = '''\
from verso.ru.dsl import EventDate, Month, external_source_records, person, wwi_record

cards = external_source_records(
    "Тестовка",
    wwi_record(person("Иванъ", "Петровъ", "Видимовъ", residence="Тестовка"),
               source_url="https://example.org/cards/101/", rank="рядовой",
               date=EventDate(1915, Month.MAY, 1)),
    wwi_record(person("Петръ", "Ивановъ", "Видимовъ", residence="Тестовка"),
               source_url="https://example.org/cards/102/", rank="рядовой",
               date=EventDate(1915, Month.JUNE, 2)),
)
'''

VOTERS = '''\
from verso.ru.dsl import listed_person, name_list_records, page, person

voters = name_list_records(
    "ГАХО", "7", "8", "9", "Тестовка", 1917,
    *page("1",
          listed_person(1, person("Иванъ", "Петровъ", "Видимовъ"), age=40),
          listed_person(2, person("Марья", "Ивановна", "Видимова"), age=38)),
    document_type="Список избирателей",
)
'''

BIRTH_FILE = "1887/t_births_1887.py"
CARD_FILE = "1915/t_external_sources_1915.py"
LIST_FILE_DSL = "1917/t_name_lists_1917.py"


def _flip(source: str, needle: str) -> str:
    """`needle` (a record call's opening) with `reviewed=False` after its first argument's comma."""
    assert source.count(needle) == 1, needle
    return source.replace(needle, needle + " reviewed=False,")


# ---------------------------------------------------------------- the prints


def test_a_card_is_printed_apart_and_a_rows_file_prints_as_before():
    without = ratchet.CallDialect(calls=CALLS.calls, page_label=CALLS.page_label, sexes=CALLS.sexes,
                                  reading_flags=CALLS.reading_flags)
    assert ratchet.record_prints(BIRTHS) == ratchet.record_prints(BIRTHS, without)
    assert ratchet.apart_prints(BIRTHS) == []
    cards = ratchet.apart_prints(CARDS)
    assert [p.label for p in cards] == ["wwi_record https://example.org/cards/101/",
                                        "wwi_record https://example.org/cards/102/"]
    assert ratchet.apart_prints(CARDS, without) == []


def test_in_one_file_a_row_and_a_card_do_not_print_each_other():
    mixed = BIRTHS + "\n" + CARDS.split("\n\n", 1)[1]
    rows, cards = ratchet.record_prints(mixed), ratchet.apart_prints(mixed)
    row_flipped = _flip(mixed, 'birth(2, Gender.MALE, 17, 18,')
    card_flipped = _flip(mixed, 'source_url="https://example.org/cards/102/",')
    assert ratchet.apart_prints(row_flipped) == cards
    assert ratchet.record_prints(card_flipped) == rows
    edited = mixed.replace('rank="рядовой",\n               date=EventDate(1915, Month.MAY',
                           'rank="ефрейтор",\n               date=EventDate(1915, Month.MAY')
    assert ratchet.record_prints(edited) == rows


def test_a_cards_flag_does_not_count_and_what_it_says_does():
    flipped = _flip(CARDS, 'source_url="https://example.org/cards/101/",')
    assert ratchet.apart_prints(flipped) == ratchet.apart_prints(CARDS)
    edited = CARDS.replace('rank="рядовой",\n               date=EventDate(1915, Month.MAY',
                           'rank="ефрейтор",\n               date=EventDate(1915, Month.MAY')
    before, after = ratchet.apart_prints(CARDS), ratchet.apart_prints(edited)
    assert before[0].fingerprint != after[0].fingerprint
    assert before[1].fingerprint == after[1].fingerprint


@pytest.mark.parametrize(("source", "expected"), [
    # Spliced from outside its set: the set whose flag it takes is not around it in the source.
    ('[death(1)]\ny = death_records(1, *x, reviewed=False)', [None]),
    ('page("1", birth(1), reviewed=False)', [None]),
    ('birth_records(1, page("1", birth(1, reviewed=False)))', [False]),
    ('birth_records(1, page("1", birth(1)), reviewed=False)', [False]),
    ('birth_records(1, page("1", birth(1), reviewed=False), reviewed=True)', [False]),
    ('birth_records(1, page("1", birth(1, reviewed=True), reviewed=False))', [True]),
    ('birth_records(1, page("1", birth(1, reviewed=None)), reviewed=False)', [False]),
    ('birth_records(1, page("1", birth(1)))', [True]),
    ('birth_records(1, page("1", birth(1)), **FLAGS)', [None]),
    ('birth_records(1, page("1", birth(1, reviewed=HELD)))', [None]),
    ('external_source_records("Т", wwi_record(person("И"), source_url="u", reviewed=False))', [False]),
])
def test_the_stated_flag_is_read_innermost_first_and_only_as_a_literal(source, expected):
    assert [flag for _, flag in ratchet.stated_flags(f"x = {source}\n")] == expected


def test_taken_back_takes_a_line_per_base_record_stated_reviewed():
    lines = [ratchet.Entry("a.py", "f1", "birth 1"), ratchet.Entry("a.py", "f1", "birth 1"),
             ratchet.Entry("a.py", "f2", "birth 2"), ratchet.Entry("b.py", "f1", "birth 1")]
    assert ratchet.taken_back(lines, {"a.py": ["f1", "f2"]}) == [lines[0], lines[2]]


# ---------------------------------------------------------------- a village


class Village:
    """A village written to disk and committed: births, cards and a name list, all reviewed at first."""

    def __init__(self, root: Path, *, tree: bool = True) -> None:
        self.root = root
        self.dir = root / "Тестовка"
        for rel, text in ((BIRTH_FILE, BIRTHS), (CARD_FILE, CARDS), (LIST_FILE_DSL, VOTERS)):
            (self.dir / rel).parent.mkdir(parents=True, exist_ok=True)
            (self.dir / rel).write_text(text, encoding="utf-8")
        if tree:
            (self.dir / "terraform" / "geni").mkdir(parents=True)
        self.git("init", "-q")
        self.git("-c", "user.name=t", "-c", "user.email=t@example.org", "commit", "-q", "--allow-empty", "-m", "0")
        self.commit("base")

    def git(self, *args: str) -> str:
        return subprocess.run(["git", *args], cwd=self.root, check=True, capture_output=True, text=True).stdout

    def commit(self, message: str) -> None:
        self.git("add", "-A")
        self.git("-c", "user.name=t", "-c", "user.email=t@example.org", "commit", "-q", "-m", message)

    def edit(self, rel: str, change: Callable[[str], str]) -> None:
        path = self.dir / rel
        path.write_text(change(path.read_text(encoding="utf-8")), encoding="utf-8")

    def ratchet(self, *args: str) -> int:
        return review_ratchet.main(["--village", "Тестовка", *args])

    def report(self, *args: str) -> list[dict[str, str]]:
        out = self.root / "report.tsv"
        self.ratchet("--extend", "--dry-run", "--report", str(out), *args)
        head, *rows = out.read_text(encoding="utf-8").splitlines()
        return [dict(zip(head.split("\t"), row.split("\t"), strict=True)) for row in rows]

    def state(self, *documents: str) -> str:
        path = self.root / "state.txt"
        path.write_text("".join(f"geni_document.{d}\n" for d in documents)
                        + "geni_profile.someone_else\n", encoding="utf-8")
        return str(path)

    def listed(self) -> list[ratchet.Entry]:
        return ratchet.read_list(self.dir / ratchet.LIST_FILE)

    def admitted(self) -> dict[str, list[bool]]:
        out: dict[str, list[bool]] = {}
        for path, _, records in discover_records(str(self.dir)):
            items = getattr(records, "records", None) or getattr(records, "entries", None) or []
            out.setdefault(path.relative_to(self.dir).as_posix(), []).extend(admitted(r) for r in items)
        return out


@pytest.fixture()
def village(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Village:
    monkeypatch.chdir(tmp_path)
    return Village(tmp_path)


def _take_back(v: Village) -> None:
    """Birth 2, card 102 and the whole name list marked unreviewed — the flip of one data PR."""
    v.edit(BIRTH_FILE, lambda s: _flip(s, 'birth(2, Gender.MALE, 17, 18,'))
    v.edit(CARD_FILE, lambda s: _flip(s, 'source_url="https://example.org/cards/102/",'))
    v.edit(LIST_FILE_DSL, lambda s: s.replace('document_type="Список избирателей",', 'document_type="Список избирателей", reviewed=False,'))


def test_a_listed_card_is_admitted_and_an_unlisted_one_held(village: Village):
    _take_back(village)
    assert village.admitted()[CARD_FILE] == [True, False]
    card = ratchet.apart_prints((village.dir / CARD_FILE).read_text(encoding="utf-8"))[1]
    (village.dir / ratchet.LIST_FILE).write_text(
        ratchet.format_list([ratchet.Entry(CARD_FILE, card.fingerprint, card.label)]), encoding="utf-8")
    assert village.admitted()[CARD_FILE] == [True, True]
    assert village.ratchet() == 0


def test_every_record_names_its_document_and_the_lists_is_shared(village: Village):
    _take_back(village)
    rows = {r["label"]: r for r in village.report("--state-file", village.state())}
    assert set(rows) == {"birth 2 м, л. 341об", "wwi_record https://example.org/cards/102/",
                         "listed_person 1, л. 1", "listed_person 2, л. 1"}
    assert all(r["document"] for r in rows.values())
    assert rows["listed_person 1, л. 1"]["document"] == rows["listed_person 2, л. 1"]["document"]
    assert {r["decision"] for r in rows.values()} == {"held: not in state"}


def test_extend_lists_what_state_holds_and_keeps_the_lines_it_has(village: Village):
    _take_back(village)
    docs = {r["label"]: r["document"] for r in village.report("--state-file", village.state())}
    first = ratchet.record_prints(BIRTHS)[0]
    kept = ratchet.Entry(BIRTH_FILE, first.fingerprint, first.label)
    (village.dir / ratchet.LIST_FILE).write_text(ratchet.format_list([kept], "# ours\n"), encoding="utf-8")
    state = village.state(docs["birth 2 м, л. 341об"], docs["wwi_record https://example.org/cards/102/"],
                          docs["listed_person 1, л. 1"])
    assert village.ratchet("--extend", "--state-file", state) == 0
    text = (village.dir / ratchet.LIST_FILE).read_text(encoding="utf-8")
    assert text.startswith("# ours\n")
    assert [e.label for e in village.listed()] == [
        "birth 1 ж, л. 341об", "birth 2 м, л. 341об", "wwi_record https://example.org/cards/102/",
        "listed_person 1, л. 1", "listed_person 2, л. 1"]
    assert village.admitted() == {BIRTH_FILE: [True, True, True], CARD_FILE: [True, True],
                                  LIST_FILE_DSL: [True, True]}


def test_extend_narrowed_to_the_records_named(village: Village):
    _take_back(village)
    rows = village.report("--state-file", village.state())
    docs = [r["document"] for r in rows]
    wanted = village.root / "flip.tsv"
    birth = next(r for r in rows if r["label"].startswith("birth"))
    wanted.write_text(f"r1_id\tnote\n{birth['r1_id']}\tthe owner's\n", encoding="utf-8")
    assert village.ratchet("--extend", "--records", str(wanted), "--state-file", village.state(*docs)) == 0
    assert [e.label for e in village.listed()] == ["birth 2 м, л. 341об"]


def _birth_id(v: Village, n: int) -> str:
    from verso.core.records.ids import RecordIds
    ids = RecordIds.for_village(v.dir)
    for _path, _, records in discover_records(str(v.dir), ids=ids):
        if isinstance(records, BirthRecords):
            return ids(records.records[n - 1])
    raise AssertionError("no births")


def test_extend_refuses_a_record_named_that_is_not_taken_back(village: Village):
    wanted = village.root / "flip.tsv"
    wanted.write_text(f"{_birth_id(village, 1)}\n", encoding="utf-8")    # reviewed still
    assert village.ratchet("--extend", "--records", str(wanted), "--state-file", village.state()) == 1
    assert not (village.dir / ratchet.LIST_FILE).exists()


def test_extend_skips_the_ids_of_another_village(village: Village, capsys: pytest.CaptureFixture[str]):
    _take_back(village)
    docs = [r["document"] for r in village.report("--state-file", village.state())]
    wanted = village.root / "flip.tsv"
    wanted.write_text(f"{_birth_id(village, 2)}\nr1:Заречье/1-2-3/1887/birth/m1\n", encoding="utf-8")
    capsys.readouterr()
    assert village.ratchet("--extend", "--records", str(wanted), "--state-file", village.state(*docs)) == 0
    assert [e.label for e in village.listed()] == ["birth 2 м, л. 341об"]
    assert "\n  1 " in capsys.readouterr().out          # one id skipped, in whichever language


def test_dry_run_writes_no_list(village: Village):
    _take_back(village)
    docs = [r["document"] for r in village.report("--state-file", village.state())]
    assert village.ratchet("--extend", "--dry-run", "--state-file", village.state(*docs)) == 0
    assert not (village.dir / ratchet.LIST_FILE).exists()


def test_a_village_without_a_tree_lists_the_records_named(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.chdir(tmp_path)
    v = Village(tmp_path, tree=False)
    _take_back(v)
    assert v.ratchet("--extend") == 2
    birth = next(r for r in v.report("--state-file", v.state()) if r["label"].startswith("birth"))
    wanted = tmp_path / "flip.tsv"
    wanted.write_text(f"{birth['r1_id']}\n", encoding="utf-8")
    assert v.ratchet("--extend", "--records", str(wanted)) == 0
    assert [e.label for e in v.listed()] == ["birth 2 м, л. 341об"]


# ---------------------------------------------------------------- --base


def _extended(v: Village) -> None:
    """A list with one line committed first, then the flip and its lines in a second commit."""
    first = ratchet.record_prints(BIRTHS)[0]
    v.edit(BIRTH_FILE, lambda s: _flip(s, 'birth(1, Gender.FEMALE, 9, 10,'))
    (v.dir / ratchet.LIST_FILE).write_text(
        ratchet.format_list([ratchet.Entry(BIRTH_FILE, first.fingerprint, first.label)]), encoding="utf-8")
    v.commit("a list")
    _take_back(v)
    docs = [r["document"] for r in v.report("--state-file", v.state())]
    assert v.ratchet("--extend", "--state-file", v.state(*docs)) == 0


def test_base_accepts_the_lines_of_records_taken_back(village: Village):
    _extended(village)
    assert len(village.listed()) == 5
    assert village.ratchet("--base", "HEAD") == 0


def test_base_refuses_a_line_of_a_record_it_already_held(village: Village):
    _extended(village)
    village.commit("the flip")
    village.edit(BIRTH_FILE, lambda s: _flip(s, 'birth(3, Gender.MALE, 20, 21,'))
    village.commit("another held record")
    third = next(p for p in ratchet.record_prints((village.dir / BIRTH_FILE).read_text(encoding="utf-8"))
                 if p.label.startswith("birth 3"))
    entries = [*village.listed(), ratchet.Entry(BIRTH_FILE, third.fingerprint, third.label)]
    (village.dir / ratchet.LIST_FILE).write_text(ratchet.format_list(entries), encoding="utf-8")
    assert village.ratchet("--base", "HEAD") == 1


def test_base_refuses_a_record_edited_as_it_was_taken_back(village: Village, capsys: pytest.CaptureFixture[str]):
    _extended(village)
    village.edit(BIRTH_FILE, lambda s: s.replace('child=person("Иванъ")', 'child=person("Іоаннъ")'))
    second = next(p for p in ratchet.record_prints((village.dir / BIRTH_FILE).read_text(encoding="utf-8"))
                  if p.label.startswith("birth 2"))
    entries = [e for e in village.listed() if not e.label.startswith("birth 2")]
    entries.append(ratchet.Entry(BIRTH_FILE, second.fingerprint, second.label))
    (village.dir / ratchet.LIST_FILE).write_text(ratchet.format_list(entries), encoding="utf-8")
    assert village.ratchet("--base", "HEAD") == 1
    assert "birth 2 м" in capsys.readouterr().out


def test_the_check_reads_a_listed_card_as_a_row(village: Village):
    _extended(village)
    village.edit(CARD_FILE, lambda s: s.replace('"Петръ", "Ивановъ", "Видимовъ"', '"Петръ", "Ивановъ", "Видимов"'))
    assert [f.kind for f in review_ratchet.village_findings(village.dir)] == ["changed"]
    assert village.ratchet("--rebind", CARD_FILE) == 0
    assert review_ratchet.village_findings(village.dir) == []


def test_fixture_texts_are_whole_files():
    for text in (BIRTHS, CARDS, VOTERS):
        compile(textwrap.dedent(text), "<fixture>", "exec")


# ---------------------------------------------------------------- what the review of the change found


def test_state_on_r1_addresses_names_a_document_by_its_record(village: Village):
    # A village on r1 addresses keeps `geni_document.d["r1:…"]` in state: the record's id, the list's set id.
    _take_back(village)
    rows = village.report("--state-file", village.state())
    birth = next(r for r in rows if r["label"].startswith("birth"))
    state = village.root / "state.txt"
    state.write_text(f'geni_document.d["{birth["r1_id"]}"]\n', encoding="utf-8")
    decided = {r["label"]: r["decision"] for r in village.report("--state-file", str(state))}
    assert decided["birth 2 м, л. 341об"] == "listed"
    assert decided["wwi_record https://example.org/cards/102/"] == "held: not in state"


def test_naming_part_of_a_name_list_is_refused(village: Village):
    _take_back(village)
    rows = village.report("--state-file", village.state())
    entry = next(r for r in rows if r["label"].startswith("listed_person 1"))
    wanted = village.root / "flip.tsv"
    wanted.write_text(f"{entry['r1_id']}\n", encoding="utf-8")
    assert village.ratchet("--extend", "--records", str(wanted), "--state-file", village.state(entry["document"])) == 1
    assert not (village.dir / ratchet.LIST_FILE).exists()


def test_a_second_run_over_the_same_records_is_quiet(village: Village):
    _take_back(village)
    rows = village.report("--state-file", village.state())
    wanted = village.root / "flip.tsv"
    wanted.write_text("".join(f"{r['r1_id']}\n" for r in rows), encoding="utf-8")
    state = village.state(*(r["document"] for r in rows))
    assert village.ratchet("--extend", "--records", str(wanted), "--state-file", state) == 0
    before = (village.dir / ratchet.LIST_FILE).read_text(encoding="utf-8")
    assert village.ratchet("--extend", "--records", str(wanted), "--state-file", state) == 0
    assert (village.dir / ratchet.LIST_FILE).read_text(encoding="utf-8") == before


def test_a_document_name_two_records_mint_is_held(village: Village):
    # Two births of one name and number in two files mint one document name; the module renames the later one
    # `…_2`, and which of the two state holds cannot be told from the name.
    twin = BIRTHS.replace('"Тестовка", "Покровская", 1887', '"Тестовка", "Покровская", 1887, tag="b"')
    (village.dir / "1887" / "t_other_births_1887.py").write_text(
        _flip(twin, 'birth(2, Gender.MALE, 17, 18,'), encoding="utf-8")
    village.edit(BIRTH_FILE, lambda s: _flip(s, 'birth(2, Gender.MALE, 17, 18,'))
    rows = village.report("--state-file", village.state())
    docs = {r["document"] for r in rows}
    assert len(rows) == 2 and len(docs) == 1
    decided = [r["decision"] for r in village.report("--state-file", village.state(*docs))]
    assert decided == ["held: document name shared with another record"] * 2


def test_cards_that_cannot_be_paired_leave_the_rows_paired(village: Village):
    mixed = _flip(BIRTHS, 'birth(1, Gender.FEMALE, 9, 10,') + textwrap.dedent('''
        from verso.ru.dsl import external_source_records, wwi_record

        cards = external_source_records("Тестовка", *[
            wwi_record(person("Иванъ"), source_url=f"https://example.org/cards/{n}/") for n in (201, 202)])
    ''')
    (village.dir / BIRTH_FILE).write_text(mixed, encoding="utf-8")
    first = ratchet.record_prints(mixed)[0]
    (village.dir / ratchet.LIST_FILE).write_text(
        ratchet.format_list([ratchet.Entry(BIRTH_FILE, first.fingerprint, first.label)]), encoding="utf-8")
    assert village.admitted()[BIRTH_FILE] == [True, True, True, True, True]   # three births, two cards
    assert review_ratchet.village_findings(village.dir) == []


def test_a_village_without_a_tree_may_list_part_of_a_name_list(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.chdir(tmp_path)
    v = Village(tmp_path, tree=False)
    _take_back(v)
    entry = next(r for r in v.report("--state-file", v.state()) if r["label"].startswith("listed_person 1"))
    wanted = tmp_path / "flip.tsv"
    wanted.write_text(f"{entry['r1_id']}\n", encoding="utf-8")
    assert v.ratchet("--extend", "--records", str(wanted)) == 0
    assert [e.label for e in v.listed()] == ["listed_person 1, л. 1"]


# ---------------------------------------------------------------- what the second review found


def test_on_r1_addresses_each_record_answers_for_its_own_document(village: Village):
    # Two documents of one res_name have two keys: the one state holds lists its record alone.
    twin = BIRTHS.replace('"Тестовка", "Покровская", 1887', '"Тестовка", "Покровская", 1887, tag="b"')
    (village.dir / "1887" / "t_other_births_1887.py").write_text(
        _flip(twin, 'birth(2, Gender.MALE, 17, 18,'), encoding="utf-8")
    village.edit(BIRTH_FILE, lambda s: _flip(s, 'birth(2, Gender.MALE, 17, 18,'))
    rows = village.report("--state-file", village.state())
    assert len({r["document"] for r in rows}) == 1 and len({r["r1_id"] for r in rows}) == 2
    state = village.root / "state.txt"
    state.write_text(f'geni_document.d["{rows[0]["r1_id"]}"]\n', encoding="utf-8")
    decided = {r["r1_id"]: r["decision"] for r in village.report("--state-file", str(state))}
    assert decided == {rows[0]["r1_id"]: "listed", rows[1]["r1_id"]: "held: not in state"}


def test_unreviewed_cards_that_cannot_be_paired_are_named(village: Village, capsys: pytest.CaptureFixture[str]):
    (village.dir / CARD_FILE).write_text(textwrap.dedent('''\
        from verso.ru.dsl import external_source_records, person, wwi_record

        cards = external_source_records("Тестовка", *[
            wwi_record(person("Иванъ"), source_url=f"https://example.org/cards/{n}/", reviewed=False)
            for n in (201, 202)])
    '''), encoding="utf-8")
    capsys.readouterr()
    village.report("--state-file", village.state())
    assert CARD_FILE in capsys.readouterr().err


def test_a_row_and_a_card_in_one_wrapper_do_not_print_each_other():
    both = textwrap.dedent('''\
        x = death_records("Т", 1915,
            death(1, Gender.MALE, 5, 6, deceased=person("Ѳома"), age=40),
            wwi_record(person("Иванъ"), source_url="https://example.org/cards/301/", rank="рядовой"))
    ''')
    rows, cards = ratchet.record_prints(both), ratchet.apart_prints(both)
    assert ratchet.apart_prints(_flip(both, 'deceased=person("Ѳома"),')) == cards
    assert ratchet.record_prints(_flip(both, 'source_url="https://example.org/cards/301/",')) == rows


# ---------------------------------------------------------------- Familio's list


def _profiles_of_birth(v: Village, n: int) -> set[str]:
    """The canonicals the births' record `n` folds its people into, as the Familio state would name its kin."""
    from verso.core.records.ids import RecordIds
    from verso.ru.pipeline.translate import translate_village
    seen: list[tuple[str, object, ratchet.RecordPrint]] = []
    gen, _ = translate_village(v.dir, admit_all_unreviewed=True, seen=seen, ids=RecordIds.for_village(v.dir))
    record = next(r for f, r, p in seen if f == BIRTH_FILE and p.label.startswith(f"birth {n} "))
    return {gen.resolve_canonical(name) for person in review_ratchet._people(record, set())
            if (name := gen.profile_minted_for(person)) is not None}


def _familio_state(v: Village, kin: set[str]) -> str:
    path = v.root / "familio-state.txt"
    path.write_text("".join(f"familio_person.{k}\n" for k in sorted(kin)), encoding="utf-8")
    return str(path)


def test_familios_list_admits_its_records_to_familios_translation_alone(village: Village):
    village.edit(BIRTH_FILE, lambda s: _flip(s, 'birth(2, Gender.MALE, 17, 18,'))
    second = ratchet.record_prints((village.dir / BIRTH_FILE).read_text(encoding="utf-8"))[1]
    (village.dir / ratchet.FAMILIO.file).write_text(
        ratchet.format_list([ratchet.Entry(BIRTH_FILE, second.fingerprint, second.label)], ratchet.FAMILIO.header),
        encoding="utf-8")

    def births(lists: tuple[str, ...]) -> list[bool]:
        for path, _, records in discover_records(str(village.dir), lists=lists):
            if path.name == Path(BIRTH_FILE).name:
                assert isinstance(records, BirthRecords)
                return [admitted(r) for r in records.records]
        raise AssertionError("no births")
    assert births(("geni",)) == [True, False, True]
    assert births(("geni", "familio")) == [True, True, True]
    assert village.ratchet() == 0


def test_extend_lists_on_familio_what_names_a_kin_familio_holds(village: Village):
    village.edit(BIRTH_FILE, lambda s: _flip(_flip(s, 'birth(2, Gender.MALE, 17, 18,'), 'birth(3, Gender.MALE, 20, 21,'))
    kin = _profiles_of_birth(village, 2) - _profiles_of_birth(village, 3)
    assert kin
    state = _familio_state(village, kin)
    assert village.ratchet("--target", "familio", "--extend", "--state-file", state) == 2       # names no records
    assert village.ratchet("--target", "familio", "--seed", "--state-file", state) == 2
    wanted = village.root / "flip.tsv"
    wanted.write_text(f"{_birth_id(village, 2)}\n{_birth_id(village, 3)}\n", encoding="utf-8")
    assert village.ratchet("--target", "familio", "--extend", "--records", str(wanted), "--state-file", state) == 0
    assert [e.label for e in ratchet.read_list(village.dir / ratchet.FAMILIO.file)] == ["birth 2 м, л. 341об"]
    assert (village.dir / ratchet.FAMILIO.file).read_text(encoding="utf-8").startswith(ratchet.FAMILIO.header)
    assert not (village.dir / ratchet.LIST_FILE).exists()


def test_a_new_familio_list_takes_only_records_taken_back(village: Village):
    village.edit(BIRTH_FILE, lambda s: _flip(s, 'birth(3, Gender.MALE, 20, 21,'))
    village.commit("birth 3 held before")
    village.edit(BIRTH_FILE, lambda s: _flip(s, 'birth(2, Gender.MALE, 17, 18,'))
    prints = ratchet.record_prints((village.dir / BIRTH_FILE).read_text(encoding="utf-8"))
    path = village.dir / ratchet.FAMILIO.file
    path.write_text(ratchet.format_list([ratchet.Entry(BIRTH_FILE, prints[1].fingerprint, prints[1].label)],
                                        ratchet.FAMILIO.header), encoding="utf-8")
    assert village.ratchet("--base", "HEAD") == 0                      # birth 2: reviewed at HEAD
    path.write_text(ratchet.format_list([ratchet.Entry(BIRTH_FILE, p.fingerprint, p.label) for p in prints[1:]],
                                        ratchet.FAMILIO.header), encoding="utf-8")
    assert village.ratchet("--base", "HEAD") == 1                      # birth 3: held at HEAD already


def test_a_review_strikes_the_record_off_every_list(tmp_path: Path):
    entry = ratchet.Entry("1900/a.py", "f1", "birth 1")
    for held in ratchet.HELD_LISTS.values():
        (tmp_path / held.file).write_text(ratchet.format_list([entry], held.header), encoding="utf-8")
    ratchet.strike(tmp_path, "1900/a.py", "f1")
    assert all(ratchet.read_list(tmp_path / h.file) == [] for h in ratchet.HELD_LISTS.values())
    assert (tmp_path / ratchet.FAMILIO.file).read_text(encoding="utf-8") == ratchet.FAMILIO.header


def test_a_record_a_fold_rests_on_is_in_a_fold():
    from verso.ru.domain import person

    class Gen:
        """What `folded_into` asks of the translation: who minted what, and where each name folds."""
        def __init__(self, minted: dict[int, str], moves: dict[str, str], sources: dict[str, list[str]]):
            self.minted, self.moves, self.sources = minted, moves, sources

        def profile_minted_for(self, p: object) -> str | None:
            return self.minted.get(id(p))

        def resolve_canonical(self, name: str) -> str:
            return self.moves.get(name, name)

        def fold_sources(self, canonical: str) -> list[str]:
            return self.sources.get(canonical, [])

    class Record:
        def __init__(self, *people: object):
            self.people = list(people)

    a, b, c = person("Иванъ"), person("Петръ"), person("Марья")
    gen = Gen({id(a): "a_1", id(b): "b_1", id(c): "c_1"}, {"a_1": "a"}, {"b_1": ["b_2"]})
    assert review_ratchet.folded_into(gen, Record(a)) == "a"          # folded into another
    assert review_ratchet.folded_into(gen, Record(b)) == "b_1"        # the keeper others fold into
    assert review_ratchet.folded_into(gen, Record(c)) is None         # in no fold


def test_the_folds_of_a_village_with_a_geni_tree_read_genis_list_alone(tmp_path: Path):
    (tmp_path / ratchet.FAMILIO.file).write_text(ratchet.FAMILIO.header, encoding="utf-8")
    assert ratchet.village_lists(tmp_path) == ("geni", "familio")
    (tmp_path / "terraform" / "geni").mkdir(parents=True)
    assert ratchet.village_lists(tmp_path) == ("geni",)
