"""An AI's `#` notes apart from the researcher's: the mark `# ai:` (`verso.ru.notes.marks`), the reader's cut by kind
(`verso.ru.dsl.notes`), marking a file (`verso.ru.dsl.ai_notes`, `verso notes mark-ai`), the researcher's list
(`verso notes accept`), dsllint NTE001/NTE002, and the other readers of comments taking the mark off. Invented people."""
from __future__ import annotations

import ast
import textwrap
from pathlib import Path

import pytest

from verso.core import workspace
from verso.ru.cli import notes as notes_cli
from verso.ru.dsl.ai_notes import mark_source, note_hash, read_entries, read_list
from verso.ru.dsl.notes import Anchor, AnchorKind, Note, extract_notes
from verso.ru.dsl.source import file_notes, find_records
from verso.ru.linters.checks import notes as check
from verso.ru.notes.marks import mark, unmark
from verso.ru.notes.stale_notes import comments

HEAD = '''\
from verso.ru.dsl import Gender, Month, birth, birth_month, birth_records, page, person
'''


def notes(body: str) -> list[Note]:
    return extract_notes(HEAD + textwrap.dedent(body))


def at(to: AnchorKind, record: int | None = None, end: int | None = None, arg: str | None = None) -> Anchor:
    return {"to": to, "record": record, "end": end, "arg": arg}


def seen(body: str) -> list[tuple[str, str, Anchor]]:
    return [(n["kind"], n["text"], n["anchor"]) for n in notes(body)]


# ----------------------------------------------------------------- the mark


@pytest.mark.parametrize(("comment", "kind", "text"), [
    ("# ai: Фамилия смазана", "ai", "Фамилия смазана"),
    ("# ai:", "ai", ""),
    ("# ai:   - отец", "ai", "  - отец"),
    ("# Сверено", "plain", "Сверено"),
    ("#", "plain", ""),
    ("#ai: слитно", "plain", "ai: слитно"),
    ("# AI: заглавными", "plain", "AI: заглавными"),
    ("# ai:без пробела", "plain", "ai:без пробела"),
    ("# ai : с пробелом", "plain", "ai : с пробелом"),
])
def test_unmark_reads_the_exact_mark_alone(comment: str, kind: str, text: str) -> None:
    assert unmark(comment) == (kind, text)


@pytest.mark.parametrize("comment", ["# Фамилия", "#", "#   - отец", "#без пробела", "# ai: уже"])
def test_mark_gives_the_same_text_back_as_an_ai_s(comment: str) -> None:
    marked = mark(comment)
    assert unmark(marked) == ("ai", unmark(comment)[1])
    assert not marked.endswith(" ")
    assert mark(marked) == marked


# ----------------------------------------------------------------- the reader

BOOK = '''\
# ai: Метрическая книга села Заречье за 1871 г., прочитана целиком.
# Сверил с исповедной 1872 г.

zarechye_births_1871 = birth_records(
    "ГАХО", "1", "2", "3", "Заречье", "Маниловская", 1871,
    *page("10",
          *birth_month(Month.MAY,
                       # ai: Фамилия отца на сгибе смазана.
                       # ai:
                       # ai: Восприемница без места жительства.
                       # Проверено мной по подлиннику.
                       birth(1, Gender.MALE, 3, 4,
                             child=person("Аверкий"),
                             # ai: Отец — отставной солдат.
                             father=person("Кузьма", "Прохоров"),
                             mother=person("Ульяна", "Савельева")),  # ai: в девичестве Коробочкина
                       birth(2, Gender.FEMALE, 5, 6,
                             child=person("Фекла"),
                             father=person("Тит", "Ермилов")),  # почерк другой
                       ),
          ),
)
'''


def test_a_run_is_cut_by_kind_and_each_piece_binds_where_the_run_does() -> None:
    assert seen(BOOK) == [
        ("ai", "Метрическая книга села Заречье за 1871 г., прочитана целиком.", at("file")),
        ("plain", "Сверил с исповедной 1872 г.", at("file")),
        ("ai", "Фамилия отца на сгибе смазана.\n\nВосприемница без места жительства.", at("record", 0)),
        ("plain", "Проверено мной по подлиннику.", at("record", 0)),
        ("ai", "Отец — отставной солдат.", at("argument", 0, arg="father")),
        ("ai", "в девичестве Коробочкина", at("field", 0, arg="mother")),
        ("plain", "почерк другой", at("field", 1, arg="father")),
    ]


def test_a_note_s_lines_are_its_piece_s() -> None:
    found = {n["text"].splitlines()[0]: n["lines"] for n in notes(BOOK)}
    assert found["Фамилия отца на сгибе смазана."] == (9, 11)
    assert found["Проверено мной по подлиннику."] == (12, 12)


def test_an_empty_line_takes_the_kind_above_it_and_at_the_top_the_one_below() -> None:
    found = seen('''\
        b = birth_records("ГАХО", "1", "2", "3", "Заречье", "Маниловская", 1871,
            #
            # ai: первая
            #
            # своя
            birth(1, Gender.MALE, 1, 2, child=person("Лука")),
        )
        ''')
    assert found == [("ai", "\nпервая\n", at("record", 0)), ("plain", "своя", at("record", 0))]


def test_a_run_of_empty_lines_alone_is_one_note_as_it_was() -> None:
    # An unmarked file reads as before the mark: a bare `#` run is a note of "" lines (the export kept it so).
    found = seen('''\
        # ai:
        #
        b = birth_records("ГАХО", "1", "2", "3", "Заречье", "Маниловская", 1871,
            #
            #
            birth(1, Gender.MALE, 1, 2, child=person("Лука")),
        )
        ''')
    assert [(kind, text) for kind, text, _ in found] == [("plain", "\n"), ("plain", "\n")]


def test_an_ai_s_range_heading_does_not_take_the_researcher_s_note_under_it() -> None:
    found = seen('''\
        b = birth_records("ГАХО", "1", "2", "3", "Заречье", "Маниловская", 1871,
            # ai: Близнецы, № 970–971
            # Моя заметка о первом.
            birth(970, Gender.MALE, 1, 2, child=person("Лука")),
            birth(971, Gender.MALE, 1, 2, child=person("Пров")),
        )
        ''')
    assert found == [("ai", "Близнецы, № 970–971", at("range", 0, 1)),
                     ("plain", "Моя заметка о первом.", at("record", 0))]


def test_marked_code_is_still_code_and_a_marked_annotation_is_prose() -> None:
    assert notes('''\
        # ai: birth(1, Gender.MALE)
        # ai: Восприемник: Петровъ
        b = birth_records("ГАХО", "1", "2", "3", "Заречье", "Маниловская", 1871)
        ''') == []
    found = seen('''\
        # ai: Восприемник: Петровъ
        b = birth_records("ГАХО", "1", "2", "3", "Заречье", "Маниловская", 1871)
        ''')
    assert found == [("ai", "Восприемник: Петровъ", at("file"))]


def test_an_unmarked_file_reads_as_before() -> None:
    plain = BOOK.replace("# ai:", "#")
    found = notes(plain)
    assert all(n["kind"] == "plain" for n in found)
    assert found[0]["text"] == "Метрическая книга села Заречье за 1871 г., прочитана целиком.\nСверил с исповедной 1872 г."
    assert found[1]["text"] == ("Фамилия отца на сгибе смазана.\n\nВосприемница без места жительства.\n"
                                             "Проверено мной по подлиннику.")


# ----------------------------------------------------------------- marking a file


def test_mark_source_marks_every_note_and_nothing_else() -> None:
    plain = HEAD + textwrap.dedent('''\
        # Шапка файла
        #   - список с отступом
        #
        # type: ignore
        b = birth_records("ГАХО", "1", "2", "3", "Заречье", "Маниловская", 1871,
            # birth(9, Gender.MALE, 1, 2)

            # Заметка к записи
            birth(1, Gender.MALE, 1, 2, child=person("Лука")),  # на полях
        )  # noqa: E501
        ''')
    done = mark_source(plain)
    assert done.refused is None and done.notes == 3 and done.lines == 5
    assert done.source == HEAD + textwrap.dedent('''\
        # ai: Шапка файла
        # ai:   - список с отступом
        # ai:
        # type: ignore
        b = birth_records("ГАХО", "1", "2", "3", "Заречье", "Маниловская", 1871,
            # birth(9, Gender.MALE, 1, 2)

            # ai: Заметка к записи
            birth(1, Gender.MALE, 1, 2, child=person("Лука")),  # ai: на полях
        )  # noqa: E501
        ''')
    assert ast.dump(ast.parse(done.source)) == ast.dump(ast.parse(plain))
    before, after = extract_notes(plain), extract_notes(done.source)
    assert [(n["text"], n["anchor"], n["lines"]) for n in after] == [(n["text"], n["anchor"], n["lines"]) for n in before]
    assert {n["kind"] for n in after} == {"ai"}
    again = mark_source(done.source)
    assert not again.changed and again.source == done.source


def test_mark_source_keeps_the_notes_the_researcher_s_list_holds() -> None:
    plain = HEAD + "# Моя\n\n# Чужая\nb = 1\n"
    done = mark_source(plain, keep={note_hash("Моя")})
    assert done.source == HEAD + "# Моя\n\n# ai: Чужая\nb = 1\n"


@pytest.mark.parametrize("run", [
    "# ai: один\n# своя\n# ai: два\n",          # between two of an AI's
    "# ai: один\n# своя\n",                     # under one
    "# своя\n#\n# ai: два\n",                   # over one, an empty line between
])
def test_an_unmarked_note_beside_an_ai_s_joins_it_marked(run: str) -> None:
    # Marked, the run is one note of an AI's: a partly marked file is marked to the end, line by line as it was.
    source = HEAD + run + "b = 1\n"
    done = mark_source(source)
    assert done.refused is None and done.changed
    assert [(n["kind"], n["text"]) for n in extract_notes(done.source)] == [
        ("ai", "\n".join(unmark(line)[1] for line in run.splitlines()))]
    assert not mark_source(done.source).changed      # a second pass has nothing to do


def test_a_note_of_the_list_with_a_line_added_beside_it_refuses_the_file() -> None:
    mine = "Проверено мной по подлиннику."
    source = HEAD + f"# {mine}\n# Фамилия смазана.\nb = birth_records('Г', '1', '2', '3', 'З', 'Т', 1871)\n"
    done = mark_source(source, {note_hash(mine)})
    assert done.refused == "listed" and done.source == source
    # With an empty line between them they are two notes: his stays, the other is marked.
    apart = source.replace("\n# Фамилия", "\n\n# Фамилия")
    done = mark_source(apart, {note_hash(mine)})
    assert done.changed and f"# {mine}\n\n# ai: Фамилия смазана." in done.source


@pytest.mark.parametrize(("written", "marked"), [
    ("# ai:x", "# ai: x"), ("#ai: слитно", "# ai: слитно"), ("# AI: заглавными", "# ai: заглавными"),
    ("# ИИ: по-русски", "# ai: по-русски"), ("#ai:", "# ai:"),
])
def test_a_misspelled_mark_is_put_right_not_doubled(written: str, marked: str, tmp_path: Path) -> None:
    done = mark_source(HEAD + written + "\nb = 1\n")
    assert done.changed and marked + "\nb = 1\n" in done.source and "ai: ai:" not in done.source
    path = tmp_path / "f.py"
    path.write_text(done.source, encoding="utf-8")
    assert check.check_file_advisory_structured(path) == []


def test_an_empty_note_tools_and_a_bom_are_left_as_they_are() -> None:
    source = ("\ufeff" + HEAD + "b = 1  #\n# pylint: disable=invalid-name\n# isort: skip\n# pragma: no cover\n"
              "# Своя\nc = 2\n")
    done = mark_source(source)
    assert done.refused is None and done.lines == 1 and done.source.startswith("\ufeff")
    assert done.source == source.replace("# Своя", "# ai: Своя")


def test_lines_are_counted_as_tokenize_counts_them() -> None:
    # A form feed or a NEL inside a line is no line break to tokenize: the mark lands on the comment's own line.
    source = HEAD + "a = '\x0c'  # раз\n# два\nb = '\x85'\n"
    done = mark_source(source)
    assert done.refused is None and "# ai: раз" in done.source and "# ai: два" in done.source


# ----------------------------------------------------------------- the command and the list


def _corpus(tmp_path: Path, *, marked: bool, listed: bool = True) -> Path:
    root = tmp_path / "ws"
    year = root / "Заречье" / "1871"
    year.mkdir(parents=True)
    notes_table = "\n[notes]\n" + ("ai_marked = true\n" if marked else "") + (
        'researcher = "corpus/researcher_notes.tsv"\n' if listed else "")
    (root / "verso.toml").write_text('schema = 6\nvillages = ["Заречье"]\nplugins = ["ru"]\n' + notes_table,
                                     encoding="utf-8")
    (year / "zarechye_births_1871.py").write_text(BOOK.replace("# ai:", "#"), encoding="utf-8")
    return root


def test_mark_ai_says_first_and_writes_with_write(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    root = _corpus(tmp_path, marked=False)
    path = root / "Заречье" / "1871" / "zarechye_births_1871.py"
    before = path.read_text(encoding="utf-8")
    with workspace.use(root):
        assert notes_cli.main(["mark-ai"]) == 0
        assert path.read_text(encoding="utf-8") == before
        out = capsys.readouterr().out
        assert "Заречье: файлов 1, заметок 5, строк 9" in out
        assert notes_cli.main(["mark-ai", "Заречье", "--write"]) == 0
    after = path.read_text(encoding="utf-8")
    assert after != before and "# ai: Метрическая книга" in after
    assert {n["kind"] for n in extract_notes(after)} == {"ai"}


def test_accept_lists_the_researcher_s_notes_and_mark_ai_leaves_them(tmp_path: Path) -> None:
    root = _corpus(tmp_path, marked=True)
    path = root / "Заречье" / "1871" / "zarechye_births_1871.py"
    with workspace.use(root):
        assert notes_cli.main(["accept", str(path)]) == 0
        listed = read_list(root / "corpus" / "researcher_notes.tsv")
        assert note_hash("Метрическая книга села Заречье за 1871 г., прочитана целиком.\nСверил с исповедной 1872 г.") in listed
        assert len(listed) == 5
        assert set(read_entries(root / "corpus" / "researcher_notes.tsv").values()) == {
            "Заречье/1871/zarechye_births_1871.py"}
        assert notes_cli.main(["mark-ai", "--write"]) == 0
        assert check.check_file_structured(path) == []
    assert "# ai:" not in path.read_text(encoding="utf-8")


def test_accept_needs_the_list_s_place(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    root = _corpus(tmp_path, marked=True, listed=False)
    with workspace.use(root):
        assert notes_cli.main(["accept", str(root / "Заречье" / "1871" / "zarechye_births_1871.py")]) == 1
    assert "[notes] researcher" in capsys.readouterr().err


# ----------------------------------------------------------------- the linters


def test_nte001_refuses_an_unmarked_note_only_where_the_corpus_marks(tmp_path: Path) -> None:
    root = _corpus(tmp_path, marked=False)
    path = root / "Заречье" / "1871" / "zarechye_births_1871.py"
    with workspace.use(root):
        assert check.check_file_structured(path) == []
    root = _corpus(tmp_path / "marked", marked=True)
    path = root / "Заречье" / "1871" / "zarechye_births_1871.py"
    with workspace.use(root):
        found = check.check_file_structured(path)
        assert len(found) == 5 and {f["level"] for f in found} == {"error"}
        assert found[0]["message"].code == "NTE001" and found[0]["message"].params == {}
        path.write_text(mark_source(path.read_text(encoding="utf-8")).source, encoding="utf-8")
        assert check.check_file_structured(path) == []


def test_nte002_names_a_misspelled_mark_over_prose_and_over_code(tmp_path: Path) -> None:
    path = tmp_path / "f.py"
    path.write_text("#ai: birth(3)\n# AI: заглавными\n# ИИ: по-русски\n# ai:слитно\n# ai: верно\n# aim: прочее\nb = 1\n",
                    encoding="utf-8")
    found = check.check_file_advisory_structured(path)
    assert [(f["line"], f["message"].params["written"]) for f in found] == [
        (1, "#ai:"), (2, "# AI:"), (3, "# ИИ:"), (4, "# ai:")]
    assert {f["level"] for f in found} == {"warn"}


# ----------------------------------------------------------------- the other readers of comments


def test_the_line_readers_cut_a_run_as_the_notes_reader_and_keep_their_hashes() -> None:
    # An empty line in a run of an AI's is an AI's (not the researcher's ""), and `##` is read as it always was.
    source = HEAD + '''\
## Метрическая книга
# ai: Первая
#
# ai: вторая
b = birth_records("ГАХО", "1", "2", "3", "Заречье", "Маниловская", 1871,
    # ai: Первая
    #
    # ai: вторая
    birth(1, Gender.MALE, 1, 2, child=person("Лука")),
)
'''
    (record,) = find_records(source)
    assert record.comments == [] and record.ai_comments == ["Первая", "", "вторая"]
    assert file_notes(source) == ["Метрическая книга"] and file_notes(source, "ai") == ["Первая", "", "вторая"]
    assert comments("## Книга\n#### ----\n")[0] == (1, "Книга")


def test_the_record_s_comments_and_the_file_s_head_are_read_without_the_mark() -> None:
    (first, second) = find_records(BOOK)
    assert first.ai_comments == ["Фамилия отца на сгибе смазана.", "", "Восприемница без места жительства.",
                                 "Отец — отставной солдат.", "в девичестве Коробочкина"]
    assert first.comments == ["Проверено мной по подлиннику."]
    assert (second.comments, second.ai_comments) == (["почерк другой"], [])
    assert file_notes(BOOK, "ai") == ["Метрическая книга села Заречье за 1871 г., прочитана целиком."]
    assert file_notes(BOOK) == ["Сверил с исповедной 1872 г."]


def test_stale_notes_read_the_comments_without_the_mark() -> None:
    assert comments("# ai: Иванъ\n# ai: Петровъ\nb = 1  # ai: на полях\n") == [
        (1, "Иванъ"), (2, "Петровъ"), (3, "на полях")]


def test_the_workspace_reads_the_notes_keys(tmp_path: Path) -> None:
    root = _corpus(tmp_path, marked=True)
    ws = workspace.load(root)
    assert ws.notes_ai_marked is True
    assert ws.researcher_notes == (root / "corpus" / "researcher_notes.tsv").resolve()
    (root / "verso.toml").write_text('schema = 6\nvillages = []\nplugins = ["ru"]\n[notes]\nai_marked = "yes"\n',
                                     encoding="utf-8")
    with pytest.raises(workspace.WorkspaceError, match=r"notes\.ai_marked"):
        workspace.load(root)
