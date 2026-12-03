"""Importing a module does nothing (`verso.core.workspace`: «Importing a module never asks»).

Every module of `verso.core` and `verso.ru` is imported in a fresh interpreter with no workspace named,
under an audit hook (PEP 578): no file is written, created, renamed or removed, no directory listed or
file read outside the interpreter's own paths and the library's packages, no process started, no
directory changed, no database or socket opened. Twice: from an empty directory, and from a bait — a
village with a workspace's `verso.toml`, a saved plan and its batches — so a module that would read
them only when they are there is caught too. A script's work waits for its `main()`
(`verso.ru.consolidation.batches.build`, run as `python -m` from a village).
"""
from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

_IMPORT_ALL = r"""
import importlib, importlib.util, json, os, pkgutil, sys

roots = [os.path.realpath(p) for p in (sys.prefix, sys.base_prefix, sys.exec_prefix, *sys.path) if p]
packages = [importlib.util.find_spec(name) for name in ("verso.core", "verso.ru")]
roots += [os.path.realpath(p) for spec in packages for p in spec.submodule_search_locations]
roots = tuple(sorted(set(roots)))
WRITES = os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND
CHANGES = {"os.mkdir", "os.remove", "os.rmdir", "os.rename", "os.replace", "os.truncate", "os.link",
           "os.symlink", "os.chmod", "os.chown", "os.utime", "shutil.rmtree", "shutil.move", "shutil.copyfile",
           "os.chdir", "subprocess.Popen", "os.system", "os.exec", "os.posix_spawn", "os.spawn", "os.fork",
           "os.forkpty", "os.putenv", "os.unsetenv", "sqlite3.connect", "socket.connect", "socket.bind"}
found = []
current = [None]

def outside(path):
    if isinstance(path, int):
        return False
    try:
        real = os.path.realpath(os.fsdecode(os.fspath(path)))
    except TypeError:
        return False
    return not any(real == root or real.startswith(root + os.sep) for root in roots)

def hook(event, args):
    if event == "open" and args:
        path, mode, flags = (tuple(args) + (None, None))[:3]
        writes = any(c in (mode or "") for c in "wax+") or bool((flags or 0) & WRITES)
        if (writes and not isinstance(path, int)) or outside(path):
            found.append([current[0], event, str(path), str(mode)])
    elif event in ("os.listdir", "os.scandir") and args and outside(args[0]):
        found.append([current[0], event, str(args[0]), ""])
    elif event in CHANGES:
        found.append([current[0], event, str(args[:1]), ""])

sys.addaudithook(hook)
names = []
for spec in packages:
    top = spec.name
    current[0] = top
    importlib.import_module(top)
    for module in pkgutil.walk_packages(sys.modules[top].__path__, top + "."):
        current[0] = module.name
        importlib.import_module(module.name)
        names.append(module.name)
print(json.dumps({"names": names, "found": found}))
"""


def _modules() -> set[str]:
    """Every module the two packages ship, by their files."""
    names = set()
    for top in ("verso.core", "verso.ru"):
        spec = importlib.util.find_spec(top)
        assert spec is not None and spec.submodule_search_locations
        for root in map(Path, spec.submodule_search_locations):
            for path in root.rglob("*.py"):
                parts = path.relative_to(root).with_suffix("").parts
                names.add(".".join((top, *parts)).removesuffix(".__init__"))
    return names - {"verso.core", "verso.ru"}


def _bait(root: Path) -> Path:
    """A workspace with a village in it, its plan saved and its batches written: what a module must not read."""
    (root / "verso.toml").write_text("schema = 1\n", encoding="utf-8")
    village = root / "Sampleton"
    (village / "batches" / "about_text").mkdir(parents=True)
    (village / "batches" / "about_text" / "batch_001.md").write_text("kept\n", encoding="utf-8")
    (village / "_plan.json").write_text('{"resource_changes": []}', encoding="utf-8")
    (village / "_plan_full.txt").write_text("", encoding="utf-8")
    return village


def _tree(root: Path) -> dict[str, bytes]:
    return {p.relative_to(root).as_posix(): p.read_bytes() if p.is_file() else b"" for p in root.rglob("*")}


@pytest.mark.parametrize("where", ["empty", "village"])
def test_importing_any_module_touches_no_file_and_needs_no_workspace(tmp_path: Path, where: str):
    cwd = _bait(tmp_path) if where == "village" else tmp_path
    before = _tree(tmp_path)
    env = {k: v for k, v in os.environ.items() if not k.startswith("VERSO_") or k.startswith("VERSO_SENTINEL")}
    # -I: the working directory is not on the path and no PYTHON* variable counts; -B: no bytecode written.
    done = subprocess.run([sys.executable, "-I", "-B", "-c", _IMPORT_ALL], cwd=cwd, env=env,
                          capture_output=True, text=True, timeout=300, check=False)
    assert done.returncode == 0, done.stderr[-3000:]
    result = json.loads(done.stdout.strip().splitlines()[-1])
    assert set(result["names"]) == _modules()
    assert "verso.ru.consolidation.batches.build" in result["names"]
    assert result["found"] == []
    assert _tree(tmp_path) == before
