- CAI002 measures a roll's two age columns by the previous revision the roll itself writes (`prev_revision_year=`), and
  by the revision chain only where it writes none. A roll of a year the chain does not know, such as 1782, is checked too
  once it writes one. The household page's `age_gap` takes the same year as `previous_year=`.
- A roll judged as a whole is judged again at every edit: the age that brings it back to its year gives CAI002 at each member
  still off it, in place of the one CAI006.
