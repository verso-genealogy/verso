"""What of a corpus is on Familio while unreviewed: the village's second list the review ratchet keeps
(`verso.core.ratchet`), beside Geni's (`verso.core.targets.geni.held`), and the mark a record listed there
carries once loaded for Familio's translation. A record so marked reaches Familio's projection and the
facts it reads; Geni's translation holds it as any unreviewed record."""
from __future__ import annotations

LIST_FILE = "unreviewed_on_familio.tsv"
# The attribute a loaded record carries while the list admits it onto Familio unreviewed.
ON_FAMILIO = "on_familio"

HEADER = """\
# Unreviewed records already on Familio — the review ratchet (verso/core/ratchet.py).
# A record with reviewed=False reaches Familio only while its fingerprint is here; a new
# one, or one changed without a review, is held. Lines only shrink: a review and
# `verso review-ratchet --prune` strike them; never add one by hand.
# A record taken back (reviewed until now) is added by `verso review-ratchet --target familio --extend`.
# file\tfingerprint\trecord
"""
