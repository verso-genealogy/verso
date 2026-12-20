- The names and the святцы answer with no workspace: where no `verso.toml` is found from the working directory up and
  `VERSO_WORKSPACE` is unset, `verso names explain`, `verso svyatcy near` and `dates` answer from the names base the
  package ships, alone, and say so once on stderr with why no workspace was found. In Python the functions of
  `verso.ru.naming` do the same once `use_base_without_workspace()` is called, or inside
  `with base_without_workspace():`; without it they need a workspace as before, and the error names the call.
  `verso names add`, `remove`, `pin`, `unpin`, `check` and `verso svyatcy coverage` refuse with a line saying they need
  a workspace. A workspace found, or named by `VERSO_WORKSPACE`, always wins; inside one nothing moves.
- `verso.core.workspace.WorkspaceNotFound`, the `WorkspaceError` of a search that found no `verso.toml`, and
  `workspace.current_or_none()`, the workspace or None when there is none to find.
