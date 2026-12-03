"""The words a GEDCOM file shows its reader: `vocabulary.toml`, in the corpus's language.

Content, not the interface — the file is written in the language of the records it carries, whatever
language the program speaks (`verso.core.i18n` does not translate content). A key is dotted
(`name.written`); a value is a `str.format` template.
"""
from __future__ import annotations

import tomllib
from collections.abc import Mapping
from functools import cache
from importlib import resources
from typing import Any


@cache
def _words() -> dict[str, str]:
    text = resources.files(__package__).joinpath("vocabulary.toml").read_text(encoding="utf-8")
    out: dict[str, str] = {}

    def flatten(table: Mapping[str, Any], prefix: str) -> None:
        for key, value in table.items():
            if isinstance(value, Mapping):
                flatten(value, f"{prefix}{key}.")
            else:
                out[f"{prefix}{key}"] = str(value)

    flatten(tomllib.loads(text), "")
    return out


def word(key: str, **params: object) -> str:
    """The word of `key`, its `{…}` filled from `params`; a key the vocabulary lacks is a `KeyError`."""
    return _words()[key].format(**params)


def known(key: str) -> bool:
    """Whether the vocabulary has a word for `key` (a role or a kind it may not name)."""
    return key in _words()
