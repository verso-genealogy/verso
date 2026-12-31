# Person folds

**English** · [Русский](persons.ru.md)

Person folds are the new form of a village's [consolidation](consolidating.md): which mentions in the records are
one person, said by the records' own ids instead of the profile names the Geni translator mints. It is two kinds of
file beside the year directories:

- `<village>/persons/*.py`: the folds themselves, one `person(…)` per person, in files by surname. They are
  neutral: they name no Geni profile, project or state block, and a village's public repository carries them.
- `<village>/geni.py`: the Geni side of each person (its legacy profile names, the state options, what only Geni
  reads) and the union folds. It is never published.

A village has one form or the other: `generate_config_names.py`, or `persons/` with `geni.py`. Both at once is a
load error. With folds, every reader of the old config (the translator, `verso facts`, the consolidation
channels) gets the same structures, rebuilt from the two files by the adapter.

## A fold

```python
from verso.ru.dsl.persons import Death, Known, Name, Reject, Residence, implied, mention, person

# Фома: жених 1849 года и отец 1850-го.
person("foma_lukich_brjukvin",
       mention("r1:Заманиловка/12-3-45/1849/marriage/3/groom", "foma_lukich_brjukvin"),
       mention("r1:Заманиловка/12-3-46/1850/birth/m7/father", "foma_lukich_brjukvin"),
       name=Name(surname="Брюквин", aliases=["Брюквинъ"]),
       reject=[Reject(Name(patronymic="Игнатьевич"))],
       known=[Known(Death(after=1890))],
       fixed=[Residence("Заманиловка")])

# Отец Нила и Фомы, в сказке не записан.
person("ignatij_brjukvin",
       implied("r1:Заманиловка/12-3-47/1850/household/4", "head", "nil_ignatevich_brjukvin"),
       known=[Known(Name(given="Игнатий"))])
```

- `mention(id, slug)` names a persona by its [`r1` id](records-json.md#ids) and the slug its record gives: the
  person's name as the record reads it (`given_patronymic_surname`, in the res_name's transliteration). The slug
  guards the id: a shifted id or a changed reading is a load error, not a fold of the wrong person.
- `implied(record, role, pin)` names a person a record implies but does not write, such as the unrecorded head of a
  census household; the pin is the slug of the person the implication hangs on (the household's first member).
- `different(a, b, …)` says that mentions are different people, so no fold may join them, and no
  [search for people to join](consolidating.md#finding-people-to-join) proposes them again.
- The four modes say what the person is, beyond the records:
  - `name=` is the name to show: a `Name(given, patronymic, surname, maiden, aliases)`.
  - `reject=` lists readings to ignore: names and event dates.
  - `known=` lists what is known from elsewhere, in groups (`Known(…)`): names, births, baptisms, deaths,
    burials, residence, occupation, cause of death.
  - `fixed=` lists what overrides the records.

  A place is one of the corpus's places, by key. A fact no enabled target reads is a load error.
- `accepted=[Accepted(check, id, …, why="…")]` says that the person's records disagree, that this is known, and that
  they are one person all the same: the check that finds the disagreement (`father`, `born`, `died`, `order`,
  `premarital`, `posthumous`, `birth_day`), the mentions of this person it is found on and, if you like, the reason.
  It changes nothing a target shows. `verso facts --check` no longer reports the disagreement of those records; a third
  record that disagrees with them is reported. Two fathers' names each answered
  against a third record are known to differ from each other too, and so on along the answers. The
  answer to a child born before the wedding is of the earliest wedding, to one born after a parent's death of the
  latest death: another record that dates the wedding later still, or the death earlier, adds nothing. An error of the source itself is said in its record instead
  (`source_age_error=`).

An answer about two mentions («one person», «two people», «not known»), a disagreement known and the right reading chosen
among the records (a part of the name into `name=`, a day into `fixed=`) are written into the folds by
`verso.ru.consolidation.fold_decisions.decide`, one at a time: a decision whose folds do not load leaves the files as
they were.

## Load errors

`persons/*.py` are loaded against the village's records, and an error names its file and line:

- an id that names no persona, with the nearest ids of the same book;
- a slug that is not the record's: «stale slug», which `verso folds-repin` repairs;
- a mention in two persons, a person id twice, or `different` naming one person twice;
- an `implied` role the record does not imply, or a stale pin;
- an `Accepted` of a check there is not, or on a mention of another person.

`verso folds-check --village V` loads and checks the folds and the Geni layer; `--translate` also holds
`geni.py` to the translation: every legacy name and union name folds something, and a person with no `geni()`
entry has mentions that share one profile. In a village addressed by its records' ids (`[geni] addresses = "r1"`)
a legacy name that folds a household's head stub also needs the person's `implied(…)` of that household; once no
legacy name is left, a person with a `geni()` entry needs a mention the translation gives a profile, and a
`moved=True` fold of two profiles or more needs its `keeper`. This is the check a corpus's CI runs.

## `geni.py`

```python
from verso.core.targets.geni import GeniProfile
from verso.core.targets.geni.layer import KNOWN, geni, geni_union

geni("foma_lukich_brjukvin",
     legacy=["_1849_01_20_foma_lukich_brjukvin_mk_marriages_3_groom",
             "_1850_03_04_foma_lukich_brjukvin_mk_births_7_father"],
     keeper="_1850_03_04_foma_lukich_brjukvin_mk_births_7_father",
     moved=True,
     additional_info=[GeniProfile(projects=["data.geni_project.zamanilovka.id"]), KNOWN],
     override=GeniProfile(about="…"))
```

`legacy` keeps the profile names the state knows the person by. `additional_info` and `override` hold only what
Geni alone reads (`projects`, `about`); `KNOWN` places the person's `known=` groups among them, first by default.

In a village addressed by its records' ids (`[geni] addresses = "r1"`) the folds are the `legacy` names or the
mentions, never both: a `geni()` call of a person with mentions and no `legacy` beside calls that write it is refused
by every command that reads the folds. While `legacy` stands it folds as before, and it must agree with the
mentions: `--translate` and `verso generate-tf` refuse a name that reaches a record the person does not mention, or
a mention no name reaches. Once every `legacy` is removed, a person's fold is its mentions: the profiles of its
personas (an `implied` head: its household's) go into the person's profile. `keeper` is then the id of a mention,
and a `moved=True` fold of two profiles or more must write it: the first mention need not be the profile the
`legacy` order kept. A mention that no record of the village holds is refused by every command that translates the
village. `verso merge-plan` reads the mentions themselves: a keyed plan names a profile by its mention's id, or by the hash of
it once the profile is absorbed. FKN001, whose names are res_names, says it did not check the village: it does not
translate.

The union folds follow the persons' folds. While `legacy` stands, a `geni_union` names the unions it gathers and the
profiles of its hints by res_name; once it is gone, by key: a union in `union_names` by the key its record gives it
(`<record>#<kind>`, `r1:…/marriage/3#couple`; a man's union in a roll is `#family-<n>`, his number; where he has two
wives one keeps that key and the other's is `#family-<n>-<w>`, her number beside his, and for a man who is not the head
`#family-<n>` alone gathers both), a profile in `undocumented_partner`, `undocumented_children` and
`exclude_children` by a mention's id (`…/head` for a household's implied head) or a fold's person id; a managed
source (`data.…`) stays as it is. The fold's own name, `geni_union`'s first argument, is no address — its key is
the tree's — and stays as written. Once `legacy` is gone the union side may still be res_names, read as before (`verso
r1-finish` writes them in keys); a key beside a `legacy` string, or keys and res_names together, are refused wherever
the folds are read, and a key that no record of the village holds by every command that translates it. `verso r1-finish` writes both sides so and drops
every `legacy`, the tree held byte for byte ([finishing a migration](geni.md#finishing-a-migration)).

A fact's place is a place of the corpus. One that is not, such as a soldier's place of death abroad, stays out of
`persons/`: the event is written there without a place, and `geni(…, places={"death": '''…'''})` gives its raw
location body to Geni. The body goes to the person's one `known=` or `fixed=` event of that kind that has no place;
none or several is a load error, and so is a body that is a place of the corpus.

## Repairing a stale slug

A corrected reading renames a persona, and every fold of it fails with «stale slug».
`verso folds-repin --village V` lists each one with its file and line, the id, the slug written and the slug the
record gives. Check each against its record, then run `--yes`, which rewrites exactly those literals. A shifted id
that now names another persona is listed the same way, so the check against the record matters. An id that names
no persona is never touched: correct it by hand. A slug is no Terraform key, so this rewrite moves no resource.

## Renaming a person's id

In a village keyed by its records' ids (`[geni] addresses = "r1"`) the id of a person with a `geni()` entry is its
profile's key (`geni_profile.p["<id>"]`): once applied it is frozen, and a corrected reading of the name is an
update of the profile, not a new id. A person whose page a published site has keeps its old address by a line of
`[site.moved]` ([the pages of persons](site.md#the-pages-of-persons)).

```bash
verso folds-repin --village V --person OLD=NEW          # list, change nothing
terraform -chdir=V/terraform/geni state pull > state.json
verso folds-repin --village V --person OLD=NEW --state state.json --yes    # rewrite, and write the moved
```

It lists every string literal of `persons/*.py` and `geni.py` that is the id — `person()`, `different()`,
`geni()`, a list that names the profile — with its file and line; a mention's slug and an implied pin are not
references and stay. NEW is checked as the loader checks an id (a word, no other person holding it) before
anything is written. With `--yes` it rewrites them and, for a person with a `geni()` entry, writes
`moved { from = geni_profile.p["OLD"] to = geni_profile.p["NEW"] }` into `terraform/geni/_moved_person_ids.tf`, sorted
and chained after the other `_moved_*.tf`; a person keyed by a persona moves no key and gets no `moved`. Run again,
it writes the same. `--yes` needs `--state` (`terraform state pull`'s JSON): a NEW whose key the state holds — a
person struck from the folds whose profile is still live, never forgotten — would give that live profile OLD's
data. It refuses, exit 1, nothing written: `--yes` without `--state`, a NEW whose key the state holds, a res_name
village (there the id is the label of the
profile and of its unions), an unknown OLD, a NEW that is taken or no id, a fold still pending (`moved=True`), a
pinned profile (`lifecycle_ignore_changes`), a migration batch not yet applied (`_moved_r1.tf`), `familio_kin.py`
or `terraform/familio/` naming OLD, NEW's key the `from` of a pending `moved` (a rename or a forget not applied:
declared again, Terraform refuses the plan — apply it and `verso stale-moved --prune` first), and a `moved` that
cannot be chained.

## In the editor: PRS001

The IDE plugins run PRS001 on `persons/*.py`: a mention that names no persona, a stale slug, an `implied` role the
record does not imply. It reads the village's cached index, `<workspace>/.verso/ids/<village>.json`, which
`verso export-records` (into the workspace's `records/`, not with `--out`) and `verso folds-index --village V`
write; it runs no DSL file. When a DSL file of the
village is newer than the cache, the rule reports «index is stale» and checks nothing. Without a cache it is silent.
`.verso/` is a cache: ignore it in the corpus's `.gitignore`.

## Moving a village: `verso folds-migrate`

```bash
verso folds-migrate --village V --report migrate.md
verso folds-migrate --village V --check
```

The codemod translates the village once with its config and resolves each `profile_names` string to the personas it
folds, then writes `persons/*.py` and `geni.py` in the config's order, with each comment beside its entry. A comment
about Geni alone goes to `geni.py`, any other to `persons/`. The old file becomes
`generate_config_names.py.legacy`, which only `--check` reads.

- A string or union name that folds nothing is dropped and listed in the report. In an entry that writes state
  blocks (`generate_moved_block`) it stops the codemod instead: its `moved`/`removed` block would go with it.
- A res_name two personas share that no entry folds becomes an explicit `person(…)`. `--apart RES_NAME` writes
  `different(…)` instead, for one the owner ruled two people.
- Anything it cannot write without a guess stops it with exit 2, and nothing is written. That is a string that
  folds a profile no mention can name, a place not of the corpus anywhere but on an event (an event's goes raw to `geni.py`), an ignored event with a
  place, or an
  `additional_info` that interleaves Geni's items with the person's.

`--check` rebuilds the old structures from the new files and holds them to the `.legacy` file: every entry and its
order, `additional_info`'s order, the move lists, the state blocks, which res_names the text names, and the partition of the personas
into persons. It exits 1 at the first difference and names it.

## `persons.json`

`verso export-records` writes the folds beside the records as `persons.json` (schema `persons-v1`), so a reader
of the [records JSON](records-json.md) has them without running Python.
A persona no fold joins is a person of its own (a derived person). `[export] derived_persons` in a village's
`village.toml` names the targets that emit those; by default `geni` and `familio`.
