"""`verso agent new-book` and `verso agent upload` (`verso.core.agent.scans`): a book made and a folder of scans put on the person's Disk, over a
server and a Disk that answer as the contract says (`contract.json`). The books and the frames are invented."""
from __future__ import annotations

import json
import re
from collections.abc import Callable, Mapping
from pathlib import Path

import pytest

from tests.core.agent.test_agent import (  # noqa: F401  # pyright: ignore[reportUnusedImport]
    CONTRACT,
    SERVER,
    TOKEN,
    Ran,
    Server,
    _json,  # pyright: ignore[reportPrivateUsage]
    _no_environment,  # pyright: ignore[reportPrivateUsage]
    connected,
    kept,
    run,
)
from verso.core.agent import AgentError, Reply, scans, submission_of
from verso.core.agent import cli as agent_cli

BOOK = next(s["body"] for s in CONTRACT if s["path"].endswith("/books") and "dry_run" not in (s.get("body") or {"dry_run": True}))
SCANS = next(s["body"] for s in CONTRACT if s["path"].endswith("/scans") and "dry_run" not in s["body"])
REF = SCANS["book"]


class Disk(Server):
    """The server with a Disk behind it: `there` — what the album holds; `lost` — how many more PUTs the way to the Disk cuts."""

    def __init__(self) -> None:
        super().__init__()
        self.there: dict[str, bytes] = {}
        self.lost = 0
        self.full = False
        self.refuses: Reply | None = None
        self.puts: list[tuple[str, Mapping[str, str]]] = []

    def __call__(self, method: str, url: str, headers: Mapping[str, str], body: bytes | None, timeout: float) -> Reply:
        if method == "PUT":
            assert body is not None
            self.puts.append((url, headers))
            if self.full:
                return Reply(507, {}, b"")
            if self.lost:
                self.lost -= 1
                raise ConnectionError("reset")
            self.there[url.rpartition("/")[2]] = body
            return Reply(201, {}, b"")
        path = url.removeprefix(f"{SERVER}/api/agent/v1/")
        if path not in ("scans", "scans/frame"):
            return super().__call__(method, url, headers, body, timeout)
        said = json.loads(body or b"")
        self.asked.append((method, path, headers, said))
        if path == "scans/frame":
            return self.refuses or _json(200, {"ok": True, "href": f"https://uploader.disk.verso.test/{said['name']}"})
        frames = [{"name": f["name"], "state": "waiting"} for f in said["frames"]]
        for frame, asked in zip(frames, said["frames"], strict=True):
            if not re.search(r"\.(jpe?g|png)\Z", frame["name"]):
                frame |= {"state": "refused", "why": "kind"}
            elif frame["name"] in self.there:
                frame["state"] = "sent" if len(self.there[frame["name"]]) == asked["size"] else "taken"
        waiting = any(f["state"] == "waiting" for f in frames)
        counts = {state: sum(f["state"] == state for f in frames) for state in {f["state"] for f in frames}}
        return _json(200, {"ok": True, **({"dry_run": True} if said.get("dry_run") else {}), "submission": said["submission"], "sort": "scans",
                           "state": "trial" if said.get("dry_run") else "running" if waiting else "done", "book": said["book"],
                           "album": "Маниловка 1903", "counts": counts, "frames": frames})


@pytest.fixture
def server() -> Disk:
    return Disk()


@pytest.fixture(autouse=True)
def _cache(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "cache"))


@pytest.fixture
def shot(tmp_path: Path) -> Path:
    """A folder of three scans, with what is no scan beside them."""
    directory = tmp_path / "снимки"
    (directory / "ещё").mkdir(parents=True)
    for n in (1, 2, 3):
        (directory / f"кадр {n}.jpg").write_bytes(f"an invented frame {n}".encode())
    (directory / "заметки.txt").write_text("not a scan", encoding="utf-8")
    (directory / ".скрытый.jpg").write_bytes(b"not told of")
    (directory / "ещё" / "кадр 4.jpg").write_bytes(b"a folder inside is not looked into")
    return directory


# ---------------------------------------------------------------- a book

@pytest.mark.usefixtures("connected")
def test_a_book_is_made(server: Disk, run: Ran, tmp_path: Path):  # noqa: F811
    file = tmp_path / "book.json"
    file.write_text(json.dumps(BOOK["book"], ensure_ascii=False), encoding="utf-8")
    code, said, _ = run("new-book", str(file), "--dry-run")
    assert (code, said["state"], said["dry_run"]) == (0, "trial", True)
    code, said, _ = run("new-book", str(file))
    assert (code, said["state"], said["book"], server.asked[-1][3]) == (0, "done", REF, BOOK)
    assert submission_of(BOOK) == BOOK["submission"] and submission_of(SCANS) == SCANS["submission"]
    assert run("status", BOOK["submission"])[0] == 0
    file.write_text("[1]", encoding="utf-8")
    assert run("new-book", str(file))[0] == 2 and run("new-book", str(tmp_path / "none.json"))[0] == 2


@pytest.mark.usefixtures("connected")
def test_the_books_of_a_year(run: Ran):  # noqa: F811
    (book, *_) = run("books")[1]["books"]
    assert run("books", "--year", str(book["year"]), "--kind", book["kind"])[1]["books"][0] == book
    assert run("books", "--year", "1700")[1]["books"] == [] and run("books", "--kind", "nothing")[1]["books"] == []


# ---------------------------------------------------------------- a folder of scans

@pytest.mark.usefixtures("connected")
def test_a_folder_goes_up(server: Disk, run: Ran, shot: Path):  # noqa: F811
    before = {p: p.read_bytes() for p in shot.rglob("*") if p.is_file()}
    code, said, _ = run("upload", "--book", REF, str(shot), "--dry-run")
    assert (code, said["state"], said["counts"]) == (0, "trial", {"waiting": 3}) and not server.puts
    code, said, err = run("upload", "--book", REF, str(shot))
    assert (code, said["state"], said["counts"], said["album"]) == (0, "done", {"sent": 3}, "Маниловка 1903") and "3" in err
    assert "frames" not in said and "next" not in said                              # hundreds of names are nothing to read
    assert server.there == {f"кадр {n}.jpg": f"an invented frame {n}".encode() for n in (1, 2, 3)}
    assert all("Authorization" not in headers and TOKEN not in url for url, headers in server.puts)      # the key goes to the server alone
    assert {p: p.read_bytes() for p in shot.rglob("*") if p.is_file()} == before
    puts = len(server.puts)
    assert run("upload", "--book", REF, str(shot))[0] == 0 and len(server.puts) == puts                  # there: not sent again


@pytest.mark.usefixtures("connected")
def test_what_was_left_out_is_named(server: Disk, run: Ran, shot: Path):  # noqa: F811
    (shot / "обложка.tiff").write_bytes(b"no frame of the album's")
    server.there["кадр 2.jpg"] = b"another picture of the name"
    code, said, _ = run("upload", "--book", REF, str(shot))
    assert (code, said["state"]) == (1, "done")
    assert said["left_out"] == [{"name": "кадр 2.jpg"}, {"name": "обложка.tiff", "why": "kind"}]
    assert server.there["кадр 2.jpg"] == b"another picture of the name"


@pytest.mark.usefixtures("connected")
def test_a_frame_cut_on_the_way_is_sent_again(server: Disk, run: Ran, shot: Path):  # noqa: F811
    server.lost = 2
    assert run("upload", "--book", REF, str(shot))[0] == 0 and len(server.there) == 3


@pytest.mark.usefixtures("connected")
def test_an_upload_broken_off_goes_on(server: Disk, run: Ran, shot: Path):  # noqa: F811
    code, said, _ = run("upload", "--book", REF, str(shot), "--wait", "0")
    assert (code, said["state"], server.puts) == (3, "running", []) and "next" in said
    assert run("upload", "--book", REF, str(shot))[0] == 0 and len(server.there) == 3


@pytest.mark.usefixtures("connected")
def test_the_way_to_the_disk_closed_ends_it(server: Disk, run: Ran, shot: Path):  # noqa: F811
    for n in range(4, 30):
        (shot / f"кадр {n}.jpg").write_bytes(b"x")
    server.lost = 10_000
    code, said, _ = run("upload", "--book", REF, str(shot))
    assert (code, said["state"]) == (3, "running")
    assert len(server.puts) <= (scans.LOST + scans.AT_ONCE) * scans.TRIES
    assert "uploader.disk.verso.test" in said["next"] and "lost" not in said                        # which address to ask to be let to


@pytest.mark.usefixtures("connected")
def test_a_full_disk_and_a_refusal_are_said(server: Disk, run: Ran, shot: Path):  # noqa: F811
    server.full = True
    code, said, err = run("upload", "--book", REF, str(shot))
    assert (code, said) == (1, None) and err.splitlines()[-1].startswith("verso.core:agent.disk_full")
    server.full, server.refuses = False, _json(403, {"ok": False, "problems": [{"code": "verso.app_server:agent.no_books", "text": "not allowed"}]})
    code, _, err = run("upload", "--book", REF, str(shot))
    assert code == 1 and "agent.no_books not allowed" in err


@pytest.mark.usefixtures("connected")
def test_a_folder_that_is_none_goes_nowhere(server: Disk, run: Ran, tmp_path: Path):  # noqa: F811
    (tmp_path / "empty").mkdir()
    assert run("upload", "--book", REF, str(tmp_path / "empty"))[0] == 2 and run("upload", "--book", REF, str(tmp_path / "none"))[0] == 2
    assert server.asked == []


def test_a_frame_goes_over_https_alone(server: Disk):
    client = agent_cli.AgentClient(SERVER, TOKEN, transport=server)
    server.refuses = _json(200, {"ok": True, "href": "http://uploader.verso.test/1"})
    with pytest.raises(AgentError):
        client.put_frame("scans-0001", "1.jpg", b"x")
    assert server.puts == []


# ---------------------------------------------------------------- a phone's frames

@pytest.fixture
def written(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """The HEIC written as JPEG, by a converter that needs no Pillow."""
    made: list[str] = []

    def convert(path: Path) -> Path:
        made.append(path.name)
        out = path.with_suffix(".jpg")
        out.write_bytes(b"jpeg of " + path.read_bytes())
        return out
    monkeypatch.setattr("verso.core.scans.image.heic_to_jpeg", convert)
    return made


@pytest.mark.usefixtures("connected")
def test_a_phones_heic_goes_up_as_jpeg(server: Disk, run: Ran, shot: Path, written: list[str], tmp_path: Path):  # noqa: F811
    (shot / "IMG_7.HEIC").write_bytes(b"seven")
    (shot / "кадр 1.heic").write_bytes(b"one")                                       # a JPEG of the name lies beside it
    (shot / "IMG_7.heif").write_bytes(b"seven too")                                  # and two of one name
    before = sorted(p.name for p in shot.iterdir())
    code, _, err = run("upload", "--book", REF, str(shot))
    assert code == 0 and "3" in err and len(written) == 3
    assert server.there["IMG_7.jpg"] == b"jpeg of seven" and server.there["кадр 1.heic.jpg"] == b"jpeg of one"
    assert server.there["IMG_7.heif.jpg"] == b"jpeg of seven too"
    assert server.there["кадр 1.jpg"] == b"an invented frame 1"
    assert sorted(p.name for p in shot.iterdir()) == before
    assert not list((tmp_path / "cache").rglob("*.jpg"))                            # all of it is up: nothing is kept


@pytest.mark.usefixtures("connected")
def test_a_heic_is_written_once(server: Disk, run: Ran, shot: Path, written: list[str]):  # noqa: F811
    (shot / "IMG_7.HEIC").write_bytes(b"seven")
    server.lost = 10_000
    assert run("upload", "--book", REF, str(shot))[0] == 3
    server.lost = 0
    assert run("upload", "--book", REF, str(shot))[0] == 0 and len(written) == 1
    ticks: Callable[[], float] = iter([0.0, *[99.0] * 9]).__next__                    # the time over before the first is written
    client = agent_cli.AgentClient(SERVER, TOKEN, transport=server)
    assert scans.upload(client, REF, shot, wait=1, clock=ticks) is None


@pytest.mark.usefixtures("connected")
def test_a_heic_this_machine_cannot_write_is_left_out(run: Ran, shot: Path, monkeypatch: pytest.MonkeyPatch):  # noqa: F811
    def missing(_: Path) -> Path:
        raise SystemExit("the extra is not there")
    monkeypatch.setattr("verso.core.scans.image.heic_to_jpeg", missing)
    (shot / "IMG_7.HEIC").write_bytes(b"seven")
    code, said, _ = run("upload", "--book", REF, str(shot))
    assert code == 1 and said["left_out"] == [{"name": "IMG_7.HEIC", "why": "kind"}]


# ---------------------------------------------------------------- a key a sandbox shuts

@pytest.mark.usefixtures("connected")
def test_a_kept_key_that_does_not_open_says_why(run: Ran, monkeypatch: pytest.MonkeyPatch):  # noqa: F811
    def shut(*_: object) -> None:
        return None
    monkeypatch.setattr("verso.core.agent.keys.Kept.token", shut)
    code, _, err = run("hello")
    assert code == 2 and "Проба" in err and "sandbox" in err
