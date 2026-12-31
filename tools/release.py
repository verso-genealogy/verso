"""A release's two steps: a version stamped into both distributions at once (their `version` and the pin
of the sister distribution, `verso-core==…`, which the two keep equal), and the changelog's fragments
gathered under it.

    python tools/release.py stamp 0.1.0          # make stamp v=0.1.0 — before a tag, and in publish.yml
    python tools/release.py changelog 0.1.0      # make changelog v=0.1.0 — in the release commit
    python tools/release.py check                # the fragments' names and shapes

A version is X.Y.Z, X.Y.Z.devN or X.Y.ZrcN; anything else is refused before a file is written.

A change's entry is a file of its own in `changelog.d/`, `<name>.<section>.md` — the name is the branch's
(several fragments of one change take `<name>-2`, …), the section one of `SECTIONS`: `summary` is the
version's prose above its sections (what moves for a corpus), `sync` what changed in the rules a corpus and a
Verso server sync by, a line every version has («Sync rules: unchanged.» where no fragment says), the others are Keep a Changelog's, each a
Markdown list. Two changes never write the same file, so two PRs never meet in `CHANGELOG.md`; the
release writes them in under its version, sections in their order and fragments by name, and removes them.
Standard library only.
"""
from __future__ import annotations

import argparse
import datetime
import re
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
PROJECTS = ("packages/verso-core", "packages/verso-ru")
_VERSION = re.compile(r"\d+\.\d+\.\d+(?:\.dev\d+|rc\d+)?")
_OWN = re.compile(r'^version = "[^"]*"$', re.M)
_SISTER = re.compile(r'("verso-(?:core|ru)(?:\[[^\]]*\])?==)[^"]*(")')

CHANGELOG = "CHANGELOG.md"
FRAGMENTS = "changelog.d"
#: The section of a change of the rules a corpus and a Verso server sync by (docs/records-json.md, «The sync reference»).
SYNC = "sync"
#: How its fragment begins, and what a version that has none says.
SYNC_CHANGED, SYNC_UNCHANGED = "Sync rules changed: ", "Sync rules: unchanged."
#: A fragment's section and its heading, in the order a version lists them; `summary` and `sync` have none.
SECTIONS: dict[str, str | None] = {"summary": None, SYNC: None, "added": "Added", "changed": "Changed",
                                   "deprecated": "Deprecated", "removed": "Removed", "fixed": "Fixed",
                                   "security": "Security", "notes": "Notes"}
#: What `changelog.d/` holds besides the fragments.
NOT_FRAGMENTS = frozenset({"README.md"})
_FRAGMENT = re.compile(r"(?P<name>[a-z0-9][a-z0-9_-]*)\.(?P<section>[a-z]+)\.md")
_VERSION_HEADING = re.compile(r"^## \d", re.M)
#: The section the changelog kept before the fragments, in any case and at any level.
UNRELEASED = re.compile(r"^#+ *\[?unreleased\b", re.M | re.I)


def stamp(version: str, root: Path = REPO) -> list[Path]:
    """Write `version` into both pyproject.toml — their own and their sister's pin; the files."""
    if not _VERSION.fullmatch(version):
        raise SystemExit(f"версия {version}: ждём X.Y.Z[.devN|rcN]")
    paths = [root / project / "pyproject.toml" for project in PROJECTS]
    texts = []
    for path in paths:
        text = path.read_text(encoding="utf-8")
        text, own = _OWN.subn(f'version = "{version}"', text, count=1)
        if own != 1:
            raise SystemExit(f"{path}: нет строки version")
        texts.append(_SISTER.sub(lambda m: f"{m.group(1)}{version}{m.group(2)}", text))
    for path, text in zip(paths, texts, strict=True):
        path.write_text(text, encoding="utf-8")
    return paths


@dataclass(frozen=True)
class Fragment:
    path: Path
    name: str
    section: str

    def text(self) -> str:
        """The fragment as written, its blank lines before and its trailing white space dropped."""
        return self.path.read_text(encoding="utf-8").lstrip("\r\n").rstrip()


def fragments(root: Path = REPO) -> tuple[list[Fragment], list[str]]:
    """The fragments of `changelog.d/`, sections in their order and by name within one; and what is wrong
    with the directory's files — a name of another shape, a section not in `SECTIONS`, an empty file, a
    section's text that is no Markdown list, a summary that is one, a `sync` that does not begin as one does."""
    found: list[Fragment] = []
    wrong: list[str] = []
    directory = root / FRAGMENTS
    for path in sorted(directory.iterdir()) if directory.is_dir() else []:
        rel = f"{FRAGMENTS}/{path.name}"
        if path.name in NOT_FRAGMENTS or path.name.startswith("."):
            continue
        m = _FRAGMENT.fullmatch(path.name)
        if path.is_symlink():
            wrong.append(f"{rel}: ссылка — фрагмент пишется файлом")
            continue
        if not path.is_file() or not m:
            wrong.append(f"{rel}: ждём <имя>.<раздел>.md (имя — строчные буквы, цифры, - и _)")
            continue
        if m["section"] not in SECTIONS:
            wrong.append(f"{rel}: раздел {m['section']} — ждём один из: {', '.join(SECTIONS)}")
            continue
        fragment = Fragment(path, m["name"], m["section"])
        text = fragment.text()
        if not text:
            wrong.append(f"{rel}: пустой")
        elif text[0].isspace():
            wrong.append(f"{rel}: первая строка с отступом — пункт списка пишется с начала строки")
        elif fragment.section == "summary" and text.startswith("- "):
            wrong.append(f"{rel}: summary — абзац о версии, не список")
        elif fragment.section == SYNC and not text.startswith(SYNC_CHANGED):
            wrong.append(f"{rel}: sync — абзац, который начинается с «{SYNC_CHANGED.strip()}»")
        elif SECTIONS[fragment.section] and not text.startswith("- "):
            wrong.append(f"{rel}: запись раздела — список Markdown, строка начинается с «- »")
        elif re.search(r"^#", text, re.M):
            wrong.append(f"{rel}: без заголовков — их пишет выпуск")
        else:
            found.append(fragment)
    order = list(SECTIONS)
    found.sort(key=lambda f: (order.index(f.section), f.name))
    return found, wrong


def version_entry(version: str, date: str, found: Sequence[Fragment]) -> str:
    """A version's entry of the changelog, from its fragments: the summaries' paragraphs, the line of the sync rules, then
    each section."""
    parts = [f"## {version} — {date}"]
    parts += [f.text() for f in found if f.section == "summary"]
    parts += [f.text() for f in found if f.section == SYNC] or [SYNC_UNCHANGED]
    for section, heading in SECTIONS.items():
        texts = [f.text() for f in found if f.section == section]
        if heading and texts:
            parts += [f"### {heading}", "\n".join(texts)]
    return "\n\n".join(parts) + "\n"


def gather(version: str, date: str | None = None, root: Path = REPO) -> list[Path]:
    """Write the fragments into `CHANGELOG.md` as `version`'s entry, above the newest one, and remove them;
    the files written and removed. Refused, before a file is touched, on a version of another shape, a
    version the changelog has, a fragment of a wrong shape, no fragment, or an `## Unreleased` section."""
    if not re.fullmatch(r"\d+\.\d+\.\d+(?:rc\d+)?", version):
        raise SystemExit(f"версия {version}: ждём X.Y.Z[rcN] — в журнал пишется выпуск, не .dev")
    when = date or datetime.date.today().isoformat()
    try:
        datetime.date.fromisoformat(when)
    except ValueError:
        raise SystemExit(f"дата {when}: ждём ГГГГ-ММ-ДД") from None
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", when):
        raise SystemExit(f"дата {when}: ждём ГГГГ-ММ-ДД")
    path = root / CHANGELOG
    if not path.is_file():
        raise SystemExit(f"{CHANGELOG}: нет файла")
    text = path.read_text(encoding="utf-8")
    if re.search(rf"^## {re.escape(version)}\b", text, re.M):
        raise SystemExit(f"{CHANGELOG}: версия {version} в нём уже есть")
    if UNRELEASED.search(text):
        raise SystemExit(f"{CHANGELOG}: раздел Unreleased — его записи переносятся во фрагменты {FRAGMENTS}/")
    found, wrong = fragments(root)
    if wrong:
        raise SystemExit("\n".join(wrong))
    if not found:
        raise SystemExit(f"{FRAGMENTS}/: ни одного фрагмента — выпуску нечего записать")
    entry = version_entry(version, when, found)
    m = _VERSION_HEADING.search(text)
    head, tail = (text[:m.start()], text[m.start():]) if m else (text.rstrip("\n") + "\n\n", "")
    path.write_text(head + entry + ("\n" + tail if tail else ""), encoding="utf-8")
    for fragment in found:
        fragment.path.unlink()
    return [path, *(f.path for f in found)]


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python tools/release.py", description=(__doc__ or "").split("\n\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)
    stamped = sub.add_parser("stamp", help="write a version into both distributions")
    stamped.add_argument("version")
    gathered = sub.add_parser("changelog", help="write changelog.d/ into CHANGELOG.md as a version's entry")
    gathered.add_argument("version")
    gathered.add_argument("--date", help="the release's day, YYYY-MM-DD (today by default)")
    sub.add_parser("check", help="the fragments of changelog.d/ have their names and shapes")
    args = parser.parse_args(argv)
    if args.command == "check":
        _, wrong = fragments()
        print("\n".join(wrong) or "фрагменты в порядке")
        return 1 if wrong else 0
    written = stamp(args.version) if args.command == "stamp" else gather(args.version, args.date)
    for path in written:
        print(path.relative_to(REPO))
    return 0


if __name__ == "__main__":
    sys.exit(main())
