"""`verso.ru.consolidation.batches.build`: a script run as `python -m` from a village, whose work waits
for `main()` — importing it reads no plan (tests/test_import_side_effects.py)."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from typing import Any

from verso.ru.consolidation.batches import build


def _update(kind: str, address: str, before: dict[str, Any], after: dict[str, Any]) -> dict[str, Any]:
    return {"type": kind, "address": address, "change": {"actions": ["update"], "before": before, "after": after}}


def _diff(address: str) -> str:
    return f"  # {address} will be updated in-place\n    ~ resource {{\n        x = 1\n    }}\n"


def _village(root: Path) -> Path:
    village = root / "Sampleton"
    (village / "batches" / "stale").mkdir(parents=True)
    (village / "batches" / "stale" / "batch_001.md").write_text("old", encoding="utf-8")
    (village / "batches" / "apply_approved.sh").write_text("#!/bin/sh\n", encoding="utf-8")
    changes = [_update("geni_profile", f"geni_profile.p{i:02d}", {"about": {"ru": "Text "}}, {"about": {"ru": "Text"}})
               for i in range(52, 0, -1)]
    changes += [_update("geni_profile", "geni_profile.renamed", {"names": {"ru": "A"}}, {"names": {"ru": "B"}}),
                _update("geni_document", "geni_document.redated", {"date": "1"}, {"date": "2"}),
                {"type": "geni_profile", "address": "geni_profile.added", "change": {"actions": ["create"]}}]
    (village / "_plan.json").write_text(json.dumps({"resource_changes": changes}), encoding="utf-8")
    (village / "_plan_full.txt").write_text(_diff("geni_profile.renamed") + _diff("geni_profile.p01"), encoding="utf-8")
    return village


def test_the_pieces_of_a_run():
    plan = {"resource_changes": [_update("geni_profile", "geni_profile.a", {"gender": "m"}, {"gender": "f"}),
                                 {"address": "geni_profile.b", "change": {"actions": ["delete"]}}]}
    assert [c["address"] for c in build.updates_of(plan)] == ["geni_profile.a"]
    assert build.categorize(build.updates_of(plan)) == {"gender": ["geni_profile.a"]}
    diffs = build.diffs_by_address(_diff("geni_union.u1"))
    assert diffs == {"geni_union.u1": "  # geni_union.u1 will be updated in-place\n    ~ resource {\n        x = 1\n    }"}
    page = build.render_batch("gender", 1, 1, ["geni_union.u1", "geni_profile.none"], "Sampleton", diffs)
    assert "**Review**" in page and "`Sampleton/batches/apply_approved.sh Sampleton/batches/gender/batch_001.md`" in page
    assert "x = 1" in page and "(diff not found)" in page


def test_run_from_the_village_rewrites_its_batches(tmp_path: Path):
    village = _village(tmp_path)
    done = subprocess.run([sys.executable, "-m", "verso.ru.consolidation.batches.build"], cwd=village,
                          capture_output=True, text=True, check=False)
    assert done.returncode == 0, done.stderr
    assert done.stdout == "Wrote 4 batch files (clean format)\n"
    written = sorted(p.relative_to(village / "batches").as_posix() for p in (village / "batches").rglob("*") if p.is_file())
    assert written == ["about_override_appendix/batch_001.md", "about_override_appendix/batch_002.md",
                       "apply_approved.sh", "documents_date/batch_001.md", "name_locale/batch_001.md"]
    first = (village / "batches" / "about_override_appendix" / "batch_001.md").read_text(encoding="utf-8")
    assert first.startswith("# `about_override_appendix` batch 001 of 002 (50 resources)\n")
    assert "| 1 | [x] | [`geni_profile.p01`](#diff-1) | change |" in first
    assert "  # geni_profile.p01 will be updated in-place" in first
