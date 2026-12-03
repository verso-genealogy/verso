"""What the reader of an export chooses (`GedcomOptions`), and how a request's strings say it."""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Literal, cast, get_args

Standard = Literal["5.5.1", "7"]
NameForm = Literal["modern", "written"]
Patronymic = Literal["both", "givn", "tag"]

_TRUE, _FALSE = ("true", "1"), ("false", "0")


@dataclass(frozen=True)
class GedcomOptions:
    """`standard` — the file's; `drafts` — the unreviewed records too, each marked; `names` — the primary NAME's
    form, the other always a second NAME; `patronymic` — in GIVN and a `_PATR` tag (`both`), GIVN alone, or the tag
    alone. The defaults are the owner's (03.12.2026); the command asks the standard itself."""
    standard: Standard = "7"
    drafts: bool = False
    names: NameForm = "modern"
    patronymic: Patronymic = "both"

    @staticmethod
    def parse(given: Mapping[str, str]) -> GedcomOptions:
        """Options from a request's strings (the App's port, the command's flags). A key or a value it does not
        know is a `ValueError` whose message is the key."""
        out = GedcomOptions()
        values: dict[str, object] = {}
        for key, value in given.items():
            if key == "standard":
                values[key] = _one_of(key, value, get_args(Standard))
            elif key == "names":
                values[key] = _one_of(key, value, get_args(NameForm))
            elif key == "patronymic":
                values[key] = _one_of(key, value, get_args(Patronymic))
            elif key == "drafts":
                if value not in _TRUE + _FALSE:
                    raise ValueError(key)
                values[key] = value in _TRUE
            else:
                raise ValueError(key)
        return GedcomOptions(
            standard=cast(Standard, values.get("standard", out.standard)),
            drafts=cast(bool, values.get("drafts", out.drafts)),
            names=cast(NameForm, values.get("names", out.names)),
            patronymic=cast(Patronymic, values.get("patronymic", out.patronymic)))

    @property
    def patronymic_tag(self) -> bool:
        """Whether the file carries the `_PATR` tag."""
        return self.patronymic != "givn"


def _one_of(key: str, value: str, allowed: tuple[str, ...]) -> str:
    if value not in allowed:
        raise ValueError(key)
    return value
