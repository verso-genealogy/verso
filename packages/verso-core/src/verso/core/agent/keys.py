"""Where the connections of this machine's agents are kept: `agent.json` of `$XDG_CONFIG_HOME/verso` (`~/.config/verso`), read and
written by its owner alone, one connection under each name an agent gives itself.

A connection is the server, and — until the person answers — the secret the agent asks with; then the project, the end and the key. On
macOS the key is in the keychain (`security`, the command on its stdin, never in an argv), and the file says so; where there is none, or
it does not open, the key is in the file. `VERSO_AGENT_TOKEN` with `VERSO_AGENT_SERVER` stand before it all: a cloud agent is given
them, and keeps nothing.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import urllib.parse
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any, cast

ENV_TOKEN, ENV_SERVER = "VERSO_AGENT_TOKEN", "VERSO_AGENT_SERVER"
SERVICE = "verso-agent"
#: The letters of a key.
KEY = re.compile(r"[A-Za-z0-9_-]{1,512}")

Run = Callable[..., subprocess.CompletedProcess[bytes]]
Connection = dict[str, Any]


def default_path() -> Path:
    return Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "verso" / "agent.json"


class Kept:
    """The connections of `path`, by the agents' names."""

    def __init__(self, path: Path | None = None, *, run: Run = subprocess.run, keychain: bool = sys.platform == "darwin") -> None:
        self.path = path or default_path()
        self._run, self._keychain = run, keychain

    def all(self) -> dict[str, Connection]:
        try:
            said = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}
        kept = cast(dict[str, Any], said).get("connections") if isinstance(said, dict) else None
        return cast(dict[str, Connection], kept) if isinstance(kept, dict) else {}

    def _write(self, name: str, connection: Connection | None) -> None:
        kept = self.all()
        kept.pop(name, None)
        if connection is not None:
            kept[name] = connection
        self.path.parent.mkdir(parents=True, exist_ok=True)
        made = self.path.with_name(f".agent-{os.getpid()}.json")
        made.unlink(missing_ok=True)
        try:
            with os.fdopen(os.open(made, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w", encoding="utf-8") as out:
                json.dump({"connections": kept}, out, ensure_ascii=False, indent=1)
            os.replace(made, self.path)
        except BaseException:
            made.unlink(missing_ok=True)
            raise

    def waiting(self, name: str, server: str, begun: Mapping[str, Any], *, port: int | None = None) -> None:
        """A connection begun: `device`, the secret to ask with, what its person is shown, and the `port` a window opened before them comes
        back to. The key `name` had is forgotten."""
        self.forget(name)
        self._write(name, {"server": server, **{k: begun[k] for k in ("device", "code", "page", "expires_at") if k in begun},
                           **({"port": port} if port is not None else {})})

    def connected(self, name: str, server: str, given: Mapping[str, Any]) -> str:
        """The key `given` for the agent `name`, kept: `keychain` or `file` — where."""
        token = str(given["token"])
        connection: Connection = {"server": server, **{k: given[k] for k in ("project", "scopes", "expires_at") if k in given}}
        where = "keychain" if self._store(self._account(name, server), token) else "file"
        if where == "file":
            connection["token"] = token
        self._write(name, connection)
        return where

    def token(self, name: str) -> str | None:
        """The key of the agent `name`; None for one that has none."""
        connection = self.all().get(name)
        if connection is None:
            return None
        if "token" in connection or "device" in connection or not self._keychain:
            return connection.get("token")
        done = self._security("find-generic-password", "-s", SERVICE, "-a", self._account(name, connection["server"]), "-w")
        return done.stdout.decode("utf-8", "replace").strip() or None if done is not None else None

    def forget(self, name: str) -> None:
        connection = self.all().get(name)
        if connection is None:
            return
        if self._keychain and "token" not in connection and "device" not in connection:
            self._security("delete-generic-password", "-s", SERVICE, "-a", self._account(name, connection["server"]))
        self._write(name, None)

    # ------------------------------------------------------------------ the keychain

    @staticmethod
    def _account(name: str, server: str) -> str:
        return f"{urllib.parse.urlsplit(server).netloc}/{urllib.parse.quote(name, safe='')}"

    def _security(self, *argv: str, said: bytes | None = None) -> subprocess.CompletedProcess[bytes] | None:
        try:
            done = self._run(["security", *argv], input=said, capture_output=True, check=False)
        except OSError:
            return None
        return done if done.returncode == 0 else None

    def _store(self, account: str, token: str) -> bool:
        """Whether the keychain took the key — asked back: `security -i` ends well whatever its lines did."""
        if not self._keychain or KEY.fullmatch(token) is None:
            return False
        self._security("-i", said=f'add-generic-password -U -s "{SERVICE}" -a "{account}" -w "{token}"\n'.encode())
        found = self._security("find-generic-password", "-s", SERVICE, "-a", account, "-w")
        return found is not None and found.stdout.decode("utf-8", "replace").strip() == token


__all__ = ["ENV_SERVER", "ENV_TOKEN", "KEY", "Kept", "default_path"]
