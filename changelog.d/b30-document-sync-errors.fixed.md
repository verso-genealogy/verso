- verso-ru, `verso document-sync`: a document whose text did not reach Geni — `geni` answered an error, timed out,
  or is not there — keeps its diff: its state is not patched, so the next plan still shows it instead of «no
  changes» over a text Geni holds the old way. One such document makes the command exit 1, naming them, and so
  does an id `--ids` names that the plan does not change; a state patch that fails after the texts reached Geni
  exits 2. It exited 0 always. `verso apply-converge` stops on a failed sync with the reason, where it synced the
  same documents again round after round.
