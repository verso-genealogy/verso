"""How the folds are written as source: a string literal, and the persons file a surname goes to.

Shared by what writes the folds — the codemod (`verso folds-migrate`) and the consolidation tools' writers
(`verso.ru.consolidation.fold_writer`) — so a file the one writes and the other extends reads as one hand's.
"""
from __future__ import annotations

import json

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
    stem = generate_res_name(surname).strip("_")
    for fem, masc in (("ova", "ov"), ("eva", "ev"), ("ina", "in"), ("yna", "yn"), ("aja", "ij")):
        if stem.endswith(fem):
            return stem[: -len(fem)] + masc
    return stem or NO_SURNAME
