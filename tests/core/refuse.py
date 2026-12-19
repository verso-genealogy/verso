"""A toy command whose records the ids refuse: a FormatError out of the command."""
from verso.core.records import FormatError

if __name__ == "__main__":
    raise FormatError("r1:toy/1/b~x: refused")
