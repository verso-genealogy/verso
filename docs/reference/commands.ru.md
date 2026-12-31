<!-- Написано tools/reference.py по коду — не правьте; `make reference`. -->

# Команды

[English](commands.md) · **Русский**

`verso <command> [args]` запускает модуль команды как программу; `verso --help` их перечисляет. `--workspace DIR` называет рабочее пространство для этой команды. У команды, чьё имя — ссылка, есть руководство.


## Ядро

| Команда | Модуль | Что делает |
|---|---|---|
| `verso agent` | `verso.core.agent.cli` | Прочитать сканы сервера Verso своей моделью и отправить прочитанное обратно: невычитанные записи, правки к уже внесённым, номера листов ещё не размеченного альбома и ответы о похожих людях, один ли это человек; решает всё это человек; завести книгу и положить её сканы на его Диск, если он это разрешил (`verso agent <subcommand>`). |
| `verso persons-schema` | `verso.core.folds.codec` | persons-v1 — своды персон села в JSON, рядом с JSON его записей: `<root>/<village>/persons.json`. |
| [`verso records-schema`](../records-json.ru.md) | `verso.core.records.schema` | records-v1.json — JSON Schema для JSON записей, собранная из таблицы полей. |
| [`verso scans`](../scans.ru.md) | `verso.core.scans.cli` | Инструменты для кадров, уже лежащих на диске каталогом изображений альбома (`verso scans <subcommand>`). |
| `verso tools` | `verso.core.tools` | Где лежат terraform и geni: сначала PATH, потом `[tools] path` рабочего пространства. |
| `verso ui-schema` | `verso.core.records.ui` | ui-v1.json — схема страницы вычитки, собранная из словаря и подсказок плагина. |
| `verso workspace` | `verso.core.workspace` | Где корпус: единственное место, где библиотека находит свои данные. |

## Плагин `ru`

| Команда | Модуль | Что делает |
|---|---|---|
| [`verso age-conflicts`](../consolidating.ru.md#свод-зашедший-слишком-далеко) | `verso.ru.consolidation.age_conflicts` | Отмечает сведённого родителя, чей возраст при рождении ребёнка неправдоподобен. |
| [`verso alike`](../consolidating.ru.md#кого-соединить) | `verso.ru.consolidation.alike` | Все пары людей, которые поиски считают возможным одним человеком, в ОДНОЙ форме. |
| [`verso all-persons`](../reference/village-db.ru.md) | `verso.ru.cli.all_persons` | Собирает всех людей из файлов записей по годам в каталоге села в village.db. |
| [`verso apply-converge`](../geni.ru.md#apply-пока-ничего-не-останется) | `verso.ru.consolidation.apply_converge` | Доводит Terraform-дерево села до сходимости: план → гейт → apply → снова. |
| [`verso audit-matches`](../consolidating.ru.md#по-плану) | `verso.ru.consolidation.batches.audit_matches` | Проверка перед apply: показывает ожидающие на Geni совпадения (по дереву, записям, умные), которые касаются профилей этого проекта Terraform. |
| [`verso audit-unions`](../consolidating.ru.md#по-плану) | `verso.ru.consolidation.batches.audit_unions` | Проверка перед apply: для каждого союза, который план хочет создать, спрашивает Geni, нет ли там уже союза той же пары. |
| `verso build-batches` | `verso.ru.consolidation.batches.build` | Раскладывает действия 'update' плана Terraform по пакетам на проверку, сгруппированным по категориям. |
| [`verso candidates`](../consolidating.ru.md#кого-соединить) | `verso.ru.consolidation.candidates` | Заранее находит кандидатов на сведение — для людей одного вида записей одного года (`--tf-file terraform/geni/mk_1840_birth.tf` или `--year 1840 --type birth`) или для всего села (`--sweep`, `verso candidates --sweep`). |
| `verso canonicalize-legacy-tf` | `verso.ru.cli.canonicalize_legacy_tf` | Приводит старые Terraform-файлы к виду, который пишет транслятор. |
| [`verso conflict-capture`](../consolidating.ru.md#сторона-geni) | `verso.ru.consolidation.conflict_capture` | Смотрит конфликты данных после слияний на Geni и сохраняет данные сторонних участников. |
| [`verso date-order`](../checks.ru.md#между-записями-после-консолидации) | `verso.ru.consolidation.date_order` | внутри одной записи |
| `verso dead-code` | `verso.ru.linters.dead_code` | То, что объявлено и ни разу не прочитано. |
| [`verso death-age`](../checks.ru.md#между-записями-до-консолидации) | `verso.ru.consolidation.death_age` | Отмечает запись о смерти, где указанный возраст расходится с записью о рождении того же ребёнка в том же селе. |
| [`verso detector`](../consolidating.ru.md#по-плану) | `verso.ru.consolidation.detector` | Находит дубли профилей Geni в плане Terraform и предлагает записи сведения для `generate_config_names.py`. |
| [`verso document-sync`](../geni.ru.md#документы-до-плана) | `verso.ru.consolidation.document_sync` | Применяет ожидающие изменения geni_document, которыми OAuth API Geni управлять не может. |
| [`verso drift`](../geni.ru.md#дрейф-и-устаревание) | `verso.ru.consolidation.drift` | Раскладывает по классам внешний дрейф Geni из сохранённого плана Terraform. |
| `verso dsl-surface` | `verso.ru.dsl.surface` | Поверхность DSL, записанная: каждое имя, которое дают фасад и его каталоги. |
| `verso dsllint` | `verso.ru.linters.dsllint` | Общая обёртка линтеров DSL — запускает все линтеры DSL и выводит единый JSON. |
| [`verso echz`](../archives.ru.md#сканы-из-читального-зала) | `verso.ru.cli.echz` | Скачивает сканы из электронного читального зала (ЭЧЗ) КАИСА. |
| [`verso estate-conflicts`](../consolidating.ru.md#свод-зашедший-слишком-далеко) | `verso.ru.consolidation.estate_conflicts` | Отмечает сведённый профиль, чьи исходные записи расходятся в его СОСЛОВИИ. |
| `verso export-csv` | `verso.ru.cli.export_csv` | `verso export-csv` — CSV села, написанные из его DSL-файлов. |
| [`verso export-gedcom`](../gedcom.ru.md) | `verso.ru.cli.export_gedcom` | export-gedcom: записи села в виде файла GEDCOM. |
| [`verso export-records`](../records-json.ru.md) | `verso.ru.cli.export_records` | export-records: наборы записей села в виде JSON records-v1. |
| [`verso facts`](../checks.ru.md) | `verso.ru.cli.facts` | Извлекает утверждения из записей села и проверяет их одним правилом. |
| [`verso facts-snapshot`](../checks.ru.md#в-ci-корпуса) | `verso.ru.cli.facts_snapshot` | Снимок находок — храповик для проверок, которые читают утверждения. |
| [`verso familio-spravochnik`](../familio.ru.md#справочник) | `verso.ru.cli.familio_spravochnik` | Собирает ``.xlsx``-справочник для отправки в Familio из записей прихода. |
| [`verso fetch-record`](../archives.ru.md#запись-в-её-таблице) | `verso.ru.cli.fetch_record` | Достаёт одну запись и из Google-таблицы, и из CSV по ключу и показывает все поля рядом для сравнения. |
| [`verso find-person`](../reference/village-db.ru.md) | `verso.ru.cli.find_person` | Ищет в village.db по части имени, с необязательными фильтрами по году и виду записи. |
| `verso fix-civil-dates` | `verso.ru.cli.fix_civil_dates` | fix-civil-dates: даты, которые называет гражданский акт о браке, — из постоянных форм комментариев в поля. |
| `verso fix-combined-name-patronymic` | `verso.ru.cli.fix_combined_name_patronymic` | Исправление: разбивает «Имя Отчество», сохранённые одной строкой, на отдельные name_orig и patr_orig/patr_old. |
| `verso fix-ich-patronymics` | `verso.ru.cli.fix_ich_patronymics` | Исправление: убирает явное отчество в современной форме у умершего или ребёнка, когда указан отец. |
| `verso fix-parent-ages` | `verso.ru.cli.fix_parent_ages` | fix-parent-ages: возрасты родителей в гражданской записи о рождении — из текста комментария в поля. |
| `verso folds-check` | `verso.ru.folds.check` | folds-check: своды села загружены и проверены — то, что запускает CI корпуса. |
| `verso folds-index` | `verso.ru.folds.index_cli` | folds-index: пишет индекс персон села в кэш, для правила сводов в редакторе (PRS001). |
| `verso folds-migrate` | `verso.ru.folds.migrate` | folds-migrate: `generate_config_names.py` села, переписанный сводами лиц — `persons/*.py` и `geni.py`. |
| [`verso folds-repin`](../persons.ru.md#устаревшая-метка) | `verso.ru.folds.slugs` | folds-repin: метка, которой записи больше не дают, переписана — исправление чтения, подтверждённое человеком; и переименование id лица. |
| [`verso generate-familio-tf`](../familio.ru.md#семейное-дерево-на-familio) | `verso.ru.cli.generate_familio_tf` | Пишет `familio_*.tf` для кровных родственников села. |
| [`verso generate-tf`](../geni.ru.md#как-пишется-дерево) | `verso.ru.cli.generate_tf` | Пишет Terraform-файлы `.tf` села из его записей на Python-DSL. |
| `verso generate-timeline` | `verso.ru.cli.generate_timeline` | Рисует кровных родственников села как генеалогическую хронологию — одна HTML-страница. |
| `verso import-sheets` | `verso.ru.importers.google_sheets` | Импортирует лист рождений, браков или смертей Google-таблицы как DSL-файл года (форматы `familio-extended` и `familio-standard`). |
| [`verso lint-config`](../consolidating.ru.md#проверка-конфига) | `verso.ru.consolidation.lint_config` | Статический линтер generate_config_names.py села. |
| [`verso lint-kin`](../familio.ru.md#семейное-дерево-на-familio) | `verso.ru.familio.lint_kin` | Статический линтер реестра KIN в ``familio_kin.py`` села. |
| [`verso merge-plan`](../consolidating.ru.md#сторона-geni) | `verso.ru.consolidation.merge_plan` | Работа на стороне Geni, которой требует apply сведения, — по сохранённому плану. |
| `verso migrate-soldier-statuses` | `verso.ru.cli.migrate_soldier_statuses` | Переписывает свободный текст статуса солдата в его константу каталога (DSL v1). |
| `verso migrate-statuses` | `verso.ru.cli.migrate_statuses` | Переводит DSL-файлы на константы статусов. |
| [`verso moved-blocks`](../geni.ru.md#переименованная-запись) | `verso.ru.consolidation.moved_blocks` | Превращает пары удаление+создание, вызванные переименованием, в блоки `moved {}`. |
| [`verso name-variants`](../consolidating.ru.md#кого-соединить) | `verso.ru.consolidation.name_variants` | Отмечает несведённую запись, чью ФАМИЛИЮ уже носит сведённый человек с этим именем. |
| [`verso names`](../workspace.ru.md#словарь-имён) | `verso.ru.cli.names` | Добавляет, удаляет, проверяет и объясняет имя в слоях имён; `layer-diff` пишет слой из старых таблиц; `explain` работает и без рабочего пространства, по базовому словарю из пакета. |
| [`verso names-csv`](../workspace.ru.md#от-старой-таблицы-к-слою) | `verso.ru.linters.names_csv` | Проверка целостности самого `names.csv` — таблицы, а не DSL, который её читает; устарела, уйдёт в 0.2. |
| `verso notes` | `verso.ru.cli.notes` | Помечает заметки ИИ `#` в DSL и ведёт список своих заметок исследователя (`verso.ru.dsl.ai_notes`). |
| [`verso proposals`](../scans.ru.md#предложения-в-карточке) | `verso.ru.proposals.cli` | proposals: прочтения, предложенные рядом с полями записи: проверка, подсчёт и выгрузка для сервера. |
| [`verso r1-finish`](../geni.ru.md#завершение-миграции) | `verso.ru.cli.r1_finish` | r1-finish: своды села на ключах снимаются с res_name — каждый `legacy=[…]` в `geni.py` убран, хранители и свод союзов записаны ключами — а дерево то же, байт в байт. |
| [`verso r1-forget`](../geni.ru.md#исправленный-id-записи) | `verso.ru.cli.r1_forget` | r1-forget: ключ, которого больше нет в переводе, отпускается, живой ресурс на Geni остаётся — в селе с ключами по id записей (`[geni] addresses = "r1"`). |
| `verso r1-migrate` | `verso.ru.cli.r1_migrate` | r1-migrate: одна порция `moved`, которая переводит стейт села от его меток к id его записей. |
| [`verso r1-move`](../geni.ru.md#исправленный-id-записи) | `verso.ru.cli.r1_move` | r1-move: исправленный id записи или упоминания переносит выросшие из него ключи — в селе с ключами по id записей (`[geni] addresses = "r1"`). |
| `verso r1-rekey` | `verso.ru.cli.r1_rekey` | r1-rekey: метки повторов номеров села, пол его восприемников и id, которые с ними меняются. |
| [`verso reconcile`](../consolidating.ru.md#кого-соединить) | `verso.ru.consolidation.reconcile` | Находит сведённого человека, дублем которого является строка именного списка или внешняя карточка. |
| [`verso remove-duplicates`](../workspace.ru.md#от-старой-таблицы-к-слою) | `verso.ru.cli.remove_duplicates` | Удаляет повторяющиеся строки из names.csv умным удалением дублей; устарела, уйдёт в 0.2. |
| [`verso review-ratchet`](../review-ratchet.ru.md) | `verso.ru.cli.review_ratchet` | Храповик вычитки: `<village>/unreviewed_on_geni.tsv` (`verso.core.ratchet`). |
| [`verso show-record`](../archives.ru.md#запись-в-её-dsl-файле) | `verso.ru.cli.show_record` | Показывает исходную запись по селу, году, виду и номеру записи. |
| [`verso sibling-spacing`](../checks.ru.md#между-записями-до-консолидации) | `verso.ru.consolidation.sibling_spacing` | Отмечает двух детей одной пары, рождённых невозможно близко друг к другу. |
| [`verso site`](../site.ru.md) | `verso.ru.cli.site` | site: записи села как статический сайт — его книги запись за записью, указатель имён, поиск. |
| [`verso split-couples`](../consolidating.ru.md#кого-соединить) | `verso.ru.consolidation.split_couples` | Отмечает одну пару, разнесённую по двум и более союзам, которые держат РАЗНЫЕ профили. |
| [`verso stale`](../geni.ru.md#дрейф-и-устаревание) | `verso.ru.cli.stale` | Падает, когда СГЕНЕРИРОВАННЫЙ артефакт устарел относительно своего DSL-источника. |
| [`verso stale-claims`](../checks.ru.md#между-записями-до-консолидации) | `verso.ru.consolidation.stale_claims` | Отмечает комментарий, называющий запись самой ранней, когда в корпусе уже есть более ранняя запись того же человека. |
| [`verso stale-moved`](../geni.ru.md#своды-которые-уже-применены) | `verso.ru.cli.stale_moved` | SMB001 — записи сведения, чьи блоки `moved` / `removed` больше не указывают ни на что в состоянии Terraform. |
| `verso stale-notes` | `verso.ru.notes.stale_notes` | Пометки, устаревшие после вычитки. |
| [`verso stale-stubs`](../consolidating.ru.md#проверка-конфига) | `verso.ru.consolidation.stale_stubs` | CST001/CST002 — записи конфига сведения, называющие запись, которой DSL больше не даёт. |
| [`verso statuses-toml`](../workspace.ru.md#данные-корпуса) | `verso.ru.cli.statuses_toml` | Статусы корпуса рабочего пространства в виде `statuses.toml`. |
| [`verso strip-dead-overrides`](../consolidating.ru.md#проверка-конфига) | `verso.ru.consolidation.strip_dead_overrides` | Кодмод: удаляет мёртвые поля `override` (ROV001) из конфига села. |
| [`verso svyatcy`](../svyatcy.ru.md) | `verso.ru.cli.svyatcy` | Святцы: импортирует таблицу и отвечает на вопросы при чтении скана; `near` и `dates` работают и без рабочего пространства, по таблице из пакета. |
| [`verso translit`](../workspace.ru.md#правила-транслитерации) | `verso.ru.cli.translit` | Показывает, добавляет, удаляет и проверяет правила транслитерации; переносит старый `transliteration.toml` корпуса в слой. |
| [`verso tree-conflicts`](../geni.ru.md#конфликты-дерева) | `verso.ru.consolidation.tree_conflicts` | Разбирает **конфликты дерева** Geni и переносит их разрешение обратно в своды села или в его конфиг. |
| [`verso triage-unions`](../consolidating.ru.md#по-плану) | `verso.ru.consolidation.triage_unions` | Разбирает удаления и пересоздания geni_union в плане со сведением. |
| [`verso union-duplicates`](../consolidating.ru.md#кого-соединить) | `verso.ru.consolidation.union_duplicates` | Отмечает двух людей с одинаковым именем внутри ОДНОГО союза — вероятно, одного человека. |
| [`verso upgrade-dsl`](../dsl.ru.md#файлы-старого-dsl) | `verso.ru.cli.upgrade_dsl` | `verso upgrade-dsl` — DSL-файлы села с v0 на v1. |
| `verso validate-import` | `verso.ru.importers.validation` | Проверяет весь путь google_sheets_importer.py, сравнивая итоговый CSV для Familio с данными исходной Google-таблицы. |
| `verso verify-batch` | `verso.ru.consolidation.batches.verify` | Проверяет, что сохранённый план Terraform меняет только разрешённые поля. |
| [`verso verify-plan`](../geni.ru.md#гейт) | `verso.ru.consolidation.verify_plan` | Гейт безопасности перед apply для плана со сведением. |
