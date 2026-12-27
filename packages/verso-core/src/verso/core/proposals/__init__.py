"""Proposals: other readings of a record's fields, offered to the owner beside the field (`proposals-v1`), and the
owner's refusals of them (`kept-v1`).

`spec` reads `<village>/proofsheets/<id>/proposals.toml` and `<village>/proofsheets/kept.toml`; `state` says how a
proposal stands against the record as it is now — computed, never stored; `write` adds refusals, carries both files
over a corrected record id and fills in whom a proposal is about; `wire` is the two as JSON, as a bundle carries them.

Nothing here applies a proposal: a reading taken is an ordinary edit of the record. The core knows no field of a
record beyond a path's shape (`spec.place`) and the three name parts of `Who`: which paths a proposal may name, and
what a record holds at one, are the plugin's (`state.Held`).
"""
