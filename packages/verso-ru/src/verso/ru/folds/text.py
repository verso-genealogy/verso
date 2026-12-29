"""How the folds are written as source: a string literal, and the persons file a surname goes to.

Shared by what writes the folds — the codemod (`verso folds-migrate`) and the consolidation tools' writers
(`verso.ru.consolidation.fold_writer`) — so a file the one writes and the other extends reads as one hand's.
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    import libcst as cst

NO_SURNAME = "_bez_familii"


def q(text: str) -> str:
    """A Python string literal of `text`, double-quoted (triple where it spans lines)."""
    if "\n" in text and "'''" not in text and "\\" not in text and not text.endswith("'"):
        return "'''" + text + "'''"
    return json.dumps(text, ensure_ascii=False)


def file_of(surname: str) -> str:
    """A persons file's name by surname: its res_name spelling, the feminine ending folded to the masculine."""
    from verso.ru.naming.transliteration import generate_res_name
    if not surname:
        return NO_SURNAME
    return _masculine(generate_res_name(surname).strip("_"))


def file_of_slug(slug: str) -> str:
    """A persons file's name by a mention's slug: its surname's, where the slug has one beside the given name and the
    patronymic."""
    words = slug.split("_")
    return _masculine(words[-1]) if len(words) > 2 else NO_SURNAME


def _masculine(stem: str) -> str:
    for fem, masc in (("ova", "ov"), ("eva", "ev"), ("ina", "in"), ("yna", "yn"), ("aja", "ij")):
        if stem.endswith(fem):
            return stem[: -len(fem)] + masc
    return stem or NO_SURNAME


def quoted(text: str) -> str:
    """A string literal on one line, as a rewrite in place writes it."""
    return '"' + text.replace("\\", "\\\\").replace('"', '\\"') + '"'


def _guards(module: cst.Module) -> set[int]:
    """The ids (`id()`) of the literals a call guards the records' reading with: a mention's slug, an implied pin."""
    import libcst as cst
    out: set[int] = set()

    class Find(cst.CSTVisitor):
        def visit_Call(self, node: cst.Call) -> None:
            func = node.func
            if isinstance(func, cst.Name) and func.value in ("mention", "implied"):
                at = 1 if func.value == "mention" else 2
                positional = [a for a in node.args if a.keyword is None]
                if len(positional) > at:
                    out.add(id(positional[at].value))

    module.visit(Find())
    return out


def person_literals(path: Path, old: str, new: str | None) -> tuple[list[int], str]:
    """The lines of the literals of `path` that are `old` (a guard aside), and the text with them `new` (None: as
    it is)."""
    import libcst as cst
    from libcst.metadata import MetadataWrapper, PositionProvider
    wrapper = MetadataWrapper(cst.parse_module(path.read_text(encoding="utf-8")))
    guards = _guards(wrapper.module)
    positions = wrapper.resolve(PositionProvider)
    lines: list[int] = []

    class Rewrite(cst.CSTTransformer):
        def leave_SimpleString(self, original_node: cst.SimpleString,
                               updated_node: cst.SimpleString) -> cst.SimpleString:
            if id(original_node) in guards or original_node.evaluated_value != old:
                return updated_node
            lines.append(positions[original_node].start.line)
            return updated_node if new is None else updated_node.with_changes(value=quoted(new))

    text = wrapper.module.visit(Rewrite()).code
    return lines, text


def named_by_familio(village: Path, old: str) -> Path | None:
    """The first file of the village's Familio side that names the person `old`."""
    word = re.compile(rf"(?<![\w]){re.escape(old)}(?![\w])")
    familio = village / "terraform" / "familio"
    for path in [village / "familio_kin.py", *(sorted(familio.rglob("*.tf")) if familio.is_dir() else [])]:
        if path.is_file() and word.search(path.read_text(encoding="utf-8")):
            return path
    return None
