- `verso triage-unions` no longer calls a union a suspected mis-binding when the plan creates its new partner or child.
  Terraform shows none of such a set before the apply, and the report read everybody in it as removed. A union whose
  partners and children both change, one of the sets not shown, is listed apart, to be checked by hand.
