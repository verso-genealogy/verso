The records JSON says which held lists hold a record: a record on Familio's review list writes `listed` beside
`review`, and the export reads every held list. A corpus's records JSON moves only where a village has Familio's list
(`unreviewed_on_familio.tsv`): each record it holds gains `listed`, and the village's `index.json` gains the list as an
input. Every other export, and every Terraform tree, CSV and Familio module, moves no byte.
