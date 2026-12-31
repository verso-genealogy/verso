"""`verso agent` (verso.core.agent): what it asks a server and what it makes of the answers — over the protocol by example
(`contract.json`: the answers of the App's server, which its tests hold to the same shapes) —, where the key is kept, what goes on
the wire. The server, the people and the books are invented."""
from __future__ import annotations

import http.server
import json
import subprocess
import threading
from collections.abc import Callable, Generator, Mapping
from contextlib import contextmanager
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, unquote, urlsplit

import pytest

from verso.core.agent import AgentClient, AgentError, Reply, server_of, submission_of, urllib_transport
from verso.core.agent.cli import main
from verso.core.agent.keys import ENV_SERVER, ENV_TOKEN, SERVICE, Kept

SERVER = "https://verso.example.org"
CONTRACT: list[dict[str, Any]] = json.loads(Path(__file__).with_name("contract.json").read_text(encoding="utf-8"))["asked"]
TOKEN = "verso_agent_0000000000000000_invented"
OFFERS = next(s["body"] for s in CONTRACT if s["path"].endswith("/proposals") and "dry_run" not in s["body"])
NUMBERS = next(s["body"] for s in CONTRACT if s["path"].endswith("/marks") and "dry_run" not in s["body"])
ANSWERS = next(s["body"] for s in CONTRACT if s["path"].endswith("/alike") and s["method"] == "POST" and "dry_run" not in s["body"])
LEAF = next(s["body"] for s in CONTRACT if s["path"].endswith("/leaves") and s["status"] == 202)


@pytest.fixture(autouse=True)
def _no_environment(monkeypatch: pytest.MonkeyPatch):
    for name in (ENV_TOKEN, ENV_SERVER):
        monkeypatch.delenv(name, raising=False)


def _json(status: int, said: object, **headers: str) -> Reply:
    return Reply(status, {"content-type": "application/json", **headers}, json.dumps(said, ensure_ascii=False).encode())


class Server:
    """A server that answers what the contract says to the same question; `replies` are answered before it, in turn."""

    def __init__(self) -> None:
        self.asked: list[tuple[str, str, Mapping[str, str], Any]] = []
        self.replies: list[Reply | Exception] = []

    def __call__(self, method: str, url: str, headers: Mapping[str, str], body: bytes | None, timeout: float) -> Reply:
        del timeout
        said = json.loads(body) if body is not None else None
        self.asked.append((method, url.removeprefix(SERVER), headers, said))
        if self.replies:
            reply = self.replies.pop(0)
            if isinstance(reply, Exception):
                raise reply
            return reply
        want = urlsplit(url)
        for step in CONTRACT:
            have = urlsplit(step["path"])
            ours, theirs = parse_qs(want.query), parse_qs(have.query)
            ours.pop("wait", None)
            theirs.pop("wait", None)
            if (step["method"], have.path, theirs, step.get("body")) == (method, want.path, ours, said):
                if "answer" not in step:
                    return Reply(step["status"], {"content-type": step["type"]}, b"\xff\xd8 a picture")
                return _json(step["status"], step["answer"])
        raise AssertionError(f"the contract holds no {method} {unquote(url)} {said}")


@pytest.fixture
def server() -> Server:
    return Server()


@pytest.fixture
def kept(tmp_path: Path) -> Kept:
    return Kept(tmp_path / "verso" / "agent.json", keychain=False)


Ran = Callable[..., tuple[int, Any, str]]


@pytest.fixture
def run(server: Server, kept: Kept, capsys: pytest.CaptureFixture[str]) -> Ran:
    """One `verso agent …`: its exit code, its answer, what it said on stderr."""
    def ran(*argv: str) -> tuple[int, Any, str]:
        code = main(list(argv), kept=kept, transport=server, sleep=lambda _: None)
        out, err = capsys.readouterr()
        return code, json.loads(out) if out else None, err
    return ran


@pytest.fixture
def connected(kept: Kept) -> None:
    kept.connected("Проба", SERVER, {"token": TOKEN, "project": "manilovka", "scopes": ["read"], "expires_at": "2026-12-27T20:00:00+00:00"})


# ---------------------------------------------------------------- the connection

def test_a_login_in_two_runs(server: Server, kept: Kept, run: Ran):
    """The first shows the code and ends — an agent's shell shows nothing of a command still running —, the second asks for the key."""
    code, said, _ = run("login", "--server", "verso.example.org", "--name", "Проба")
    assert (code, said["waiting"], said["code"], said["page"]) == (3, True, "ABC-234", "https://verso.test/agents")
    code, said, _ = run("login", "--wait", "0")
    assert (code, said["code"]) == (3, "ABC-234")                                   # not allowed yet: the same code
    server.replies = [_json(202, {"ok": True, "waiting": True, "interval": 5}), _json(200, CONTRACT[2]["answer"])]
    code, said, err = run("login")
    assert (code, said["project"], said["key"], said["server"]) == (0, "manilovka", "file", SERVER)
    assert TOKEN not in json.dumps(said) + err
    assert [path for _, path, _, _ in server.asked] == ["/api/agent/v1/device", *["/api/agent/v1/token"] * 3]
    assert all("Authorization" not in headers for _, _, headers, _ in server.asked)
    assert kept.token("Проба") == TOKEN and kept.path.stat().st_mode & 0o777 == 0o600


def test_a_login_that_waits_shows_the_code_first(server: Server, run: Ran):
    server.replies = [_json(201, CONTRACT[0]["answer"]), _json(200, CONTRACT[2]["answer"])]
    code, said, err = run("login", "--server", SERVER, "--name", "Проба", "--wait", "30")
    assert (code, said["project"]) == (0, "manilovka") and "ABC-234" in err


@pytest.mark.parametrize("status", [400, 503])
def test_a_refused_connection_is_begun_anew(server: Server, kept: Kept, run: Ran, status: int):
    run("login", "--server", SERVER, "--name", "Проба")
    server.replies = [_json(status, {"ok": False, "problems": [{"code": "verso.app_server:agent.denied", "text": "refused on the page"}]})]
    code, said, err = run("login")
    assert (code, said, err) == (1, None, "verso.app_server:agent.denied refused on the page\n")
    assert ("Проба" in kept.all()) is (status == 503)                                # the server away: the code still waits


@pytest.mark.usefixtures("connected")
def test_logout_forgets_a_key_that_is_over_too(server: Server, kept: Kept, run: Ran):
    server.replies = [_json(401, {"ok": False, "problems": [{"code": "verso.app_server:agent.key_refused", "text": "over"}]})]
    assert run("logout")[0] == 0 and kept.all() == {}
    code, _, err = run("hello")
    assert code == 2 and "verso agent login" in err


@pytest.mark.usefixtures("connected")
def test_two_agents_of_one_machine_are_told_apart(server: Server, kept: Kept, run: Ran):
    kept.connected("Другой", SERVER, {"token": "verso_agent_1_other"})
    assert run("hello")[0] == 2
    assert run("hello", "--name", "Другой")[0] == 0
    assert server.asked[-1][2]["Authorization"] == "Bearer verso_agent_1_other"


@pytest.mark.usefixtures("connected")
def test_a_key_of_the_environment_stands_before_the_kept(server: Server, kept: Kept, run: Ran, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv(ENV_TOKEN, "verso_agent_2_cloud")
    assert run("hello")[0] == 2                                                        # a key alone says no server
    monkeypatch.setenv(ENV_SERVER, SERVER)
    assert run("hello")[0] == 0 and server.asked[-1][2]["Authorization"] == "Bearer verso_agent_2_cloud"
    assert run("logout")[0] == 0 and "Проба" in kept.all()


# ---------------------------------------------------------------- where the key is kept

class Keychain:
    """`security` of a Mac, as far as it is asked."""

    def __init__(self, *, locked: bool = False) -> None:
        self.items: dict[str, str] = {}
        self.argvs: list[list[str]] = []
        self.locked = locked

    def __call__(self, argv: list[str], *, input: bytes | None = None, **_: object) -> subprocess.CompletedProcess[bytes]:
        self.argvs.append(argv)
        if argv[1] == "-i":
            assert input is not None
            words = input.decode().split('"')
            if not self.locked:
                assert words[1] == SERVICE
                self.items[words[3]] = words[5]
            return subprocess.CompletedProcess(argv, 0, b"", b"")
        account = argv[argv.index("-a") + 1]
        found = self.items.pop(account, None) if argv[1].startswith("delete") else self.items.get(account)
        return subprocess.CompletedProcess(argv, 0 if found is not None else 44, f"{found or ''}\n".encode(), b"")


def test_a_key_of_the_environment_with_a_line_break_is_the_key(server: Server, run: Ran, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv(ENV_TOKEN, TOKEN + "\n")
    monkeypatch.setenv(ENV_SERVER, SERVER)
    assert run("books")[0] == 0
    assert server.asked[-1][2]["Authorization"] == f"Bearer {TOKEN}"


def test_what_is_no_key_goes_nowhere_and_is_not_said(server: Server, run: Ran, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv(ENV_TOKEN, f"{TOKEN}\nCookie: s")
    monkeypatch.setenv(ENV_SERVER, SERVER)
    code, out, err = run("books")
    assert (code, server.asked) == (2, []) and out is None and ENV_TOKEN in err and TOKEN not in err


def test_on_a_mac_the_key_is_in_the_keychain_alone(tmp_path: Path):
    chain = Keychain()
    kept = Kept(tmp_path / "agent.json", run=chain, keychain=True)
    assert kept.connected('Имя "в кавычках"', SERVER, {"token": TOKEN, "project": "manilovka"}) == "keychain"
    assert TOKEN not in kept.path.read_text(encoding="utf-8") and TOKEN not in str(chain.argvs)
    assert kept.token('Имя "в кавычках"') == TOKEN
    kept.forget('Имя "в кавычках"')
    assert chain.items == {} and kept.all() == {}


def test_a_keychain_that_does_not_open_leaves_the_key_in_the_file(tmp_path: Path):
    kept = Kept(tmp_path / "agent.json", run=Keychain(locked=True), keychain=True)
    assert kept.connected("Проба", SERVER, {"token": TOKEN}) == "file"
    assert kept.token("Проба") == TOKEN and kept.path.stat().st_mode & 0o777 == 0o600


# ---------------------------------------------------------------- what it reads and sends

def _of(path: str, nth: int = 0) -> dict[str, Any]:
    return [s for s in CONTRACT if urlsplit(s["path"]).path == f"/api/agent/v1/{path}" and s["status"] == 200][nth]


@pytest.mark.usefixtures("connected")
def test_what_it_reads(server: Server, run: Ran, tmp_path: Path):
    book, album, label = LEAF["book"], LEAF["album"], LEAF["label"]
    for argv, step in ((("hello",), _of("hello")), (("books",), _of("books")), (("leaves", "--book", book), _of("leaves")),
                       (("records", "--book", book, "--label", label), _of("records")),
                       (("records", "--book", book, "--label", label, "--blind"), _of("records", 1)),
                       (("task", "--book", book, "--label", label), _of("task")), (("task", "--kind", "marking"), _of("task", 1)),
                       (("task", "--kind", "numbers"), _of("task", 2)), (("frames", "--book", book), _of("frames")),
                       (("people", "--book", book), _of("people")), (("history", "--ref", OFFERS["proposals"][0]["ref"]), _of("history")), (("records", "--ref", OFFERS["proposals"][0]["ref"]), _of("records", 2))):
        code, said, err = run(*argv)
        assert (code, err) == (0, "") and said == {k: v for k, v in step["answer"].items() if k != "ok"}, argv
    out = tmp_path / "leaf.jpg"
    code, said, _ = run("leaf", "--album", album, "--label", label, "-o", str(out))
    assert (code, said) == (0, {"file": str(out), "bytes": out.stat().st_size}) and out.read_bytes()[:2] == b"\xff\xd8"
    assert run("crop", "--album", album, "--label", label, "--box", "100,50,300,900", "--angle", "-1.5", "-o", str(out))[0] == 0
    frame = NUMBERS["frames"][1]["file"]
    assert run("frame", "--book", book, "--file", frame, "-o", str(out))[0] == 0
    assert run("frame", "--book", book, "--file", frame, "--box", "0,700,200,1000", "-o", str(out))[0] == 0
    assert all(headers["Authorization"] == f"Bearer {TOKEN}" and TOKEN not in path for _, path, headers, _ in server.asked)
    assert run("records", "--book", book)[0] == 2 and run("task")[0] == 2
    with pytest.raises(SystemExit):
        run("history")                                       # of a record named, always


@pytest.mark.usefixtures("connected")
def test_a_member_is_named_by_their_line(run: Ran, tmp_path: Path):
    """Of a household that skips a number: what is proposed at `members/2` is of whom `records` says there, not of the member numbered 2."""
    asked = next(s["body"] for s in CONTRACT if s["path"].endswith("/proposals") and "members/" in json.dumps(s["body"]))
    (offer,) = asked["proposals"]
    code, said, _ = run("records", "--ref", offer["ref"])
    (record,) = said["records"]
    fields = record["fields"]
    assert code == 0 and [fields[f"members/{n}/number"] for n in (1, 2, 3)] == [1, 3, 4] and not any(p.startswith("members/4/") for p in fields)
    assert offer["version"] == record["version"]              # a numbered place is whoever stands there at that version
    (change,) = offer["set"]
    assert change["path"] == "members/2/age" and str(fields[change["path"]]) == change["was"]
    file = tmp_path / "offers.json"
    file.write_text(json.dumps({"proposals": [offer]}, ensure_ascii=False), encoding="utf-8")
    code, said, _ = run("propose", str(file), "--dry-run")
    assert (code, said["counts"]) == (0, {"would_offer": 1})


@pytest.mark.usefixtures("connected")
def test_a_leaf_is_sent_and_waited_for(server: Server, run: Ran, tmp_path: Path):
    """The schema and the name are given it: the same leaf sent again is the same upload."""
    file = tmp_path / "leaf.json"
    file.write_text(json.dumps({k: v for k, v in LEAF.items() if k not in ("schema", "submission")}, ensure_ascii=False), encoding="utf-8")
    code, said, _ = run("send", str(file), "--dry-run")
    assert (code, said["state"]) == (0, "trial")
    code, said, _ = run("send", str(file))
    assert (code, said["state"], said["submission"]) == (0, "done", LEAF["submission"])
    assert server.asked[-2][3] == LEAF and "submissions/" in server.asked[-1][1]
    assert submission_of({**LEAF, "submission": "another", "dry_run": True}) == LEAF["submission"]
    assert run("status", LEAF["submission"])[0] == 0


@pytest.mark.usefixtures("connected")
def test_proposals_are_sent_asked_after_and_taken_back(server: Server, run: Ran, tmp_path: Path):
    """The schema and the name are given them; one of them refused makes the exit code 1, whatever became of the others."""
    file = tmp_path / "offers.json"
    file.write_text(json.dumps({"proposals": OFFERS["proposals"]}, ensure_ascii=False), encoding="utf-8")
    code, said, _ = run("propose", str(file), "--dry-run")
    assert (code, said["state"], said["counts"]) == (1, "trial", {"would_offer": 1, "refused": 1})
    code, said, _ = run("propose", str(file))
    assert (code, [p["state"] for p in said["proposals"]]) == (1, ["waiting", "refused"]) and server.asked[-1][3] == OFFERS
    assert submission_of(OFFERS) == OFFERS["submission"] == said["submission"]
    assert run("status", OFFERS["submission"])[0] == 1
    code, said, _ = run("withdraw", OFFERS["submission"])
    assert (code, said["withdrawn"], said["counts"]) == (0, 1, {"withdrawn": 1, "refused": 1})
    server.replies = [ConnectionError("reset")]                                       # sent again, it is the same upload
    assert _client(server, []).propose(OFFERS)["submission"] == OFFERS["submission"]


@pytest.mark.usefixtures("connected")
def test_leaf_numbers_are_sent_asked_after_and_taken_back(server: Server, run: Ran, tmp_path: Path):
    """The schema and the name are given them: the same numbers sent again are the same upload."""
    file = tmp_path / "numbers.json"
    file.write_text(json.dumps({"book": NUMBERS["book"], "frames": NUMBERS["frames"]}, ensure_ascii=False), encoding="utf-8")
    code, said, _ = run("mark", str(file), "--dry-run")
    assert (code, said["state"], said["counts"]) == (0, "trial", {"would_wait": 3})
    code, said, _ = run("mark", str(file))
    assert (code, said["counts"], server.asked[-1][3]) == (0, {"waiting": 3}, NUMBERS)
    assert submission_of({**NUMBERS, "dry_run": True}) == NUMBERS["submission"] == said["submission"]
    assert run("status", NUMBERS["submission"])[0] == 0
    code, said, _ = run("withdraw", NUMBERS["submission"])
    assert (code, said["withdrawn"], said["counts"]) == (0, 3, {"withdrawn": 3})
    server.replies = [ConnectionError("reset")]
    assert _client(server, []).mark(NUMBERS)["submission"] == NUMBERS["submission"]


@pytest.mark.usefixtures("connected")
def test_people_alike_are_listed_and_compared(server: Server, run: Ran):
    """The ids go in the address whole, whatever stands in them; a filter that is not asked for is not sent."""
    code, said, _ = run("alike")
    [found] = said["pairs"]
    assert (code, said["total"], server.asked[-1][1]) == (0, 1, "/api/agent/v1/alike")
    code, said, _ = run("pair", found["a"]["id"], found["b"]["id"])
    assert (code, said["a"]["id"], said["b"]["id"]) == (0, found["a"]["id"], found["b"]["id"])
    server.replies = [_json(200, {"ok": True, "pairs": []})]
    run("alike", "--differ", "--words", "Анна Петрова", "--place", "Маниловка", "--offset", "20", "--limit", "5")
    assert parse_qs(urlsplit(server.asked[-1][1]).query) == {"differ": ["yes"], "q": ["Анна Петрова"], "place": ["Маниловка"], "offset": ["20"], "limit": ["5"]}


@pytest.mark.usefixtures("connected")
def test_answers_about_people_alike_are_sent_asked_after_and_taken_back(server: Server, run: Ran, tmp_path: Path):
    """`propose` tells them from proposals by what the file holds; the same answers sent again are the same upload."""
    file = tmp_path / "answers.json"
    file.write_text(json.dumps({"pairs": ANSWERS["pairs"]}, ensure_ascii=False), encoding="utf-8")
    code, said, _ = run("propose", str(file), "--dry-run")
    assert (code, said["state"], said["counts"]) == (0, "trial", {"would_offer": 1})
    code, said, _ = run("propose", str(file))
    assert (code, said["counts"], server.asked[-1][3]) == (0, {"waiting": 1}, ANSWERS)
    assert submission_of({**ANSWERS, "dry_run": True}) == ANSWERS["submission"] == said["submission"]
    assert run("status", ANSWERS["submission"])[0] == 0
    code, said, _ = run("withdraw", ANSWERS["submission"])
    assert (code, said["withdrawn"], said["counts"]) == (0, 1, {"withdrawn": 1})
    server.replies = [ConnectionError("reset")]
    assert _client(server, []).answer(ANSWERS)["submission"] == ANSWERS["submission"]


@pytest.mark.usefixtures("connected")
def test_a_pair_refused_is_exit_code_1(server: Server, run: Ran):
    server.replies = [_json(200, {"ok": True, "submission": "alike-0001", "state": "done", "pairs": [{"n": 0, "state": "waiting"}, {"n": 1, "state": "refused"}]})]
    assert run("status", "alike-0001")[0] == 1


@pytest.mark.usefixtures("connected")
def test_offered_whole_is_exit_code_0(server: Server, run: Ran):
    server.replies = [_json(200, {"ok": True, "submission": "offers-0001", "state": "done", "proposals": [{"n": 0, "state": "waiting"}, {"n": 1, "state": "replaced"}]})]
    assert run("status", "offers-0001")[0] == 0


@pytest.mark.usefixtures("connected")
@pytest.mark.parametrize(("state", "record", "code"), [("running", "waiting", 3), ("done", "skipped", 0), ("done", "failed", 1)])
def test_how_an_upload_stands_is_the_exit_code(server: Server, run: Ran, state: str, record: str, code: int):
    server.replies = [_json(200, {"ok": True, "submission": "leaf-0001", "state": state, "records": [{"n": 0, "state": record}]})]
    assert run("status", "leaf-0001")[0] == code


@pytest.mark.usefixtures("connected")
@pytest.mark.parametrize("told", [None, [None], [{"id": "p1"}]])
def test_an_answer_of_another_shape_is_shown_as_it_came(server: Server, run: Ran, told: object):
    server.replies = [_json(200, {"ok": True, "submission": "offers-0001", "state": "done", "proposals": told})]
    assert run("status", "offers-0001")[0] == 0


@pytest.mark.usefixtures("connected")
@pytest.mark.parametrize("said", ["{", "[]", '{"proposals": "\\ud800"}', '{"proposals": ' + "[" * 200_000 + "]" * 200_000 + "}"], ids=["cut", "list", "half", "deep"])
def test_a_file_that_is_no_leaf_goes_nowhere(server: Server, run: Ran, tmp_path: Path, said: str):
    file = tmp_path / "leaf.json"
    file.write_text(said, encoding="utf-8")
    for what in ("send", "propose", "mark"):
        assert run(what, str(file))[0] == 2 and run(what, str(tmp_path / "none.json"))[0] == 2 and server.asked == []


@pytest.mark.usefixtures("connected")
def test_every_problem_of_a_refusal_is_said(server: Server, run: Ran, tmp_path: Path):
    file = tmp_path / "leaf.json"
    file.write_text(json.dumps(LEAF), encoding="utf-8")
    server.replies = [_json(400, {"ok": False, "problems": [{"code": "verso.app_server:agent.bad_leaf", "text": f"records/{n}: bad"} for n in (0, 1)]})]
    code, said, err = run("send", str(file))
    assert (code, said) == (1, None)
    assert err.splitlines() == [f"verso.app_server:agent.bad_leaf records/{n}: bad" for n in (0, 1)]


# ---------------------------------------------------------------- the way there

def _client(server: Server, slept: list[float]) -> AgentClient:
    return AgentClient(SERVER, TOKEN, transport=server, sleep=slept.append)


def test_a_cut_question_is_asked_again_and_an_upload_too(server: Server):
    slept: list[float] = []
    server.replies = [ConnectionError("reset"), ConnectionError("reset")]
    assert _client(server, slept).get("hello")["project"] == "manilovka" and slept == [2.0, 4.0]
    server.replies = [ConnectionError("reset")]
    assert _client(server, slept).send(LEAF)["submission"] == LEAF["submission"]
    server.replies = [ConnectionError("reset")] * 3
    with pytest.raises(AgentError) as caught:
        _client(server, slept).get("hello")
    assert (caught.value.code, caught.value.status) == ("verso.core:agent.unreachable", 0)


def test_a_connection_begun_is_not_begun_twice(server: Server):
    server.replies = [ConnectionError("reset")]
    with pytest.raises(AgentError):
        _client(server, []).post("device", {"agent": "Проба"})
    assert len(server.asked) == 1


@pytest.mark.parametrize("status", [429, 503])
def test_a_short_wait_is_waited_and_a_long_one_is_said(server: Server, status: int):
    slept: list[float] = []
    busy = {"ok": False, "problems": [{"code": "verso.app_server:agent.images", "text": "later"}]}
    server.replies = [_json(status, busy, **{"retry-after": "7"})]
    assert _client(server, slept).get("hello")["project"] == "manilovka" and slept == [7.0]
    server.replies = [_json(status, busy, **{"retry-after": "3000"})]
    with pytest.raises(AgentError) as caught:
        _client(server, slept).get("hello")
    assert caught.value.retry_after == 3000.0 and slept == [7.0]


@pytest.mark.parametrize(("reply", "code"), [
    (Reply(404, {}, b"<html>"), "agent.not_verso"), (Reply(302, {"location": "https://elsewhere.example"}, b""), "agent.not_verso"),
    (Reply(502, {}, b"<html>"), "agent.no_answer"), (Reply(200, {}, b"<html>"), "agent.no_answer")])
def test_an_answer_of_no_verso_is_told_as_one(server: Server, reply: Reply, code: str):
    server.replies = [reply]
    with pytest.raises(AgentError) as caught:
        _client(server, []).get("hello")
    assert caught.value.code == f"verso.core:{code}"


@pytest.mark.parametrize(("said", "kept"), [("verso.example.org", SERVER), (f"{SERVER}/agents?x=1", SERVER), ("http://localhost:8080", "http://localhost:8080")])
def test_a_servers_address(said: str, kept: str):
    assert server_of(said) == kept


@pytest.mark.parametrize("said", ["http://verso.example.org", "ftp://verso.example.org", "https://", "https://a:b@verso.example.org"])
def test_an_address_the_key_does_not_go_to(said: str):
    with pytest.raises(AgentError):
        server_of(said)


@contextmanager
def _serving(answer: Callable[[http.server.BaseHTTPRequestHandler], None]) -> Generator[str]:
    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            answer(self)

        def log_message(self, format: str, *args: object) -> None:
            del format, args

    with http.server.HTTPServer(("127.0.0.1", 0), Handler) as running:
        threading.Thread(target=running.serve_forever, daemon=True).start()
        try:
            yield f"http://127.0.0.1:{running.server_address[1]}"
        finally:
            running.shutdown()


def test_the_wire_follows_no_redirect_with_the_key():
    asked: list[str] = []

    def answer(to: http.server.BaseHTTPRequestHandler) -> None:
        asked.append(to.path)
        to.send_response(302)
        to.send_header("Location", "/elsewhere")
        to.send_header("Content-Length", "0")
        to.end_headers()
    with _serving(answer) as url:
        assert urllib_transport("GET", f"{url}/hello", {}, None, 5.0).status == 302
    assert asked == ["/hello"]


def test_an_answer_cut_in_the_middle_is_no_answer():
    def answer(to: http.server.BaseHTTPRequestHandler) -> None:
        to.send_response(200)
        to.send_header("Content-Length", "100")
        to.end_headers()
        to.wfile.write(b"{")
    with _serving(answer) as url, pytest.raises(ConnectionError):
        urllib_transport("GET", url, {}, None, 5.0)


def test_the_key_goes_to_this_machine_past_a_proxy(monkeypatch: pytest.MonkeyPatch):
    for name in ("no_proxy", "NO_PROXY"):
        monkeypatch.delenv(name, raising=False)
    for name in ("http_proxy", "HTTP_PROXY"):
        monkeypatch.setenv(name, "http://127.0.0.1:9")       # nobody answers there

    def answer(to: http.server.BaseHTTPRequestHandler) -> None:
        to.send_response(200)
        to.send_header("Content-Length", "2")
        to.end_headers()
        to.wfile.write(b"{}")
    with _serving(answer) as url:
        assert urllib_transport("GET", f"{url}/hello", {"Authorization": f"Bearer {TOKEN}"}, None, 5.0).status == 200


def test_a_header_that_is_none_is_told_without_its_text():
    with pytest.raises(ConnectionError) as told:
        urllib_transport("GET", "http://127.0.0.1:9/", {"Authorization": f"Bearer {TOKEN}\n"}, None, 5)
    assert TOKEN not in str(told.value)


def test_a_picture_that_cannot_be_kept_is_told(server: Server, run: Ran, tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv(ENV_TOKEN, TOKEN)
    monkeypatch.setenv(ENV_SERVER, SERVER)
    server.replies.append(Reply(200, {"content-type": "image/jpeg"}, b"\xff\xd8"))
    code, _, err = run("leaf", "--album", "A", "--label", "1", "-o", str(tmp_path / "none" / "leaf.jpg"))
    assert code == 1 and "leaf.jpg" in err
