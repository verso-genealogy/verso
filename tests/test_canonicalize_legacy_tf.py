"""`verso canonicalize-legacy-tf` pairs legacy profiles with the translator's by the res_name form: a village
addressed by its records' ids has no res_names to pair, and the command refuses it."""
from __future__ import annotations

from pathlib import Path

import pytest

from verso.ru.cli import canonicalize_legacy_tf


def test_canonicalize_legacy_tf_refuses_r1(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    village = tmp_path / "Обломовка"
    (village / "terraform" / "geni").mkdir(parents=True)
    (village / "village.toml").write_text('schema = 1\n[geni]\naddresses = "r1"\n', encoding="utf-8")
    before = tmp_path / "out"
    before.mkdir()
    assert canonicalize_legacy_tf.main(["--village", str(village), "--translator-dir", str(before), "--apply"]) == 1
    assert "r1" in capsys.readouterr().err
    assert list((village / "terraform" / "geni").iterdir()) == []


def test_canonicalize_legacy_tf_warns_that_it_goes(tmp_path: Path) -> None:
    village = tmp_path / "Обломовка"
    (village / "terraform" / "geni").mkdir(parents=True)
    translated = tmp_path / "out"
    translated.mkdir()
    with pytest.warns(DeprecationWarning, match=r"canonicalize-legacy-tf .*0\.2"):
        canonicalize_legacy_tf.main(["--village", str(village), "--translator-dir", str(translated)])
