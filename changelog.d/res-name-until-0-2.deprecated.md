- Addresses by res_name go in 0.2: a village whose `village.toml` does not say `[geni] addresses = "r1"` makes `verso
  generate-tf` warn (`DeprecationWarning`). An applied village moves with `verso r1-migrate` and `verso r1-finish`; one with
  no state yet writes the key and generates.
- `verso moved-blocks`, `verso detector` and `verso canonicalize-legacy-tf`, which work on those addresses alone, warn and go
  in 0.2 with them. In a village keyed by its records' ids they refuse, as before.
