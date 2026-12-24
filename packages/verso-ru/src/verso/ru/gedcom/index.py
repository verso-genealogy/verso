"""The replayed export (`verso.ru.pipeline.replay`) with the `#` notes a GEDCOM file carries, an AI's marked by the
vocabulary's word."""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from verso.core.records.notes import AI_NOTE, NOTE
from verso.ru.gedcom import vocabulary
from verso.ru.pipeline import replay
from verso.ru.pipeline.replay import InputRefused, NodeIds, record_id_of

__all__ = ["Index", "InputRefused", "NodeIds", "record_id_of"]


@dataclass
class Index(replay.Index):
    def notes_of(self, record_id: str, *, ai: bool) -> tuple[str, ...]:
        """The `#` notes on a record's node: the researcher's (`note`), then with `ai` an AI's (`ai_note`) marked
        «ИИ: », each in the file's order."""
        return _texts(self.record_of(record_id)[3], ai=ai)

    def file_notes_of(self, path: str, *, ai: bool) -> tuple[str, ...]:
        """The `#` notes on a file's node (its own and those bound to nothing), as `notes_of` gives a record's."""
        return next((_texts(doc, ai=ai) for rel, doc in self.files if rel == path), ())


def _texts(node: Mapping[str, Any], *, ai: bool) -> tuple[str, ...]:
    """The researcher's notes as written, then with `ai` an AI's, each once opened by the vocabulary's mark («ИИ: …»); an empty
    AI's note (a bare `# ai:`) is none, as an empty note of the researcher's is dropped where the notes are written."""
    marked = node.get(AI_NOTE, ()) if ai else ()
    return (*(str(n["text"]) for n in node.get(NOTE, ())),
            *(vocabulary.word("ai_note", text=str(n["text"])) for n in marked if str(n["text"]).strip()))
