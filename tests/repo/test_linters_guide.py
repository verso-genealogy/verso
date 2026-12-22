"""The linters' guide: its index names every check and its codes, and leads to a section that is there."""
from __future__ import annotations

import re
from pathlib import Path

from verso.ru.linters.codes import LINTER_CODES

LIB = Path(__file__).resolve().parent.parent.parent
LINTERS = LIB / "packages" / "verso-ru" / "src" / "verso" / "ru" / "linters"
# The two linters that read no DSL: not in dsllint's registry, so not in LINTER_CODES.
OUTSIDE = {"names_csv", "dead_code"}
ROW = re.compile(r"^\| `([a-z_]+)` \| ([^|]+) \| ([^|]+) \| ([^|]+) \|$")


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
    for line in (LINTERS / "CLAUDE.md").read_text(encoding="utf-8").splitlines():
        if match := ROW.match(line):
            check, codes, file, section = (cell.strip() for cell in match.groups())
            assert check not in rows, f"две строки индекса для {check}"
            rows[check] = (_codes(codes), file, section)
    return rows


def test_every_check_has_its_row_with_its_codes():
    rows = _rows()
    assert set(rows) == set(LINTER_CODES) | OUTSIDE, set(rows) ^ (set(LINTER_CODES) | OUTSIDE)
    for check, codes in LINTER_CODES.items():
        assert rows[check][0] == list(codes), (check, rows[check][0], list(codes))


def test_every_row_leads_to_its_section():
    for check, (codes, file, section) in _rows().items():
        if file == "—":
            assert section == "—", check
            continue
        path = re.fullmatch(r"\[`(guide/[a-z-]+\.md)`\]\(\1\)", file)
        assert path, (check, file)
        headings = [line for line in (LINTERS / path.group(1)).read_text(encoding="utf-8").splitlines()
                    if line.startswith("## ")]
        named = section if section == "Other checks" else section.strip("`")
        wanted = "## Other checks" if section == "Other checks" else f"## `{named}`"
        heading = next((h for h in headings if h == wanted or h.startswith(wanted + " ")), None)
        assert heading, (check, path.group(1), section)
        if check in OUTSIDE:  # no registry to hold the codes to: the section's heading names them
            assert codes[0] in heading and codes[-1] in heading, (check, codes, heading)


def test_every_guide_file_is_in_the_index():
    text = (LINTERS / "CLAUDE.md").read_text(encoding="utf-8")
    for path in sorted((LINTERS / "guide").glob("*.md")):
        assert f"](guide/{path.name})" in text, path.name
