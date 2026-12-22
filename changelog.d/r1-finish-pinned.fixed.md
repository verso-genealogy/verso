- `verso r1-finish` refused a village with a pinned profile (`lifecycle_ignore_changes`) once a row of `r1-map.tsv` led
  one of its fold's res_names to the profile's own resource, `geni_profile.pinned_<hash>`: the row was read as
  disagreeing with the translation. It is now held to the key the hash is of; a row to another profile's resource is
  refused as before.
