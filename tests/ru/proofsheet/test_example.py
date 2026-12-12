from __future__ import annotations

import shutil
from pathlib import Path

from tests.ru.proofsheet.fixture import mini_world
from verso.core.scans.cli import main

EXAMPLE = Path(__file__).resolve().parents[3] / "plugins" / "verso-reading" / "skills" / "proofsheet" / "example.toml"


def test_skill_example_checks_clean(tmp_path: Path, capsys):
    """The skill's example is a spec of the mini fixture: its structure, and the full check against the records and frames."""
    assert main(["proofsheet", "check", str(EXAMPLE), "--structure"]) == 0
    world = mini_world(tmp_path)
    spec = world.village / "proofsheets" / "toy-1900-godparents" / "spec.toml"
    spec.parent.mkdir(parents=True)
    shutil.copy(EXAMPLE, spec)
    code = main(["proofsheet", "check", str(spec), "--frames", str(world.frames)])
    out = capsys.readouterr().out
    assert code == 0, out
