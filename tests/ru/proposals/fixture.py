"""The proposals tests' corpus: the mini village's own export, and a sheet written beside it. All invented."""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

import village_fixture
from verso.core.pipeline.records import export_village

VILLAGE = "Маниловка"
BIRTHS = "r1:Хлестаковка/755-473-169/1900/birth"
DEATHS = "r1:Хлестаковка/755-473-169/1900/death"
ROLL = "r1:Маниловка/10-4-4044/1858/household/1"

SURNAME = ('path = "father/surname.original"', 'was = "Примеровъ"', 'value = "Промеровъ"')


@dataclass(frozen=True)
class World:
    village: Path
    records: Path

    def sheet(self, *proposals: str, name: str = "sheet", head: str = "") -> Path:
        path = self.village / "proofsheets" / name / "proposals.toml"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(f'schema = "proposals-v1"\nid = "{name}"\nsource = "read again"\n{head}\n'
                        + "\n".join(proposals), encoding="utf-8")
        return path

    def kept(self, *rows: str) -> Path:
        path = self.village / "proofsheets" / "kept.toml"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text('schema = "kept-v1"\n' + "\n".join(f"\n[[kept]]\n{row}" for row in rows) + "\n",
                        encoding="utf-8")
        return path


def world(tmp: Path) -> World:
    root = village_fixture.root(tmp)
    export_village(root / VILLAGE, root / "records")
    return World(root / VILLAGE, root / "records")


def proposal(id_: str, record: str, *sets: tuple[str, ...], who: str = "", comment: tuple[str, str] | None = None) -> str:
    """One `[[proposal]]` of `sets`, each the lines of its table."""
    lines = ["[[proposal]]", f'id = "{id_}"', f'record = "{record}"', 'why = "the hand is clear"']
    if who:
        lines.append(f"who = {who}")
    for one in sets:
        lines += ["[[proposal.set]]", *one]
    if comment is not None:
        lines += ["[proposal.comment]", f'path = "{comment[0]}"', f'was = "{comment[1]}"']
    return "\n".join(lines) + "\n"


def change(path: str, was: str, value: str | None) -> tuple[str, str, str]:
    return f'path = "{path}"', f'was = "{was}"', "clear = true" if value is None else f'value = "{value}"'


def tree(root: Path) -> Mapping[str, bytes]:
    return {p.relative_to(root).as_posix(): p.read_bytes() for p in sorted(root.rglob("*")) if p.is_file()}
