"""tools/release.py — a version stamped into the distributions at once, and the changelog's fragments gathered."""
from __future__ import annotations

import re
import shutil
import tomllib
from pathlib import Path
from typing import Any

import pytest

from tools import release

REPO = Path(__file__).resolve().parent.parent.parent    # the library's root


def _tree(tmp_path: Path) -> Path:
    for project in release.PROJECTS:
        (tmp_path / project).mkdir(parents=True)
        shutil.copy(REPO / project / "pyproject.toml", tmp_path / project / "pyproject.toml")
    return tmp_path


def _project(root: Path, project: str) -> dict[str, Any]:
    return tomllib.loads((root / project / "pyproject.toml").read_text(encoding="utf-8"))["project"]


def test_stamp_moves_every_version_and_sister_pin(tmp_path: Path):
    root = _tree(tmp_path)
    written = release.stamp("0.1.0.dev7", root)
    assert sorted(p.relative_to(root).as_posix() for p in written) == sorted(
        f"{p}/pyproject.toml" for p in release.PROJECTS)
    for project in release.PROJECTS:
        meta = _project(root, project)
        assert meta["version"] == "0.1.0.dev7"
        sisters = [d for d in meta.get("dependencies", []) if d.startswith("verso-")]
        assert all(d.endswith("==0.1.0.dev7") for d in sisters), sisters
    assert "verso-core==0.1.0.dev7" in _project(root, "packages/verso-ru")["dependencies"]
    # Third-party pins stay as they are (which versions they are is Dependabot's).
    third = [d for d in _project(REPO, "packages/verso-ru")["dependencies"] if not d.startswith("verso-")]
    assert third and all(d in _project(root, "packages/verso-ru")["dependencies"] for d in third), third


@pytest.mark.parametrize("version", ["0.1", "v0.1.0", "0.1.0-dev1", "0.1.0.post1", "1.2.3.dev"])
def test_stamp_refuses_a_version_of_another_shape(tmp_path: Path, version: str):
    root = _tree(tmp_path)
    before = {p: (root / p / "pyproject.toml").read_bytes() for p in release.PROJECTS}
    with pytest.raises(SystemExit, match=f"версия {version}: ждём X.Y.Z"):
        release.stamp(version, root)
    assert {p: (root / p / "pyproject.toml").read_bytes() for p in release.PROJECTS} == before


def test_stamp_twice_is_stamp_once(tmp_path: Path):
    root = _tree(tmp_path)
    release.stamp("0.2.0rc1", root)
    once = {p: (root / p / "pyproject.toml").read_bytes() for p in release.PROJECTS}
    release.stamp("0.2.0rc1", root)
    assert {p: (root / p / "pyproject.toml").read_bytes() for p in release.PROJECTS} == once


_PREAMBLE = "# Changelog\n\nThe format follows Keep a Changelog.\n\n"
_OLDER = "## 0.1.1 — 2020-01-02\n\n### Fixed\n\n- An older fix.\n"


def _changelog(tmp_path: Path, fragments: dict[str, str], text: str = _PREAMBLE + _OLDER) -> Path:
    (tmp_path / release.CHANGELOG).write_text(text, encoding="utf-8")
    directory = tmp_path / release.FRAGMENTS
    directory.mkdir()
    (directory / "README.md").write_text("# changelog.d\n\nNot a fragment.\n", encoding="utf-8")
    for name, body in fragments.items():
        (directory / name).write_text(body, encoding="utf-8")
    return tmp_path


def test_changelog_gathers_the_fragments_under_the_version_and_removes_them(tmp_path: Path):
    root = _changelog(tmp_path, {
        "b-two.fixed.md": "- A second fix,\n  wrapped.\n",
        "a-one.added.md": "- A new command.\n",
        "a-one.summary.md": "What moves for a corpus.\n",
        "c-three.fixed.md": "\n- A third fix.\n- And a fourth.\n\n",
        "b-two.summary.md": "Another paragraph.",
        "c-three.deprecated.md": "- An old name.\n",
    })
    written = release.gather("0.1.2", "2020-02-03", root)
    assert (root / release.CHANGELOG).read_text(encoding="utf-8") == _PREAMBLE + (
        "## 0.1.2 — 2020-02-03\n\n"
        "What moves for a corpus.\n\nAnother paragraph.\n\n"
        "Sync rules: unchanged.\n\n"
        "### Added\n\n- A new command.\n\n"
        "### Deprecated\n\n- An old name.\n\n"
        "### Fixed\n\n- A second fix,\n  wrapped.\n- A third fix.\n- And a fourth.\n\n") + _OLDER
    assert sorted(p.name for p in (root / release.FRAGMENTS).iterdir()) == ["README.md"]
    assert root / release.CHANGELOG in written and len(written) == 7


def test_a_version_says_what_changed_in_the_sync_rules(tmp_path: Path):
    root = _changelog(tmp_path, {"b.sync.md": "Sync rules changed: a repeat is counted by its leaf.\n", "a.summary.md": "Prose.\n",
                                 "a.added.md": "- New.\n"})
    release.gather("0.1.2", "2020-02-03", root)
    assert (root / release.CHANGELOG).read_text(encoding="utf-8") == _PREAMBLE + (
        "## 0.1.2 — 2020-02-03\n\nProse.\n\nSync rules changed: a repeat is counted by its leaf.\n\n### Added\n\n- New.\n\n") + _OLDER


def test_changelog_with_no_version_yet_takes_the_first(tmp_path: Path):
    root = _changelog(tmp_path, {"x.changed.md": "- Changed.\n"}, text=_PREAMBLE)
    release.gather("0.1.0", "2020-01-01", root)
    assert (root / release.CHANGELOG).read_text(encoding="utf-8") == \
        _PREAMBLE + "## 0.1.0 — 2020-01-01\n\nSync rules: unchanged.\n\n### Changed\n\n- Changed.\n"


@pytest.mark.parametrize(("name", "body", "said"), [
    ("Upper.added.md", "- x\n", "ждём <имя>.<раздел>.md"),
    ("x.md", "- x\n", "ждём <имя>.<раздел>.md"),
    ("x.Added.md", "- x\n", "ждём <имя>.<раздел>.md"),
    ("x.improved.md", "- x\n", "раздел improved"),
    ("x.added.md", "\n\n", "пустой"),
    ("x.added.md", "An item not in a list.\n", "список Markdown"),
    ("x.summary.md", "- a list\n", "не список"),
    ("x.sync.md", "- Sync rules changed: a list\n", "sync — абзац"),
    ("x.sync.md", "Sync rules: unchanged.\n", "Sync rules changed:"),
    ("x.added.md", "- x\n\n### Added\n", "без заголовков"),
    ("x.added.md", "  - one\n  - two\n", "с отступом"),
])
def test_changelog_refuses_a_fragment_of_another_shape_and_writes_nothing(tmp_path: Path, name: str, body: str,
                                                                          said: str):
    root = _changelog(tmp_path, {name: body, "ok.added.md": "- Fine.\n"})
    before = (root / release.CHANGELOG).read_bytes()
    assert any(said in line for line in release.fragments(root)[1])
    with pytest.raises(SystemExit, match=re.escape(said)):
        release.gather("0.1.2", "2020-02-03", root)
    assert (root / release.CHANGELOG).read_bytes() == before
    assert (root / release.FRAGMENTS / "ok.added.md").is_file()


@pytest.mark.parametrize(("version", "date", "text", "fragments", "said"), [
    ("0.1.2.dev0", None, _PREAMBLE + _OLDER, {"x.added.md": "- x\n"}, "не .dev"),
    ("0.1.2", "2.3.2020", _PREAMBLE + _OLDER, {"x.added.md": "- x\n"}, "дата 2.3.2020"),
    ("0.1.1", None, _PREAMBLE + _OLDER, {"x.added.md": "- x\n"}, "версия 0.1.1 в нём уже есть"),
    ("0.1.2", None, _PREAMBLE + "## Unreleased (0.1.2.dev0)\n\n" + _OLDER, {"x.added.md": "- x\n"}, "Unreleased"),
    ("0.1.2", None, _PREAMBLE + _OLDER, {}, "ни одного фрагмента"),
    ("0.1.2", "2020-13-45", _PREAMBLE + _OLDER, {"x.added.md": "- x\n"}, "дата 2020-13-45"),
    ("0.1.2", None, _PREAMBLE + "### unreleased\n\n" + _OLDER, {"x.added.md": "- x\n"}, "Unreleased"),
    ("0.1.2", None, _PREAMBLE + "## [Unreleased]\n\n" + _OLDER, {"x.added.md": "- x\n"}, "Unreleased"),
])
def test_changelog_refuses_before_writing(tmp_path: Path, version: str, date: str | None, text: str,
                                          fragments: dict[str, str], said: str):
    root = _changelog(tmp_path, fragments, text=text)
    with pytest.raises(SystemExit, match=re.escape(said)):
        release.gather(version, date, root)
    assert (root / release.CHANGELOG).read_text(encoding="utf-8") == text
    assert sorted(p.name for p in (root / release.FRAGMENTS).iterdir()) == sorted(["README.md", *fragments])



def test_changelog_refuses_a_symlink_and_a_missing_changelog(tmp_path: Path):
    root = _changelog(tmp_path, {"x.added.md": "- x\n"})
    (root / release.FRAGMENTS / "y.added.md").symlink_to(root / release.FRAGMENTS / "x.added.md")
    assert release.fragments(root)[1] == ["changelog.d/y.added.md: ссылка — фрагмент пишется файлом"]
    (root / release.FRAGMENTS / "y.added.md").unlink()
    (root / release.CHANGELOG).unlink()
    with pytest.raises(SystemExit, match="нет файла"):
        release.gather("0.1.2", None, root)


def test_changelog_puts_the_version_above_the_newest_version_not_another_heading(tmp_path: Path):
    preamble = _PREAMBLE + "## How to read it\n\nProse.\n\n"
    root = _changelog(tmp_path, {"x.fixed.md": "- x\n"}, text=preamble + _OLDER)
    release.gather("0.1.2", "2020-02-03", root)
    assert (root / release.CHANGELOG).read_text(encoding="utf-8") == \
        preamble + "## 0.1.2 — 2020-02-03\n\nSync rules: unchanged.\n\n### Fixed\n\n- x\n\n" + _OLDER
