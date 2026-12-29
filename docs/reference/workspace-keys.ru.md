<!-- Написано tools/reference.py по коду — не правьте; `make reference`. -->

# Ключи рабочего пространства

[English](workspace-keys.md) · **Русский**

Неизвестный ключ или таблица отклоняются с именем файла и ключа. `verso.toml` — схемы 7 (схема новее, чем у кода, отклоняется).


## `verso.toml`

| Таблица | Ключи |
|---|---|
| `(верхний уровень)` | `app`, `corpus`, `i18n`, `names`, `notes`, `plugins`, `schema`, `tools`, `translit`, `villages` |
| `corpus` | `dir` |
| `i18n` | `locale`, `packs` |
| `names` | `base`, `dir`, `layers`, `writable` |
| `notes` | `ai_marked`, `globs`, `researcher` |
| `tools` | `path` |
| `translit` | `address`, `display` |

## `<village>/village.toml`

| Таблица | Ключи |
|---|---|
| `(верхний уровень)` | `census`, `csv`, `export`, `geni`, `records`, `schema`, `sheets`, `site`, `timeline` |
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

| Таблица | Ключи |
|---|---|
| `(верхний уровень)` | `landlords`, `maiden_families`, `owner_aliases`, `owners_and_state`, `state_peasants`, `village_aliases` |
| `landlords` | `token`, `villages` |
| `owners_and_state` | `owners`, `parish`, `state` |
| `owners_and_state.side` | `in`, `village` |
| `state_peasants` | `books`, `village`, `who` |

## `<corpus>/familio.toml`

| Таблица | Ключи |
|---|---|
| `(верхний уровень)` | `archives`, `landlords` |

## `<corpus>/timeline.toml`

| Таблица | Ключи |
|---|---|
| `(верхний уровень)` | `event` |
| `event` | `detail`, `from`, `label`, `to` |

## `<corpus>/places.toml`

| Таблица | Ключи |
|---|---|
| `["<place>"]` | `city`, `country`, `county`, `familio`, `lat`, `lon`, `same_as`, `state` |
