"""`verso document-sync` patches the state only of the documents whose text reached Geni, and fails when one
did not: a timeout, an error from geni, or no geni at all."""
from __future__ import annotations

import json
import subprocess
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from verso.core.tools import ToolNotFound
from verso.ru.consolidation import document_sync


def _plan(path: Path, *ids: str) -> Path:
    changes = [{"type": "geni_document", "address": f"geni_document.doc_{i}", "name": f"doc_{i}",
                "change": {"actions": ["update"], "before": {"id": i}, "after": {"id": i, "text": f"текст {i}\n",
                                                                                 "projects": ["p"]}}}
               for i in ids]
    path.write_text(json.dumps({"resource_changes": changes}), encoding="utf-8")
    return path


@pytest.fixture
def patched(monkeypatch: pytest.MonkeyPatch) -> list[list[str]]:
    """The tf ids each `patch_state` call was given."""
    calls: list[list[str]] = []

    def patch_state(docs: list[dict[str, Any]], tf_dir: str) -> int:
        calls.append([d["tf_id"] for d in docs])
        return len(docs)
    monkeypatch.setattr(document_sync, "patch_state", patch_state)
    return calls


def _answering(verdicts: dict[str, dict[str, object]]) -> Callable[[str, str], dict[str, object]]:
    """An `update_one` that answers each document's verdict, as `geni document text set` would have."""
    def update_one(tf_id: str, text: str) -> dict[str, object]:
        return verdicts[tf_id]
    return update_one


def test_every_text_synced_patches_all_and_exits_0(tmp_path, monkeypatch, patched):
    monkeypatch.setattr(document_sync, "update_one", _answering({"document-1": {"verdict": "updated"},
                                                                 "document-2": {"verdict": "updated"}}))
    plan = _plan(tmp_path / "plan.json", "document-1", "document-2")
    assert document_sync.main(["--plan", str(plan), "--village", str(tmp_path)]) == 0
    assert patched == [["document-1", "document-2"]]


def test_a_failed_document_keeps_its_diff_and_the_run_fails(tmp_path, monkeypatch, patched):
    verdicts: dict[str, dict[str, object]] = {"document-1": {"verdict": "unchanged"},
                                              "document-2": {"verdict": "error", "error": "HTTP 500"}}
    monkeypatch.setattr(document_sync, "update_one", _answering(verdicts))
    plan = _plan(tmp_path / "plan.json", "document-1", "document-2")
    assert document_sync.main(["--plan", str(plan), "--village", str(tmp_path)]) == 1
    assert patched == [["document-1"]]


def test_no_document_synced_patches_nothing(tmp_path, monkeypatch, patched):
    monkeypatch.setattr(document_sync, "update_one", _answering({"document-1": {"verdict": "error", "error": "timeout"}}))
    plan = _plan(tmp_path / "plan.json", "document-1")
    assert document_sync.main(["--plan", str(plan), "--village", str(tmp_path)]) == 1
    assert patched == []


def test_no_geni_is_an_error_of_each_document(monkeypatch):
    def no_geni(name: str) -> str:
        raise ToolNotFound(f"{name}: not on PATH")
    monkeypatch.setattr(document_sync, "tool", no_geni)
    assert document_sync.update_one("document-1", "текст")["verdict"] == "error"


def test_geni_answering_an_error_or_a_timeout(monkeypatch):
    monkeypatch.setattr(document_sync, "tool", str)

    def refused(*a: Any, **k: Any) -> subprocess.CompletedProcess[str]:
        return subprocess.CompletedProcess(list(a), 1, "", "401 Unauthorized")
    monkeypatch.setattr(subprocess, "run", refused)
    assert document_sync.update_one("document-1", "текст") == {"verdict": "error", "error": "401 Unauthorized"}

    def slow(*a: object, **k: object) -> subprocess.CompletedProcess[str]:
        raise subprocess.TimeoutExpired("geni", 120)
    monkeypatch.setattr(subprocess, "run", slow)
    assert document_sync.update_one("document-1", "текст")["verdict"] == "error"


def test_state_only_run_patches_all(tmp_path, monkeypatch, patched):
    monkeypatch.setattr(document_sync, "update_one", _answering({}))          # a KeyError if asked
    plan = _plan(tmp_path / "plan.json", "document-1")
    assert document_sync.main(["--plan", str(plan), "--village", str(tmp_path), "--no-update"]) == 0
    assert patched == [["document-1"]]


def test_json_that_is_no_object_is_an_error(monkeypatch):
    monkeypatch.setattr(document_sync, "tool", str)

    def listed(*a: Any, **k: Any) -> subprocess.CompletedProcess[str]:
        return subprocess.CompletedProcess(list(a), 0, "[]", "")
    monkeypatch.setattr(subprocess, "run", listed)
    assert document_sync.update_one("document-1", "текст")["verdict"] == "error"


def test_a_state_patch_that_fails_after_the_texts_did_not(tmp_path, monkeypatch):
    """The texts reached Geni; the state did not take them: exit 2, not the «text did not reach Geni» of 1."""
    monkeypatch.setattr(document_sync, "update_one", _answering({"document-1": {"verdict": "updated"}}))

    def refused(docs: list[dict[str, Any]], tf_dir: str) -> int:
        raise subprocess.CalledProcessError(1, ["terraform", "state", "push"])
    monkeypatch.setattr(document_sync, "patch_state", refused)
    plan = _plan(tmp_path / "plan.json", "document-1")
    assert document_sync.main(["--plan", str(plan), "--village", str(tmp_path)]) == document_sync.STATE_FAILED


def test_an_id_the_plan_does_not_change_fails(tmp_path, monkeypatch, patched):
    monkeypatch.setattr(document_sync, "update_one", _answering({"document-1": {"verdict": "updated"}}))
    plan = _plan(tmp_path / "plan.json", "document-1")
    assert document_sync.main(["--plan", str(plan), "--village", str(tmp_path), "--ids", "documnet-1"]) == 1
    assert document_sync.main(["--plan", str(plan), "--village", str(tmp_path),
                               "--ids", "document-1,documnet-2"]) == 1
    assert patched == [["document-1"]]
