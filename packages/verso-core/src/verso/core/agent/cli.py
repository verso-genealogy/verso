"""Read a Verso server's scans with a model of your own and send back what it read: unread records, corrections of the records there are,
the leaf numbers of an album nobody marked yet and whether people alike are one, for their person to decide; make a book and put its scans
on their Disk, if they allowed it (`verso agent <subcommand>`).

    verso agent login --server https://verso.example.org --name "Claude Code"   # opens a window where its person allows it, and waits
    verso agent login                                                           # again: it waits on, or gets the key once they typed the code
    verso agent books --year 1901
    verso agent new-book book.json --dry-run                                    # {"kind", "year", "archive", "fund", "inventory", "case", "parish"}
    verso agent upload --book REF ~/scans/1901                                  # run again, it goes on where it was broken off
    verso agent leaves --book REF
    verso agent leaf --album ALBUM --label 12 -o leaf.jpg
    verso agent history --ref REF                                               # what a record's fields held before, if its person allowed it
    verso agent task --book REF --label 12                                      # the prompt, the card and the schema of an answer
    verso agent crop --album ALBUM --label 12 --box 112,80,245,930 -o crop.jpg
    verso agent send leaf-12.json --dry-run
    verso agent send leaf-12.json
    verso agent propose corrections.json                                        # {"proposals": [{"id", "ref", "version", "why", "set": [{"path", "was", "value"}]}]}
    verso agent alike --limit 20                                                # the pairs of people alike nobody answered about
    verso agent pair A B                                                        # two of them side by side, by the ids of `alike`
    verso agent propose answers.json                                            # {"pairs": [{"a", "b", "answer": "one" | "apart", "why"}]}
    verso agent withdraw SUBMISSION                                             # those nobody decided yet
    verso agent frames --book REF                                               # the frames of an album that waits for its leaf numbers
    verso agent frame --book REF --file 0007.jpg -o frame.jpg
    verso agent mark numbers.json                                               # {"book", "album", "frames": [{"file", "number", "sure"}]}

Every answer is JSON on stdout; a refusal is a line for each problem on stderr, its code first. Exit 0 — done; 1 — refused, or a
record of the upload failed or a proposal or a pair of it was refused (a record that is there already, or of a kind the project has no book for, is
told in the answer alone), or a scan of the folder was left out; 2 — the command line; 3 — not over yet: the connection waits for its
person, the upload is still being written, not all the scans are up.
"""
from __future__ import annotations

import argparse
import json
import os
import signal
import sys
import threading
import time
from collections.abc import Callable, Generator, Mapping
from contextlib import contextmanager, suppress
from pathlib import Path
from typing import TYPE_CHECKING, Any, cast

from verso.core.agent import AgentClient, AgentError, Transport, server_of, urllib_transport
from verso.core.agent import scans as folder
from verso.core.agent.keys import ENV_SERVER, ENV_TOKEN, KEY, Kept
from verso.core.i18n import Message
from verso.core.messages import t

if TYPE_CHECKING:
    from verso.core.agent.window import Browser, Window

DONE, REFUSED, USAGE, WAITING = 0, 1, 2, 3
#: How long a second `login` waits for the person, and `send` for the records, in seconds.
ALLOWED, WRITTEN = 60.0, 120.0
#: How long one `upload` puts scans up, and `login` waits at a window it opened, in seconds: an agent's shell holds a command some ten minutes.
SENDING = 480.0
#: How long one question of a `login` at its window is waited for, in seconds: nobody hears the browser meanwhile.
POLL = 10.0
#: What a file of proposals holds.
OFFERED = '{"proposals": [{"id", "ref", "version", "why", "set": [{"path", "was", "value"}]}]}'
#: What a file of answers about people alike holds.
ANSWERED = '{"pairs": [{"a", "b", "answer": "one" | "apart", "why"}]}'
#: What a file of leaf numbers holds.
NUMBERED = '{"book", "album", "frames": [{"file", "number", "sure"}]}'
#: What a file of a new book holds.
MADE = '{"kind", "year", "archive", "fund", "inventory", "case", "parish"}'


class _Usage(Exception):
    """A command line that asks for what is not there."""


def _over(refused: AgentError) -> bool:
    """Whether the server has done with a connection: refused by its person, or past its time."""
    return 400 <= refused.status < 500 and refused.status != 429


def _unheard(client: AgentClient, device: str) -> None:
    """The server told that nobody hears the window any more. It gives no key for that: one allowed this very moment waits for the next run."""
    with suppress(AgentError):
        client.post("token", {"device": device, "listening": False}, timeout=POLL)


@contextmanager
def _stopped_aloud() -> Generator[None]:
    """A command an agent's shell stops (SIGTERM) ends as one a person interrupts: what is to be said at the end is said."""
    if threading.current_thread() is not threading.main_thread():
        yield
        return

    def stop(signum: int, frame: object) -> None:
        del frame
        raise SystemExit(128 + signum)

    before = signal.signal(signal.SIGTERM, stop)
    try:
        yield
    finally:
        signal.signal(signal.SIGTERM, before)


def _print(said: Mapping[str, Any]) -> None:
    print(json.dumps(said, ensure_ascii=False, indent=1))


class Command:
    """One run of `verso agent`: where the keys are kept and how the server is reached."""

    def __init__(self, args: argparse.Namespace, *, kept: Kept, transport: Transport, sleep: Callable[[float], None],
                 browser: Browser | None = None) -> None:
        self.args, self.kept, self.transport, self.sleep, self.browser = args, kept, transport, sleep, browser

    def _name(self) -> str:
        """The agent this run is of: the one named, else the only one there is."""
        if self.args.name:
            return self.args.name
        names = sorted(self.kept.all())
        if len(names) != 1:
            raise _Usage(str(t("agent.which", names=", ".join(names)) if names else t("agent.not_connected")))
        return names[0]

    def _to(self, server: str, token: str | None = None) -> AgentClient:
        return AgentClient(server, token, transport=self.transport, sleep=self.sleep)

    def client(self) -> AgentClient:
        """The client of the environment's key, else of the kept one."""
        token, server = os.environ.get(ENV_TOKEN, "").strip(), os.environ.get(ENV_SERVER, "").strip()
        if token:
            if KEY.fullmatch(token) is None:
                raise _Usage(str(t("agent.bad_key", env=ENV_TOKEN)))
            if not server:
                raise _Usage(str(t("agent.no_server", env=ENV_SERVER)))
            return self._to(server, token)
        name = self._name()
        connection, token = self.kept.all().get(name), self.kept.token(name)
        if connection is not None and token is None and "device" not in connection:
            raise _Usage(str(t("agent.key_closed", name=name)))              # kept, and not given: a sandbox shuts the keychain
        if connection is None or token is None or KEY.fullmatch(token) is None:
            raise _Usage(str(t("agent.not_connected")))
        return self._to(connection["server"], token)

    # ------------------------------------------------------------------ the connection

    def login(self) -> int:
        with _stopped_aloud():
            return self._login()

    def _login(self) -> int:
        args = self.args
        kept = self.kept.all()
        name = args.name or (next(iter(kept)) if len(kept) == 1 else None)
        if name is None:
            raise _Usage(str(t("agent.login_name")))
        before = kept.get(name)
        server = server_of(args.server) if args.server else before["server"] if before else None
        if server is None:
            raise _Usage(str(t("agent.login_server")))
        client = self._to(server)
        if before is not None and "device" in before and before["server"] == server and not args.new:
            window = self._window(before["port"]) if before.get("port") and args.wait != 0 else None
            if window:                                   # what the first run said may have been lost with it
                print(str(t("agent.window", code=before.get("code"), page=before.get("page"))), file=sys.stderr, flush=True)
            return self._answered(client, name, before["device"], args.wait, before, window)
        window = None if args.no_browser or args.wait == 0 else self._window()
        begun: dict[str, Any] = {}
        try:
            begun = client.post("device", {"agent": name, **({"port": window.port} if window else {})})
            shown = {k: begun.get(k) for k in ("code", "page", "expires_at")}
            if window and not self._opened(name, server, begun, window):     # an older server, or no browser came: the code is typed
                window.close()
                window = None
            if window is None:
                self.kept.waiting(name, server, begun)
                if not args.wait:
                    _print({"waiting": True, **shown, "next": str(t("agent.next"))})
                    return WAITING
                print(str(t("agent.type_code", code=begun.get("code"), page=begun.get("page"))), file=sys.stderr, flush=True)
        except BaseException:
            if window:
                window.close()
                if "device" in begun:
                    _unheard(client, str(begun["device"]))
            raise
        return self._answered(client, name, str(begun["device"]), args.wait, shown, window)

    def _window(self, port: int = 0) -> Window | None:
        """Where the browser comes back to on this computer; None where no window can be opened or no address be had."""
        from verso.core.agent import window          # here: no other command needs a server

        if self.browser is None and not window.can_open():
            return None
        try:
            return window.Window(port)
        except OSError:
            return None

    def _opened(self, name: str, server: str, begun: Mapping[str, Any], at: Window) -> bool:
        """Whether the page with the code is open before the person: the server gave its address, and a browser took it. The connection is
        kept and the code said before that: a browser may be long to come."""
        from verso.core.agent import window

        page, back = begun.get("open"), begun.get("page")
        if not all(isinstance(url, str) and window.PAGE.fullmatch(url) for url in (page, back)):
            return False
        self.kept.waiting(name, server, begun, port=at.port)
        print(str(t("agent.window", code=begun.get("code"), page=back)), file=sys.stderr, flush=True)
        return (self.browser or window.open_page)(str(page))

    def _answered(self, client: AgentClient, name: str, device: str, wait: float | None, shown: Mapping[str, Any], window: Window | None) -> int:
        """The key once the person allowed it, asked for up to `wait` seconds: at the `window` this command opened, or by the code typed."""
        try:
            if window:
                said = self._at_window(client, device, SENDING if wait is None else wait, str(shown.get("page")), window)
            else:
                said = self._typed(client, device, ALLOWED if wait is None else wait)
        except AgentError as refused:
            if not _over(refused):
                raise
            now = self.kept.all().get(name) or {}
            if now.get("device") == device:
                self.kept.forget(name)                   # refused, or over: the next login begins anew
            elif "device" not in now and now.get("server") == client.server:       # another run of this login has the key already
                _print({**{k: now[k] for k in ("project", "scopes", "expires_at") if k in now}, "server": client.server,
                        "key": "file" if "token" in now else "keychain"})
                return DONE
            raise
        finally:
            if window:
                window.close()
        if said is None:
            _print({"waiting": True, **{k: shown.get(k) for k in ("code", "page", "expires_at")}, "next": str(t("agent.next"))})
            return WAITING
        where = self.kept.connected(name, client.server, said)
        _print({**{k: v for k, v in said.items() if k != "token"}, "server": client.server, "key": where})
        return DONE

    def _typed(self, client: AgentClient, device: str, wait: float) -> dict[str, Any] | None:
        until = time.monotonic() + wait
        while True:
            said = client.post("token", {"device": device})
            if "token" in said:
                return said
            if time.monotonic() >= until:
                return None
            self.sleep(min(float(said.get("interval") or 5), max(until - time.monotonic(), 0.5)))

    def _at_window(self, client: AgentClient, device: str, wait: float, back: str, window: Window) -> dict[str, Any] | None:
        """What the server gave for the proof the browser brought to `window`, or for the code typed meanwhile. The wait is long, so an answer
        that did not come ends nothing: it is asked again, with the proof if one was brought. The server is told when nobody hears the
        window any more, so that it sends no browser there."""
        until = time.monotonic() + wait
        given: dict[str, Any] | None = None
        held = ""                                        # a proof the server has not answered about
        lost: AgentError | None = None
        over: AgentError | None = None

        def ask(**more: object) -> dict[str, Any] | None:
            nonlocal lost
            try:
                said = client.post("token", {"device": device, **more}, timeout=POLL)
            except AgentError as refused:
                if _over(refused):
                    raise
                lost = refused
                return None
            lost = None
            return said

        def take(proof: str) -> bool:
            """Whether the browser is done here: all but a proof the server does not know."""
            nonlocal given, held, over
            try:
                said = ask(proof=proof)
            except AgentError as refused:
                over = refused
                return True
            if said is None:
                held = proof
            elif "token" in said:
                given = said
            return said is None or "token" in said

        try:
            while given is None:
                said = ask(listening=True, **({"proof": held} if held else {}))
                if said is not None:
                    held = ""
                    if "token" in said:
                        given = said
                        break
                if time.monotonic() >= until:
                    break
                window.wait(min(float((said or {}).get("interval") or 5), max(until - time.monotonic(), 0.5)), take, back)
                if over is not None:
                    raise over
        finally:
            if given is None and over is None and lost is None:
                _unheard(client, device)
        if given is None and lost is not None:
            raise lost
        return given

    def logout(self) -> int:
        client = self.client()
        try:
            client.post("logout", {})
        except AgentError as refused:
            if refused.status != 401:                    # over already: nothing to revoke
                raise
        if not os.environ.get(ENV_TOKEN):
            self.kept.forget(self._name())
        _print({"connected": False})
        return DONE

    # ------------------------------------------------------------------ what it reads

    def hello(self) -> int:
        return self._shown("hello")

    def _shown(self, path: str, /, **asked: str | float | None) -> int:
        _print(self.client().get(path, **asked))
        return DONE

    def books(self) -> int:
        """The books, those of a year and a kind alone where they are named: a big project's list is long to read whole."""
        year, kind = self.args.year, self.args.kind
        said = self.client().get("books")
        if year is not None or kind is not None:
            said["books"] = [b for b in said.get("books") or () if (year is None or b.get("year") == year) and (kind is None or b.get("kind") == kind)]
        _print(said)
        return DONE

    def leaves(self) -> int:
        return self._shown("leaves", book=self.args.book, album=self.args.album)

    def frames(self) -> int:
        return self._shown("frames", book=self.args.book, album=self.args.album)

    def records(self) -> int:
        args = self.args
        if args.ref is None and (args.book is None or args.label is None):
            raise _Usage(str(t("agent.records_what")))
        return self._shown("records", ref=args.ref, book=args.book, album=args.album, label=args.label, values=0 if args.blind else None)

    def history(self) -> int:
        return self._shown("history", ref=self.args.ref)

    def task(self) -> int:
        if self.args.kind is None and self.args.book is None:
            raise _Usage(str(t("agent.task_what")))
        return self._shown("task", kind=self.args.kind, book=self.args.book, label=self.args.label)

    def people(self) -> int:
        return self._shown("people", book=self.args.book)

    def alike(self) -> int:
        args = self.args
        return self._shown("alike", differ="yes" if args.differ else None, q=args.words, place=args.place, offset=args.offset, limit=args.limit)

    def pair(self) -> int:
        return self._shown("pair", a=self.args.a, b=self.args.b)

    def leaf(self) -> int:
        return self._picture("leaf.jpg")

    def crop(self) -> int:
        return self._picture("crop.jpg", box=self.args.box, angle=self.args.angle)

    def frame(self) -> int:
        return self._picture("frame.jpg", file=self.args.file, box=self.args.box)

    def _picture(self, path: str, **asked: object) -> int:
        args = self.args
        if "file" not in asked:
            asked["label"] = args.label
        data = self.client().image(path, album=args.album, book=args.book, **asked)
        args.out.write_bytes(data)
        _print({"file": str(args.out), "bytes": len(data)})
        return DONE

    # ------------------------------------------------------------------ what it sends

    def _file(self, no: Callable[[str, str], Message], like: str) -> dict[str, Any]:
        """The upload of the file named, a JSON object; `no` says it is none, `like` what one is."""
        named = str(self.args.file)
        try:
            said = json.loads(sys.stdin.read() if named == "-" else Path(named).read_text(encoding="utf-8"))
            json.dumps(said, ensure_ascii=False).encode("utf-8")               # half of a surrogate pair is no text to send
        except (OSError, ValueError, RecursionError) as error:
            raise _Usage(str(no(named, str(error)))) from None
        if not isinstance(said, dict):
            raise _Usage(str(no(named, like)))
        return cast(dict[str, Any], said)

    def send(self) -> int:
        leaf = self._file(lambda file, why: t("agent.no_leaf", file=file, why=why), "{…}")
        client = self.client()
        said = client.send(leaf, dry_run=self.args.dry_run)
        if said.get("state") == "running" and self.args.wait > 0:
            said = client.status(str(said["submission"]), wait=self.args.wait)
        return self._stands(said)

    def propose(self) -> int:
        proposals = self._file(lambda file, why: t("agent.no_proposals", file=file, why=why), '{"proposals": […]} / {"pairs": […]}')
        client = self.client()
        return self._stands((client.answer if "pairs" in proposals else client.propose)(proposals, dry_run=self.args.dry_run))

    def mark(self) -> int:
        marks = self._file(lambda file, why: t("agent.no_marks", file=file, why=why), NUMBERED)
        return self._stands(self.client().mark(marks, dry_run=self.args.dry_run))

    def new_book(self) -> int:
        book = self._file(lambda file, why: t("agent.no_new_book", file=file, why=why), MADE)
        return self._stands(self.client().new_book(book, dry_run=self.args.dry_run))

    def upload(self) -> int:
        args = self.args
        directory = Path(args.dir).expanduser()
        try:
            if not folder.pictures(directory):
                raise _Usage(str(t("agent.no_scans", dir=args.dir)))
        except OSError as error:
            raise _Usage(str(t("agent.no_folder", dir=args.dir, why=error.strerror or type(error).__name__))) from None
        said = folder.upload(self.client(), args.book, directory, wait=args.wait, dry_run=args.dry_run, told=_far)
        if said is None:
            _print({"state": "running", "next": str(t("agent.upload_again"))})
            return WAITING
        frames, lost = [f for f in said.pop("frames", None) or () if isinstance(f, dict)], said.pop("lost", None)
        again = t("agent.upload_lost", why=lost) if lost else t("agent.upload_again")
        out = [{k: f[k] for k in ("name", "why") if k in f} for f in frames if f.get("state") in ("refused", "taken")]
        _print({**said, **({"left_out": out} if out else {}), **({"next": str(again)} if said.get("state") == "running" else {})})
        return WAITING if said.get("state") == "running" else REFUSED if out else DONE

    def withdraw(self) -> int:
        _print(self.client().withdraw(self.args.submission))
        return DONE

    def status(self) -> int:
        return self._stands(self.client().status(self.args.submission, wait=self.args.wait))

    @staticmethod
    def _stands(said: Mapping[str, Any]) -> int:
        _print(said)
        if said.get("state") == "running":
            return WAITING
        bad = [r for sort, state in (("records", "failed"), ("proposals", "refused"), ("pairs", "refused")) for r in said.get(sort) or ()
               if isinstance(r, dict) and r.get("state") == state]
        return REFUSED if bad else DONE


def _far(what: str, n: int, of: int) -> None:
    """How far an upload is, on stderr: each tenth frame and the last."""
    if n % 10 == 0 or n == of:
        print(str(t("agent.heic_made", n=n, of=of) if what == "heic" else t("agent.frames_up", n=n, of=of)), file=sys.stderr, flush=True)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="verso agent", description=str(t("agent.description")), epilog=str(t("agent.epilog")))
    sub = parser.add_subparsers(dest="subcommand", required=True, metavar=str(t("agent.sub_metavar")))

    def command(name: str, said: Message) -> argparse.ArgumentParser:
        p = sub.add_parser(name, help=str(said), description=str(said))
        p.add_argument("--name", metavar="NAME", help=str(t("agent.arg_name")))
        return p

    def book(p: argparse.ArgumentParser, *, required: bool = False) -> None:
        p.add_argument("--book", metavar="REF", required=required, help=str(t("agent.arg_book")))

    def album(p: argparse.ArgumentParser, *, required: bool = False) -> None:
        p.add_argument("--album", metavar="ALBUM", required=required, help=str(t("agent.arg_album")))

    def label(p: argparse.ArgumentParser, *, required: bool = False) -> None:
        p.add_argument("--label", metavar="LABEL", required=required, help=str(t("agent.arg_label")))

    login = command("login", t("agent.help_login"))
    login.add_argument("--server", metavar="URL", help=str(t("agent.arg_server")))
    login.add_argument("--new", action="store_true", help=str(t("agent.arg_new")))
    login.add_argument("--no-browser", action="store_true", help=str(t("agent.arg_no_browser")))
    login.add_argument("--wait", type=float, metavar="SECONDS", help=str(t("agent.arg_login_wait")))
    command("hello", t("agent.help_hello"))
    command("logout", t("agent.help_logout"))
    books = command("books", t("agent.help_books"))
    books.add_argument("--year", type=int, metavar="YEAR", help=str(t("agent.arg_year")))
    books.add_argument("--kind", metavar="KIND", help=str(t("agent.arg_book_kind")))
    new_book = command("new-book", t("agent.help_new_book"))
    new_book.add_argument("file", metavar="FILE", help=str(t("agent.arg_new_book", shape=MADE)))
    new_book.add_argument("--dry-run", action="store_true", help=str(t("agent.arg_dry_run")))
    upload = command("upload", t("agent.help_upload"))
    book(upload, required=True)
    upload.add_argument("dir", metavar="DIR", help=str(t("agent.arg_dir")))
    upload.add_argument("--dry-run", action="store_true", help=str(t("agent.arg_upload_dry_run")))
    upload.add_argument("--wait", type=float, default=SENDING, metavar="SECONDS", help=str(t("agent.arg_upload_wait")))
    leaves = command("leaves", t("agent.help_leaves"))
    book(leaves, required=True)
    album(leaves)
    leaf, crop = command("leaf", t("agent.help_leaf")), command("crop", t("agent.help_crop"))
    crop.add_argument("--box", metavar="T,L,B,R", required=True, help=str(t("agent.arg_box")))
    crop.add_argument("--angle", type=float, metavar="DEGREES", help=str(t("agent.arg_angle")))
    for picture in (leaf, crop):
        album(picture, required=True)
        label(picture, required=True)
        book(picture)
        picture.add_argument("-o", "--out", type=Path, metavar="FILE", required=True, help=str(t("agent.arg_out")))
    records = command("records", t("agent.help_records"))
    book(records)
    album(records)
    label(records)
    records.add_argument("--ref", metavar="REF", help=str(t("agent.arg_ref")))
    records.add_argument("--blind", action="store_true", help=str(t("agent.arg_blind")))
    history = command("history", t("agent.help_history"))
    history.add_argument("--ref", metavar="REF", required=True, help=str(t("agent.arg_ref")))
    task = command("task", t("agent.help_task"))
    task.add_argument("--kind", metavar="KIND", help=str(t("agent.arg_kind")))
    book(task)
    label(task)
    book(command("people", t("agent.help_people")), required=True)
    alike, pair = command("alike", t("agent.help_alike")), command("pair", t("agent.help_pair"))
    alike.add_argument("--differ", action="store_true", help=str(t("agent.arg_differ")))
    alike.add_argument("--words", metavar="WORDS", help=str(t("agent.arg_words")))
    alike.add_argument("--place", metavar="PLACE", help=str(t("agent.arg_place")))
    alike.add_argument("--offset", type=int, metavar="N", help=str(t("agent.arg_offset")))
    alike.add_argument("--limit", type=int, metavar="N", help=str(t("agent.arg_limit")))
    for side in ("a", "b"):
        pair.add_argument(side, metavar=side.upper(), help=str(t("agent.arg_side")))
    send = command("send", t("agent.help_send"))
    send.add_argument("file", metavar="FILE", help=str(t("agent.arg_file")))
    send.add_argument("--dry-run", action="store_true", help=str(t("agent.arg_dry_run")))
    send.add_argument("--wait", type=float, default=WRITTEN, metavar="SECONDS", help=str(t("agent.arg_wait")))
    propose = command("propose", t("agent.help_propose"))
    propose.add_argument("file", metavar="FILE", help=str(t("agent.arg_proposals", shape=OFFERED, pairs=ANSWERED)))
    propose.add_argument("--dry-run", action="store_true", help=str(t("agent.arg_dry_run")))
    frames, frame = command("frames", t("agent.help_frames")), command("frame", t("agent.help_frame"))
    for of in (frames, frame):
        book(of, required=True)
        album(of)
    frame.add_argument("--file", metavar="FILE", required=True, help=str(t("agent.arg_frame")))
    frame.add_argument("--box", metavar="T,L,B,R", help=str(t("agent.arg_frame_box")))
    frame.add_argument("-o", "--out", type=Path, metavar="FILE", required=True, help=str(t("agent.arg_out")))
    mark = command("mark", t("agent.help_mark"))
    mark.add_argument("file", metavar="FILE", help=str(t("agent.arg_marks", shape=NUMBERED)))
    mark.add_argument("--dry-run", action="store_true", help=str(t("agent.arg_dry_run")))
    withdraw = command("withdraw", t("agent.help_withdraw"))
    withdraw.add_argument("submission", metavar="SUBMISSION", help=str(t("agent.arg_submission")))
    status = command("status", t("agent.help_status"))
    status.add_argument("submission", metavar="SUBMISSION", help=str(t("agent.arg_submission")))
    status.add_argument("--wait", type=float, default=0.0, metavar="SECONDS", help=str(t("agent.arg_wait")))
    return parser


def main(argv: list[str] | None = None, *, kept: Kept | None = None, transport: Transport = urllib_transport,
         sleep: Callable[[float], None] = time.sleep, browser: Browser | None = None) -> int:
    """`browser` opens a page in place of the person's own: a test's."""
    args = build_parser().parse_args(argv)
    run = Command(args, kept=kept or Kept(), transport=transport, sleep=sleep, browser=browser)
    try:
        return getattr(run, args.subcommand.replace("-", "_"))()
    except _Usage as error:
        print(f"verso agent: {error}", file=sys.stderr)
        return USAGE
    except AgentError as refused:
        for problem in refused.problems:
            print(f"{problem.get('code')} {problem.get('text') or ''}".rstrip(), file=sys.stderr)
        if refused.retry_after is not None:
            print(str(t("agent.retry_after", seconds=round(refused.retry_after))), file=sys.stderr)
        return REFUSED
    except OSError as error:                             # a picture or a connection that cannot be kept
        print(f"verso agent: {t('agent.no_file', file=error.filename or '', why=error.strerror or type(error).__name__)}", file=sys.stderr)
        return REFUSED


if __name__ == "__main__":
    sys.exit(main())
