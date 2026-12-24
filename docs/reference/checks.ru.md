<!-- Написано tools/reference.py по коду — не правьте; `make reference`. -->

# Проверки

[English](checks.md) · **Русский**

`verso facts --village V --check CHECK` задаёт одну проверку вычитанным записям села и завершается с кодом 1 при находке (`identity` — при нарушенном инварианте); находка, которую снимает заметка записи, считается отдельно и находкой не является. Проверку, на которую отвечает одна запись, задаёт одной записи и `verso.ru.pipeline.signals.signals_on_json` (см. JSON записей); названное поле снимает находку. Руководство — [проверки](../checks.ru.md).


## `verso facts --check`

| Проверка | Одна запись | Снимается полем |
|---|---|---|
| `identity` | — | — |
| `date-order` | внутри одной статьи | `source_date_error=` |
| `birth-claims` | — | — |
| `father-claims` | — | — |
| `death-claims` | — | — |
| `name-days` | да | `calendar_note=` |
| `wedding-calendar` | да | `calendar_note=` |
| `baptism-lag` | да | `lag_note=` |
| `burial-lag` | да | `lag_note=` |
| `posthumous-birth` | — | — |
| `children-span` | — | — |
| `wedding-ages` | да | `age_note=` |
| `parent-ages` | да | `source_age_error=` |
| `parent-age-drift` | — | — |
| `household-ages` | двор, со своей сказкой | `source_age_error=` |
| `premarital-birth` | — | — |
| `birth-days` | — | — |
| `divorce-claims` | — | — |

## Пороги

Каждый — число, которое держит проверка, как его печатает Python, с первым предложением его комментария в коде.

| Модуль | Имя | Значение | Что это |
|---|---|---|---|
| `verso.ru.facts.checks.birth_days` | `MAX_DAYS` | `366` | Два дня одного рождения дальше друг от друга, чем на столько, — вопрос `birth-claims`, а не этой проверки. |
| `verso.ru.facts.checks.births` | `BIRTH_SLACK_YEARS` | `2.0` | Насколько далеко могут разойтись два утверждения о рождении одного человека, прежде чем оба не смогут быть верны: два года или пятая часть большего указанного возраста, что шире. |
| `verso.ru.facts.checks.dates` | `CIRCA_SLACK_YEARS` | `2` | Насколько год «около» может отстоять от истины, в годах. |
| `verso.ru.facts.checks.deaths` | `NEAR_SLACK_DAYS` | `365` | Насколько далеко за допуском названного года разрыв остаётся LOW — см. docstring модуля. |
| `verso.ru.facts.checks.divorces` | `LAST_OLD_STYLE` | `(1918, 1, 31)` | Последний день, который государство считало по старому стилю, — 31 января 1918 года, как его пишет этот стиль. |
| `verso.ru.facts.checks.lags` | `BURIAL_DAYS` | `3` | Погребение позже смерти больше чем на столько дней — находка … |
| `verso.ru.facts.checks.lags` | `BURIAL_HIGH_DAYS` | `9` | … и HIGH, если позже этого. |
| `verso.ru.facts.checks.lags` | `BAPTISM_DAYS` | `11` | Крещение позже рождения больше чем на столько дней — находка. |
| `verso.ru.facts.checks.name_days` | `BEFORE` | `3` | За сколько дней до рождения может приходиться память святого, который всё ещё мог дать ребёнку имя. |
| `verso.ru.facts.checks.name_days` | `AFTER` | `3` | Сколько дней после более позднего из крещения и восьмого дня. |
| `verso.ru.facts.checks.name_days` | `NAMING_DAY` | `7` | Восьмой день: ребёнку, рождённому в день 0, имя давали в день 7. |
| `verso.ru.facts.checks.name_days` | `FAR_DAYS` | `30` | Находка лежит дальше чем на столько дней за пределами окна — там, где настоящие промахи встречаются в десять раз реже, чем дают случайные дни. |
| `verso.ru.facts.checks.name_days` | `LOOKALIKE_RATIO` | `0.7` | Насколько имя, чья память в окне, должно быть похоже, чтобы его предложить как прочтение. |
| `verso.ru.facts.checks.neighbours` | `NEIGHBOUR_SPAN` | `4` | Насколько далеко друг от друга могут стоять номера двух строк одного списка, чтобы их ещё читали как один двор. |
| `verso.ru.facts.checks.neighbours` | `SPOUSE_MAX_GAP` | `20` | Наибольшая разница в годах между возрастами двух строк одного двора, при которой они ещё могут быть супругами. |
| `verso.ru.facts.checks.neighbours` | `PARENT_MIN_GAP` | `14` | Наименьшее число лет, на которое родитель среди строк одного двора старше ребёнка. |
| `verso.ru.facts.checks.parent_ages` | `DRIFT_SLACK_YEARS` | `2.0` | Два акта одной пары указывают возрасты, чьи промежутки рождения расходятся больше чем на столько: одна и та же пара жизней не может дать оба. |
| `verso.ru.facts.checks.parenthood` | `FATHER_DAYS` | `294` | Как долго после смерти отца ребёнок ещё может быть его: 294 дня, предел посмертного рождения, который использует Gramps. |
| `verso.ru.facts.checks.parenthood` | `PREMARITAL_HIGH_DAYS` | `365` | Ребёнок, родившийся раньше венчания родителей больше чем на столько, — HIGH. |
| `verso.ru.facts.checks.parenthood` | `MOTHER_SPAN_YEARS` | `28.0` | Дети матери, рождённые дальше друг от друга, чем на столько, — это две матери. |
| `verso.ru.facts.checks.parenthood` | `MOTHER_SPAN_HIGH_YEARS` | `30.0` | … а дальше этого никакое прочтение дат свод не спасает. |
| `verso.ru.facts.checks.stated_age` | `DEFAULT_TOLERANCE_DAYS` | `90.0` | Возраст при погребении может промахнуться мимо рождения на столько дней и не быть находкой: нижняя граница — три месяца, заданная источниками, а не вкусом, — «полгода» и «6 мес» горюхинский писарь пишет о ЛЮБОМ младенце до года, и в корпусе их десятки на 280–300 днях, так что всё, что строже, объявляет ошибкой собственную манеру прихода. |
| `verso.ru.facts.checks.stated_age` | `DEFAULT_TOLERANCE_FRACTION` | `0.2` | … ни на эту долю указанного возраста: находка должна пережить оба порога. |
| `verso.ru.facts.checks.stated_age` | `NAMESAKE_RATIO` | `12.0` | За этим отношением прошедшего времени к указанному возрасту две записи описывают двух людей, а не одно плохо прочитанное число. |
| `verso.ru.facts.checks.wedding_ages` | `MINIMUM_AGES` | `(((1830, 7, 19), 18, 16), ((1774, 12, 17), 15, 13))` | (с этой даты, жених, невеста) — действовавший брачный возраст. |
| `verso.ru.facts.checks.wedding_ages` | `DISPENSATION_YEARS` | `0.5` | Насколько ниже минимума по обычаю опускаются книги. |
| `verso.ru.facts.checks.wedding_ages` | `GAP_YEARS` | `20.0` | Супруги, чьи возрасты расходятся больше чем на столько, — находка. |
| `verso.ru.facts.checks.wedding_calendar` | `LAST_YEAR` | `1917` | Последний год юлианских церковных книг, которые читает эта проверка. |
| `verso.ru.consolidation.age_conflicts` | `MOTHER_MAX_DEFAULT` | `50` | Мать старше этого при рождении ребёнка отмечается как неправдоподобно старая (`--mother-max`). |
| `verso.ru.consolidation.age_conflicts` | `FATHER_MAX_DEFAULT` | `70` | Отец старше этого при рождении ребёнка отмечается как неправдоподобно старый (`--father-max`). |
| `verso.ru.consolidation.age_conflicts` | `MOTHER_MIN_DEFAULT` | `12` | Мать моложе этого при рождении ребёнка отмечается как неправдоподобно юная («Ребёнок родился в слишком раннем возрасте» Geni). |
| `verso.ru.consolidation.age_conflicts` | `FATHER_MIN_DEFAULT` | `12` | Отец моложе этого при рождении ребёнка отмечается как неправдоподобно юный (`--father-min`). |
| `verso.ru.consolidation.death_age` | `UNIT_RATIO_TOLERANCE` | `0.25` | Насколько близко отношение прожитого времени к указанному возрасту должно подойти к двенадцати (или к одной двенадцатой), в долях от него, чтобы находку назвать возрастом, прочитанным не в тех единицах. |
| `verso.ru.consolidation.sibling_spacing` | `DEFAULT_MIN_GAP_DAYS` | `270` | Кратчайший промежуток между двумя живыми рождениями у одной матери, который записи могут иметь в виду буквально. |
| `verso.ru.consolidation.sibling_spacing` | `TWIN_DAYS` | `2` | Двое детей, записанных в один день (или с разницей в день), — близнецы: книги пишут их подряд идущими номерами, и в корпусе несколько таких пар. |
