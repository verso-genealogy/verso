"""The Geni target layer (`geni.py`): its calls, and its load against the folds — on the toy, whose folds are the
core's neutral calls."""
from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from tests.core.test_folds_load import FIXTURE
from verso.core.folds import FoldError, FoldErrors
from verso.core.folds.load import read_folds
from verso.core.targets.geni import GeniProfile
from verso.core.targets.geni.layer import KNOWN, geni, load_geni_layer, set_fields

HEAD = "from verso.core.targets.geni import GeniProfile\nfrom verso.core.targets.geni.layer import KNOWN, geni, geni_union\n"


@pytest.fixture
def village(toy_workspace: Path) -> Path:
    target = toy_workspace / FIXTURE.name
    shutil.copytree(FIXTURE, target)
    return target


def _load(village: Path, body: str):
    (village / "geni.py").write_text(HEAD + body, encoding="utf-8")
    folds, errors = read_folds(village)
    assert errors == []
    return load_geni_layer(village, folds)


def test_layer_keeps_the_order_and_the_known_marker(village: Path):
    layer = _load(village, 'geni("agafja", legacy=["b", "a"], keeper="a", moved=True,\n'
                           '     additional_info=[GeniProfile(projects=["data.x"]), KNOWN])\n'
                           'geni("foma_lukich", legacy=["c"])\n'
                           'geni_union("u", union_names=["x_and_y"])\n')
    assert [e.person for e in layer.entries] == ["agafja", "foma_lukich"]
    first = layer.entries[0]
    assert first.legacy == ("b", "a") and first.keeper == "a" and first.moved and first.additional_info[1] is KNOWN
    assert first.site is not None and (first.site.path, first.site.line) == ("geni.py", 3)
    assert layer.unions[0].union_names == ("x_and_y",) and "geni_union" in layer.text


def test_layer_refuses_what_the_folds_do_not_hold(village: Path):
    with pytest.raises(FoldErrors) as caught:
        _load(village, 'geni("nobody", legacy=["a"])\n'
                       'geni("agafja", legacy=["a"], keeper="z")\n'
                       'geni("agafja", legacy=["q"])\n'
                       'geni_union("u", union_names=["n"])\ngeni_union("u", union_names=["m"])\n')
    found = [str(e) for e in caught.value.errors]
    assert found == [
        "geni.py:3: geni(nobody): no such person in persons/",
        "geni.py:4: a is already in geni(nobody)",
        "geni.py:4: keeper z: not among legacy",
        "geni.py:5: geni(agafja) is already written at geni.py:4",
        "geni.py:7: geni_union(u) is already written at geni.py:6"]


def test_a_union_name_in_two_folds_is_a_warning(village: Path):
    layer = _load(village, 'geni_union("u", union_names=["n"])\ngeni_union("v", union_names=["n"])\n')
    assert layer.warnings == ("n is in two union folds, u and v: the later wins",)


@pytest.mark.usefixtures("toy_workspace")
def test_raw_profiles_carry_only_what_geni_alone_reads():
    assert set_fields(GeniProfile(projects=["data.x"], about="a")) == ["projects", "about"]
    with pytest.raises(FoldError, match="belongs in persons/"):
        geni("x", override=GeniProfile(first_name="Анна"))
    with pytest.raises(FoldError, match="no target reads it"):
        geni("x", additional_info=[GeniProfile(source_date="1890")])
    with pytest.raises(FoldError, match="KNOWN once"):
        geni("x", additional_info=[KNOWN, KNOWN])
    with pytest.raises(FoldError, match="list of strings"):
        geni("x", legacy="a")  # type: ignore[arg-type]
