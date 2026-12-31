"""The window of a sign-in: `verso agent login` opens the server's page in the person's browser and waits for the answer at an address of
this computer (RFC 8252, 7.3).

The page's address carries the connection's code, and a link may be anybody's; so what the person allows there is good for a proof alone,
which their browser brings to 127.0.0.1 — of the computer the browser is on. `Window` hears it, and hands it to who asks for the key.
"""
from __future__ import annotations

import os
import re
import sys
import threading
import time
import webbrowser
from collections.abc import Callable
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, urlsplit

HOST, PATH = "127.0.0.1", "/cb"
#: What a browser is sent to: a page, and nothing that ends the header it stands in.
PAGE = re.compile(r"https?://[!-~]+")
#: How long a browser's connection may stay silent, in seconds: some open one ahead and send nothing.
SILENT = 2.0
#: How long a browser may be in coming, in seconds.
OPENING = 5.0
#: What a server's proof looks like: anything else asked here is not its.
PROOF = re.compile(r"[A-Za-z0-9_-]{8,128}")

Browser = Callable[[str], bool]


def can_open() -> bool:
    """Whether a window can be opened before the person: not over SSH, where it would open on another computer or in the terminal itself."""
    if os.environ.get("SSH_CONNECTION") or os.environ.get("SSH_TTY"):
        return False
    return sys.platform in ("darwin", "win32") or bool(os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY"))


def open_page(url: str) -> bool:
    """`url` in the person's browser; False where there is none. The browser gets neither stdout nor stderr: it would write into the answer,
    and one started by this command would hold them open after it."""
    sys.stdout.flush()
    sys.stderr.flush()
    kept = [(n, os.dup(n)) for n in (1, 2)]
    nowhere = os.open(os.devnull, os.O_WRONLY)
    came: list[bool] = []

    def call() -> None:
        try:
            came.append(webbrowser.open(url))
        except (webbrowser.Error, OSError):
            came.append(False)

    try:
        for n, _ in kept:
            os.dup2(nowhere, n)
        opening = threading.Thread(target=call, daemon=True)
        opening.start()
        opening.join(OPENING)
        return came[0] if came else True                  # not back yet: a browser that holds its caller is open
    finally:
        for n, own in kept:
            os.dup2(own, n)
            os.close(own)
        os.close(nowhere)


class _Server(HTTPServer):
    #: On Windows it would let another program take the address while it is heard.
    allow_reuse_address = sys.platform != "win32"

    def handle_error(self, request: object, client_address: object) -> None:
        """A browser that went away says nothing on stderr."""


class Window:
    """The address the browser comes back to. `OSError` where none can be had: a sandbox, a port taken since."""

    def __init__(self, port: int = 0) -> None:
        self._take: Callable[[str], bool] = lambda _: False
        self._back = ""
        self._done = False
        window = self

        class Answer(BaseHTTPRequestHandler):
            timeout = SILENT

            def do_GET(self) -> None:
                window._answer(self)

            def log_message(self, format: str, *args: object) -> None:
                del format, args                          # the line would say the proof

        self._server = _Server((HOST, port), Answer)
        self.port = self._server.server_port

    def _answer(self, asked: BaseHTTPRequestHandler) -> None:
        url = urlsplit(asked.path)
        proof = parse_qs(url.query).get("proof", [""])[0]
        if asked.headers.get("Host") == f"{HOST}:{self.port}" and url.path == PATH and PROOF.fullmatch(proof) and not self._done:
            self._done = self._take(proof)
            if self._done:
                asked.send_response(303)
                asked.send_header("Location", self._back)
                asked.send_header("Content-Length", "0")
                asked.end_headers()
                return
        asked.send_error(404)

    def wait(self, seconds: float, take: Callable[[str], bool], back: str) -> bool:
        """Hear the browser for up to `seconds`: whether `take` took the proof it brought; the browser is sent `back` then."""
        self._take, self._back, self._done = take, back, False
        until = time.monotonic() + seconds
        while not self._done and (left := until - time.monotonic()) > 0:
            self._server.timeout = left
            self._server.handle_request()
        return self._done

    def close(self) -> None:
        self._server.server_close()


__all__ = ["PAGE", "Browser", "Window", "can_open", "open_page"]
