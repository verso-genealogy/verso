- The names and the святцы work with no workspace: where no `verso.toml` is found from the working directory up and
  `VERSO_WORKSPACE` is unset, `verso names explain`, `verso svyatcy near` and `dates` and the functions of
  `verso.ru.naming` answer from the names base the package ships, alone, and say so once on stderr. `verso names add`,
  `remove`, `pin`, `unpin`, `check` and `verso svyatcy coverage` refuse with a line saying they need a workspace.
  A workspace found, or named by `VERSO_WORKSPACE`, always wins; inside one nothing moves.
- `verso.core.workspace.WorkspaceNotFound`, the `WorkspaceError` of a search that found no `verso.toml`, and
  `workspace.current_or_none()`, the workspace or None when there is none to find. `verso.ru.naming.layers.base_only()`
  and `sources_or_base(ws)`: the lexicon's sources with no workspace.
