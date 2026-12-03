"""Importing a module does nothing (`verso.core.workspace`: «Importing a module never asks»).

Every module of `verso.core` and `verso.ru` is imported in a fresh interpreter, from an empty
directory with no workspace named, under an audit hook (PEP 578): no file is written, created,
renamed or removed, no directory listed or file read outside the interpreter's own paths and the
library's packages, no process started, no directory changed. A script's work waits for its
`main()` (`verso.ru.consolidation.batches.build`, run as `python -m` from a village).
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

_IMPORT_ALL = r"""
import importlib, importlib.util, json, os, pkgutil, sys

roots = [os.path.realpath(p) for p in (sys.prefix, sys.base_prefix, sys.exec_prefix, *sys.path) if p]
packages = [importlib.util.find_spec(name) for name in ("verso.core", "verso.ru")]
roots += [os.path.realpath(p) for spec in packages for p in spec.submodule_search_locations]
roots = tuple(sorted(set(roots)))
WRITES = os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND
CHANGES = {"os.mkdir", "os.remove", "os.rmdir", "os.rename", "os.replace", "os.truncate", "os.link",
           "os.symlink", "os.chmod", "os.chown", "os.utime", "shutil.rmtree", "shutil.move", "shutil.copyfile",
           "os.chdir", "subprocess.Popen", "os.system", "os.exec", "os.posix_spawn", "os.spawn", "os.fork"}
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
        if module.name.rsplit(".", 1)[-1] == "__main__":
            continue                    # a package's command line: run, never imported
        current[0] = module.name
        importlib.import_module(module.name)
        names.append(module.name)
print(json.dumps({"names": names, "found": found}))
"""


def test_importing_any_module_touches_no_file_and_needs_no_workspace(tmp_path: Path):
    env = {k: v for k, v in os.environ.items() if not k.startswith("VERSO_") or k.startswith("VERSO_SENTINEL")}
    # -I: the working directory is not on the path and no PYTHON* variable counts; -B: no bytecode written.
    done = subprocess.run([sys.executable, "-I", "-B", "-c", _IMPORT_ALL], cwd=tmp_path, env=env,
                          capture_output=True, text=True, timeout=300, check=False)
    assert done.returncode == 0, done.stderr[-3000:]
    result = json.loads(done.stdout.strip().splitlines()[-1])
    assert "verso.ru.consolidation.batches.build" in result["names"]
    assert "verso.ru.consolidation.batches.verify" in result["names"]
    assert len(result["names"]) >= 350, "the modules of both packages"
    assert result["found"] == []
    assert list(tmp_path.iterdir()) == []
