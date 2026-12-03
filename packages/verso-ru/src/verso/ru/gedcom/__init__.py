"""GEDCOM from records JSON: the facts layer's personas projected into `verso.core.targets.gedcom`'s model.

The model and the two writers know no language and no record kind; this package owns every word a reader sees
(`vocabulary.toml`) and every mapping of an assertion to a GEDCOM structure. The input is records-v1 file nodes
alone — no DSL file is executed.
"""
from verso.ru.gedcom import vocabulary
from verso.ru.gedcom.index import InputRefused
from verso.ru.gedcom.options import GedcomOptions
from verso.ru.gedcom.projection import GedcomInvalid, Projected, project, write, write_checked

__all__ = ["GedcomInvalid", "GedcomOptions", "InputRefused", "Projected", "project", "vocabulary", "write", "write_checked"]
