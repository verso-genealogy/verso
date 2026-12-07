"""`verso fix-civil-dates`: the dates a civil marriage act names, lifted from the comments' fixed forms into
`marriage_date=`, `groom_birth_date=`, `bride_birth_date=`.

Invented fixtures, written to a tmp dir as DSL files. The reader is `verso.ru.domain.civil_date_text`; the codemod
edits the keywords' spans and writes a file only when its Records JSON differs by the comments and the lifted dates
alone.
"""
from __future__ import annotations

from pathlib import Path

from verso.ru.cli import fix_civil_dates

HEAD = '''from verso.ru.dsl import Month, marriage, marriage_records, person

'''


def _act(number: int, comment: str | None = None, groom: str = "", bride: str = "", extra: str = "") -> str:
    own = f", comment={comment!r}" if comment is not None else ""
    return (f'    marriage({number}, 25, Month.JANUARY,\n'
            f'             groom=person("Иван", "Петров", "Горюхин"{groom}),\n'
            f'             bride=person("Анна", "Ильина", "Горюхина"{bride}){own}{extra}),\n')


def _book(*acts: str, civil: bool = True, head: str = HEAD) -> str:
    flag = "    civil=True,\n" if civil else ""
    return (head + 'marriages = marriage_records(\n    "Госархив", "21", "3", "114", "Горюхино", "", 1921,\n'
            + "".join(acts) + flag + ")\n")


def _file(tmp_path: Path, text: str) -> Path:
    path = tmp_path / "Горюхино" / "1921" / "goryukhino_marriages_1921.py"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def _fixed(tmp_path: Path, text: str, *, check: bool = False) -> tuple[str, fix_civil_dates.Outcome]:
    path = _file(tmp_path, text)
    outcome = fix_civil_dates.fix_file(path, check=check)
    return path.read_text(encoding="utf-8"), outcome


def test_a_late_registration_s_wedding_moves_and_the_rest_of_the_comment_stays(tmp_path: Path):
    text, outcome = _fixed(tmp_path, _book(_act(1, "со слов; поздняя регистрация: брак 16.10.1905", extra=", page='3'")))
    assert "comment='со слов', marriage_date=EventDate(1905, Month.OCTOBER, 16), page='3'" in text
    assert text.startswith("from verso.ru.dsl import EventDate, Month, marriage, marriage_records, person\n")
    assert outcome.changed and outcome.refused is None and dict(outcome.forms) == {"late": 1}


def test_a_comment_said_whole_goes_and_the_date_takes_its_place(tmp_path: Path):
    text, _ = _fixed(tmp_path, _book(_act(1, "поздняя регистрация: брак 16.10.1905")))
    assert "bride=person(\"Анна\", \"Ильина\", \"Горюхина\"), marriage_date=EventDate(1905, Month.OCTOBER, 16))" in text
    assert "comment" not in text


def test_a_spouse_s_birth_moves_to_the_act_and_leaves_the_person(tmp_path: Path):
    text, outcome = _fixed(tmp_path, _book(_act(1, groom=', comment="р. 4.07.1897"',
                                                bride=', comment="вдова; р. 1899"')))
    assert 'groom=person("Иван", "Петров", "Горюхин"),' in text
    assert 'bride=person("Анна", "Ильина", "Горюхина", comment="вдова")' in text
    assert text.rstrip().endswith(
        "groom_birth_date=EventDate(1897, Month.JULY, 4), bride_birth_date=EventDate(1899)),\n    civil=True,\n)")
    assert dict(outcome.forms) == {"born": 2}


def test_a_role_s_birth_on_the_record_moves(tmp_path: Path):
    text, outcome = _fixed(tmp_path, _book(_act(1, "ЗАГС; жених р. 4.07.1897")))
    assert "comment='ЗАГС', groom_birth_date=EventDate(1897, Month.JULY, 4))" in text
    assert dict(outcome.forms) == {"role_born": 1}


def test_a_parish_book_is_not_touched(tmp_path: Path):
    source = _book(_act(1, "поздняя регистрация: брак 16.10.1905"), civil=False)
    text, outcome = _fixed(tmp_path, source)
    assert text == source and not outcome.changed


def test_a_written_field_is_not_written_again(tmp_path: Path):
    source = _book(_act(1, "поздняя регистрация: брак 16.10.1905", extra=", marriage_date=EventDate(1905)"),
                   head="from verso.ru.dsl import EventDate, Month, marriage, marriage_records, person\n\n")
    text, outcome = _fixed(tmp_path, source)
    assert text == source and not outcome.changed


def test_the_older_form_is_counted_and_left(tmp_path: Path):
    source = _book(_act(1, "поздняя регистрация: рег. 25.01.1921, брак 16.10.1905"))
    text, outcome = _fixed(tmp_path, source)
    assert text == source and not outcome.changed and outcome.forms["dated_by_wedding"] == 1


def test_check_writes_nothing(tmp_path: Path):
    source = _book(_act(1, "поздняя регистрация: брак 16.10.1905"))
    text, outcome = _fixed(tmp_path, source, check=True)
    assert text == source and outcome.changed and outcome.acts == 1


def test_a_month_already_imported_is_not_imported_twice(tmp_path: Path):
    head = "from calendar import Month\n\nfrom verso.ru.dsl import marriage, marriage_records, person\n\n"
    text, _ = _fixed(tmp_path, _book(_act(1, "поздняя регистрация: брак 16.10.1905"), head=head))
    assert "from verso.ru.dsl import EventDate, marriage, marriage_records, person\n" in text


def test_a_file_without_the_facade_is_refused(tmp_path: Path):
    head = "from verso.ru.dsl import Month\nfrom verso.ru.dsl import marriage, marriage_records, person\n\n"
    source = _book(_act(1, "поздняя регистрация: брак 16.10.1905"), head=head)
    text, outcome = _fixed(tmp_path, source)
    assert text == source and outcome.refused is not None


def test_the_command_counts_and_exits(tmp_path: Path, capsys):
    path = _file(tmp_path, _book(_act(1, "поздняя регистрация: брак 16.10.1905"),
                                 _act(2, "поздняя регистрация: рег. 25.01.1921, брак 3.02.1919")))
    assert fix_civil_dates.main([str(path.parent), "--check"]) == 1
    out = capsys.readouterr().out
    assert "1" in out and "поздняя регистрация: рег." in out
    assert fix_civil_dates.main([str(path)]) == 0
    assert fix_civil_dates.main([str(path), "--check"]) == 0


def test_the_comment_s_own_separators_stay(tmp_path: Path):
    text, _ = _fixed(tmp_path, _book(_act(1, "ЗАГС;оба ;  х;поздняя регистрация: брак 16.10.1905 ")))
    assert "comment='ЗАГС;оба ;  х', marriage_date=" in text


def test_a_last_keyword_with_a_trailing_comma_goes_with_its_line(tmp_path: Path):
    act = ('    marriage(1, 25, Month.JANUARY,\n'
           '             groom=person("Иван",\n'
           '                          comment="р. 4.07.1897",\n'
           '                          ),\n'
           '             bride=person("Анна")),\n')
    text, outcome = _fixed(tmp_path, _book(act))
    assert outcome.changed and outcome.refused is None
    assert 'groom=person("Иван",\n                          ),' in text
    compile(text, "f.py", "exec")


def test_a_keyword_last_on_its_line_takes_the_comma_before_it(tmp_path: Path):
    act = ('    marriage(1, 25, Month.JANUARY,\n'
           '             groom=person("Иван",\n'
           '                          comment="р. 4.07.1897"),\n'
           '             bride=person("Анна")),\n')
    text, _ = _fixed(tmp_path, _book(act))
    assert 'groom=person("Иван"),' in text
    compile(text, "f.py", "exec")


def test_the_guard_refuses_a_comment_changed_beyond_the_lift(tmp_path: Path):
    source = _book(_act(1, "ЗАГС; поздняя регистрация: брак 16.10.1905"))
    path = _file(tmp_path, source)
    good, _, _ = fix_civil_dates.plan(source)
    assert fix_civil_dates.guard(path, source, good) is None
    assert fix_civil_dates.guard(path, source, good.replace("'ЗАГС'", "'мусор'")) is not None
    assert fix_civil_dates.guard(path, source, good.replace('"Горюхина")', '"Горюхина", comment="x")')) is not None


def test_a_crlf_file_keeps_its_line_endings(tmp_path: Path):
    source = _book(_act(1, "поздняя регистрация: брак 16.10.1905")).replace("\n", "\r\n")
    path = tmp_path / "Горюхино" / "1921" / "goryukhino_marriages_1921.py"
    path.parent.mkdir(parents=True)
    path.write_bytes(source.encode("utf-8"))
    assert fix_civil_dates.fix_file(path).changed
    raw = path.read_bytes()
    assert b"\r\n" in raw and b"\n" not in raw.replace(b"\r\n", b"")
