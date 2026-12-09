"""Person folds: which mentions of a village's records are one person (`model`), loaded from the village's
`persons/*.py` and checked against the records (`load`, `index`), answered as `Identity` (`identity`).

The core knows no vocabulary of a person: what a fold says of one — its name forms, researched facts — is the
plugin's, kept as an opaque bag of options. The plugin gives the rules a fold is checked by (`plugins.folds()`):
a persona's slug, whether a record is admitted, whether a slot is a person, what a record implies.
"""
from verso.core.folds.model import Different, FoldError, FoldErrors, Folds, Implied, Mention, Person, Site

__all__ = ["Different", "FoldError", "FoldErrors", "Folds", "Implied", "Mention", "Person", "Site"]
