<!-- Written by tools/reference.py from the code — do not edit; `make reference`. -->

# Workspace keys

**English** · [Русский](workspace-keys.ru.md)

An unknown key or table is refused, naming the file and the key. `verso.toml` is of schema 7 (a newer schema than the code's is refused).


## `verso.toml`

| Table | Keys |
|---|---|
| `(top level)` | `app`, `corpus`, `i18n`, `names`, `notes`, `plugins`, `schema`, `tools`, `translit`, `villages` |
| `corpus` | `dir` |
| `i18n` | `locale`, `packs` |
| `names` | `base`, `dir`, `layers`, `writable` |
| `notes` | `ai_marked`, `globs`, `researcher` |
| `tools` | `path` |
| `translit` | `address`, `display` |

## `<village>/village.toml`

| Table | Keys |
|---|---|
| `(top level)` | `census`, `csv`, `export`, `geni`, `records`, `schema`, `sheets`, `site`, `timeline` |
| `census` | `order`, `prev_revision` |
| `census.order` | `suffix`, `year` |
| `csv` | `skip` |
| `export` | `derived_persons` |
| `geni` | `addresses`, `project_rules`, `projects` |
| `records` | `r1_tags` |
| `site` | `moved`, `published` |
| `timeline` | `era`, `split_note` |
| `timeline.era` | `detail`, `from`, `label`, `to` |

## `<corpus>/estates.toml`

| Table | Keys |
|---|---|
| `(top level)` | `landlords`, `maiden_families`, `owner_aliases`, `owners_and_state`, `state_peasants`, `village_aliases` |
| `landlords` | `token`, `villages` |
| `owners_and_state` | `owners`, `parish`, `state` |
| `owners_and_state.side` | `in`, `village` |
| `state_peasants` | `books`, `village`, `who` |

## `<corpus>/familio.toml`

| Table | Keys |
|---|---|
| `(top level)` | `archives`, `landlords` |

## `<corpus>/timeline.toml`

| Table | Keys |
|---|---|
| `(top level)` | `event` |
| `event` | `detail`, `from`, `label`, `to` |

## `<corpus>/places.toml`

| Table | Keys |
|---|---|
| `["<place>"]` | `city`, `country`, `county`, `familio`, `lat`, `lon`, `same_as`, `state` |
