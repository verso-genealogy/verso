"""An invented village for the folds' tests (tests/fixtures/folds/ru): three record files of Заманиловка under the
tests' corpus, its consolidation config in today's form (`legacy/`), and the same folds in the new form (`new/`:
`persons/` and `geni.py`). A test works on a copy, in a workspace of its own."""
from __future__ import annotations

import shutil
from collections.abc import Generator
from contextlib import contextmanager
from pathlib import Path

from tests import village_fixture
from verso.core import workspace

RU = Path(__file__).resolve().parents[1] / "fixtures" / "folds" / "ru"
VILLAGE = "Заманиловка"


@contextmanager
def village(tmp: Path, *, legacy: bool = False, new: bool = True) -> Generator[Path]:
    """The village in a workspace of its own, with the config's old form, its new form, both or neither."""
    root = tmp / "root"
    target = root / VILLAGE
    shutil.copytree(RU / VILLAGE, target)
    if legacy:
        shutil.copy(RU / "legacy" / "generate_config_names.py", target / "generate_config_names.py")
    if new:
        shutil.copytree(RU / "new" / "persons", target / "persons")
        shutil.copy(RU / "new" / "geni.py", target / "geni.py")
    village_fixture.workspace(tmp, root)
    with workspace.use(root):
        yield target
