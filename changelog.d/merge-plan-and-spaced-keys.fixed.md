- `verso merge-plan` no longer reads a union's living members as dropped when the same plan creates a new member of it.
  Terraform shows none of such a set before the apply, and the command listed everybody in it for
  `geni profile detach-union`; with `--run-after` it detached them. It now detaches nobody from a set it cannot read,
  names the union in a note, and asks for a run on the second, refreshed plan. For the same reason it no longer calls a
  forgotten union a child's only parent union, nor picks a merge's canonical by a union's children, where the child
  may stand in a set it cannot read: it says so, as it does of a merge it cannot check against the unions.
- `verso merge-plan` no longer lists a detach from a union the plan keeps under another address.
- `verso r1-move` and `verso r1-forget` take the ids of a village or a shelfmark with a space in its name
  (`r1:Малые Глупцы/12-3-45 А/…`). Every such id was refused as no id of rule r1.
