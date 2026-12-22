"""The linters' guide: its index names every check and its codes, and leads to the section that speaks of it."""
from __future__ import annotations

import re
from pathlib import Path

from verso.ru.linters.codes import LINTER_CODES

LIB = Path(__file__).resolve().parent.parent.parent
LINTERS = LIB / "packages" / "verso-ru" / "src" / "verso" / "ru" / "linters"
INDEX = LINTERS / "CLAUDE.md"
# The two linters that read no DSL: not in dsllint's registry, so not in LINTER_CODES.
OUTSIDE = {"names_csv", "dead_code"}
ROW = re.compile(r"^\| `([a-z_]+)` \| ([^|]+) \| ([^|]+) \| ([^|]+) \|$")
LINK = re.compile(r"\[`(guide/[a-z-]+\.md)`\]\(\1\)")


def _codes(cell: str) -> list[str]:
    codes: list[str] = []
    for part in cell.split(","):
        start, _, end = part.strip().partition("–")
        if not end:
            codes.append(start)
            continue
        prefix, first, last = start[:-3], int(start[-3:]), int(end[-3:])
        assert end[:-3] == prefix, part
        codes += [f"{prefix}{n:03d}" for n in range(first, last + 1)]
    return codes


def _rows() -> dict[str, tuple[list[str], str, str]]:
    rows: dict[str, tuple[list[str], str, str]] = {}
    for line in INDEX.read_text(encoding="utf-8").splitlines():
        if match := ROW.match(line):
            check, codes, file, section = (cell.strip() for cell in match.groups())
            assert check not in rows, f"two rows of the index for {check}"
            rows[check] = (_codes(codes), file, section)
    return rows


def _sections(path: Path) -> dict[str, str]:
    """A file's `## ` sections: each heading and its body, to the next `## `."""
    parts = re.split(r"^(?=## )", path.read_text(encoding="utf-8"), flags=re.M)
    return {part.splitlines()[0]: part for part in parts if part.startswith("## ")}


def _file(cell: str) -> Path:
    if cell == "this file":
        return INDEX
    link = LINK.fullmatch(cell)
    assert link, cell
    return LINTERS / link.group(1)


def test_every_check_has_its_row_with_its_codes():
    rows = _rows()
    assert set(rows) == set(LINTER_CODES) | OUTSIDE, set(rows) ^ (set(LINTER_CODES) | OUTSIDE)
    for check, codes in LINTER_CODES.items():
        assert rows[check][0] == list(codes), (check, rows[check][0], list(codes))


def test_every_row_leads_to_a_section_that_speaks_of_its_check():
    for check, (codes, file, section) in _rows().items():
        if file == "—":
            assert section == "—", check
            continue
        wanted = "## Other checks" if section == "Other checks" else f"## {section}"
        found = [(h, body) for h, body in _sections(_file(file)).items() if h == wanted or h.startswith(wanted + " ")]
        assert len(found) == 1, (check, file, section)
        heading, body = found[0]
        assert f"`{check}`" in body, (check, heading)
        if check in OUTSIDE:  # no registry to hold the codes to: the section's heading names them
            assert codes[0] in heading and codes[-1] in heading, (check, codes, heading)


def test_every_check_a_heading_names_has_its_row_there():
    rows = _rows()
    for path in [INDEX, *sorted((LINTERS / "guide").glob("*.md"))]:
        here = "this file" if path == INDEX else f"[`guide/{path.name}`](guide/{path.name})"
        for heading in _sections(path):
            for check in re.findall(r"`([a-z_]+)`", heading.partition(" — ")[0]):
                assert check in rows, (path.name, check)
                assert rows[check][1] == here, (check, path.name, rows[check][1])


def test_every_guide_file_is_in_the_index():
    text = INDEX.read_text(encoding="utf-8")
    for path in sorted((LINTERS / "guide").glob("*.md")):
        assert f"](guide/{path.name})" in text, path.name
