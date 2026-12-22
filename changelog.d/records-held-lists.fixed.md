- The records export no longer refuses Familio's mark (`on_familio`): it wrote no word of Familio's list, so a reader
  of the JSON could not tell a record on Familio from one held everywhere.
- Read from the records JSON, a module is never handed Familio's mark: a walk sets it where it asks for Familio's
  list, as from the DSL, so a record on Familio's list alone cannot reach Geni's translation.
