# Consolidation

**English** · [Русский](consolidating.ru.md)

One person appears in many records — christened, married, godfather to a neighbour's child, buried — and
each record gives a profile of its own. Consolidation joins the records that are one person into one
profile on Geni. A village says which records are whom in its consolidation config,
`<village>/generate_config_names.py`, and `verso generate-tf` writes one profile for each
([from the DSL to Geni](geni.md)).

A village can also say this as [person folds](persons.md): `persons/*.py` and `geni.py`, by the records' ids. This is
the newer form, the one a village keyed by its records' ids (`[geni] addresses = "r1"`) uses; the config below and its
res_names belong to a village [addressed by res_name](compatibility.md#the-workspaces-schema), a way that goes in 0.2. The
rules, the finders and the Geni side on this page hold for both.

Two rules hold throughout:

- **Finding is read-only; joining is explicit.** Every command that looks for people to join, or for a join
  gone too far, only reads and reports. What changes anything — an edit of the config, a merge on Geni
  (`geni profile merge`, which Geni cannot undo), `terraform apply` — is a decision a person takes, on
  both records read. A question «are these two one person?» is answered by reading, not by merging.
- **It goes in rounds.** A join made shows the next one; a merge on Geni leaves its relatives to merge
  after it. Expect to run the channels again after each apply.

## The config

```python
profiles_to_consolidate = {
    "nikolaj_ilich_falaleev": {
        "generate_moved_block": True,
        "profile_names": [
            "_1850_01_03_nikolaj_ilich_falaleev_mk_births_1_god_parent_1",
            "_1850_04_14_nikolaj_ilich_falaleev_mk_births_1_father",
        ],
    },
}
profile_move_list = {}
```

An entry's key is the person's res_name, the Terraform address of the joined profile; `profile_names`
are the records' own res_names (sorted), each folded into it. The keys an entry takes:

| Key | What it does |
|---|---|
| `profile_names` | the records that are this person (required, not empty, sorted) |
| `preference` | a `GeniProfile` whose name fields (first, middle, last, maiden) are the values to keep where the records disagree; its `nicknames` are kept as aliases, so a record's variant that matches one is no conflict |
| `override` | a `GeniProfile` whose values replace what the records give, after every merge: names, residence, occupation, an event's date or place, `nicknames` whole; its `about` is added |
| `additional_info` | `GeniProfile`s merged in like one more record: a field the records leave empty is filled, a residence replaces theirs, a given name that differs becomes an alias, an event takes the better date, `projects` and `nicknames` are added to, `about` is appended; a value the person already has changes nothing |
| `ignore` | `GeniProfile`s whose name fields (first, middle, last, maiden, title) and event dates are dropped wherever a record gives them — no conflict, no alias, no widening of a date; other fields are not matched |
| `lifecycle_ignore_changes` | attributes Terraform should not change on Geni (`["projects"]` for a profile another manager holds) |
| `generate_moved_block` | write the state-continuity blocks for this person (below) |
| `keeper` | the record whose Geni profile the person keeps; `profile_names[0]` by default — pin it on a person already applied, or a record of an earlier date sorted first takes its place and the generated `moved` points at the wrong profile (`verso generate-tf` warns) |
| `adopt_external` | the person is a profile that was on Geni before: every record is let go, none moved |

`preference` chooses among the values the records give, `override` replaces them, `additional_info` adds
what they lack, and `ignore` throws one away. An `ignore` of the value `preference` keeps defeats it: the
pin is set, then scrubbed, and the variant it was meant to reject wins (CCN011).

`unions_to_consolidate` does the same for unions: a key and its `union_names`, with
`undocumented_partner`, `undocumented_children`, `exclude_children` and an `override` of the wedding's date
and place. `profile_move_list` (record → person) must be defined, `{}` will do: the library adds every
`profile_names` record to it. The unions' move list it does not fill: without a `union_move_list_v2` that
the config builds, `unions_to_consolidate` folds nothing.

```python
union_move_list_v2 = {name: key for key, entry in unions_to_consolidate.items() for name in entry["union_names"]}
```

**State continuity.** With `generate_moved_block: True` the generator writes, into
`_moved_consolidated_profiles.tf`, a `moved` from the keeper's address to the person's — the keeper's Geni
id becomes the person's — and a `removed { destroy = false }` for every other record, which Terraform lets
go without deleting the profile on Geni. Without them a join plans as deletes, and
[the gate](geni.md#the-gate) refuses it. They matter for one apply;
[`verso stale-moved`](geni.md#folds-that-have-landed) finds the ones that have done their work. The unions'
blocks are written by hand.

### Checking the config

```
verso lint-config Степанчиково/generate_config_names.py
```

`verso lint-config` reads the config without running it (`./generate_config_names.py` without a path) and
exits 1 on any finding; `--json` prints them for a tool. Entries a config adds with
`profiles_to_consolidate.update({...})` are read with the literal, CCN008 and CCN009 aside:

| Code | The finding |
|---|---|
| CCN000 | the config's tables are not literal dicts |
| CCN001 | a person's key twice |
| CCN002 | one record in two persons |
| CCN003 | one record twice in one person |
| CCN004 | a person's `profile_names` missing, empty or not a list of strings, or an entry (of either table) that is not a dict |
| CCN005 | a key the entry does not take |
| CCN006 | a `GeniProfile(...)` with a positional argument, a `**`, or a field it does not have |
| CCN007 | `generate_moved_block` not a bool |
| CCN008 | a record that is another person's key, or a person of several records keyed by one of them |
| CCN009 | `profile_names` not sorted (`verso detector --normalize-sort` sorts them) |
| CCN010 | a nickname that repeats the surname or the maiden name |
| CCN011 | an `ignore` of the value its own `preference` keeps |
| CCN012 | a `keeper` never read (no `generate_moved_block`) |
| CCN013 | a `keeper` that names no record of the person |
| CCN014 | one key twice inside one entry (Python keeps the last) |

`verso generate-tf` says, as it writes the tree, which values two records disagree on and which pins did
nothing ([writing the tree](geni.md#writing-the-tree)). Two commands clean after it:

- `verso stale-stubs --village V` — CST001 (a person's entry) and CST002 (a union's) name a record the DSL
  no longer gives, so they fold nothing and the duplicate they were written for stands. It translates the
  village and exits 1 on a finding not in `<village>/consolidation_stale_baseline.txt`
  (`--update-baseline` rewrites it); `--suggest` says for each whether the record is already folded under
  its new name (dead text), its duplicate is live in the tree (a lost fold), or no record answers it
  (for a person to read), and exits 0;
- `verso strip-dead-overrides --village V` — deletes the `override` fields ROV001 calls dead from the
  config's literal (`--dry-run` only says which); an `override` written on one line, and the
  `.update({...})` blocks, it leaves for a hand. Generate again: the tree must not move by a byte.

## Finding people to join

These read the village's records and the config, and change nothing. A candidate is read on both records
before anything is joined.

```
verso candidates --sweep --village Степанчиково
```

- `verso candidates` — scores the people of one year's file (`--tf-file terraform/geni/mk_1850_birth.tf`, or
  `--year 1850 --type birth`; types `birth`, `marriage`, `death`, `census`) or of the whole village
  (`--sweep`) against the rest, on the family around them: a shared spouse or relative counts, a name alone
  is at most `low` (`--sweep` leaves `low` out). It writes `<name>.candidates.json` and
  `<name>_consolidation_report.md` into the village (or `--out FILE` for the JSON, the report beside it),
  and for each `high` group a `profiles_to_consolidate` entry ready to paste — in a village keyed by its
  records' ids the `person(…)` and `geni(…)` calls; it never edits the config or the folds.
  `--no-infants` turns off the pairing of a child's birth with an infant's burial; `--geni-matches` also
  asks Geni's matches of the profiles already applied. It exits 0.
- `verso union-duplicates --village Степанчиково` — two people of one name inside one union, likely one
  person written twice. `--sibling-gap` (2) is the years apart below which two children of one name are
  kept as a candidate; `--all` shows the pairs it set aside (a name given again after a death, siblings,
  one household, two christenings, alive after a death) and why. Its report is headed `union-dups:`.
- `verso split-couples --village Степанчиково` — one couple spread over unions held by different profiles:
  a census household beside its metric-book twin, a join half done. Join both spouses first, then run
  `verso union-duplicates` for the children. `--generation-gap` (25) sets apart a couple of the same names
  a generation later.
- `verso name-variants --village Степанчиково` — a record not yet joined whose surname the person of the
  same name and father already carries.
- `verso reconcile --village Степанчиково` — a name-list line or an external card (a court record, a war
  card) and the person it is: CANDIDATE (one; HIGH when the card states a birth that can be checked, or
  when its neighbours on a list ordered by household back it), AMBIGUOUS (several, none backed), NONE.
  `--parents` asks the same of the parents a civil act names.

- `verso alike --village Степанчиково` — every pair the channels above propose, once each, with what agrees
  in the records of the two (a spouse, a father, a mother, children, a surname, a birth) and what differs
  (sex, father, mother, birth, death, one roll that counts them both, children one person cannot have had).
  Pairs with nothing against them stand first. `--json` gives the same as codes with their parameters: each
  person by a mention (its `r1` id and slug) and, once folded, by the fold's id; a shared spouse who is not
  folded either comes with its own two mentions (`pair`), since folding one half of a couple leaves two
  marriages. `--out FILE` writes to a file. A pair in whose records nothing agrees is only counted. It
  exits 0.

Two people a fold keeps apart, `different(…)` ([person folds](persons.md)), are proposed by none of these:
an answer given once is not asked again. It holds for the whole fold — a mention kept apart from one
mention of a person is kept apart from the person —, and `--all` shows such a pair as SAID_APART. A group of three or
more that `verso split-couples` or `verso union-duplicates` finds stands for the others, and names the two kept apart.

All but `verso candidates` and `verso alike` take `--json` and `--all` (where they set findings aside), and
exit 1 on a CANDIDATE.
`verso name-variants --audit-folded` and `verso reconcile --audit-folded` replay the joins already made and
say whether the channel would have found each (exit 1 on any it would miss).

## A join gone too far

A join of two people into one shows in what the records then say of one life. Beside the facts layer's
checks ([the checks](checks.md#across-records-after-consolidation)):

- `verso age-conflicts --village Степанчиково` — a parent too old or too young at a child's birth
  (`--mother-max` 50, `--father-max` 70, `--mother-min` 12, `--father-min` 12). A birth known only as a range
  is tested at its kindest end; a parent of unknown sex gets the father's bounds.
- `verso estate-conflicts --village Степанчиково` — one person's records in different estates
  (`--min-estates`, 2). `--pairs` ranks the pairs of estates: `ALIAS` (owners of one name and patronymic),
  `SAME` (one owner's family), `----` (different families: the strongest sign). Owners the corpus's
  `estates.toml` lists as one (`[owner_aliases]`) are no finding. A clerk misbooks an estate now and then,
  so it is a sign, not a proof.

Both exit 1 on a finding and take `--json`.

## From a plan

These read the saved plan, `_plan.json` ([the plan](geni.md#the-plan)).

- `verso detector` (in the village's directory; `--plan`, `--config`) — the profiles the plan shows sharing
  one Geni id, which is what a merge on Geni leaves: it prints the config entries that join them, the
  `moved` and `removed` blocks for the unions that collapse with them, the documents that would be
  replaced, and the `terraform state mv` / `rm` lines. `--write` adds the entries to the config and deletes
  the entries of persons folded into another. It exits 0 whatever it found. Run it on a refreshed plan,
  after the merge. A village keyed by its records' ids (`[geni] addresses = "r1"`) it refuses, exit 1: its
  plan names keys, and the detector writes res_names. There a fold is written by
  `verso tree-conflicts --write` or by hand, and `verso generate-tf` writes the `moved` and `removed` of
  folds. The command goes in 0.2 with the res_name addresses ([compatibility](compatibility.md#the-workspaces-schema)).
- `verso triage-unions --village Степанчиково` — each union the plan deletes or replaces: `husk` (no
  partners, no children — safe), `live-couple` (partners — prefer a `moved`), `live-children` (children — a
  `moved` or `removed { destroy = false }` is needed); and an update that changes both the partners and the
  children, a union bound to the wrong couple. Terraform does not show a set before the apply when the plan
  creates a new member of it: if both change and one is not shown, the union is listed apart, to be checked by
  hand. In a village keyed by its records' ids no delete is safe: each
  line says to let the key go (`verso r1-forget`) or to pin it (`union_keys.tsv`). A report, not a gate: [the gate](geni.md#the-gate) is
  `verso verify-plan`.
- `verso audit-unions` and `verso audit-matches` (in the village's directory) ask Geni, before an apply:
  whether a union the plan creates already exists there (then `terraform import` it, and
  `undocumented_children` for children Geni holds that the records do not), and whether a profile the
  village manages has pending matches on Geni. Each exits 1 when it finds one. A `geni` call that fails
  counts as nothing found: read the output for its error.

## The Geni side

A record let go with `removed { destroy = false }` is half a join: Terraform forgets its profile, and only a
merge on Geni folds it into the person.

```
verso merge-plan --village Степанчиково
```

`verso merge-plan` reads that half off the plan and the config and lists the work in its order: the merges
to run before the apply (a profile that is a partner or a child of a union the plan rebuilds: Geni will not
swap a partner of a full union — «Marriage already has two partners» —, so the ids must agree first), the
unions to read after them, the merges after the apply (profiles in no union: godparents, witnesses), the
unions to detach a child from, and the conflicts to read. It finds the
person of each forgotten profile in the config, in the unions the plan rebuilds, or in the config's git
history; `--into DUP=CANONICAL` names one by hand. One it cannot place is UNRESOLVED, one the config and the
unions place differently is a CONFLICT: neither is ever run, and either exits 1. Merges that go round, two profiles
named into each other, are UNRESOLVED. A profile whose Geni id one the plan keeps has too is merged already, and a
CONFLICT where the config or `--into` folds it into another. Nor is a member
detached from a union while a merge is open so: the member's own, or that of a partner of the union or of the other
union that holds the member. The detach is a note, with its command, until that merge is settled. So is a detach
from a kept union that the merges make one couple with another kept union holding the member: Geni fuses the two.
It reads `.plan` or
`.plan-fast` through `--plan` too, and warns when the plan is newer than the `_plan.json` it read.

It runs the merges itself only when told: `--run-before` the merges before the apply, `--run-after` those
after it and the detaches, each a second apart (`--pause`), logged to `<village>/_merge_plan_log.tsv`, each
checked first so a merge already done is skipped. A profile that stands in several unions is detached by the
web id of the one to leave (`geni profile unions`): the union whose partners and children are those of the
plan's union, read on Geni. Where none or several match, or the tree view lists fewer unions than the API, the
detach fails and names the unions: it never guesses.

A union that gets a member the same plan creates shows Terraform none of that set before the apply: the new
member's id is not known yet, and the set is unknown whole. `verso merge-plan` detaches nobody from such a set and
names the union in a note: run it again on the second, refreshed plan, which lists a member really dropped.
A child of a forgotten union that may stand in such a set is named in a note of its own, with the command: no later
plan lists it. Two unions the merges give the same partners fuse before the new one comes, and need no detach. A merge whose place in the unions cannot be checked for the same reason still runs as the config says, with a
note to check it by hand.

`--check-unions` reads the unions. A merge on Geni cannot be undone.

```
verso conflict-capture --village Степанчиково
```

A merge on Geni leaves data conflicts where the two profiles held different values. Resolved bare, the
survivor's values win and what another contributor added is lost; and only what the config holds survives
the next apply. `verso conflict-capture` reads the conflicts of the village's profiles (`--profile` for
one): `external_added` (the survivor had nothing, the merged profile had a value) and `disagreement`, and
prints the `preference` or `override` that would keep each. `--write` writes them into the person's
`additional_info` as a note in its `about`; a value to keep as a field is for you to write. `--resolve`
resolves the conflicts on Geni — on its own, whether or not `--write` was given, and it cannot be undone.
It exits 0. Duplicate relatives a merge leaves behind are [tree conflicts](geni.md#tree-conflicts).
