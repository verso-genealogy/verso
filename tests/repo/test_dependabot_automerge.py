"""dependabot-automerge.yml merges a green Dependabot PR once a day — but never a bump of a dependency
whose bytes reach a corpus's output: dependabot.yml keeps those in PRs of their own so that a corpus
compares its output across each, and no CI here sees a corpus."""
from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path
from typing import Any

import pytest
import yaml

GITHUB = Path(__file__).resolve().parent.parent.parent / ".github"


def _yaml(path: Path) -> dict[Any, Any]:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def _output_pins() -> set[str]:
    pip = [u for u in _yaml(GITHUB / "dependabot.yml")["updates"] if u["package-ecosystem"] == "pip"]
    return {name for u in pip for group in u.get("groups", {}).values()
            for name in group.get("exclude-patterns", [])}


def test_the_output_pins_are_left_for_the_corpus_check():
    job = _yaml(GITHUB / "workflows" / "dependabot-automerge.yml")["jobs"]["merge"]
    step = next(s for s in job["steps"] if "pulls?state=open" in str(s.get("run", "")))
    held = set(step["env"]["HELD_FOR_CORPUS_CHECK"].split())
    assert _output_pins() == {"python-dateutil", "openpyxl", "libcst"}
    assert held == _output_pins()
    assert 'for pin in $HELD_FOR_CORPUS_CHECK; do' in step["run"]
    assert '"$ref" == *"/$pin-"*' in step["run"]


# --- the merge queue runs CI on a group whoever queued it ---------------------------------------------------------

def _ci() -> dict[Any, Any]:
    return _yaml(GITHUB / "workflows" / "ci.yml")


def test_ci_takes_a_queue_group_by_the_queues_push():
    # YAML 1.1 reads the key `on` as true.
    on = _ci()[True]
    assert "gh-readonly-queue/main/**" in on["push"]["branches"]
    # An event of GITHUB_TOKEN starts no workflow, and a second trigger would run each group twice.
    assert "merge_group" not in on
    jobs = _ci()["jobs"]
    assert "merge_group" not in json.dumps(jobs)
    # The ratchets compare a group with its base: `event.before` of a ref just made is all zeros, and they would
    # quietly compare with nothing.
    assert jobs["changes"]["outputs"]["group_base"] == "${{ steps.diff.outputs.group_base }}"
    ratchets = next(s for s in jobs["test"]["steps"] if "make ui-ratchet" in str(s.get("run", "")))
    assert "needs.changes.outputs.group_base || github.event.before" in ratchets["env"]["BASE"]


def _git(cwd: Path, *args: str) -> str:
    return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.org", *args],
                          cwd=cwd, check=True, capture_output=True, text=True).stdout.strip()


def _commit(repo: Path, name: str) -> str:
    (repo / name).parent.mkdir(parents=True, exist_ok=True)
    (repo / name).write_text(name, encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", name)
    return _git(repo, "rev-parse", "HEAD")


@pytest.mark.parametrize(("queued", "ref", "code"), [
    (["docs/dsl.md"], "refs/heads/gh-readonly-queue/main/pr-7-{base}", "false"),
    (["docs/dsl.md", "tools/x.py"], "refs/heads/gh-readonly-queue/main/pr-7-{base}", "true"),
    # Two PRs in the group, the code in the first: the base is the ref's, not HEAD's parent.
    (["tools/x.py", "docs/dsl.md"], "refs/heads/gh-readonly-queue/main/pr-7-{base}", "true"),
    # A base nobody has, a ref that names none, a push to main: everything runs.
    (["docs/dsl.md"], "refs/heads/gh-readonly-queue/main/pr-7-" + "0" * 40, "true"),
    (["docs/dsl.md"], "refs/heads/gh-readonly-queue/main/pr-7", "true"),
    (["docs/dsl.md"], "refs/heads/main", "true"),
])
def test_what_a_queue_group_changes(tmp_path: Path, queued: list[str], ref: str, code: str):
    origin, clone, out = tmp_path / "origin", tmp_path / "clone", tmp_path / "out"
    origin.mkdir()
    _git(origin, "init", "-q", "-b", "main")
    _commit(origin, "README.md")
    base = _commit(origin, "tools/base.py")
    for name in queued:
        _commit(origin, name)
    # The checkout step's depth: the base is not in it when the group holds more than one commit.
    _git(tmp_path, "clone", "-q", "--depth=2", origin.as_uri(), str(clone))
    step = next(s for s in _ci()["jobs"]["changes"]["steps"] if s.get("id") == "diff")
    ref = ref.format(base=base)
    subprocess.run(["bash", "-c", step["run"]], cwd=clone, check=True, capture_output=True,
                   env=os.environ | {"GITHUB_EVENT_NAME": "push", "GITHUB_REF": ref, "GITHUB_OUTPUT": str(out)})
    got = dict(line.split("=", 1) for line in out.read_text(encoding="utf-8").splitlines())
    assert got["code"] == code
    assert got["group_base"] == (ref[-40:] if ref[-40:].isalnum() and "queue" in ref else "")
