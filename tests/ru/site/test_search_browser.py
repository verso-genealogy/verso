"""The site's search (`assets/search.js`) in a real browser: a headless Chrome opens the built search page, served
over HTTP as a host would serve it, and the test reads the page once the search has answered (`_dom`). The index is the test's own — invented
names that hold every pre-reform letter the search folds — so the script's folding of a query is compared with
Python's folding of the index (`model.fold`), which the build writes.

Chrome is found on the PATH (`google-chrome`, `chromium`…) or where macOS keeps it; where there is none the test is
skipped, but not on CI (`CI` set), whose runners have one.
"""
from __future__ import annotations

import copy
import fcntl
import functools
import http.server
import itertools
import json
import os
import re
import select
import shutil
import signal
import sys
import tempfile
import threading
import time
from collections.abc import Iterator
from html import unescape
from pathlib import Path
from typing import Any
from urllib.parse import parse_qsl, quote, urlencode

import pytest

from tests.ru.site.conftest import VILLAGE
from tests.ru.site.test_build import _build
from verso.ru import site as site_package
from verso.ru.messages import t
from verso.ru.site import model, pages

_MAC = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
# (path, title, year, source, parish): the sources and the parishes are those the fixture's site draws as choices.
BOOKS = [["books/manilovka/1-1-1/1900/birth/", "Рождения 1900 — Маниловка", 1900, "metric", "Маниловка"],
         ["books/manilovka/1-1-1/1901/death/", "Смерти 1901 — Маниловка", 1901, "metric", "Маниловка"],
         ["books/zamanilovka/2-2-2/1828/household/", "Ревизия 1828 — Заманиловка", 1828, "census", "Заманиловка"],
         ["books/manilovka/card/wwi/", "Карточки: ПМВ", None, "cards", "Маниловка"]]
# (book, anchor, name, unread), and (written, modern, record, role) — the index's row, its folded text the build's own.
RECORDS = [[0, "m1", "Рождение № 1 (м)", 0], [0, "m2", "Рождение № 2 (м)", 0], [1, "m4а", "Смерть № 4 (м)", 1],
           [1, "m1~2", "Смерть № 1 (м)", 0], [0, "f3", "Рождение № 3 (ж)", 0], [2, "h1", "Двор № 1", 0],
           [3, "c1", "Карточки: военная служба", 1]]
PEOPLE = [
    ("Насѣмовъ Ѳеодоръ", "Насемов Федор", 0, "отец"),
    ("Ѳеодоръ Сѣмовъ", "Федор Семов", 1, "младенец"),
    ("Іоаннъ Ѵпаркинъ", "Иоанн Ипаркин", 2, "умерший"),
    ("Подъячевъ Ёлкинъ", "", 3, "отец"),
    ("Марья", "", 4, "мать"),
    ("Ѳеодоръ Шкатулкинъ", "Федор Шкатулкин", 5, "хозяин"),
    ("Шкатулкинъ Ѳеодоръ", "Шкатулкин Федор", 6, "военнослужащий"),
]


def _chrome() -> str | None:
    for name in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "chrome"):
        if found := shutil.which(name):
            return found
    return _MAC if sys.platform == "darwin" and Path(_MAC).is_file() else None


# Enough of one invented name for a count of five figures, which the status sets apart as the pages do.
MANY = 10_234


def _index() -> dict[str, Any]:
    rows = [[model.fold(f"{written} {modern}"), written, modern, record, role] for written, modern, record, role in PEOPLE]
    rows += [["многоимъ", "Многоимъ", "", 0, "отец"] for _ in range(MANY)]
    return {"books": BOOKS, "records": RECORDS, "rows": rows}


def _year(text: str) -> int | None:
    """A bound as the page takes it: a whole year, as a field of numbers holds it («1e3» is 1000), else none."""
    try:
        value = float(text)
    except ValueError:
        return None
    return int(value) if value.is_integer() else None


def _kept(record: list[Any], narrow: dict[str, str]) -> bool:
    """What the filters keep, worked out in Python: years either way round, a book without one out of any bound."""
    book = BOOKS[record[0]]
    low, high = (_year(narrow.get(key, "")) for key in ("from", "to"))
    if low is not None and high is not None and low > high:
        low, high = high, low
    if (low is not None or high is not None) and book[2] is None:
        return False
    sources = {"metric", "civil", "census", "list", "cards"}                    # the choices the fixture's page draws
    villages = {"Горюхино", "Заманиловка", "Маниловка", "Хлестаковка"}
    return ((low is None or book[2] >= low) and (high is None or book[2] <= high)
            and (narrow.get("source") not in sources or book[3] == narrow["source"])
            and (narrow.get("village") not in villages or book[4] == narrow["village"])
            and not (narrow.get("reviewed") == "1" and record[3]))


def _matched(query: str) -> list[list[Any]]:
    """The rows the search should list for `query`, worked out in Python: every word inside a row, those that begin
    a word of it first."""
    words = model.fold(query).split()
    first, rest = [], []
    for row in _index()["rows"]:
        if all(word in row[0] for word in words):
            (first if all(" " + word in " " + row[0] for word in words) else rest).append(row)
    return first + rest


def _expected(query: str, narrow: dict[str, str] | None = None) -> list[str]:
    return [row[1] for row in _matched(query) if _kept(RECORDS[row[3]], narrow or {})]


# A page of the same site that opens the search for «федор» (its source one the page does not offer) in a frame,
# sets the source to the revisions there as a reader would, then a year before the site's, a parish, the read
# records only and a new query, submitted; and writes down what the search said at each step, and its address.
_DRIVER = """<!doctype html><meta charset="utf-8"><title>driver</title><pre id="out"></pre>
<iframe id="page" src="search/?q=%D1%84%D0%B5%D0%B4%D0%BE%D1%80&source=no-such"></iframe>
<script>
var frame = document.getElementById("page");
// The next step once the search has answered: its status no longer the loading line. Looked at after the task
// that set the filter, so that the answer to it, which follows within that task's microtasks, is in.
function answered(then) {
  setTimeout(function look() {
    var status = frame.contentDocument.getElementById("status");
    if (status.textContent === status.dataset.loading) { setTimeout(look, 25); } else { then(); }
  }, 0);
}
frame.addEventListener("load", function () {
  var page = frame.contentDocument, seen = {};
  function look(step) {
    seen[step] = { status: page.getElementById("status").textContent,
                   address: decodeURIComponent(frame.contentWindow.location.search),
                   results: page.querySelectorAll("#results tbody tr").length };
  }
  answered(function () {
    look("loaded");
    seen.loaded.source = page.getElementById("source").selectedIndex;
    var source = page.getElementById("source");
    source.value = "census";
    source.dispatchEvent(new Event("change", { bubbles: true }));
    answered(function () {
      look("changed");
      page.getElementById("from").value = "1800";
      page.getElementById("village").value = "Заманиловка";
      page.getElementById("reviewed").checked = true;
      page.getElementById("q").value = "шкатулкин";
      page.getElementById("search").requestSubmit();
      answered(function () {
        look("submitted");
        document.getElementById("out").textContent = JSON.stringify(seen);
      });
    });
  });
});
</script>
"""


# The search page of a village of a long name in frames as wide as two phones: where each part of the bar stands, the
# lines the menu takes, how wide the page is, and how a mention is laid.
_PHONES = """<!doctype html><meta charset="utf-8"><title>phones</title><pre id="out"></pre>
<iframe width="390" height="800" src="search/?q=%D1%84%D0%B5%D0%B4%D0%BE%D1%80"></iframe>
<iframe width="320" height="800" src="search/?q=%D1%84%D0%B5%D0%B4%D0%BE%D1%80"></iframe>
<script>
var frames = Array.from(document.querySelectorAll("iframe"));
window.addEventListener("load", function look() {
  if (frames.some(function (frame) { return !frame.contentDocument.querySelector("#results tbody tr"); })) {
    setTimeout(look, 25);
    return;
  }
  document.getElementById("out").textContent = JSON.stringify(frames.map(function (frame) {
    var page = frame.contentDocument;
    page.querySelector(".brand").textContent = "Село с очень длинным названием Маниловка";
    function box(what) { return page.querySelector(what).getBoundingClientRect(); }
    var tops = Array.from(page.querySelectorAll(".top nav a"), function (link) { return link.getBoundingClientRect().top; });
    return { width: page.documentElement.scrollWidth, wide: frame.clientWidth, brand: box(".brand").top, name: box(".brand").bottom,
             theme: box(".theme").top, end: box(".theme").right, menu: box(".top nav").top, under: box(".top nav").bottom,
             search: box(".top .search").top, links: tops.length, lines: new Set(tops).size,
             head: getComputedStyle(page.querySelector(".ment thead")).display,
             row: getComputedStyle(page.querySelector(".ment tbody tr")).display };
  }));
});
</script>
"""


@pytest.fixture(scope="module")
def served(tmp_path_factory: pytest.TempPathFactory, file_node: dict[str, Any]) -> Iterator[str]:
    """The fixture's site with the test's index, served on a port of its own; the address of its search page."""
    out = tmp_path_factory.mktemp("search") / "site"
    _build(file_node, out)
    (out / "search" / "index.json").write_text(json.dumps(_index(), ensure_ascii=False), encoding="utf-8")
    (out / "driver.html").write_text(_DRIVER, encoding="utf-8")       # a page that sets a filter on the search's
    (out / "phones.html").write_text(_PHONES, encoding="utf-8")
    handler = functools.partial(_Quiet, directory=str(out))
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_address[1]}/search/"
    finally:
        server.shutdown()
        server.server_close()


class _Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, format: str, *args: Any) -> None:
        pass


# What a page of the search is done with: its script ran and the search answered — the status is no longer the
# loading line («Читаю указатель…»), which the script sets before it fetches the index.
_ANSWERED = """document.readyState === "complete" && (function (status) {
  return status !== null && status.textContent !== status.dataset.loading;
}(document.getElementById("status")))"""


def _dom(address: str, tmp_path: Path, ready: str = _ANSWERED) -> str:
    """The page at `address` as the browser holds it once `ready`, a script's expression, is true of it.

    The test waits for the page itself, in real time, not for Chrome to judge it done (`--virtual-time-budget`
    and `--dump-dom`): on a busy machine that budget ran out before the search had answered, and a browser that
    printed the page could still end with exit 2 when its teardown outlasted its own watchdog (about 10 s on macOS).
    So the browser is asked over its DevTools pipe, and ended, every process of it, once the page is read."""
    chrome = _chrome()
    if chrome is None:
        if os.environ.get("CI"):
            pytest.fail("no Chrome on a CI runner: the search's browser test cannot run")
        pytest.skip("no Chrome here")
    assert chrome is not None
    profile = Path(tempfile.mkdtemp(prefix="chrome-", dir=tmp_path))     # a profile a run: no lock left by the last
    log = profile / "browser.log"
    commands_in, commands = (_high(fd) for fd in os.pipe())             # the browser reads its commands on fd 3,
    answers, answers_out = (_high(fd) for fd in os.pipe())              # writes its answers on fd 4
    try:
        with log.open("wb") as errors:
            pid = os.posix_spawn(chrome, [
                chrome, "--headless=new", "--no-sandbox", "--disable-gpu", "--no-first-run", "--no-default-browser-check",
                f"--user-data-dir={profile}", "--remote-debugging-pipe", "about:blank"], os.environ, setsid=True,
                setsigdef=(signal.SIGPIPE,),                            # as subprocess gives it: Python ignores it
                file_actions=[(os.POSIX_SPAWN_OPEN, 0, os.devnull, os.O_RDONLY, 0),
                              (os.POSIX_SPAWN_DUP2, errors.fileno(), 1), (os.POSIX_SPAWN_DUP2, errors.fileno(), 2),
                              (os.POSIX_SPAWN_DUP2, commands_in, 3), (os.POSIX_SPAWN_DUP2, answers_out, 4)])
    except BaseException:
        for fd in (commands_in, commands, answers, answers_out):
            os.close(fd)
        raise
    os.close(commands_in)
    os.close(answers_out)
    seen: list[str] = []
    why: BaseException | None = None
    try:
        page = _page(_DevTools(commands, answers, time.monotonic() + 120), address, ready, seen)
    except Exception as error:                     # the browser's log says more than where the conversation stopped
        page, why = None, error
    finally:
        status = _ended(pid)
        os.close(commands)
        os.close(answers)
    assert page is not None, (f"the page was not ready ({why!r}, the browser's status {status}); "
                              f"the page last seen: {seen[-1][-1500:] if seen else None}\n"
                              f"the browser's log: {log.read_text(errors='replace')[-1500:]}")
    return page


def _high(fd: int) -> int:
    """`fd` moved above the descriptors a spawned process is given (0–4), so that none is its own target."""
    moved = fcntl.fcntl(fd, fcntl.F_DUPFD_CLOEXEC, 10)
    os.close(fd)
    return moved


class _DevTools:
    """Chrome's DevTools protocol over the pipe `--remote-debugging-pipe` opens: a command written, its answer
    read; the events between are not the test's. Every read gives up at `deadline`."""

    def __init__(self, commands: int, answers: int, deadline: float) -> None:
        self.deadline = deadline
        self._commands, self._answers, self._read, self._ids = commands, answers, b"", itertools.count(1)

    def __call__(self, method: str, session: str | None = None, **params: Any) -> dict[str, Any] | None:
        """The result of `method` — None when the browser refused it."""
        ask = next(self._ids)
        message = {"id": ask, "method": method, "params": params} | ({"sessionId": session} if session else {})
        out = memoryview(json.dumps(message).encode() + b"\0")
        while out:
            out = out[os.write(self._commands, out):]
        while True:
            while b"\0" not in self._read:
                left = self.deadline - time.monotonic()
                if left <= 0 or not select.select([self._answers], [], [], left)[0]:
                    raise TimeoutError(f"no answer to {method}")
                if not (chunk := os.read(self._answers, 1 << 16)):
                    raise EOFError(f"the browser closed its pipe before it answered {method}")
                self._read += chunk
            line, _, self._read = self._read.partition(b"\0")
            answer = json.loads(line)
            if answer.get("id") == ask:
                return None if "error" in answer else answer["result"]


def _page(devtools: _DevTools, address: str, ready: str, seen: list[str]) -> str:
    """The page at `address`, opened in a tab of its own, once `ready` is true of it; the last seen is kept in `seen`."""
    target = devtools("Target.createTarget", url=address)
    assert target is not None, "the browser opened no tab"
    attached = devtools("Target.attachToTarget", targetId=target["targetId"], flatten=True)
    assert attached is not None, "the browser gave no session of the tab"
    expression = f"[Boolean({ready}), document.documentElement.outerHTML]"
    while True:
        answer = devtools("Runtime.evaluate", attached["sessionId"], expression=expression, returnByValue=True)
        value = ((answer or {}).get("result") or {}).get("value")      # a page between two documents answers none
        if isinstance(value, list) and len(value) == 2:
            seen[:] = [value[1]]
            if value[0]:
                return value[1]
        if time.monotonic() > devtools.deadline:
            raise TimeoutError("the page was never ready")
        time.sleep(0.05)


def _ended(pid: int) -> int:
    """The browser and every process of its group gone, killed — its profile is thrown away, and a shutdown it was
    asked for could outlast its watchdog too; how it ended (its exit code, or minus the signal that ended it)."""
    try:
        os.killpg(pid, signal.SIGKILL)
    except (ProcessLookupError, PermissionError):     # nothing of it alive: macOS says EPERM when all that is left
        pass                                            # is the browser's own exit, not yet collected
    return os.waitstatus_to_exitcode(os.waitpid(pid, 0)[1])


def _search(page: str, query: str, tmp_path: Path, narrow: dict[str, str] | None = None,
            ) -> tuple[str, list[tuple[str, list[str]]]]:
    """The search page after the browser ran `query`, narrowed as the address asks: its status line and each
    result's (link, the text of its cells); the table is hidden when nothing is listed."""
    dom = _dom(f"{page}?{urlencode({'q': query, **(narrow or {})}, quote_via=quote)}", tmp_path)
    status = re.search(r'<p id="status"[^>]*>(.*?)</p>', dom, re.S)
    found = re.search(r'<div class="scroll" id="results"([^>]*)>.*?<tbody>(.*?)</tbody>', dom, re.S)
    assert status and found, dom[-2000:]
    items = []
    for row in re.findall(r"<tr>(.*?)</tr>", found.group(2), re.S):
        link = re.search(r'<a href="([^"]*)">', row)
        assert link, row
        items.append((unescape(link.group(1)),
                      [unescape(re.sub(r"<[^>]+>", "", cell)) for cell in re.findall(r"<td>(.*?)</td>", row, re.S)]))
    assert ("hidden" in found.group(1)) == (not items)
    return unescape(re.sub(r"<[^>]+>", "", status.group(1))), items


def _counted(count: int) -> str:
    """«1 упоминание», «4 упоминания», «10 234 упоминаний»: as the pages count them."""
    return str(pages.counted(t("site.names.mentions", count=count), count))


@pytest.mark.parametrize("query", [
    "Федор", "ФЕОДОРЪ", "ѳеодор сѣмов", "семов", "Иоанн Ипаркин", "Ѵпаркинъ", "елкин", "Ёлкин", "Подъячев", "подячев",
    "Марья", "нет такого",
])
def test_the_search_finds_in_a_browser_what_python_folds_alike(served: str, query: str, tmp_path: Path) -> None:
    """The script folds a query as Python folded the index (the old letters as the new, ё as е, a hard sign gone
    only at a word's end) and lists a word that begins a name before one found inside another."""
    status, items = _search(served, query, tmp_path)
    expected = _expected(query)
    assert _shown(items) == expected
    assert status == ("Ничего не найдено." if not expected else _counted(len(expected)))


def test_a_result_leads_to_its_record_and_says_what_it_is(served: str, tmp_path: Path) -> None:
    """A result links to its book's page and the record's anchor (encoded, «~» kept), shows the modern name, marks
    a record not yet read against its scan, and names the role, the year and the record."""
    _, items = _search(served, "семов", tmp_path)
    assert items[0] == ("../books/manilovka/1-1-1/1900/birth/#m2",
                        ["1900", "младенец", "Ѳеодоръ Сѣмовъ Федор Семов", "Рождение № 2 (м)"])
    assert items[1][0] == "../books/manilovka/1-1-1/1900/birth/#m1"           # «Насѣмовъ»: found inside a word
    _, items = _search(served, "ипаркин", tmp_path)
    assert items == [("../books/manilovka/1-1-1/1901/death/#m4%D0%B0",
                      ["1901", "умерший", "Іоаннъ Ѵпаркинъ Иоанн Ипаркин", "Смерть № 4 (м) не вычитано"])]
    _, items = _search(served, "елкин", tmp_path)
    assert items[0][0] == "../books/manilovka/1-1-1/1901/death/#m1~2"
    _, items = _search(served, "шкатулкинъ ѳеодоръ", tmp_path, {"source": "cards"})
    assert items[0][1][0] == ""                                              # a card's file is of no year


def test_a_count_of_five_figures_is_grouped_as_the_pages_group_it(served: str, tmp_path: Path) -> None:
    status, items = _search(served, "многоим", tmp_path)
    assert status == "10\u00a0234 упоминания. Показаны первые 200 — уточните запрос." and len(items) == 200


def _shown(items: list[tuple[str, list[str]]]) -> list[str]:
    return [next(row[1] for row in _index()["rows"] if cells[2].startswith(row[1])) for _, cells in items]


@pytest.mark.parametrize("narrow", [
    {"from": "1850"}, {"to": "1900"}, {"from": "1901", "to": "1828"}, {"from": "1900", "to": "1900"},
    {"source": "census"}, {"source": "cards"}, {"source": "civil"}, {"source": "no-such"},
    {"village": "Заманиловка"}, {"village": "Хлестаковка"}, {"reviewed": "1"}, {"reviewed": "0"},
    {"from": "1828", "village": "Маниловка", "reviewed": "1"}, {"from": "год"}, {"from": "1e3"}, {"from": "1850.5"},
    {"from": "1800"},
])
def test_the_filters_the_address_sets_narrow_what_is_found(served: str, narrow: dict[str, str], tmp_path: Path) -> None:
    """The address's filters, set on the page, narrow the found as Python would: a year's bound leaves out the
    cards, which have none; bounds either way round are one span; a choice the page does not offer and a year that
    is no number narrow nothing. The status says how many of the found are kept."""
    status, items = _search(served, "федор", tmp_path, narrow)
    expected, total = _expected("федор", narrow), len(_matched("федор"))
    assert total == 4 and _shown(items) == expected
    if not expected:
        assert status == f"С этим отбором ничего не найдено, без него — {total}."
    elif len(expected) < total:
        assert status == f"{_counted(len(expected))} из {total}"
    else:
        assert status == _counted(total)


def test_the_filters_are_shown_by_the_script(served: str, tmp_path: Path) -> None:
    dom = _dom(served, tmp_path)
    fieldset = re.search(r'<fieldset id="filters"[^>]*>', dom)
    assert fieldset and "hidden" not in fieldset.group(0)


def test_a_filter_changed_searches_again_and_the_address_keeps_it(served: str, tmp_path: Path) -> None:
    """A choice the page does not offer reads «any»; a filter set on the page searches again at once; a year outside
    the site's does not stop the form; and the address names the query and every filter set: a search is a link to
    send."""
    dom = _dom(served.removesuffix("search/") + "driver.html", tmp_path,
               ready='document.getElementById("out") !== null && document.getElementById("out").textContent !== ""')
    out = re.search(r'<pre id="out">(.*?)</pre>', dom, re.S)
    assert out and out.group(1), dom[-2000:]
    seen = json.loads(unescape(out.group(1)))
    assert seen["loaded"]["source"] == 0 and seen["loaded"]["status"] == "4 упоминания"
    assert seen["changed"]["status"] == "1 упоминание из 4" and seen["changed"]["results"] == 1
    assert dict(parse_qsl(seen["changed"]["address"].removeprefix("?"))) == {"q": "федор", "source": "census"}
    assert seen["submitted"]["status"] == "1 упоминание из 2" and seen["submitted"]["results"] == 1
    assert dict(parse_qsl(seen["submitted"]["address"].removeprefix("?"))) == {
        "q": "шкатулкин", "from": "1800", "source": "census", "village": "Заманиловка", "reviewed": "1"}


@pytest.fixture(scope="module", params=["ru", "en"])
def as_built(request: pytest.FixtureRequest, tmp_path_factory: pytest.TempPathFactory, file_node: dict[str, Any],
             ) -> Iterator[tuple[str, str, dict[str, Any]]]:
    """The fixture's site as the build leaves it, one name of it written as markup: its language, the address of its
    search and its own index."""
    out, node = tmp_path_factory.mktemp("built") / "site", copy.deepcopy(file_node)
    text = json.dumps(node, ensure_ascii=False).replace("Сидоровъ", "Сидоровъ<i>&amp;")
    site_package.build([json.loads(text)], out=out, village=VILLAGE, lang=request.param)
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(_Quiet, directory=str(out)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        yield (request.param, f"http://127.0.0.1:{server.server_address[1]}/search/",
               json.loads((out / "search" / "index.json").read_text(encoding="utf-8")))
    finally:
        server.shutdown()
        server.server_close()


def test_the_script_reads_the_index_the_build_writes(as_built: tuple[str, str, dict[str, Any]], tmp_path: Path) -> None:
    """The found are the index's own rows, in the site's language; a name that looks like markup is text; a parish
    other than the site's is named under the record."""
    lang, page, index = as_built
    status, items = _search(page, "петр", tmp_path)
    found = [row for row in index["rows"] if "петр" in row[0]]
    assert status == ("%d " % len(found) + {"ru": "упоминаний", "en": "mentions"}[lang]) and len(found) > 10
    said = set()
    for _, written, modern, record, role in found:
        book, _, name, unread = index["records"][record]
        _, _, year, _, parish = index["books"][book]
        said.add((str(year or ""), role, written + (f" {modern}" if modern else ""),
                  name + (" " + {"ru": "не вычитано", "en": "not proofread"}[lang] if unread else "")
                  + (f" {parish}" if parish != "Маниловка" else "")))
    assert {tuple(cells) for _, cells in items} == said
    assert any("<i>&amp;" in cells[2] for _, cells in items) and any(cells[3].endswith("Горюхино") for _, cells in items)


def test_on_a_phone_the_bar_and_the_mentions_fit(served: str, tmp_path: Path) -> None:
    """The bar is three rows — the village's name with the theme button at its end, the menu, the search — however long
    the name is: the menu's links run in lines, never in a column. A mention is a block, and nothing is wider than the
    screen."""
    dom = _dom(served.removesuffix("search/") + "phones.html", tmp_path,
               ready='document.getElementById("out") !== null && document.getElementById("out").textContent !== ""')
    out = re.search(r'<pre id="out">(.*?)</pre>', dom, re.S)
    assert out
    for seen in json.loads(unescape(out.group(1))):
        assert seen["width"] <= seen["wide"], seen
        assert seen["brand"] < seen["menu"] and seen["theme"] < seen["name"] <= seen["menu"], seen
        assert seen["end"] > seen["wide"] - 40, seen
        assert seen["under"] <= seen["search"] and seen["lines"] <= 2 < seen["links"], seen
        assert (seen["head"], seen["row"]) == ("none", "grid"), seen


def test_the_page_is_read_when_ready_whatever_the_browser_does_after(tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
                                                                    ) -> None:
    """The page is read once it is ready, not before — a page between two documents answers nothing, and an event
    may come between the answers — and then taken as it is, whatever the browser does next: here it ends as Chrome's
    teardown watchdog ends it (exit 2), leaving a child that holds its pipes; no process of it is left behind."""
    child, script, browser = tmp_path / "child.pid", tmp_path / "browser.py", tmp_path / "browser"
    script.write_text(f"""import json, os, pathlib, subprocess, sys
held = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"], pass_fds=(3, 4))
pathlib.Path({str(child)!r}).write_text(str(held.pid))
pages = iter([None, [False, "<html><p>loading</p></html>"], [True, "<html><p>answered</p></html>"]])
read = b""
while True:
    while b"\\0" not in read:
        read += os.read(3, 65536)
    line, _, read = read.partition(b"\\0")
    ask, page = json.loads(line), None
    if ask["method"] == "Target.createTarget":
        answer = {{"id": ask["id"], "result": {{"targetId": "tab"}}}}
    elif ask["method"] == "Target.attachToTarget":
        answer = {{"id": ask["id"], "result": {{"sessionId": "session"}}}}
    elif (page := next(pages)) is None:
        answer = {{"id": ask["id"], "error": {{"message": "Cannot find context"}}}}
    else:
        answer = {{"id": ask["id"], "result": {{"result": {{"type": "object", "value": page}}}}}}
    os.write(4, json.dumps({{"method": "Page.frameNavigated", "params": {{}}}}).encode() + b"\\0")
    os.write(4, json.dumps(answer).encode() + b"\\0")
    if page and page[0]:
        sys.exit(2)
""", encoding="utf-8")
    browser.write_text(f'#!/bin/sh\nexec "{sys.executable}" "{script}" "$@"\n', encoding="utf-8")
    browser.chmod(0o755)
    monkeypatch.setattr(sys.modules[__name__], "_chrome", lambda: str(browser))
    started = time.monotonic()
    assert _dom("http://127.0.0.1:9/", tmp_path) == "<html><p>answered</p></html>"
    assert time.monotonic() - started < 30
    pid = int(child.read_text())
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline:
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            break
        time.sleep(0.05)
    else:
        pytest.fail(f"the browser's child {pid} outlived the page")
