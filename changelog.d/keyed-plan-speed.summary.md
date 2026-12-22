The Terraform tree of a village keyed by its records' ids (`[geni] addresses = "r1"`) is written so that a plan of it is
linear in its resources: every reference to a profile and `resources.tf` change their text, and `verso generate-tf` has to
be run again there. No address, no attribute and no value changes, so a plan of the new tree has no changes; a village of
the `res_name` addresses gets the same bytes as before.
