"""`verso r1-rekey`: the tags a village's repeated numbers take, the sex its godparents' ids need, and the map of the
ids that move (`verso.ru.records.repeats`, `verso.ru.cli.r1_rekey`). The village, its book and its people are
invented."""
from __future__ import annotations

import itertools
from pathlib import Path

import pytest

from verso.ru.cli import r1_rekey
from verso.ru.linters.checks import repeats

HEAD = "from verso.ru.dsl import Gender, Month, birth, birth_month, birth_records, person\n\n"
BOOK = '"ГА Глуповской области", "12", "3", "77", "Заманиловка Нижняя", "Никольская", 1915'


def _village(tmp_path: Path, body: str, *, persons: str | None = None) -> Path:
    village = tmp_path / "Заманиловка Нижняя"
    (village / "1915").mkdir(parents=True)
    (village / "village.toml").write_text("schema = 1\n", encoding="utf-8")
    (village / "1915" / "zn_births_1915.py").write_text(
        HEAD + f"zn_births_1915 = birth_records(\n    {BOOK},\n{body})\n", encoding="utf-8")
    if persons is not None:
        (village / "persons").mkdir()
        (village / "persons" / "folds.py").write_text(persons, encoding="utf-8")
    return village


def _b(number: int, day: int, name: str, sex: str = "MALE", **slots: str) -> str:
    more = "".join(f", {k}={v}" for k, v in slots.items())
    return f"birth({number}, Gender.{sex}, {day}, {day}, child=person({name!r}){more})"


MONTHLY = (f"    *birth_month(Month.JANUARY, {_b(1, 3, 'Иванъ')}),\n"
           f"    *birth_month(Month.FEBRUARY, {_b(1, 4, 'Петръ')}),\n"
           f"    *birth_month(Month.MARCH, {_b(1, 5, 'Савва')}, {_b(2, 6, 'Фома')}),\n")
K = "r1:Заманиловка Нижняя/12-3-77/1915/birth"


def test_tag_repeats_monthly(tmp_path: Path):
    plan = r1_rekey.plan(_village(tmp_path, MONTHLY))
    assert plan.renames == {f"{K}/m1~2": f"{K}/m1~февр", f"{K}/m1~3": f"{K}/m1~март",
                            f"{K}/m1~2/child": f"{K}/m1~февр/child", f"{K}/m1~3/child": f"{K}/m1~март/child"}
    assert [t.tag for t in plan.tags] == ["февр", "март"]


def test_tag_repeats_letters(tmp_path: Path):
    body = f"    *birth_month(Month.MAY, {_b(5, 3, 'Иванъ')}, {_b(5, 7, 'Петръ')}, {_b(5, 9, 'Савва')}),\n"
    plan = r1_rekey.plan(_village(tmp_path, body))
    assert [t.tag for t in plan.tags] == ["b", "c"]
    assert plan.renames[f"{K}/m5~3"] == f"{K}/m5~c"


def test_godparent_roles_renamed_and_sex_written(tmp_path: Path):
    body = (f"    *birth_month(Month.MAY, {_b(3, 3, 'Иванъ', god_parent1='person(\"Марья\")')}),\n"
            f"    *birth_month(Month.MAY, {_b(4, 3, 'Петръ', god_parent1='person(\"Савва\")', god_parent2='person(\"Анна\")')}),\n")
    plan = r1_rekey.plan(_village(tmp_path, body))
    assert [(g.slot, g.sex) for g in plan.genders] == [(1, "FEMALE")]
    assert plan.renames == {f"{K}/m3/godparent1": f"{K}/m3/godmother",
                            f"{K}/m4/godparent1": f"{K}/m4/godfather",
                            f"{K}/m4/godparent2": f"{K}/m4/godmother"}


def test_rekey_writes_the_dsl_and_the_persons(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    persons = ("from verso.core.folds.calls import mention, person\n\n"
               'person("ivan_x",\n'
               f'       mention("{K}/m1~2/child", "иван"),\n'
               f'       mention("{K}/m1/child", "иван"),\n'
               f'       mention("{K}/m3/godparent2", "анна"),\n'
               "       )\n")
    body = MONTHLY + f"    *birth_month(Month.MAY, {_b(3, 3, 'Иванъ', god_parent2='person(\"Анна\")')}),\n"
    village = _village(tmp_path, body, persons=persons)
    assert r1_rekey.main(["--village", str(village), "--write"]) == 0
    dsl = (village / "1915" / "zn_births_1915.py").read_text(encoding="utf-8")
    assert 'tag="февр"' in dsl and 'tag="март"' in dsl and dsl.count("tag=") == 2
    folds = (village / "persons" / "folds.py").read_text(encoding="utf-8")
    assert f'"{K}/m1~февр/child"' in folds and f'"{K}/m1/child"' in folds and f'"{K}/m3/godmother"' in folds
    assert "r1_tags = true" in (village / "village.toml").read_text(encoding="utf-8")
    out = capsys.readouterr().out
    assert f"{K}/m1~2\t{K}/m1~февр" in out.splitlines()


def test_rekey_idempotent(tmp_path: Path):
    village = _village(tmp_path, MONTHLY)
    assert r1_rekey.main(["--village", str(village), "--write"]) == 0
    written = (village / "1915" / "zn_births_1915.py").read_text(encoding="utf-8")
    plan = r1_rekey.plan(village)
    assert (plan.tags, plan.genders, plan.renames) == ([], [], {})
    assert r1_rekey.main(["--village", str(village), "--write"]) == 0
    assert (village / "1915" / "zn_births_1915.py").read_text(encoding="utf-8") == written


def test_without_write_nothing_changes(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    village = _village(tmp_path, MONTHLY)
    before = (village / "1915" / "zn_births_1915.py").read_text(encoding="utf-8")
    assert r1_rekey.main(["--village", str(village)]) == 0
    assert (village / "1915" / "zn_births_1915.py").read_text(encoding="utf-8") == before
    assert "r1_tags" not in (village / "village.toml").read_text(encoding="utf-8")
    assert "февр" in capsys.readouterr().out


def test_after_the_rekey_the_linter_is_clean(tmp_path: Path):
    body = MONTHLY + f"    *birth_month(Month.MAY, {_b(3, 3, 'Иванъ', god_parent1='person(\"Марья\")')}),\n"
    village = _village(tmp_path, body)
    dsl = village / "1915" / "zn_births_1915.py"
    (village / "village.toml").write_text("schema = 1\n\n[records]\nr1_tags = false\n", encoding="utf-8")
    assert r1_rekey.main(["--village", str(village), "--write"]) == 0
    assert (village / "village.toml").read_text(encoding="utf-8") == "schema = 1\n\n[records]\nr1_tags = true\n"
    assert repeats.check_file_structured(dsl) == []


def test_a_record_outside_the_calls_refuses_the_file(tmp_path: Path):
    # A repeat the edit cannot address by its call (the record bound before its set, read out of order): nothing
    # is written.
    village = _village(tmp_path, MONTHLY)
    dsl = village / "1915" / "zn_births_1915.py"
    text = dsl.read_text(encoding="utf-8")
    dsl.write_text(text.replace("zn_births_1915 = birth_records(", f"EXTRA = {_b(1, 9, 'Фома')}\n"
                                "zn_births_1915 = birth_records(", 1)
                   .replace("\n)\n", "\n    *birth_month(Month.MAY, EXTRA),\n)\n"), encoding="utf-8")
    before = dsl.read_text(encoding="utf-8")
    assert r1_rekey.main(["--village", str(village), "--write"]) == 2
    assert dsl.read_text(encoding="utf-8") == before
    assert "r1_tags" not in (village / "village.toml").read_text(encoding="utf-8")


def test_a_file_that_does_not_load_refuses_the_village(tmp_path: Path):
    village = _village(tmp_path, MONTHLY)
    (village / "1915" / "zn_broken_1915.py").write_text("raise RuntimeError('broken')\n", encoding="utf-8")
    before = (village / "1915" / "zn_births_1915.py").read_text(encoding="utf-8")
    assert r1_rekey.main(["--village", str(village), "--write"]) == 2
    assert (village / "1915" / "zn_births_1915.py").read_text(encoding="utf-8") == before
    assert "r1_tags" not in (village / "village.toml").read_text(encoding="utf-8")


def test_after_the_rekey_the_folds_index_names_the_new_ids(tmp_path: Path):
    from verso.core.folds import cache
    from verso.core.pipeline.folds import village_index
    body = f"    *birth_month(Month.MAY, {_b(3, 3, 'Иванъ', god_parent1='person(\"Марья\")')}),\n"
    village = _village(tmp_path, body)
    assert f"{K}/m3/godparent1" in village_index(village)
    cache.write_index_cache(village, village_index(village))
    assert r1_rekey.main(["--village", str(village), "--write"]) == 0
    index = village_index(village)
    assert f"{K}/m3/godmother" in index and f"{K}/m3/godparent1" not in index
    assert cache.stale(village)


def test_a_listed_record_stays_on_geni(tmp_path: Path):
    # An unreviewed record on Geni (its line in unreviewed_on_geni.tsv) that the rekey tags keeps its line, on the
    # call's new fingerprint: the export still admits it.
    from verso.core import ratchet
    from verso.core.pipeline.load import village_modules
    from verso.core.targets.geni.held import LIST_FILE, ON_GENI
    body = MONTHLY.replace("child=person('Петръ'))", "child=person('Петръ'), reviewed=False)")
    village = _village(tmp_path, body)
    dsl = village / "1915" / "zn_births_1915.py"
    prints = ratchet.record_prints(dsl.read_text(encoding="utf-8"))
    held = next(p for p in prints if "reviewed=False" in dsl.read_text(encoding="utf-8").splitlines()[p.line - 1])
    (village / LIST_FILE).write_text(f"# listed\n1915/zn_births_1915.py\t{held.fingerprint}\t{held.label}\n",
                                     encoding="utf-8")

    def admitted() -> list[str]:
        return [str(r.child.name_orig) for _, m in village_modules(village)
                for r in m.zn_births_1915.records if getattr(r, ON_GENI, False)]

    assert admitted() == ["Петръ"]
    assert r1_rekey.main(["--village", str(village), "--write"]) == 0
    assert 'tag="февр"' in dsl.read_text(encoding="utf-8")
    assert admitted() == ["Петръ"]
    assert (village / LIST_FILE).read_text(encoding="utf-8").startswith("# listed\n")


def _nb(day: int, name: str) -> str:
    return f"birth(None, Gender.MALE, {day}, {day}, child=person({name!r}))"


def test_tags_past_z_take_two_letters(tmp_path: Path):
    # A group past 25 repeats: the letters go on as aa, ab, …, passing over a tag the group holds already.
    names = ["Иванъ", "Петръ", "Савва", "Фома", "Лука", "Кузьма"]
    body = "".join(f"    *birth_month(Month.MAY, {_nb(1 + i % 28, names[i % 6])}),\n" for i in range(33))
    body += f"    *birth_month(Month.JUNE, {_nb(2, 'Фома').removesuffix(')')}, tag=\"ab\")),\n"
    village = _village(tmp_path, body)
    tags = [t.tag for t in r1_rekey.plan(village).tags]
    assert tags == [*"bcdefghijklmnopqrstuvwxyz", "aa", "ac", "ad", "ae", "af", "ag", "ah"]
    assert r1_rekey.main(["--village", str(village), "--write"]) == 0
    assert repeats.check_file_structured(village / "1915" / "zn_births_1915.py") == []
    again = r1_rekey.plan(village)
    assert (again.tags, again.set_tags, again.renames) == ([], [], {})


def test_sets_past_z_take_two_letters(tmp_path: Path):
    # A book written in 29 record sets: the sets after the first take b … z, then aa, ab, ac.
    village = _village(tmp_path, f"    {_b(1, 3, 'Иванъ')},\n")
    dsl = village / "1915" / "zn_births_1915.py"
    more = "".join(f"zn_births_1915_{i} = birth_records(\n    {BOOK},\n    {_b(i, 4, 'Петръ')},\n)\n"
                   for i in range(2, 30))
    dsl.write_text(dsl.read_text(encoding="utf-8") + more, encoding="utf-8")
    assert [s.tag for s in r1_rekey.plan(village).set_tags] == [*"bcdefghijklmnopqrstuvwxyz", "aa", "ab", "ac"]
    assert r1_rekey.main(["--village", str(village), "--write"]) == 0
    assert repeats.check_file_structured(dsl) == []
    again = r1_rekey.plan(village)
    assert (again.tags, again.set_tags, again.renames) == ([], [], {})


def test_the_letters_past_z():
    from verso.ru.records.repeats import tag_letters
    seq = list(itertools.islice(tag_letters({"c", "ab"}), 30))
    assert seq[:3] == ["b", "d", "e"] and seq[23:30] == ["z", "aa", "ac", "ad", "ae", "af", "ag"]
    assert list(itertools.islice(tag_letters(set()), 24 + 26 * 26, 26 + 26 * 26)) == ["zz", "aaa"]


def test_a_second_set_of_one_book_is_tagged(tmp_path: Path):
    # Two record sets of one book in a file: the second states a letter, its document's id moves to it, and the
    # records keep one numbering (a 2 in each set is a repeat, tagged as one).
    village = _village(tmp_path, f"    {_b(1, 3, 'Иванъ')},\n")
    dsl = village / "1915" / "zn_births_1915.py"
    dsl.write_text(dsl.read_text(encoding="utf-8") + f"zn_births_1915_b = birth_records(\n    {BOOK},\n"
                   f"    {_b(2, 4, 'Петръ')},\n)\n", encoding="utf-8")
    found = r1_rekey.plan(village)
    assert [s.tag for s in found.set_tags] == ["b"]
    assert found.renames == {f"{K}~2": f"{K}~b"}
    assert r1_rekey.main(["--village", str(village), "--write"]) == 0
    assert dsl.read_text(encoding="utf-8").count('tag="b"') == 1
    assert repeats.check_file_structured(dsl) == []
    again = r1_rekey.plan(village)
    assert (again.tags, again.set_tags, again.renames) == ([], [], {})


@pytest.mark.parametrize(("before", "after"), [
    ("schema = 1\n", "schema = 1\n\n[records]\nr1_tags = true\n"),
    ("schema = 1\n\n[records]\n", "schema = 1\n\n[records]\nr1_tags = true\n"),
    ("schema = 1\n\n[records] # ids\n", "schema = 1\n\n[records] # ids\nr1_tags = true\n"),
    ("schema = 1\n\n[records]\nr1_tags = false\n", "schema = 1\n\n[records]\nr1_tags = true\n"),
    ("[records]\nr1_tags = true\n", "[records]\nr1_tags = true\n"),
])
def test_the_switch(before: str, after: str):
    import tomllib
    assert r1_rekey.switch_on(before) == after
    assert tomllib.loads(after)["records"]["r1_tags"] is True


def test_a_tag_named_twice_refuses_the_village(tmp_path: Path):
    body = (f"    *birth_month(Month.MAY, {_b(5, 3, 'Иванъ')}, {_b(5, 7, 'Петръ', tag=repr('b'))}, "
            f"{_b(5, 9, 'Савва', tag=repr('b'))}),\n")
    village = _village(tmp_path, body)
    assert r1_rekey.main(["--village", str(village), "--write"]) == 2
    assert "r1_tags" not in (village / "village.toml").read_text(encoding="utf-8")


def test_a_reviewed_record_of_the_same_print_takes_no_line(tmp_path: Path):
    # Two calls alike but for `reviewed=` (which no print reads): the line is the unreviewed one's, as `admit`
    # gives it, and stays with it when the rekey tags it — not with the reviewed one standing first.
    from verso.core import ratchet
    from verso.core.pipeline.load import village_modules
    from verso.core.targets.geni.held import LIST_FILE, ON_GENI
    village = _village(tmp_path, f"    {_b(1, 3, 'Иванъ')},\n    {_b(1, 3, 'Иванъ', reviewed='False')},\n")
    dsl = village / "1915" / "zn_births_1915.py"
    first, second = ratchet.record_prints(dsl.read_text(encoding="utf-8"))
    assert first.fingerprint == second.fingerprint
    (village / LIST_FILE).write_text(f"# listed\n1915/zn_births_1915.py\t{second.fingerprint}\t{second.label}\n",
                                     encoding="utf-8")

    def admitted() -> list[bool]:
        return [getattr(r, ON_GENI, False) for _, m in village_modules(village) for r in m.zn_births_1915.records]

    assert admitted() == [False, True]
    assert r1_rekey.main(["--village", str(village), "--write"]) == 0
    assert dsl.read_text(encoding="utf-8").count("tag=") == 1
    assert admitted() == [False, True]
