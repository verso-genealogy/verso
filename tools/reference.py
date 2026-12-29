"""The library's reference, written from the code: docs/reference/.

Five pages, each what one part of the code declares, so the reference cannot drift from it, and each in
English and in Russian (`X.ru.md`):
the commands of `verso` (the core's and each installed plugin's), the keys of `verso.toml`,
`village.toml` and the corpus's files, the DSL linters and their codes, the DSL's facade v1, the checks
over the records and their thresholds.
`tests/test_reference.py` and CI (`make reference check=1`) fail when a page is stale. A sentence the code
says in English — a command's summary, a check's, a threshold's comment — has its Russian in
`tools/reference_ru.toml`, beside the English it translates: a sentence the code changed is a stale
translation, and the check says so.

    python -m tools.reference           # make reference: write the pages
    python -m tools.reference --check   # make reference check=1: what is stale; exit 1
"""
from __future__ import annotations

import argparse
import ast
import importlib.util
import json
import re
import sys
import tomllib
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "reference"
CHECKS = ROOT / "packages" / "verso-ru" / "src" / "verso" / "ru" / "linters" / "checks"
API = ROOT / "packages" / "verso-ru" / "src" / "verso" / "ru" / "dsl" / "api-v1.json"
HEAD = "<!-- Written by tools/reference.py from the code — do not edit; `make reference`. -->\n\n"
HEAD_RU = "<!-- Написано tools/reference.py по коду — не правьте; `make reference`. -->\n\n"
TRANSLATIONS = ROOT / "tools" / "reference_ru.toml"


@dataclass
class Lang:
    """The language a page is written in: its fixed prose (`say`), and the sentences the code says in English
    (`row`), translated from `tools/reference_ru.toml` — a missing or stale one is kept in `problems` and written
    in English."""
    code: str
    table: dict[str, dict[str, dict[str, str]]] = field(default_factory=dict)
    problems: list[str] = field(default_factory=list)
    asked: set[tuple[str, str]] = field(default_factory=set)

    @property
    def ru(self) -> bool:
        return self.code == "ru"

    def say(self, en: str, ru: str) -> str:
        return ru if self.ru else en

    def row(self, table: str, key: str, en: str) -> str:
        if not self.ru:
            return en
        self.asked.add((table, key))
        entry = self.table.get(table, {}).get(key)
        if entry is None:
            self.problems.append(f"{TRANSLATIONS.name}: [{table}.\"{key}\"] нет перевода: «{en}»")
            return en
        if entry.get("en") != en:
            self.problems.append(f"{TRANSLATIONS.name}: [{table}.\"{key}\"] перевод устарел, английский теперь: «{en}»")
            return en
        return entry["ru"]

    def head(self, page: str, title: str) -> str:
        """The page's comment, its title and the way to the other language."""
        stem = page.removesuffix(".md")
        other = f"[English]({stem}.md) · **Русский**" if self.ru else f"**English** · [Русский]({stem}.ru.md)"
        return (HEAD_RU if self.ru else HEAD) + f"# {title}\n\n{other}\n"

    def page(self, guide: str) -> str:
        """A page of docs/ (`page.md#anchor`) in this language: a translation's section is the one at the same
        place among its headings."""
        if not self.ru:
            return guide
        page, _, anchor = guide.partition("#")
        ru = page.removesuffix(".md") + ".ru.md"
        if not anchor:
            return ru
        en_anchors = _ordered_anchors((ROOT / "docs" / page).read_text(encoding="utf-8"))
        ru_anchors = _ordered_anchors((ROOT / "docs" / ru).read_text(encoding="utf-8"))
        if anchor not in en_anchors or len(ru_anchors) != len(en_anchors):
            raise SystemExit(f"reference: {guide} — нет такого раздела, или у {ru} другие заголовки")
        return f"{ru}#{ru_anchors[en_anchors.index(anchor)]}"


def _ordered_anchors(text: str) -> list[str]:
    """GitHub's anchors of a Markdown text's ATX headings, in order (code blocks left out); a repeated one gets
    `-1`, `-2`, … as on GitHub. An anchor the text names itself, `<a id="x"></a>`, stands where it is written."""
    seen: dict[str, int] = {}
    out: list[str] = []
    fence = False
    for line in text.splitlines():
        if re.match(r"\s*(`{3,}|~{3,})", line):
            fence = not fence
            continue
        m = None if fence else re.match(r" {0,3}#{1,6}\s+(.*?)\s*#*\s*$", line)
        named = None if fence else re.fullmatch(r'<a id="([^"]+)"></a>', line.strip())
        if named:
            out.append(named.group(1))
        elif m:
            heading = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", m.group(1)).replace("`", "")
            slug = re.sub(r"[^\w\- ]", "", heading.strip().lower()).replace(" ", "-")
            n = seen.get(slug, 0)
            seen[slug] = n + 1
            out.append(slug if n == 0 else f"{slug}-{n}")
    return out


def _translations() -> dict[str, dict[str, dict[str, str]]]:
    return tomllib.loads(TRANSLATIONS.read_text(encoding="utf-8")) if TRANSLATIONS.is_file() else {}


def _docline(source: str) -> str:
    """The first sentence of a module's docstring (its first paragraph, on one line), read without
    importing it. A sentence ends at a full stop: a colon introduces what follows it («The святцы: import
    the table, …»), and a summary cut there says nothing."""
    doc = (ast.get_docstring(ast.parse(source)) or "").strip()
    return _first_sentence(" ".join(line.strip() for line in doc.split("\n\n")[0].splitlines()))


def _first_sentence(text: str) -> str:
    """A text's first sentence — up to a full stop followed by a space — escaped for a table cell."""
    end = re.search(r"(?<=\.)\s", text)
    return (text[:end.start()] if end else text).replace("|", "\\|")


def _module_source(module: str) -> str:
    spec = importlib.util.find_spec(module)
    if spec is None or spec.origin is None:
        raise SystemExit(f"reference: нет модуля {module}")
    return Path(spec.origin).read_text(encoding="utf-8")


#: A command's guide: the page of docs/ (and its section) that tells how to use it. The command's name in
#: the reference links there; `tests/repo/test_reference.py` holds every page and section to exist and to
#: name the command.
GUIDES: dict[str, str] = {
    "age-conflicts": "consolidating.md#a-join-gone-too-far",
    "alike": "consolidating.md#finding-people-to-join",
    "all-persons": "reference/village-db.md",
    "apply-converge": "geni.md#applying-until-nothing-is-left",
    "audit-matches": "consolidating.md#from-a-plan",
    "audit-unions": "consolidating.md#from-a-plan",
    "candidates": "consolidating.md#finding-people-to-join",
    "conflict-capture": "consolidating.md#the-geni-side",
    "date-order": "checks.md#across-records-after-consolidation",
    "death-age": "checks.md#across-records-before-consolidation",
    "detector": "consolidating.md#from-a-plan",
    "document-sync": "geni.md#documents-before-the-plan",
    "drift": "geni.md#drift-and-stale",
    "echz": "archives.md#scans-from-a-reading-room",
    "estate-conflicts": "consolidating.md#a-join-gone-too-far",
    "export-gedcom": "gedcom.md",
    "export-records": "records-json.md",
    "facts": "checks.md",
    "facts-snapshot": "checks.md#in-a-corpuss-ci",
    "familio-spravochnik": "familio.md#a-справочник",
    "fetch-record": "archives.md#a-record-in-its-sheet",
    "find-person": "reference/village-db.md",
    "folds-repin": "persons.md#repairing-a-stale-slug",
    "generate-familio-tf": "familio.md#a-family-tree-on-familio",
    "generate-tf": "geni.md#writing-the-tree",
    "lint-config": "consolidating.md#checking-the-config",
    "lint-kin": "familio.md#a-family-tree-on-familio",
    "merge-plan": "consolidating.md#the-geni-side",
    "moved-blocks": "geni.md#a-renamed-record",
    "name-variants": "consolidating.md#finding-people-to-join",
    "names": "workspace.md#the-names-lexicon",
    "names-csv": "workspace.md#from-the-old-table-to-a-layer",
    "proposals": "scans.md#proposals-in-the-card",
    "r1-finish": "geni.md#finishing-a-migration",
    "r1-forget": "geni.md#a-corrected-record-id",
    "r1-move": "geni.md#a-corrected-record-id",
    "reconcile": "consolidating.md#finding-people-to-join",
    "records-schema": "records-json.md",
    "remove-duplicates": "workspace.md#from-the-old-table-to-a-layer",
    "review-ratchet": "review-ratchet.md",
    "scans": "scans.md",
    "show-record": "archives.md#a-record-in-its-dsl-file",
    "sibling-spacing": "checks.md#across-records-before-consolidation",
    "site": "site.md",
    "split-couples": "consolidating.md#finding-people-to-join",
    "stale": "geni.md#drift-and-stale",
    "stale-claims": "checks.md#across-records-before-consolidation",
    "stale-moved": "geni.md#folds-that-have-landed",
    "stale-stubs": "consolidating.md#checking-the-config",
    "statuses-toml": "workspace.md#the-corpuss-data",
    "strip-dead-overrides": "consolidating.md#checking-the-config",
    "svyatcy": "svyatcy.md",
    "translit": "workspace.md#the-transliterations-rules",
    "tree-conflicts": "geni.md#tree-conflicts",
    "triage-unions": "consolidating.md#from-a-plan",
    "union-duplicates": "consolidating.md#finding-people-to-join",
    "upgrade-dsl": "dsl.md#files-of-an-older-dsl",
    "verify-plan": "geni.md#the-gate",
}


def _command_cell(name: str, lang: Lang) -> str:
    guide = GUIDES.get(name)
    return f"[`verso {name}`](../{lang.page(guide)})" if guide else f"`verso {name}`"


def render_commands(lang: Lang) -> str:
    """Every command of `verso`: the core's, then each installed plugin's, with its module; a command with a
    guide links to it."""
    from verso.core import cli, plugins

    groups: list[tuple[str, Mapping[str, str]]] = [(lang.say("The core", "Ядро"), cli.COMMANDS)]
    groups += [(lang.say(f"Plugin `{name}`", f"Плагин `{name}`"), plugin.commands)
               for name, plugin in sorted(plugins.installed().items())]
    lines = [lang.head("commands.md", lang.say("Commands", "Команды")), lang.say(
        "`verso <command> [args]` runs the command's module as a program; `verso --help` lists them. "
        "`--workspace DIR` names the workspace for that command. A command whose name is a link has a guide.\n",
        "`verso <command> [args]` запускает модуль команды как программу; `verso --help` их перечисляет. "
        "`--workspace DIR` называет рабочее пространство для этой команды. У команды, чьё имя — ссылка, есть "
        "руководство.\n")]
    for title, commands in groups:
        lines += [f"\n## {title}\n", lang.say("| Command | Module | What it does |", "| Команда | Модуль | Что делает |"),
                  "|---|---|---|"]
        for name in sorted(commands):
            module = commands[name]
            said = lang.row("commands", name, _docline(_module_source(module)))
            lines.append(f"| {_command_cell(name, lang)} | `{module}` | {said} |")
    return "\n".join(lines) + "\n"


def _key_table(title: str, keys: Mapping[str, frozenset[str]], lang: Lang) -> list[str]:
    lines = [f"\n## `{title}`\n", lang.say("| Table | Keys |", "| Таблица | Ключи |"), "|---|---|"]
    top = lang.say("(top level)", "(верхний уровень)")
    for table in sorted(keys):
        lines.append(f"| `{table or top}` | {', '.join(f'`{k}`' for k in sorted(keys[table]))} |")
    return lines


def render_workspace_keys(lang: Lang) -> str:
    """The keys of verso.toml, village.toml and the corpus's files — what their readers accept."""
    from verso.core import corpus_data, places, workspace
    from verso.ru import corpus_data as ru_data
    from verso.ru.plugin import PLUGIN

    lines = [lang.head("workspace-keys.md", lang.say("Workspace keys", "Ключи рабочего пространства")), lang.say(
        f"An unknown key or table is refused, naming the file and the key. `verso.toml` is of "
        f"schema {workspace.SCHEMA} (a newer schema than the code's is refused).\n",
        f"Неизвестный ключ или таблица отклоняются с именем файла и ключа. `verso.toml` — схемы "
        f"{workspace.SCHEMA} (схема новее, чем у кода, отклоняется).\n")]
    lines += _key_table("verso.toml", workspace._KEYS, lang)  # pyright: ignore[reportPrivateUsage]
    # village.toml: the core's `[geni]` and the tables the ru plugin reads, as one file.
    village = {**corpus_data.VILLAGE_KEYS, **ru_data.VILLAGE_KEYS,
               "": corpus_data.VILLAGE_KEYS[""] | frozenset(ru_data.TABLES)}
    lines += _key_table("<village>/village.toml", village, lang)
    lines += _key_table("<corpus>/estates.toml", ru_data._ESTATES_KEYS, lang)  # pyright: ignore[reportPrivateUsage]
    lines += _key_table("<corpus>/familio.toml", ru_data._FAMILIO_KEYS, lang)  # pyright: ignore[reportPrivateUsage]
    lines += _key_table("<corpus>/timeline.toml", ru_data._TIMELINE_KEYS, lang)  # pyright: ignore[reportPrivateUsage]
    lines += _key_table("<corpus>/places.toml",  # the core's keys and ru's attributes
                        {"[\"<place>\"]": places._PLACE_KEYS | frozenset(PLUGIN.place_attributes)}, lang)  # pyright: ignore[reportPrivateUsage]
    return "\n".join(lines) + "\n"


def render_linters(lang: Lang) -> str:
    """Each DSL check: its module's first sentence and its codes — `verso.ru.linters.codes.LINTER_CODES`,
    each linter's under the module it runs from."""
    from verso.ru.linters.codes import COMMON_CODES, LINTER_CODES
    from verso.ru.linters.dsllint import LINTERS
    checks = {path.stem: path.read_text(encoding="utf-8") for path in sorted(CHECKS.glob("*.py"))
              if path.name != "__init__.py"}
    owned: dict[str, set[str]] = {}
    for linter in LINTERS:
        module = linter.plain.__module__.rsplit(".", 1)[-1]
        owned.setdefault(module, set()).update(LINTER_CODES[linter.name])
    for name in checks:  # a check dsllint does not run (the names layers' own) owns the codes of its name
        if name not in owned and name in LINTER_CODES:
            owned[name] = set(LINTER_CODES[name])
    lines = [lang.head("linters.md", lang.say("Linters", "Линтеры")), lang.say(
        "`dsllint` runs every check over DSL files (`--json` for tools). "
        "A code is hard (fails at once) or advisory (held by the baseline ratchet).\n",
        "`dsllint` прогоняет каждую проверку по DSL-файлам (`--json` — для инструментов). "
        "Код бывает жёстким (падает сразу) или рекомендательным (его держит храповик базы, `--baseline`).\n"), lang.say(
        "`dsllint --json` prints, per file and linter, its findings: `level`, `line`, `message`, "
        "then `code`, `params` (what the DSL wrote; a part said in words is `{key, params}`) and "
        "`token` (what the finding is about, or `null`), and `identity` where the check names the finding "
        "otherwise than by its params (NOR001: `record` and `role`, the person and not the name's text), "
        "then `col`/`end_col` and `fix` where the check has them. A finding is its code and params — its "
        "`identity`, where it has one — in no language; its message is the catalog's text in the "
        "interface's language.\n",
        "`dsllint --json` печатает по файлу и линтеру его находки: `level`, `line`, `message`, "
        "затем `code`, `params` (что написал DSL; часть, сказанная словами, — `{key, params}`) и "
        "`token` (о чём находка, или `null`), и `identity`, где проверка узнаёт находку не по параметрам "
        "(NOR001: `record` и `role` — персона, а не текст имени), затем `col`/`end_col` и `fix`, где они есть "
        "у проверки. Находка — это её код и параметры (её `identity`, где она есть), ни на каком языке; её "
        "сообщение — текст каталога на языке интерфейса.\n"), lang.say(
        "The baseline ratchet (`dsllint --baseline FILE`) keeps a row per advisory finding: "
        "`CODE <tab> KEY <tab> FILE <tab> excerpt`, `KEY = sha256(file, code, params as JSON with "
        "sorted keys, nth)[:16]` — the `identity` in place of the params where the finding has one, `nth` its "
        "occurrence among identical ones — under the line `# baseline v2`; only CODE and KEY are matched. A file without that line (v1, keyed by "
        "the message) is refused, and `--update-baseline` writes it anew.\n",
        "Храповик базы (`dsllint --baseline FILE`) держит по строке на рекомендательную находку: "
        "`CODE <tab> KEY <tab> FILE <tab> excerpt`, `KEY = sha256(file, code, params as JSON with "
        "sorted keys, nth)[:16]` (`identity` вместо параметров, где она есть у находки; `nth` — её номер среди "
        "одинаковых) под строкой `# baseline v2`; сравниваются только CODE и KEY. Файл без этой строки (v1, с ключом по "
        "сообщению) отклоняется, а `--update-baseline` пишет его заново.\n"),
        lang.say("| Module | Codes | What it checks |", "| Модуль | Коды | Что проверяет |"), "|---|---|---|"]
    for name, source in checks.items():
        said = lang.row("linters", name, _docline(source))
        lines.append(f"| `{name}` | {', '.join(sorted(owned.get(name, ()))) or '—'} | {said} |")
    lines += ["", lang.say(
        f"Any linter: {', '.join(COMMON_CODES)} — a file that does not parse (`SyntaxError`, "
        "`parse error`), a check that crashed.",
        f"Любой линтер: {', '.join(COMMON_CODES)} — файл, который не разбирается (`SyntaxError`, "
        "`parse error`), проверка, которая упала.")]
    return "\n".join(lines) + "\n"


def _params(params: Sequence[Sequence[object]]) -> str:
    out: list[str] = []
    starred = False
    for name, kind, default in params:
        if kind == "KEYWORD_ONLY" and not starred:
            out.append("*")
        starred = starred or kind in ("VAR_POSITIONAL", "KEYWORD_ONLY")
        star = "*" if kind == "VAR_POSITIONAL" else "**" if kind == "VAR_KEYWORD" else ""
        out.append(f"{star}{name}" + (f"={default}" if default is not None else ""))
    return ", ".join(out)


def render_dsl_api(lang: Lang) -> str:
    """The DSL's facade v1 (`verso.ru.dsl` and its catalogs), from api-v1.json."""
    api = json.loads(API.read_text(encoding="utf-8"))
    lines = [lang.head("dsl-api.md", lang.say(f"DSL API v{api['api']}", f"API DSL v{api['api']}")), lang.say(
        "What a DSL file may import (IMP001 refuses anything else). `DSL_API` rises only when a "
        "name goes or is renamed; a new keyword with a default, or a parameter that gains a default, is compatible.\n",
        "Что DSL-файл может импортировать (IMP001 отклоняет всё остальное). `DSL_API` растёт, только когда "
        "имя уходит или переименовывается; новый именованный аргумент со значением по умолчанию или параметр, "
        "получивший значение по умолчанию, совместимы.\n")]
    for module, names in api["modules"].items():
        lines.append(f"\n## `{module}`\n")
        for name, entry in names.items():
            kind = entry["kind"]
            if kind == "function":
                lines.append(f"- `{name}({_params(entry['params'])})`")
            elif kind == "enum":
                lines.append(f"- `{name}` ({lang.say('enum', 'перечисление')}): "
                             f"{', '.join(f'`{m}`' for m in entry['members'])}")
            elif kind == "class":
                lines.append(f"- `{name}` ({lang.say('class', 'класс')})")
            else:
                lines.append(f"- `{name}` = `{entry['value'] or '\"\"'}`")
    return "\n".join(lines) + "\n"


RU = ROOT / "packages" / "verso-ru" / "src" / "verso" / "ru"
#: The modules whose `#:`-documented numbers are the checks' thresholds: the facts layer's checks, and the
#: commands that compare records outside it.
THRESHOLDS = sorted((RU / "facts" / "checks").glob("*.py")) + [
    RU / "consolidation" / name for name in ("age_conflicts.py", "death_age.py", "sibling_spacing.py")]


def _number(node: ast.expr) -> bool:
    """A number, or a tuple of them (nested): what a threshold is written as."""
    if isinstance(node, ast.Constant):
        return isinstance(node.value, (int, float)) and not isinstance(node.value, bool)
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
        return _number(node.operand)
    return isinstance(node, ast.Tuple) and bool(node.elts) and all(_number(e) for e in node.elts)


def _thresholds(path: Path) -> list[tuple[str, str, str]]:
    """A module's public numbers with a `#:` comment right above them: (name, its value — as Python prints it, so
    `0.20` is `0.2` —, the comment's first sentence). A comment that speaks of two constants gives each its own."""
    source = path.read_text(encoding="utf-8")
    lines = source.splitlines()
    out: list[tuple[str, str, str]] = []
    for node in ast.parse(source).body:
        target, value = ((node.targets[0], node.value) if isinstance(node, ast.Assign) and len(node.targets) == 1
                         else (node.target, node.value) if isinstance(node, ast.AnnAssign) else (None, None))
        if not (isinstance(target, ast.Name) and target.id.isupper() and not target.id.startswith("_")
                and value is not None and _number(value)):
            continue
        comment: list[str] = []
        n = node.lineno - 2
        while n >= 0 and lines[n].lstrip().startswith("#:"):
            comment.insert(0, lines[n].lstrip()[2:].strip())
            n -= 1
        if comment:
            out.append((target.id, ast.unparse(value), _first_sentence(" ".join(comment))))
    return out


def render_checks(lang: Lang) -> str:
    """The checks over the records: what `verso facts --check` asks, which of them one record answers alone and
    the field that answers each, and the thresholds the checks hold — each a number of the code."""
    from verso.ru.facts.checks import FACTS_CHECKS
    from verso.ru.facts.signals import CHECKS, IN_PART, STAND_DOWN

    lines = [lang.head("checks.md", lang.say("Checks", "Проверки")), lang.say(
        "`verso facts --village V --check CHECK` asks one check of a village's reviewed records and exits 1 "
        "on a finding (`identity`, on a broken invariant); a finding a record's note stands down is counted "
        "apart and is none. A check one record answers alone is also asked of one record by "
        "`verso.ru.pipeline.signals.signals_on_json` (see records JSON); the field named stands a finding "
        "down. The guide is [the checks](../checks.md).\n",
        "`verso facts --village V --check CHECK` задаёт одну проверку вычитанным записям села и завершается с кодом 1 "
        "при находке (`identity` — при нарушенном инварианте); находка, которую снимает заметка записи, "
        "считается отдельно и находкой не является. Проверку, на которую отвечает одна запись, задаёт одной "
        "записи и `verso.ru.pipeline.signals.signals_on_json` (см. JSON записей); названное поле снимает "
        "находку. Руководство — [проверки](../checks.ru.md).\n"),
        "\n## `verso facts --check`\n",
        lang.say("| Check | One record | Stood down by |", "| Проверка | Одна запись | Снимается полем |"), "|---|---|---|"]
    yes = lang.say("yes", "да")
    for name in FACTS_CHECKS:
        alone = name in CHECKS
        said = lang.row("one_record", name, IN_PART[name]) if name in IN_PART else yes
        lines.append(f"| `{name}` | {said if alone else '—'} | {f'`{STAND_DOWN[name]}=`' if alone else '—'} |")
    lines += [lang.say("\n## Thresholds\n", "\n## Пороги\n"), lang.say(
        "Each a number a check holds, as Python prints it, with the first sentence of its comment in the code.\n",
        "Каждый — число, которое держит проверка, как его печатает Python, с первым предложением его "
        "комментария в коде.\n"),
        lang.say("| Module | Name | Value | What it is |", "| Модуль | Имя | Значение | Что это |"), "|---|---|---|---|"]
    for path in THRESHOLDS:
        module = path.relative_to(ROOT / "packages" / "verso-ru" / "src").with_suffix("").as_posix().replace("/", ".")
        for name, value, said in _thresholds(path):
            lines.append(f"| `{module}` | `{name}` | `{value}` | {lang.row('thresholds', f'{module}.{name}', said)} |")
    return "\n".join(lines) + "\n"


PAGES = {"commands.md": render_commands, "workspace-keys.md": render_workspace_keys,
         "linters.md": render_linters, "dsl-api.md": render_dsl_api, "checks.md": render_checks}


def pages() -> tuple[dict[str, str], list[str]]:
    """Every page by its file name — each in English and in Russian —, and the translations missing or stale."""
    table = _translations()
    out: dict[str, str] = {}
    problems: list[str] = []
    for code in ("en", "ru"):
        lang = Lang(code, table)
        for name, render in PAGES.items():
            out[name if code == "en" else name.removesuffix(".md") + ".ru.md"] = render(lang)
        problems += lang.problems
        if lang.ru:
            problems += [f"{TRANSLATIONS.name}: [{t}.\"{k}\"] не нужен — код этого больше не говорит"
                         for t in sorted(table) for k in sorted(table[t]) if (t, k) not in lang.asked]
    return out, problems


def write(out: Path = OUT) -> list[Path]:
    out.mkdir(parents=True, exist_ok=True)
    written = []
    texts, problems = pages()
    for name, text in texts.items():
        (out / name).write_text(text, encoding="utf-8")
        written.append(out / name)
    for problem in problems:
        print(problem, file=sys.stderr)
    return written


def check(out: Path = OUT) -> list[str]:
    """A page missing or not what the code says now, and a translation missing or stale."""
    stale = []
    texts, problems = pages()
    for name, text in texts.items():
        path = out / name
        if not path.is_file() or path.read_text(encoding="utf-8") != text:
            stale.append(f"{path.relative_to(ROOT).as_posix()}: устарела — make reference")
    return stale + problems


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m tools.reference", description=(__doc__ or "").split("\n\n")[0])
    parser.add_argument("--check", action="store_true", help="say which page is stale and write nothing")
    args = parser.parse_args(argv)
    if args.check:
        stale = check()
        print("\n".join(stale) or "reference: страницы совпадают с кодом")
        return 1 if stale else 0
    for path in write():
        print(path.relative_to(ROOT))
    return 0


if __name__ == "__main__":
    sys.exit(main())
