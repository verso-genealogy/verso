The records JSON says which held lists hold a record: a record on Familio's review list writes `listed` beside
`review`, and the export reads every held list. A corpus's records JSON moves only where a village has Familio's list
(`unreviewed_on_familio.tsv`): each record it holds gains `listed`, and the village's `index.json` gains the list as an
input. Every other export, and every Terraform tree, CSV and Familio module, moves no byte.
The export now pairs Familio's list with the DSL as it pairs Geni's: a file Familio's list names whose record calls
cannot be paired with its records stops the export, as it stops Familio's translation and the ratchet's check.
