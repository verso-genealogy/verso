"""The crop kinds of a `proofsheet-v1` spec and the keys each takes beyond the core's common ones — handed to the
core's `parse_spec`, which refuses a kind or a key declared here nowhere. There is no `file` kind: an image that is
not cut from an album's frames could not be rebuilt from the spec in another checkout."""
from __future__ import annotations

from collections.abc import Mapping

CROP_KINDS: Mapping[str, frozenset[str]] = {
    "record": frozenset({"record", "album", "folio", "number", "gender", "year", "record_kind", "household",
                         "piece", "row", "guess_ok"}),
    # A box may name the record it shows (`record`, or `number` with `record_kind` and `gender`): the manifest then
    # says how to remember it as the record's window.
    "box": frozenset({"album", "folio", "box", "angle", "record", "number", "gender", "record_kind"}),
    "spread": frozenset({"record", "album", "folio", "band", "layout"}),
    "column": frozenset({"album", "folio", "part", "col"}),
    "page": frozenset({"album", "folio", "marks"}),
}

__all__ = ["CROP_KINDS"]
