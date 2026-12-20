"""The load of a village's `persons/*.py` against its records: resolution, slugs, uniqueness, `different`.

The village is invented (`tests/fixtures/folds/Тихие Ключи`, a toy book with a space in its name), copied into the
toy workspace, so a test may insert a record or write a fold file of its own."""
from __future__ import annotations

import shutil
import textwrap
from pathlib import Path

import pytest

from verso.core import i18n
from verso.core.folds import FoldErrors, Folds, Implied, Mention, Person, Site
from verso.core.folds.index import Entry, IdIndex, RecordEntry, build_index
from verso.core.folds.load import check_folds, load_folds
from verso.core.pipeline.load import village_modules
from verso.core.records.encode import encode_record
from verso.core.records.ids import RecordIds, walk

FIXTURE = Path(__file__).parents[1] / "fixtures" / "folds" / "Тихие Ключи"
BOOK = "r1:Тихие Ключи/7-1-12"


@pytest.fixture
def village(toy_workspace: Path) -> Path:
    target = toy_workspace / FIXTURE.name
    shutil.copytree(FIXTURE, target)
    return target


def index_of(village: Path) -> IdIndex:
    return build_index([vars(module) for _, module in village_modules(village)])


def write(village: Path, name: str, text: str) -> None:
    head, _, body = text.partition("\n")
    (village / "persons" / name).write_text(head + "\n" + textwrap.dedent(body), encoding="utf-8")


HEAD = "from verso.core.folds.calls import different, mention, person\n"


def errors_of(village: Path) -> list[str]:
    with pytest.raises(FoldErrors) as caught:
        load_folds(village, index_of(village))
    return [str(e) for e in caught.value.errors]


def test_fixture_loads(village: Path):
    folds = load_folds(village, index_of(village))
    assert folds.village == "Тихие Ключи"
    assert [p.id for p in folds.persons] == ["foma_lukich", "agafja"]
    first = folds.persons[0].mentions[0]
    assert isinstance(first, Mention) and first.site == Site("persons/lukich.py", 5)
    assert folds.persons[0].site == Site("persons/lukich.py", 4)
    assert folds.different[0].site == Site("persons/lukich.py", 14)


def test_loads_from_path_with_space(village: Path):
    assert " " in str(village) and len(load_folds(village, index_of(village)).persons) == 2


def test_index_names_personas_as_the_records_json(village: Path):
    index = index_of(village)
    for _, module in village_modules(village):
        ids = RecordIds()
        ids.walk(vars(module))
        for record_set, record in walk(vars(module)):
            node = encode_record(record, ids(record), record_set=record_set)
            assert {p["id"] for p in node["persons"]} <= set(index)   # type: ignore[index, union-attr]
    entry = index[f"{BOOK}/1850/note/12/who"]
    assert entry == Entry(slug="агафья_пахомовна", admitted=True, person=True)
    assert not index[f"{BOOK}/1851/note/6/who"].admitted
    assert not index[f"{BOOK}/1850/note/0/who"].person


def test_unknown_mention_fails_with_site(village: Path):
    write(village, "brjukvin.py", HEAD + """
        # a mistyped number

        person("savva",
               mention("r1:Тихие Ключи/7-1-12/1850/note/41/who", "савва_кузьмич"))
        """)
    found = errors_of(village)
    assert len(found) == 1
    assert found[0].startswith("persons/brjukvin.py:6: no such persona: r1:Тихие Ключи/7-1-12/1850/note/41/who; nearest: ")
    nearest = found[0].split("nearest: ")[1].split(", ")
    assert 1 <= len(nearest) <= 3 and all(n.startswith(f"{BOOK}/1850/") for n in nearest)


def test_mention_in_two_files_is_refused(village: Path):
    write(village, "again.py", HEAD + """
        person("foma_again", mention("r1:Тихие Ключи/7-1-12/1851/note/5/who", "фома_лукич"))
        """)
    found = errors_of(village)
    assert found == ["persons/lukich.py:6: r1:Тихие Ключи/7-1-12/1851/note/5/who is already in person foma_again "
                     "(persons/again.py:3)"]


def test_person_id_twice_is_refused(village: Path):
    write(village, "again.py", HEAD + """
        person("agafja", mention("r1:Тихие Ключи/7-1-12/1850/note/14/who", "савва_кузьмич"))
        """)
    assert errors_of(village) == ["persons/lukich.py:9: person agafja is already written at persons/again.py:3"]


def test_shift_fails_on_slug(village: Path):
    """A repeat of number 13 read in before the folded one: the folded `13` becomes `13~2`, and `13` now names
    the inserted persona. The load names the slug written and the slug found, and never follows the shift."""
    book = village / "1850" / "book_notes_1850.py"
    text = book.read_text(encoding="utf-8")
    book.write_text(text.replace('note(12, who("Агафья Пахомовна")),',
                                 'note(12, who("Агафья Пахомовна")),\n             note(13, who("Савва Кузьмич")),'),
                    encoding="utf-8")
    found = errors_of(village)
    assert found == ["persons/lukich.py:5: stale slug: r1:Тихие Ключи/7-1-12/1850/note/13/who is written «фома_лукич», "
                     "the record gives «савва_кузьмич» — verso folds-repin"]


def test_stale_slug_message(village: Path):
    book = village / "1851" / "book_notes_1851.py"
    book.write_text(book.read_text(encoding="utf-8").replace("Фома Лукич", "Хома Лукич"), encoding="utf-8")
    with i18n.use("ru"):
        found = errors_of(village)
    assert len(found) == 1 and "метка устарела" in found[0] and "хома_лукич" in found[0]


def _relative_index(slugs: list[str]) -> IdIndex:
    record = f"{BOOK}/1850/note/20"
    return IdIndex({f"{record}/relative{i}": Entry(s, True, True) for i, s in enumerate(slugs, 1)})


def test_relative_shift_fails_on_slug():
    """A relative inserted before a folded `relative2`: `relative2` now names the inserted one."""
    folded = Mention(f"{BOOK}/1850/note/20/relative2", "kuzma", Site("persons/a.py", 3))
    folds = Folds("v", (Person("kuzma", (folded,)),))
    assert check_folds(folds, _relative_index(["anna", "kuzma"])) == []
    [error] = check_folds(folds, _relative_index(["anna", "ilja", "kuzma"]))
    assert "«kuzma»" in str(error) and "«ilja»" in str(error)


def test_member_shift_fails_on_slug():
    """A roll's member by number: a member numbered anew names another member, and the slug says so."""
    record = f"{BOOK}/1850/note/21"
    folded = Mention(f"{record}/member3", "petr", Site("persons/a.py", 3))
    folds = Folds("v", (Person("petr", (folded,)),))
    index = IdIndex({f"{record}/member3": Entry("semen", True, True), f"{record}/member4": Entry("petr", True, True)})
    [error] = check_folds(folds, index)
    assert error.site == Site("persons/a.py", 3) and "«semen»" in str(error)


def test_different_inside_one_person_fails(village: Path):
    write(village, "zz.py", HEAD + """
        different(mention("r1:Тихие Ключи/7-1-12/1850/note/13/who", "фома_лукич"),
                  mention("r1:Тихие Ключи/7-1-12/1851/note/5/who", "фома_лукич"))
        different("foma_lukich", "nobody")
        """)
    found = errors_of(village)
    assert found == [
        "persons/zz.py:3: different: r1:Тихие Ключи/7-1-12/1850/note/13/who and r1:Тихие Ключи/7-1-12/1851/note/5/who "
        "are one person, foma_lukich",
        "persons/zz.py:5: different: no such person: nobody"]


def test_errors_of_several_files_come_together_sorted(village: Path):
    write(village, "a.py", HEAD + 'person("x", mention("r1:Тихие Ключи/7-1-12/1850/note/14/who", "савва"))\n')
    write(village, "b.py", HEAD + 'person("y", mention("r0:x", "y"))\n')
    write(village, "c.py", HEAD + 'person("z", mention("r1:Тихие Ключи/7-1-12/1850/note/14/who", "савва_кузьмич")\n')
    found = errors_of(village)
    assert [f.split(":")[0] + ":" + f.split(":")[1] for f in found] == ["persons/a.py:2", "persons/b.py:2", "persons/c.py:2"]
    assert "stale slug" in found[0] and "rule r1" in found[1] and "does not load" in found[2]


def test_implied_mentions_are_checked_against_the_record():
    record = f"{BOOK}/1850/note/30"
    index = IdIndex({f"{record}/who": Entry("anna", True, True)},
                    {record: RecordEntry(admitted=True, implies={"head": "anna"})})
    good = Person("head30", (Implied(record, "head", "anna", Site("p.py", 1)),))
    assert check_folds(Folds("v", (good,)), index) == []
    stale = Person("h", (Implied(record, "head", "ivan", Site("p.py", 2)),))
    other = Person("i", (Implied(record, "father", "anna", Site("p.py", 3)),))
    twice = Person("j", (Implied(record, "head", "anna", Site("p.py", 4)),))
    nowhere = Person("k", (Implied(f"{BOOK}/1850/note/31", "head", "anna", Site("p.py", 5)),))
    found = [str(e) for e in check_folds(Folds("v", (good, stale, other, twice, nowhere)), index)]
    assert found[0].startswith("p.py:2: stale pin") and "«ivan»" in found[0]
    assert found[2].startswith("p.py:3:") and "does not imply «father»" in found[2]
    assert found[3] == f"p.py:4: {record} head is already in person head30 (p.py:1)"
    assert found[4].startswith(f"p.py:5: no such record: {BOOK}/1850/note/31; nearest: {record}")


def test_a_load_reads_the_texts_given_in_place_of_the_files(village: Path):
    """A tool that rewrites the folds loads them as it will write them before it writes a byte (`reading`): the
    texts given stand for their files, every other file is read from the disk, and nothing is written."""
    from verso.core.folds.load import fold_source, read_folds, reading
    path = village / "persons" / "lukich.py"
    before = path.read_text(encoding="utf-8")
    renamed = before.replace('person("agafja",', 'person("agafja_pakhomovna",')
    with reading({path: renamed}):
        folds, errors = read_folds(village)
        assert fold_source(path) == renamed
    assert errors == []
    assert [p.id for p in folds.persons] == ["foma_lukich", "agafja_pakhomovna"]
    assert path.read_text(encoding="utf-8") == before == fold_source(path)
    assert [p.id for p in read_folds(village)[0].persons] == ["foma_lukich", "agafja"]
