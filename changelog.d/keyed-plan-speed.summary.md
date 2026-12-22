The Terraform tree of a village keyed by its records' ids (`[geni] addresses = "r1"`) is written so that a plan of it
is linear in its resources: a reference to a profile of the `for_each` and `resources.tf` change their text, and
`verso generate-tf` has to be run again there. No address, no attribute and no value changes, so the regenerated tree
goes in the commit that moves the pin, and a refreshed `terraform plan` of it must say «No changes» before that
merges. A village of the `res_name` addresses gets the same bytes as before.
