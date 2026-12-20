"""A toy command whose folds do not load: a FoldErrors out of the command."""
from verso.core.folds.model import FoldError, FoldErrors, Site

if __name__ == "__main__":
    raise FoldErrors([FoldError(Site("persons/toy.py", 3), "r1:toy/1/b is already in person a"),
                      FoldError(None, "toy_1: refused")])
