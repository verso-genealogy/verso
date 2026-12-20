"""The names and the святцы with no workspace at all: no `verso.toml` from the working directory up, `VERSO_WORKSPACE`
unset — a researcher with no corpus of their own. The lexicon is the base the package ships, alone (`layers.base_only`),
said once on stderr; a workspace found always wins; what writes or reads a workspace's own layers or records refuses.

Every directory here is written into tmp_path; the names asked are the base's, the surname invented.
"""
from __future__ import annotations

from collections.abc import Callable, Iterator
from pathlib import Path

import pytest

from verso.core import workspace
from verso.ru import naming
from verso.ru.cli import names as names_cli
from verso.ru.cli import svyatcy as svyatcy_cli
from verso.ru.gender import Gender
from verso.ru.naming import layers, names_registry

M, F = Gender.MALE, Gender.FEMALE

#: What a researcher asks of the public naming functions: the base answers each (none raises).
QUESTIONS: tuple[tuple[str, Callable[[], object]], ...] = (
    ("canonicalize_name", lambda: naming.canonicalize_name("Агафья")),
    ("canonicalize_name/old", lambda: naming.canonicalize_name(naming.modernize_orthography("Агафія"))),
    ("canonicalize_patronymic", lambda: naming.canonicalize_patronymic("Иванов")),
    ("name_from_genitive", lambda: naming.name_from_genitive("Агапии")),
    ("genitive_from_name", lambda: naming.genitive_from_name("Лев")),
    ("father_name_for_patronymic", lambda: naming.father_name_for_patronymic("Феодоров")),
    ("derive_patronymic", lambda: naming.derive_patronymic("Иван", M)),
    ("derive_old_patronymic", lambda: naming.derive_old_patronymic("Иван", F)),
    ("genitive_given_name", lambda: naming.genitive_given_name("Иван", M)),
    ("genitive_patronymic", lambda: naming.genitive_patronymic("Иванович")),
    ("feminize_surname", lambda: naming.feminize_surname("Зюзиков")),
    ("get_gender_from_name", lambda: naming.get_gender_from_name("Мария")),
    ("matching_base", lambda: naming.matching_base("Агафья", F)),
)


def _answers() -> dict[str, object]:
    return {name: ask() for name, ask in QUESTIONS}


@pytest.fixture
def outside(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Path]:
    """The working directory an outside researcher's repository (a `.git`, no `verso.toml`), `VERSO_WORKSPACE` unset,
    the process's workspace forgotten and the base-only note not yet said."""
    here = tmp_path / "research"
    (here / ".git").mkdir(parents=True)
    monkeypatch.chdir(here)
    monkeypatch.delenv(workspace.ENV, raising=False)
    monkeypatch.setattr(layers, "_said_base_only", False)
    workspace.pin(None)
    names_registry.reload()
    yield here
    names_registry.reload()


def test_the_naming_functions_answer_from_the_base_alone(outside: Path, base_workspace: Path) -> None:
    """With no workspace each function answers what a workspace holding the base alone answers — and names them."""
    alone = _answers()
    assert alone["canonicalize_name"] == alone["canonicalize_name/old"] == "Агафия"
    assert alone["name_from_genitive"] == "Агапия"
    assert alone["father_name_for_patronymic"] == "Феодор"
    assert alone["derive_patronymic"] == "Иванович" and alone["genitive_given_name"] == "Ивана"
    assert alone["feminize_surname"] == "Зюзикова"
    with workspace.use(base_workspace):
        assert _answers() == alone
    assert sorted(path.name for path in outside.iterdir()) == [".git"]     # nothing written


@pytest.mark.usefixtures("outside")
def test_the_note_is_said_once_on_stderr(capsys: pytest.CaptureFixture[str]) -> None:
    _answers()
    names_registry.reload()                      # the lexicon built again: the note is not said again
    _answers()
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err.count("нет рабочей области") == 1
    assert "«ru»" in captured.err and workspace.ENV in captured.err


def test_a_workspace_found_wins_and_says_nothing(outside: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """A `verso.toml` in the working directory is the workspace, its layer answering over the base — no note."""
    (outside / "names").mkdir()
    (outside / "names" / "names.tsv").write_text("sex\tname\tbases\tcanonical\tsource\tnote\nM\tЗюзей\t\t\ttest\t\n",
                                                 encoding="utf-8")
    (outside / "verso.toml").write_text('schema = 6\nplugins = ["ru"]\n[names]\nlayers = ["names"]\n', encoding="utf-8")
    assert naming.get_gender_from_name("Зюзей") == M
    assert workspace.current().root == outside.resolve()
    assert capsys.readouterr().err == ""


def test_the_tests_workspace_says_nothing(capsys: pytest.CaptureFixture[str]) -> None:
    """Inside a workspace the fallback is never reached: no note, the workspace's own layers."""
    names_registry.reload()
    _answers()
    assert "нет рабочей области" not in capsys.readouterr().err
    assert len(names_registry._held_sources) > 1             # the base and the tests' own layer above it


def test_a_workspace_named_and_missing_is_still_an_error(outside: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(workspace.ENV, str(outside))          # VERSO_WORKSPACE names a directory without verso.toml
    with pytest.raises(workspace.WorkspaceError, match=r"нет verso\.toml"):
        naming.canonicalize_name("Агафья")


@pytest.mark.usefixtures("outside")
def test_explain_answers_from_the_base(base_workspace: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert names_cli.main(["explain", "Агафья"]) == 0
    alone = capsys.readouterr()
    assert 'canonicalize_name(Агафья, F) = "Агафия"' in alone.out
    assert "base: names.tsv Ж Агафья → Агафия" in alone.out
    assert "нет рабочей области" in alone.err
    with workspace.use(base_workspace):
        assert names_cli.main(["explain", "Агафья"]) == 0
    assert capsys.readouterr().out == alone.out              # the same lines a workspace of the base alone prints


@pytest.mark.parametrize("argv", [
    ["add", "--gender", "М", "--name", "Зюзей"],
    ["remove", "--gender", "М", "--name", "Зюзей"],
    ["pin", "--gender", "М", "--form", "Зюзеев"],
    ["unpin", "--gender", "М", "--form", "Зюзеев"],
    ["check"],
])
def test_what_writes_or_checks_a_layer_refuses(outside: Path, argv: list[str],
                                               capsys: pytest.CaptureFixture[str]) -> None:
    assert names_cli.main(argv) == 1
    err = capsys.readouterr().err
    assert f"verso names {argv[0]} " in err and "рабочей области" in err
    assert sorted(path.name for path in outside.iterdir()) == [".git"]     # nothing written


@pytest.mark.usefixtures("outside")
def test_svyatcy_near_and_dates_answer(base_workspace: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert svyatcy_cli.main(["near", "1848-04-16", "--gender", "F", "--like", "Агапія", "--limit", "3"]) == 0
    assert svyatcy_cli.main(["dates", "--gender", "F", "Агапия"]) == 0
    alone = capsys.readouterr()
    assert alone.out.splitlines()[1].endswith("16.04  Агапия")
    assert alone.out.splitlines()[-1] == "Агапия: 16.04"
    with workspace.use(base_workspace):
        assert svyatcy_cli.main(["near", "1848-04-16", "--gender", "F", "--like", "Агапія", "--limit", "3"]) == 0
        assert svyatcy_cli.main(["dates", "--gender", "F", "Агапия"]) == 0
    assert capsys.readouterr().out == alone.out


@pytest.mark.usefixtures("outside")
def test_svyatcy_coverage_refuses(capsys: pytest.CaptureFixture[str]) -> None:
    assert svyatcy_cli.main(["coverage", "--village", "Зюзино"]) == 1
    err = capsys.readouterr().err
    assert "verso svyatcy coverage" in err and "рабочей области нет" in err
    assert "нет рабочей области (" not in err                 # refused before the names are asked
