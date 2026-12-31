"""A folder of scans put on the Disk of the agent's person, for a book of the project (`verso agent upload`).

The server says which album the book's frames go to and what is there (`AgentClient.scans`), then gives an address for each frame that is
not, and the frame goes there itself: neither the Disk's key nor the server is on the way. Nothing there is written over, and an upload
broken off goes on when it is begun again: what is there is passed over.

The folder's own files alone, no folder inside it; nothing in it is changed. A phone's HEIC is written as JPEG first, into the cache
(`$XDG_CACHE_HOME/verso/agent-upload`), by the extra `verso-core[heic]`: where that is not installed, the server refuses the frame by its name.
"""
from __future__ import annotations

import hashlib
import os
import shutil
import threading
import time
import unicodedata
from collections.abc import Callable, Mapping, Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from verso.core.agent import AgentClient, AgentError

#: What is taken for a scan of the folder; the rest is not told of. Which of them go up is the server's to say.
PICTURES = (".jpg", ".jpeg", ".png", ".heic", ".heif", ".tif", ".tiff", ".webp", ".bmp")
HEIC = (".heic", ".heif")
#: The frames sent at once, and how many times one the Disk did not take is sent.
AT_ONCE, TRIES = 3, 3
#: The frames lost one after another that end the upload: the way to the Disk is closed.
LOST = 5
#: How many times the server is asked whether the last frames are seen on the Disk, and how long between, in seconds.
SEEN, PAUSE = 4, 2.0


@dataclass(frozen=True)
class Frame:
    """A scan to put up: its name there, and the file."""
    name: str
    path: Path
    size: int


def cache_of(directory: Path) -> Path:
    """Where the JPEGs made of the folder's HEIC are kept until all of it is up."""
    root = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache") / "verso" / "agent-upload"
    return root / hashlib.sha256(str(directory.resolve()).encode()).hexdigest()[:24]


def pictures(directory: Path) -> list[Path]:
    """The scans of `directory` itself, by name."""
    return sorted((p for p in directory.iterdir() if p.suffix.lower() in PICTURES and not p.name.startswith(".") and p.is_file()),
                  key=lambda p: p.name)


def frames_of(files: Sequence[Path], cache: Path, over: Callable[[], bool], told: Callable[[int, int], None]) -> list[Frame] | None:
    """`files` as they go up, a HEIC as the JPEG made of it, kept in `cache`; None where the time was `over` first."""
    names = {_name(p.name).lower() for p in files}
    heic = [p for p in files if p.suffix.lower() in HEIC]
    out: list[Frame] = []
    done = 0
    for file in files:
        name, path = _name(file.name), file
        if file.suffix.lower() in HEIC:
            if over():
                return None
            made = _jpeg(file, cache)
            done += 1
            told(done, len(heic))
            if made is not None:
                path, name = made, f"{Path(name).stem}.jpg"
                if name.lower() in names:                # a JPEG of the name lies beside it, or another HEIC's: another picture, as far as anyone knows
                    name = f"{_name(file.name)}.jpg"
                names.add(name.lower())
        out.append(Frame(name, path, path.stat().st_size))
    return out


def _name(name: str) -> str:
    return unicodedata.normalize("NFC", name)


def _jpeg(file: Path, cache: Path) -> Path | None:
    """The JPEG of a HEIC, made once; None where this machine cannot."""
    stat = file.stat()
    made = cache / f"{hashlib.sha256(f'{file.name}\n{stat.st_size}\n{stat.st_mtime_ns}'.encode()).hexdigest()[:24]}.jpg"
    if made.exists():
        return made
    from verso.core.scans.image import heic_to_jpeg      # here: Pillow is an extra's
    cache.mkdir(parents=True, exist_ok=True, mode=0o700)
    copy = made.with_suffix(file.suffix.lower())
    shutil.copyfile(file, copy)
    try:
        return heic_to_jpeg(copy)
    except (Exception, SystemExit):                      # the extra is not there (it says so as a SystemExit), or no picture
        return None
    finally:
        copy.unlink(missing_ok=True)


def upload(client: AgentClient, book: str, directory: Path, *, wait: float, dry_run: bool = False,
           told: Callable[[str, int, int], None] = lambda what, n, of: None, clock: Callable[[], float] = time.monotonic) -> dict[str, Any] | None:
    """The scans of `directory` put into the album of `book`: how the upload stands, `state` «running» where the time — `wait` seconds — was
    over before it, with `lost` — why the Disk took no frame — where that ended it. None where not all HEIC were written as JPEG by then: nothing was asked of the server. `told` hears how far it is:
    (`heic` or `frames`, done, of how many)."""
    until = clock() + wait
    cache = cache_of(directory)
    frames = frames_of(pictures(directory), cache, lambda: clock() >= until, lambda n, of: told("heic", n, of))
    if frames is None:
        return None
    asked = [(f.name, f.size) for f in frames]
    said = client.scans(book, asked, dry_run=dry_run)
    if dry_run:
        return said
    left = _waiting(said, frames)
    lost: str | None = None
    if left:
        lost = _send(client, str(said["submission"]), left, lambda: clock() >= until, told)
        for n in range(SEEN):                            # a frame the Disk took is in its listing a moment later
            said = client.scans(book, asked)
            if not _waiting(said, frames) or clock() >= until:
                break
            if n + 1 < SEEN:
                client.sleep(PAUSE)
    if said.get("state") == "done":
        shutil.rmtree(cache, ignore_errors=True)
        return said
    return {**said, "lost": lost} if lost else said


def _waiting(said: Mapping[str, Any], frames: Sequence[Frame]) -> list[Frame]:
    """The frames the album waits for, as the server tells of each in the order asked."""
    return [f for f, stands in zip(frames, said.get("frames") or (), strict=False) if stands.get("state") == "waiting"]


def _send(client: AgentClient, submission: str, frames: Sequence[Frame], over: Callable[[], bool],
          told: Callable[[str, int, int], None]) -> str | None:
    """`frames` sent, `AT_ONCE` at a time: none is begun once the time is `over`, a refusal ends the rest and is raised, and so does the
    way to the Disk closed (`LOST` in a row) — quietly: how the frames stand is asked of the server. Why the last one was not taken, where any was lost."""
    lock, stop = threading.Lock(), threading.Event()
    done = lost = 0
    why: str | None = None

    def one(frame: Frame) -> None:
        nonlocal done, lost, why
        failed = ""
        for n in range(TRIES):
            if stop.is_set() or over():
                return
            try:
                client.put_frame(submission, frame.name, frame.path.read_bytes())
            except ConnectionError as error:
                failed = str(error) or type(error).__name__
                client.sleep(2.0 * (n + 1))
                continue
            except BaseException:
                stop.set()
                raise
            with lock:
                done, lost = done + 1, 0
                told("frames", done, len(frames))
            return
        with lock:
            lost, why = lost + 1, failed
            if lost >= LOST:
                stop.set()

    with ThreadPoolExecutor(AT_ONCE) as pool:
        runs = [pool.submit(one, frame) for frame in frames]
        refused = [e for run in runs if (e := run.exception()) is not None]
    if refused:
        raise next((e for e in refused if isinstance(e, AgentError)), refused[0])
    return why


__all__ = ["Frame", "cache_of", "frames_of", "pictures", "upload"]
