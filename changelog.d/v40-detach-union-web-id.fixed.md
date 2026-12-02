- `verso merge-plan --run-after` detaches a profile that stands in several unions by the web id of the union
  to leave, where it handed `geni profile detach-union` the short `union-…` id: go-geni matches a short id by
  the children and one shared partner, so a one-parent union the plan forgets and the couple's union it keeps
  both matched, and the detach failed as ambiguous. The web id is the one of the unions `geni profile unions`
  lists whose partners and children are exactly the plan's union's, read on Geni; nothing looser is tried. A
  profile in one union keeps the short id. Where none or several match, or the tree view lists fewer unions
  than the API, the detach fails and names the unions and the command to run by hand.
