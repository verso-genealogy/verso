- pyright's `reportOptionalMemberAccess` and `reportArgumentType` are errors in `pyrightconfig.json`, no longer
  warnings: the library's code and its tests have none left, and `make lint` (CI's) now fails on a new one. A
  corpus whose own pyright config keeps its switches equal to the library's moves the two rules with it. No output
  moves.
