"""The client of a Verso server's door for outside agents (`/api/agent/v1/*`): what `verso agent` speaks through.

An agent is a program its person runs, reading scans with a model of its own. It asks the server for the books, the leaves,
the records on them, the pictures and the task the server's own reading gives its model, and sends back a leaf it read — new
unread records —, what it reads otherwise in the records there are, the leaf numbers written on an album's frames, and whether two
people alike are one, all three for its person to decide. Where its person allowed it, it makes a book and puts its scans on their Disk
(`new_book`, `verso.core.agent.scans`). It cannot change, mark read or delete a record, mark an album, join two people, nor change or
delete a book or a scan: the door has no such path.

    client = AgentClient("https://verso.example.org", token)
    client.get("leaves", book=ref)
    client.image("crop.jpg", album=album, label="12", box="112,80,245,930")
    client.send(leaf)                                       # the same leaf sent again is the same upload
    client.propose({"proposals": [{"id": "father", "ref": ref, "why": "the ѣ is clear at five times",
                                   "set": [{"path": "father/surname.original", "was": "Примеровъ", "value": "Примѣровъ"}]}]})

**A proposal** is one question about one person of a record, or about the record's own fields: what stands there (`was`: as
`records` says it in `fields`, empty where it says none), what is read (`value`, or `clear`: true), other readings (`or`). Each is
taken or refused alone; a later one about the same field takes the earlier one's place. One about somebody at a numbered place
(`members/3`, `godparent/2`) says the `version` of the record `records` gave too: a line put in since makes the place another's.

**The numbers of the leaves**: an album whose frames nobody told the pages of yet is read frame by frame (`frames`, `frame.jpg`), and the
number written on each is sent (`mark`), sure or not. They wait on the album's page: its person takes them, and the marking is theirs.

    client.image("frame.jpg", book=ref, album=album, file="0007.jpg")
    client.mark({"book": ref, "album": album, "frames": [{"file": "0007.jpg", "number": "12", "sure": True}]})

**People alike**: the pairs the data's searches take for one person and nobody answered about (`alike`), two of them side by side (`pair`),
and what the agent says of a pair, `one` or `apart`, and why (`answer`). It stands beside the pair until the person answers.

    client.get("alike", limit=20)
    client.get("pair", a=a, b=b)
    client.answer({"pairs": [{"a": a, "b": b, "answer": "apart", "why": "the husbands are two men"}]})

**A box** is `[top, left, bottom, right]` in thousandths of the leaf as `leaf.jpg` gives it, everywhere; of `frame.jpg` — of the whole frame.

A refusal is `AgentError`: the server's problems, each a constant `code` with its `params` and a `text` in the language asked
(`Accept-Language`: the interface's), the HTTP status, and how long to wait where the server says it. A question cut on the way is
asked again, and so is an upload: its name makes the second the first. A wait the server asks for (429, 503) is waited while it is
short. The standard library alone; the key goes in the header and nowhere else, over HTTPS (plain HTTP to this machine alone), and
no redirect is followed.
"""
from __future__ import annotations

import hashlib
import json
import time
import urllib.parse
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any, Protocol, cast

from verso.core import i18n
from verso.core.i18n import Message
from verso.core.messages import t

PREFIX = "/api/agent/v1/"
#: The schema of a leaf an agent sends.
LEAF = "agent-leaf-v1"
#: The schema of what it proposes of the records there are.
PROPOSALS = "agent-proposals-v1"
#: The schemas of a new book and of a folder of scans.
BOOK, SCANS = "agent-book-v1", "agent-scans-v1"
#: The schema of the leaf numbers it read on an album's frames.
MARKS = "agent-marks-v1"
#: The schema of what it says of people alike.
ALIKE = "agent-alike-v1"
#: The longest the server holds a question of how an upload stands, in seconds.
POLL = 25
#: How often a question cut on the way is asked, and the longest `Retry-After` waited for, in seconds.
TRIES, PATIENCE = 3, 60.0
#: The hosts plain HTTP may go to.
LOCAL = ("127.0.0.1", "localhost", "::1")


class AgentError(Exception):
    """A refusal of the server, or no answer of it (`status` 0): `problems` — each `{code, params?, text}` —, the first's `code`,
    `retry_after` in seconds where the server says it."""

    def __init__(self, problems: Sequence[Mapping[str, Any]], *, status: int = 0, retry_after: float | None = None) -> None:
        super().__init__("; ".join(str(p.get("text") or p.get("code")) for p in problems))
        self.problems = [dict(p) for p in problems]
        self.status, self.retry_after = status, retry_after

    @property
    def code(self) -> str:
        return str(self.problems[0].get("code", "")) if self.problems else ""


@dataclass(frozen=True)
class Reply:
    status: int
    headers: Mapping[str, str]
    body: bytes


class Transport(Protocol):
    def __call__(self, method: str, url: str, headers: Mapping[str, str], body: bytes | None, timeout: float) -> Reply: ...


def urllib_transport(method: str, url: str, headers: Mapping[str, str], body: bytes | None, timeout: float) -> Reply:
    """The standard library's; `ConnectionError` when no answer came whole. Plain HTTP goes to this machine past any proxy: one would
    see the key."""
    import http.client               # here: the command line and its help need none of them
    import urllib.error
    import urllib.request

    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, *args: Any, **kwargs: Any) -> None:
            del args, kwargs

    request = urllib.request.Request(url, data=body, method=method, headers=dict(headers))
    lost = (urllib.error.URLError, OSError, http.client.HTTPException)
    direct = [urllib.request.ProxyHandler({})] if url.startswith("http://") else []
    try:
        try:
            with urllib.request.build_opener(NoRedirect, *direct).open(request, timeout=timeout) as answer:
                return Reply(answer.status, {k.lower(): v for k, v in answer.headers.items()}, answer.read())
        except urllib.error.HTTPError as error:
            return Reply(error.code, {k.lower(): v for k, v in error.headers.items()}, error.read())
    except ValueError as error:                          # a header that is none: its text would say the key
        raise ConnectionError(type(error).__name__) from None
    except lost as error:
        raise ConnectionError(str(getattr(error, "reason", "") or type(error).__name__)) from None


def server_of(url: str) -> str:
    """The server's address as it is kept: its scheme and host alone. HTTPS, but to this machine."""
    parts = urllib.parse.urlsplit(url.strip() if "://" in url else f"https://{url.strip()}")
    if parts.scheme not in ("https", "http") or not parts.hostname or parts.username is not None:
        raise AgentError([_said(t("agent.bad_server", server=url))])
    if parts.scheme == "http" and parts.hostname not in LOCAL:
        raise AgentError([_said(t("agent.https_only", server=url))])
    return f"{parts.scheme}://{parts.netloc}"


def _said(message: Message) -> dict[str, object]:
    return {"code": f"{message.package}:{message.key}", "params": dict(message.params), "text": str(message)}


def submission_of(upload: Mapping[str, Any]) -> str:
    """The name of an upload nobody named — a leaf, proposals, marks, answers about people alike, a book, scans —, made of what is in it: the same sent again is the same upload."""
    kept = {k: v for k, v in upload.items() if k not in ("schema", "submission", "dry_run")}
    if isinstance(kept.get("book"), Mapping):
        sort = "book-"
    elif "frames" in kept:
        sort = "scans-" if any(isinstance(f, Mapping) and "size" in f for f in kept["frames"]) else "marks-"
    else:
        sort = "proposals-" if "proposals" in kept else "alike-" if "pairs" in kept else "leaf-"
    return sort + hashlib.sha256(json.dumps(kept, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()[:32]


@dataclass
class AgentClient:
    """A client of the server at `server`, by the key `token` (none — to begin a connection)."""
    server: str
    token: str | None = field(default=None, repr=False)
    transport: Transport = field(default=urllib_transport, repr=False)
    sleep: Callable[[float], None] = field(default=time.sleep, repr=False)

    def __post_init__(self) -> None:
        self.server = server_of(self.server)

    # ------------------------------------------------------------------ the questions

    def get(self, path: str, /, **asked: str | float | None) -> dict[str, Any]:
        """The answer of `GET path`, the parameters that are None left out."""
        return _json(self._ask("GET", path, asked, None, 60.0))

    def image(self, path: str, /, **asked: object) -> bytes:
        """The picture of `GET path`."""
        reply = self._ask("GET", path, asked, None, 180.0)
        if not reply.headers.get("content-type", "").startswith("image/"):
            raise AgentError([_said(t("agent.not_verso", server=self.server))], status=reply.status)
        return reply.body

    def post(self, path: str, body: Mapping[str, object], *, again: bool = False, timeout: float = 120.0) -> dict[str, Any]:
        """The answer of `POST path`, waited for up to `timeout` seconds; `again` — cut on the way, it may be sent once more."""
        return _json(self._ask("POST", path, {}, json.dumps(body, ensure_ascii=False).encode("utf-8"), timeout, again=again))

    # ------------------------------------------------------------------ an upload

    def send(self, leaf: Mapping[str, Any], *, dry_run: bool = False) -> dict[str, Any]:
        """A leaf read, uploaded: how the upload stands. Its schema and its name are given where it has none; `dry_run` — checked by the
        server, nothing kept."""
        return self._upload("leaves", LEAF, leaf, dry_run)

    def propose(self, proposals: Mapping[str, Any], *, dry_run: bool = False) -> dict[str, Any]:
        """Proposals (`{"proposals": […]}`), uploaded: what became of each. As `send` else."""
        return self._upload("proposals", PROPOSALS, proposals, dry_run)

    def mark(self, marks: Mapping[str, Any], *, dry_run: bool = False) -> dict[str, Any]:
        """The leaf numbers read on an album's frames (`{"book", "album", "frames": [{file, number, sure, …}]}`), uploaded: they wait for
        the album's person. As `send` else."""
        return self._upload("marks", MARKS, marks, dry_run)

    def answer(self, pairs: Mapping[str, Any], *, dry_run: bool = False) -> dict[str, Any]:
        """What is said of people alike (`{"pairs": [{"a", "b", "answer": "one" | "apart", "why"}]}`), uploaded: what became of each. As
        `send` else."""
        return self._upload("alike", ALIKE, pairs, dry_run)

    def new_book(self, book: Mapping[str, Any], *, dry_run: bool = False) -> dict[str, Any]:
        """A book made (`{"kind", "year", "archive", "fund", "inventory", "case", "parish", …}`): its `book`, the ref the others are asked with.
        As `send` else."""
        return self._upload("books", BOOK, {"book": dict(book)}, dry_run)

    def scans(self, book: str, frames: Sequence[tuple[str, int]], *, dry_run: bool = False) -> dict[str, Any]:
        """The frames of a book, by name and size: the `album` they go to, and how each stands there. Asked again, it is the same upload as it
        stands by now. The frames themselves go one by one (`put_frame`)."""
        return self._upload("scans", SCANS, {"book": book, "frames": [{"name": name, "size": size} for name, size in frames]}, dry_run)

    def put_frame(self, submission: str, name: str, data: bytes) -> bool:
        """One frame of the upload `submission` put on the person's Disk, by the address the server is given for it alone: no key goes there.
        Whether it is there; `AgentError` where the server refuses or the Disk is full, `ConnectionError` where the Disk did not take it."""
        said = self.post("scans/frame", {"submission": submission, "name": name}, again=True)
        if "href" not in said:
            return bool(said.get("there"))
        href = str(said["href"])
        parts = urllib.parse.urlsplit(href)
        if parts.scheme != "https" and parts.hostname not in LOCAL:
            raise AgentError([_said(t("agent.not_verso", server=self.server))])
        try:
            reply = self.transport("PUT", href, {"Content-Type": "application/octet-stream", "User-Agent": "verso-agent"}, data, 600.0)
        except ConnectionError as error:                 # by its host: a program may be let to the server and not to the Disk
            raise ConnectionError(f"{parts.hostname}: {error}") from None
        if reply.status in (413, 507):
            raise AgentError([_said(t("agent.disk_full"))], status=reply.status)
        if reply.status >= 300:
            raise ConnectionError(f"{parts.hostname}: HTTP {reply.status}")
        return True

    def _upload(self, path: str, schema: str, upload: Mapping[str, Any], dry_run: bool) -> dict[str, Any]:
        body = {"schema": schema, "submission": submission_of(upload), **upload}
        body.pop("dry_run", None)
        return self.post(path, {**body, "dry_run": True} if dry_run else body, again=True)

    def withdraw(self, submission: str) -> dict[str, Any]:
        """The proposals of the upload `submission` nobody decided yet, its leaf numbers nobody took, or its answers about
        people alike nobody answered about, taken back: how many (`withdrawn`), and how it stands then."""
        return self.post(f"submissions/{urllib.parse.quote(submission, safe='')}/withdraw", {}, again=True)

    def status(self, submission: str, *, wait: float = 0) -> dict[str, Any]:
        """How the upload `submission` stands, asked for up to `wait` seconds while it is being written."""
        until = time.monotonic() + wait
        path = f"submissions/{urllib.parse.quote(submission, safe='')}"
        while True:
            hold = min(max(until - time.monotonic(), 0.0), POLL)
            said = _json(self._ask("GET", path, {"wait": round(hold, 1)}, None, hold + 60.0))
            if said.get("state") != "running" or time.monotonic() >= until:
                return said
            self.sleep(1.0)

    # ------------------------------------------------------------------ the way

    def _ask(self, method: str, path: str, asked: Mapping[str, object], body: bytes | None, timeout: float, *, again: bool = True) -> Reply:
        query = urllib.parse.urlencode({k: v for k, v in asked.items() if v is not None})
        url = f"{self.server}{PREFIX}{path}{'?' + query if query else ''}"
        headers = {"Accept": "application/json, image/*", "Accept-Language": i18n.language(), "User-Agent": "verso-agent"}
        if self.token is not None:
            headers["Authorization"] = f"Bearer {self.token}"
        if body is not None:
            headers["Content-Type"] = "application/json"
        cut = waited = 0
        while True:
            try:
                reply = self.transport(method, url, headers, body, timeout)
            except ConnectionError as error:
                cut += 1
                if not again or cut >= TRIES:
                    raise AgentError([_said(t("agent.unreachable", server=self.server, why=str(error)))]) from None
                self.sleep(2.0 * cut)
                continue
            if reply.status < 300:
                return reply
            refused = _refused(reply, self.server)
            if reply.status not in (429, 503) or waited >= TRIES or refused.retry_after is None or refused.retry_after > PATIENCE:
                raise refused
            waited += 1
            self.sleep(refused.retry_after)


def _parsed(body: bytes) -> dict[str, Any] | None:
    try:
        said = json.loads(body)
    except ValueError:                                   # UnicodeDecodeError with it
        return None
    return cast(dict[str, Any], said) if isinstance(said, dict) else None


def _json(reply: Reply) -> dict[str, Any]:
    said = _parsed(reply.body)
    if said is None:
        raise AgentError([_said(t("agent.no_answer", status=reply.status))], status=reply.status)
    said.pop("ok", None)
    return said


def _refused(reply: Reply, server: str) -> AgentError:
    said = _parsed(reply.body) or {}
    given = said.get("problems")
    problems = [cast(Mapping[str, Any], p) for p in cast(list[Any], given) if isinstance(p, Mapping)] if isinstance(given, list) else []
    if not problems:                                     # a proxy's own answer, or no server of Verso
        problems = [_said(t("agent.not_verso", server=server)) if reply.status in (301, 302, 303, 307, 308, 404)
                    else _said(t("agent.no_answer", status=reply.status))]
    after = reply.headers.get("retry-after", "")
    return AgentError(problems, status=reply.status, retry_after=float(after) if after.isdigit() else None)


__all__ = ["ALIKE", "BOOK", "LEAF", "MARKS", "PROPOSALS", "SCANS", "AgentClient", "AgentError", "Reply", "Transport", "server_of", "submission_of", "urllib_transport"]
