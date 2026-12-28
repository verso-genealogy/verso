# From the DSL to Geni

**English** · [Русский](geni.ru.md)

A village's records become profiles, unions and documents on [Geni](https://www.geni.com) through
Terraform: `verso generate-tf` writes the village's Terraform tree from its DSL, Terraform plans it
against Geni with the provider `dmalch/genealogy`, and a gate reads the saved plan before anything is
applied. The commands name the village by its directory, `--village DIR`: `generate-tf`, `stale`,
`stale-moved` and `apply-converge` require it, the others take the current directory without it, and
`verso drift` is given the Terraform directory itself.

```
DSL ─ generate-tf ─▶ terraform/geni/*.tf ─ terraform plan ─▶ .plan ─ show -json ─▶ _plan.json
                                                                                     │
       apply ◀── verify-plan (the gate) ◀── document-sync, moved-blocks ◀────────────┘
```

Terraform and the `geni` command line are found on `PATH` first, then in the workspace's
`[tools] path` (`verso tools terraform` says where).

## What a village needs

`verso generate-tf` writes resources, never the scaffolding around them. The village keeps by hand, in
`<village>/terraform/geni/`:

- `main.tf` — `required_providers` with `dmalch/genealogy`, the backend (one state per village), and
  the `provider "geni"` block;
- `projects.tf` — a `data "geni_project"` for every project a profile joins.

The projects themselves are listed in the village's `village.toml`, `[geni]` (`projects`, and
`project_rules` for a project chosen by the place; see [the workspace](workspace.md#the-corpuss-data)).
A place the corpus's `places.toml` knows is written with its county, state and country.

A village whose records join one person into one profile also says which records are whom, and the
generator writes one profile for them all. It says so in [person folds](persons.md), `<village>/persons/*.py`
with `<village>/geni.py`, or in the older form, `<village>/generate_config_names.py`, whose
`profiles_to_consolidate` lists each person's records ([consolidation](consolidating.md)); never in both. A
village with neither gets one profile per record.

## Writing the tree

```
verso generate-tf --village Степанчиково
```

It writes `<village>/terraform/geni/` (or `--output-dir`): files per year and kind of book (`mk_` a metric
book, `rs_` a revision list, `ir_` a confession list, `ext_` external cards, `list_` a name list), the joined
profiles and unions in `consolidated_*.tf`, and the config's state-continuity blocks in
`_moved_consolidated_profiles.tf`. A full run deletes the `mk_` and `rs_` year files and the profile shards
it no longer writes — an `ext_`, `list_` or `ir_` file it no longer writes stays, and `verso stale` names
it —, then runs `terraform fmt` on the tree when Terraform is found. A record with `reviewed=False` stays
out of the tree unless the review ratchet's list holds it ([the review ratchet](review-ratchet.md)).

`--year 1850` (repeated, or `--year 1850,1851`) writes only those years' `mk_`, `rs_`, `ext_` and `list_`
files and leaves the consolidated ones alone: they need the whole village.

A DSL file that fails to import is skipped with a warning, and its records are missing from the tree.
`--strict` refuses that and exits 2 before writing anything.

The generator reports, on stderr, what the config made it do and did not need to:

| Exit | Report | Fails with |
|---|---|---|
| 3 | a value two records of one person disagree on, which consolidation dropped with no pin to choose it | `--fail-on-conflicts` |
| 4 | ROV001 — an `override` that sets a value the profile already had and silences no conflict | `--fail-on-conflicts` |
| 5 | RIG001 — an `ignore` that never matched | `--fail-on-conflicts` |
| 6 | RPF001 — a `preference` that never changed what the profile renders | `--fail-on-redundant-config` |
| 7 | RAI001 — an `additional_info` whose merge changed nothing | `--fail-on-redundant-config` |

The tree is written either way; without the flags these are warnings. The first code found wins, in this
order.

The tree is committed. A DSL edit not followed by `verso generate-tf` leaves it stale, and on a village
already applied a stale tree is dangerous: where profiles are addressed by res_name, a name changed in the
DSL changes the address of its profile, and Terraform would destroy the live profile and create another. In a
village keyed by its records' ids (`[geni] addresses = "r1"`) a name moves no address, but a corrected number
does ([a corrected record id](#a-corrected-record-id)). `verso stale` catches a stale tree
(see [drift and stale](#drift-and-stale)).

### When a revision's member died

A revision dates a death seldom, and more often says until when a member was alive. The generator writes the death on
the member's profile by the first row that fits what the line says:

| The line | The death on Geni |
|---|---|
| left by «умер», «умерла» or «умеръ», with the year | about that year, in the roll's village |
| the same, without the year | before the roll, about its year |
| a current age | after the roll's date |
| no current age, left alive in a known year: transferred, married out, sent for a soldier, fled | after about that year |
| the same, without the year, but with the age at the previous revision | after about the previous revision's year, where it is known |
| anything else | none |

- The first two rows ask for the whole reason: «умер от холеры» is not read as a death. Without a current age, any reason
  that speaks of a death («скончался», «убит», «за смертью») or of an empty household («двор пуст») gives no bound at all.
- An age that only repeats the previous one is no current age. A member the roll does not name (`hidden=True`) gets a death
  by the first two rows only, never an «after».
- In a [fold](persons.md) an exact later date of death wins over such a bound; of two bounds the later «after» stays, and of
  the same year the one without «about».

The father a roll implies but does not write (its head has a brother or a sister and no parent) has a profile too. He gets
a birth place only when every member the roll names states that place as their origin.

## The plan

The tools read the plan Terraform saved, shown as JSON, from fixed places in the village:

```
terraform -chdir=Степанчиково/terraform/geni plan -out=.plan
terraform -chdir=Степанчиково/terraform/geni show -json .plan > Степанчиково/_plan.json
```

`.plan` is in `terraform/geni/`, `_plan.json` in the village's directory. A plan with `-refresh=false` is
fast and asks Geni nothing: it compares the config with the state as stored, so it sees no edit made on
Geni since the last apply. The gate and `verso drift` need a refreshed plan for that.

## The gate

```
verso verify-plan --village Степанчиково
```

`verso verify-plan` reads `_plan.json` and refuses (exit 1) a plan that would lose something live on
Geni. It asks no network: everything it needs is in the plan. Run it on the exact plan about to be
applied; it refuses a `_plan.json` older than `.plan` (a `terraform plan` that was not exported again),
unless `--plan` names the JSON to read.

| Kind | What the plan would do | The usual cause and fix |
|---|---|---|
| `profile_delete` | delete a `geni_profile` — a real profile, its Geni id, its merges and edits | a record's res_name renamed with no `moved {}` block (`verso moved-blocks`), or a fold whose keeper is wrong |
| `profile_replace` | replace a `geni_profile`: the provider deletes the profile on Geni and creates a new one under a new id | `projects`, which forces a replace: a co-author put the profile in a project the config does not list — `additional_info` for that project, or `lifecycle_ignore_changes: ["projects"]` |
| `union_delete_with_children` | delete a `geni_union` that still holds children on Geni, detaching them | a `moved {}` to keep the union's id, or `removed { destroy = false }` |
| `document_replace` | force-replace a `geni_document`, losing its id and date | the text changed: `verso document-sync` first |
| `union_shared_id` | keep two live union resources that hold one Geni id (seen on a refreshed plan only) | Geni fused two unions when their partners were merged; one resource keeps the id, the others get a `moved` or `removed` (else the apply fails with «Marriage already has two partners») |
| `multi_parent_child` | put one child into two parent unions after the apply — a Geni duplicate-parents conflict the apply itself creates | a parent written as a profile of one record, never folded into his person: add the record to the person's `profile_names`, then `removed { destroy = false }` the union left over |
| `field_erasure` | empty, in place, a value Geni holds: a surname, a baptism, a wedding date, a death, an occupation, a partner or a child of a union | see below |
| `identity_shift` | in a village keyed by its records' ids, update a profile `r1:<record>/<role>` into the person (sex, name, patronymic, surname) another key of the record had — that key updated or deleted — or leave its own person to a key of the record the plan creates; across records, keys that take each other's person round — a swap, a cycle of three or more (a chain of namesakes is none; a swap whose one side is also respelled is not seen: in a migration `--moves-only` refuses it) | a person inserted into a list of the record (`relatives=[…]`), people moved between its slots: the profiles' state is to move with them (a `moved` a key), not their names |

A childless union deleted and created again is a warning (`union_delete`), not an error — but in a
village keyed by its records' ids (`[geni] addresses = "r1"`) a keyed union's delete — and its replace,
which deletes it — is an error. The key joined another union of the couple (`verso r1-forget`), was renamed — the
plan creates the same family under a new key: pin the old one in `union_keys.tsv` —, or its record's id was corrected
(`verso r1-move`). There the report's advice names these, and a `mention` in `persons/` for a profile to fold, not a
`moved` and `profile_names`; a union of `managed.tf` (`<label>#managed`) alone is let go of by hand. `multi_parent_child`
is read from what the plan says will exist after the apply, not from the changes alone: the pair is usually
one union already there and one being created, and neither looks wrong alone. A union whose children are
known only at apply is skipped.

**A field erasure** says whose value it is:

- **edited on Geni since the last apply** — the refresh brought it in: a co-author's edit, or a merge.
  Keep it in the config (`additional_info`). Only a refreshed plan sees this kind;
- **applied from this config before** — the generator stopped writing it. Fix the config or the record.

Not an erasure: a value Geni computes and the provider only reads (a union's list on a profile, an
event's name), a date or a place given another shape (a range narrowed to a day, a place name giving way
to an address), a set whose members are swapped, and a `removed` block's `forget`.

`--moves-only` is the gate of a migration's batch (`verso r1-migrate`): every resource change is to be a
`no-op` — a move is one — and anything else, an update, a create, a delete, a `removed` block's `forget`,
is `not_a_move`. The outputs are not read: the keyed tree's `<type>_keys_once` are new in its first plan.

`--allow-erasure` is for a loss that is meant: the erasures stay in the report, as warnings, and every
other check still refuses. `--json` prints the violations (`severity`, `kind`, `address`, `detail`) for a
tool.

The gate only reports. It has no switch to let a destroy through: a corpus that does mean one applies
the plan itself, having read the report. A wrapper around `terraform apply` that runs the gate first is
the corpus's own, and so is any override it offers.

## Documents before the plan

Geni's API does not give back a document's text or its projects, and cannot change the text. So the
state never holds them, and a document whose text changed plans as a force-replace — which the gate
refuses.

```
verso document-sync --village Степанчиково
```

`verso document-sync` reads the plan's changed documents, sets each one's text through the `geni` command
line (`geni document text set`, which posts only a text that differs), and writes the config's text and
projects into the Terraform state. The next plan has an in-place update, or nothing. `--no-update` only
patches the state; `--ids` and `--limit` restrict it to some documents; `--no-state` leaves the state
alone. A changed rendering of a document's text — a new release that writes ages otherwise — is the usual
reason to run it.

A document whose text did not reach Geni — `geni` answered an error, timed out, or is not there — keeps its
diff: its state is not patched, so the next plan still shows it. One such document makes the command exit 1,
naming it, and so does an id `--ids` names that the plan does not change; a state patch that fails exits 2. Run it again once Geni answers: the texts already set are posted no more.

## A renamed record

A record's res_name is the Terraform address of its profile. On a village already applied, a rename
with no `moved {}` block is a destroy and a create.

```
verso moved-blocks --village Степанчиково --dry-run
```

`verso moved-blocks` pairs each profile the plan deletes with one it creates **inside the same record** —
a metric-book entry, a revision list's household and member, a name list's line — first by the person's
name (the role moved: someone read into the wrong place), then by the role (the name changed). Then it
sorts the pairs:

- **AUTO** — the same person in the same role: only the surname changed, or nothing of the name (a
  corrected date). Written to
  `terraform/geni/_moved_auto_renames.tf`, a file the command owns and writes whole.
- **REVIEW** — the role moved, or the given name or patronymic changed. Printed, never written: a
  changed given name looks the same as another person in the same place. Confirm each is the same person,
  then copy its block into a file of your own.
- **UNPAIRED** — a delete with no create in its record: a real destroy. An external card and a joined
  person have no record to pair within, so their renames are always here; write their `moved` blocks by
  hand.

Without `--dry-run` it writes the AUTO blocks; plan again and the deletes should be gone. It exits 0
whatever it found: read the REVIEW and UNPAIRED lists.

A village keyed by its records' ids (`[geni] addresses = "r1"`) has no renames: a re-read name is an
`update` of its key. `verso moved-blocks` refuses it (exit 1, no plan read); a corrected record number
or sex is `verso r1-move`, and people moved between a record's slots are caught by
`verso verify-plan` (`identity_shift`). `verso canonicalize-legacy-tf`, which pairs by res_name too,
refuses it as well.

## A corrected record id

In a village keyed by its records' ids a key moves with its record's id: a corrected number, sex (`…/birth/m7` →
`…/birth/f7`), shelfmark or book's year (of a book of one record: below), or a mention's slot corrected (`…/witness1` → `…/witness2`). Correct the DSL
first, then:

```
verso r1-move --village V OLD NEW            # print the moved blocks and the ids to rewrite, change nothing
terraform -chdir=V/terraform/geni state pull > state.json
verso r1-move --village V OLD NEW --write --state state.json    # rewrite, and write the moved blocks
```

OLD and NEW are both a record's id or both a mention's. Every key that grew from NEW moves from the key OLD gave it:
the record's mentions' profiles, its document, its unions (`<record>#<kind>`; a mention's, `<record>#<role>`), and a
persona a pending fold still names. A fold's profile is its person's id, which does not move. Every id that names OLD
in `persons/*.py` and `geni.py`, and every pin of `union_keys.tsv`, is rewritten (`#` notes kept), and so are a record's
[proposals](scans.md#proposals-in-the-card); the blocks go into
`terraform/geni/_moved_r1_fix.tf`, chained after the other `_moved_*.tf`. Run again, it writes the same bytes. While
`legacy` stands, a `geni_union` whose `union_names` spell the record's number is corrected by hand: they are labels;
once it is gone they are keys (`<record>#<kind>`), rewritten with the rest. Refused, exit 1,
nothing written: a village not keyed, ids of different levels, `--write` without `--state`, the migration's batch
pending, OLD still in the DSL (or its slot taken by someone else), NEW not in it, a key the state holds, a key a
pending `moved` leads out of, a key another `moved` already leads
into, a `moved` that cannot be chained.

`--write` reads the state (`terraform state pull`'s JSON) and never moves into a key it already holds: that key is
another resource's, which the plan would destroy, its place taken by the record moved. That is a shift — № 4 read as
№ 5 and № 3 as № 4, both applied: `r1-move 3 4` is refused. Carry it one record at a time, from the end whose new id is
free: correct № 4 → № 5 alone, `r1-move`, apply, `verso stale-moved --prune`; then № 3 → № 4. A key of NEW that a
pending `moved` of a hand batch still leads out of (a forget, another move not applied) is refused too — declared
again, Terraform refuses the plan: take the correction back, apply the batch, prune it, correct again.

A corrected shelfmark or year moves every record of its book, and `r1-move` carries one: while the folds name another
record of the book by its old id, it is refused, the keyed tree not built. No command carries a whole book yet.

A key gone from the translation — a record removed from the DSL, two unions folded into one — is let go of, its
Geni resource kept:

```
verso r1-forget --village V KEY…             # print the blocks, change nothing
verso r1-forget --village V KEY… --write     # write them
```

For each KEY the pair `moved { from = <type>.<l>["KEY"] to = <type>.absorbed_<12 hex> }` and `removed { from =
<type>.absorbed_<12 hex> lifecycle { destroy = false } }` joins the same file: a key with `#` is a union's (a card's
`#scan-<n>` a document's), a record's id a document's, a mention's or a person's id a profile's. A key still in the
translation, or of no such form, is refused; one forgotten already is left as it is.

`verso generate-tf` writes the keyed tree's own state blocks (`_moved_consolidated_profiles.tf`,
`_moved_pinned_profiles.tf`) chained after these batches — every other `_moved_*.tf` of the tree's directory, which
stays as written: a fold into a person's id renamed (`verso folds-repin --person`) goes the keeper → the old id → the
new. A `moved` that cannot be chained after them (two from one address, a cycle) is refused, exit 2, and so is
any `moved`, a batch's or the tree's own, out of an address the tree declares again: Terraform would refuse the
plan, the moved object still existing. Two hand `moved` into one address are refused too (Terraform's «ambiguous
move statements»): a hand block is chained as it is written, or not at all. A comment may stand on any line of
a batch (`moved { # why`); a `moved` or `removed` that cannot be read — a side missing, a module's address, a key no
tool writes — is named and refused, never passed over (the fold writer names it beside the fold it did not write).

## Finishing a migration

A migrated village still folds by its `legacy` strings, and its `r1-map.tsv` maps its old labels to their keys. Once
the migration's batch is applied (and `_moved_r1.tf` pruned, or left with no block), the res_names are taken off:

```
verso r1-finish --village V            # print the edit of geni.py, change nothing
verso r1-finish --village V --write    # write it, and delete terraform/geni/r1-map.tsv
```

Every `legacy=[…]` is dropped. A keeper written as a res_name becomes its mention's id, and a pending fold
(`moved=True`) of two profiles or more with no keeper gets the first `legacy` string's written out, so its `moved`
starts where it did. A `geni_union`'s `union_names` become its unions' keys (`<record>#<kind>`; a res_name two unions
were minted as gives both) and its hints' profiles a mention's id; a fold's person id, a managed source (`data.…`) and
the fold's own name stay as written. `#` notes are kept: one inside a dropped list moves before the argument that
follows it.

The map is the village's translation as it stands: the label each appearance was minted as, the unions each union
name gathered. Where `r1-map.tsv` stands, it is held to it: a row that takes a res_name elsewhere than its key or its
fold's is refused (`geni_profile.pinned_<hash>`, the own resource of a profile with `lifecycle_ignore_changes`, is
read as the key it is the hash of). The edit is translated before anything is written, and its keyed tree (the
generated files, the folds' state blocks, the raw translation) is held to the bytes before: a byte that moves refuses
it. The command writes `geni.py` and deletes `r1-map.tsv`, nothing else — not `_moved_r1_reverse.tf.off`, not the
state. A village with no `legacy` and no res_name of the union side left is finished: said so, exit 0, nothing
written, so a run again changes nothing. A village whose `legacy` was removed by hand, its union side left in
res_names (read as before), is not: the command writes that side in keys. A keyed village with no tree, or with no
`geni()` entry, is finished the same way; one with no tree is translated with every review list it has, as
`verso folds-check` reads it, and needs no `union_keys.tsv`.

Refused, exit 1, nothing written: a village not keyed (with a tree, `verso r1-migrate` comes first; without one, the
switch, since only a keyed village folds by its mentions), the migration's batch pending, a keyed tree that cannot be
built, a res_name of `legacy`, a keeper or the union side that no key answers (or a hint's that two do and no fold holds:
a fold's own res_name of two appearances — twins' parents, one res_name for the two births — is one profile, its first key, as the
tree takes it), a union the keys would fold
elsewhere, a pending fold whose `legacy` stands in another order than its mentions (its state blocks would change
order: write `legacy` in the mentions' order, `verso generate-tf`, then again), a keyed tree that warns (a keeper
written out would silence a «keeper-pin» warning for good: the keeper the committed `_moved_consolidated_profiles.tf`
keeps is named, to write by hand once the state is checked), a row of `r1-map.tsv` that disagrees, a res_name the
rewrite cannot reach (not a string literal of the call), an edit whose tree moves a byte. Without libcst (the extra
`[dsl-tools]`) it says so, exit 1, as `verso r1-move` does.

After it `_moved_r1_reverse.tf.off` is a way back only with the finish and the migration both reverted in git (it is
written against the res_name tree), and only while no key has moved since (`verso r1-move`, `verso r1-forget`).

## Folds that have landed

A config entry with `generate_moved_block: True` writes a `moved` from its keeper to the person's
address and a `removed { destroy = false }` for each of its other records (an entry with
`adopt_external: True` writes a `removed` for every record and no `moved`). They are needed for one
apply. After it, the state holds the person alone, and the blocks are no-ops for ever.

```
verso stale-moved --village Степанчиково
```

`verso stale-moved` reads the state (`terraform state list`, or `--state-file` with its output) and
lists the entries all of whose addresses have left it — inert — and those still load-bearing. An entry
with one address still in state has not been applied, and its blocks are what stands between the next
apply and a destroyed profile: leave it. `--strict` exits 1 on an inert entry, `--json` prints both
lists, and `--prune` deletes `generate_moved_block` and `keeper` from every inert entry of the config
(in a village that writes its folds, `moved=` and `keeper=` from the person's `geni(…)` entry).
Prune is a choice, not a cleanup that must happen: the blocks cost nothing at plan time and are the way
back if the state is ever rolled back. After pruning, regenerate: only
`_moved_consolidated_profiles.tf` may change.

In a village keyed by its records' ids (`[geni] addresses = "r1"`) it builds the keyed tree, as `verso generate-tf`
does, and holds its keys to the state, each instance apart (`geni_profile.p["a"]` and `geni_profile.p["b"]` are two).
What the state still needs is what it reaches: the addresses it holds, followed along every `moved` — of every
`_moved_*.tf` beside the tree (a `_moved_manual_profiles.tf` by hand among them, the set `verso generate-tf` chains)
and of the tree's own, together. A block whose source (a `removed`'s label) is reached is load-bearing though the
state does not hold it — a link of a chain not applied (`r1-move 3 4`, then `4 5`; a person renamed twice), a fold
whose keeper a pending move carries —; only what nothing in the state reaches is inert:

- a fold's blocks are the keyed tree's — the keeper's `moved` from its mention's key, each other source's `moved` to
  `geni_profile.absorbed_<12 hex>` and its `removed`; `--prune` takes `moved=` and `keeper=` off an inert fold's
  `geni(…)`, and a fold no longer pending needs no keeper;
- the hand batches — the migration's `_moved_r1.tf`, `_moved_r1_fix.tf` (`verso r1-move`, `verso r1-forget`) and
  `_moved_person_ids.tf` (`verso folds-repin --person`) — block by block, an absorbed pair with its source. `--prune`
  drops the inert blocks and deletes a file it empties; a hand file no tool of ours writes is read for reach and never
  rewritten, and `_moved_r1_reverse.tf.off` and `r1-map.tsv` it never touches;
- a union built from more than one source whose key the state holds is pinned by `--prune` in `union_keys.tsv`,
  where no line pins it yet, so that a source with a smaller key joining it later moves no key. A pin already there
  wins; a line naming another key for the union is refused, exit 1, nothing written.

A plain run lists all three, `--json` adds `batches` and `pins`, `--strict` exits 1 on an inert fold or block, and a
keyed tree that cannot be built is said, exit 2.

It needs the state, so it runs where the backend is reachable, not in CI.

## Applying until nothing is left

A large apply against Geni rarely lands in one run: the API rate-limits and blocks partway. The shape is
plan, gate, apply, and again, until the plan says «No changes».

```
verso apply-converge --village Степанчиково
```

`verso apply-converge` runs that loop, at most `--max-rounds` times (5). Each round it plans, exports
`_plan.json`, and runs the gate:

- `document_replace` alone — it runs `verso document-sync`, then plans and checks again; a sync that fails
  (any exit but 0) stops the loop with the reason and that exit code, rather than syncing the same documents
  round after round;
- any other kind of the gate — it stops: that needs a person. It never passes `--allow-erasure`;
- any other apply error (a 429, a 5xx, a blocked request, a timeout …) — another round. Such an apply
  may have landed its write all the same: the next plan says so;
- `access denied` or `not authorized` — it stops: a profile another Geni user manages, which no retry
  will change. An entry's `lifecycle_ignore_changes: ["projects"]` stops Terraform from trying to add it
  to the village's projects.

A plan that fails stops it. It applies every plan the gate passes, with no one reading it: read the
first plan yourself before you start the loop. `--log-dir` also writes the output to
`<log-dir>/<village>-converge.log`. It exits 0 once the plan is empty.

## Drift and stale

Two different things:

- **stale** — the committed tree (or CSVs) is not what the DSL writes now. Fixed by generating again.
- **drift** — someone changed the tree on Geni. Fixed in the config.

```
verso stale --village Степанчиково
```

`verso stale` generates the Terraform tree into a temporary directory and compares it with the tree's
files git tracks (which files is git's index: a file not added is not in CI either); it does the same for
the CSVs committed in the year directories and for `terraform/familio/`. `--tf`, `--csv`, `--familio`
check one of them. In a village keyed by its records' ids it also names a hand-written file the generator
reads — `managed.tf`, a `_moved_*.tf` of yours — that git does not track. It exits 1 when anything differs; a corpus's CI runs it. It generates with `--strict`
and `--fail-on-conflicts`, and it needs Terraform for `terraform fmt`: a check that cannot run — a DSL file
that does not import, a fold conflict left unpinned, no Terraform, a DSL file that does not export its
CSVs — says why (the generator's exit code and its last lines, or the file and its error) and exits 1, and
the other checks still run. A DSL file that does not export stops the CSV check whole: no CSV is compared
until it does.

```
verso drift Степанчиково/terraform/geni
```

`verso drift` reads a saved plan (`.plan` in that directory, `--plan` for another, `-` for JSON on stdin)
and sorts each resource that changed on Geni:

| Class | What changed | The fix |
|---|---|---|
| MERGE | a profile's or union's id changed — merged on Geni | fold the record into the person: `profiles_to_consolidate` and `removed { destroy = false }`; in a village keyed by its records' ids, the record's `mention` in `persons/`, and in `geni.py` `keeper=` and `moved=True` |
| PROJECT-REPLACE | the projects force a replace | `additional_info` for a project the profile was added to; for a co-author's profile, which cannot be added, `lifecycle_ignore_changes` |
| CONTENT | a real value: a name, an event's date or place, the unions, the about | keep the co-author's value with `additional_info`, or correct the DSL |
| DERIVED-NAME | only an event's name, which Geni computes from the profile's | nothing |

Without a refresh the plan has no drift, and `verso drift` reads its planned changes instead. It also lists
the planned replaces, creates and deletes.

## Tree conflicts

A tree conflict on Geni is a profile left with duplicate close relatives after a merge: two parent unions
whose fathers or mothers are one person twice, or two spouses who are one. The `geni` command line lists
them (`geni tree-conflicts list`) and shows one; Geni has no command to resolve them. The fix is to merge
the duplicates on Geni, keeping the larger tree, and then tell the village's folds or its config, or the
next apply undoes the merge.

```
verso tree-conflicts --village Степанчиково
```

`verso tree-conflicts` lists the live conflicts (a listed one that no longer is is skipped), maps each
duplicate's Geni id to its Terraform profile (from the state: `terraform state pull`) and its person in
the village's folds or its config, and prints, per conflict, the `geni profile compare` and
`geni profile merge` to run and the fold to add. `--write`, after the merges on Geni, writes the folds
that are certain (AUTO): into the village's `persons/` and `geni.py`, or into `generate_config_names.py`
for a village that keeps one; it checks each merge happened first and refuses one that did not. In a village
keyed by its records' ids (`[geni] addresses = "r1"`) the state names a profile by its key, and a fold is written as
the village folds: by `legacy` while a string stands, as above; once none does, as the person's mentions and a
`geni(…)` entry with `moved=True` and a `keeper`, the id of the survivor's mention (a new person's id is made of its
name, and is never a profile's key the state holds — a person struck while its profile lives —, nor one a pending
`moved` leads out of), with no `legacy`. A fold whose survivor cannot be told is left to a person.
`--config` is the config's path, a relative one taken from `--village`; on a village that writes its folds the
default names no file, and the folds are read and written, as they are for a `generate_config_names.py.legacy`
named there (on such a village the `.legacy` is never written). A fold between two persons the village already
has, or of a profile another manager holds, is left to a person. `--manual` shows both parent unions of each
conflict, for a child whose mother must be chosen by hand; `--mapped-only` hides conflicts outside the
village's tree; `--collection` chooses Geni's list (`managed` by default). A conflict that is right as it
stands — a man's two successive wives, which Geni reports as duplicate spouses — is recorded in
`tree_conflicts_adjudicated.tsv` in the current directory (`focus_guid`, `role`, `absorbed_guid`, `reason`,
tab-separated) and not shown again. It exits 2 when Geni's list cannot be read or `--write` has nowhere to
write (the village has neither a config nor folds; refused before Geni is asked), and 1 when the folds
`--write` wrote do not load (the write is undone).

After `--write`, first the tree again from what was written: `verso lint-config` and
`verso generate-tf` for a village that keeps its config; `verso folds-check --translate` and
`verso generate-tf` for one that writes its folds. Then a refreshed plan exported to `_plan.json`;
`verso detector`, which reads it and prints the `moved` and `removed` blocks the merged unions need
(paste them into a file of your own); a plan exported again, now with the blocks; and
`verso verify-plan` — with no destroy. In a village keyed by its records' ids `verso triage-unions` takes the
detector's place: a union's key that goes is let go of (`verso r1-forget`) or pinned (`union_keys.tsv`), and no block is
pasted. The command prints these steps with the village's paths.
