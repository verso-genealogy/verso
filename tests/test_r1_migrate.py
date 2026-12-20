"""`verso r1-migrate`: one batch of `moved` carrying a village's state from its labels to its records' ids. Заманиловка
(`tests/ru/folds_fixture.py`, invented: its people, numbers and archive are made up), its res_name tree written by
`verso generate-tf`, and a state invented from that tree: every resource it declares, one instance each."""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import uuid
from collections.abc import Generator, Iterable
from contextlib import contextmanager
from pathlib import Path
from typing import Any

import pytest

from tests.ru import folds_fixture
from verso.core.targets.geni import address
from verso.ru.cli import generate_tf, r1_migrate
from verso.ru.consolidation.verify_plan import check_plan

_GENI = (folds_fixture.RU / "new" / "geni.py").read_text(encoding="utf-8")
_PIN = _GENI.replace("     moved=True,\n", '     moved=True, lifecycle_ignore_changes=["projects"],\n')
_FOMA = "geni_profile.foma_lukich_brjukvin"
_FATHER_LABEL = "geni_profile._1850_03_04_foma_lukich_brjukvin_mk_births_7_father"
_GROOM_LABEL = "geni_profile._1849_01_20_foma_lukich_brjukvin_mk_marriages_3_groom"
_FATHER = "r1:Заманиловка/12-3-46/1850/birth/m7/father"
_UNION = "geni_union.foma_lukich_brjukvin_and_agafija_petrovna_brjukvina"
_UNION_KEY = "r1:Заманиловка/12-3-45/1849/marriage/3#couple"
_UNION_SOURCES = f"{_UNION_KEY};r1:Заманиловка/12-3-46/1850/birth/m7#parents"
_HEADER = re.compile(r'^resource "(geni_[a-z_]+)" "([^"]+)" \{$', re.M)
_MOVED = re.compile(r"^moved \{\n  from = (?P<frm>.+)\n  to   = (?P<to>.+)\n\}$", re.M)
_DATA = {"mode": "data", "type": "geni_project", "name": "zamanilovka", "instances": [{"attributes": {}}]}


@pytest.fixture(autouse=True)
def _no_fmt(monkeypatch: pytest.MonkeyPatch) -> None:
    def unformatted(_directory: Path) -> None:
        return None
    monkeypatch.setattr(generate_tf, "_terraform_fmt", unformatted)


@contextmanager
def _zamanilovka(tmp_path: Path, geni: str = _GENI) -> Generator[Path]:
    """Заманиловка with its folds, its res_name tree written where the village keeps it."""
    with folds_fixture.village(tmp_path / "village") as v:
        (v / "geni.py").write_text(geni, encoding="utf-8")
        assert generate_tf.main(["--village", str(v)]) == 0
        yield v


def _geni_dir(v: Path) -> Path:
    return v / "terraform" / "geni"


def _labels(v: Path) -> list[str]:
    """Every resource the village's tree declares, as `<type>.<label>`."""
    return [f"{rtype}.{label}" for path in sorted(_geni_dir(v).glob("*.tf"))
            for rtype, label in _HEADER.findall(path.read_text(encoding="utf-8"))]


def _state(addresses: Iterable[str], *, data: bool = True) -> dict[str, Any]:
    """A state of one instance an address (`<type>.<label>` or `<type>.<label>["<key>"]`)."""
    resources: dict[tuple[str, str], dict[str, Any]] = {}
    for text in addresses:
        a = address.parse(text)
        held = resources.setdefault((a.rtype, a.label), {"mode": "managed", "type": a.rtype, "name": a.label,
                                                         "instances": []})
        held["instances"].append({"attributes": {"id": f"x-{len(resources)}"}}
                                 | ({} if a.key is None else {"index_key": a.key}))
    return {"version": 4, "resources": [*resources.values(), *([_DATA] if data else [])]}


def _settled(v: Path) -> dict[str, Any]:
    """The state of the tree applied: every resource it declares (the folds' sources moved and removed long ago)."""
    return _state(_labels(v))


def _run(v: Path, state: dict[str, Any], tmp_path: Path, *more: str) -> int:
    path = tmp_path / "state.json"
    path.write_text(json.dumps(state, ensure_ascii=False), encoding="utf-8")
    return r1_migrate.main(["--village", str(v), "--state", str(path), *more])


def _moves(text: str) -> list[tuple[str, str]]:
    return [(m["frm"], m["to"]) for m in _MOVED.finditer(text)]


def _follow(moves: Iterable[tuple[str, str]], start: str) -> str:
    """Where Terraform takes an address of the state along `moves` (a chain is followed to its end)."""
    to = dict(moves)
    at, seen = start, {start}
    while at in to and to[at] not in seen:
        at = to[at]
        seen.add(at)
    return at


_LOCAL = re.compile(r"^  geni_(profile|union|document)_\S+ = \{\n(.*?)^  \}$", re.M | re.S)
_ENTRY = re.compile(r'^    ("(?:[^"\\]|\\.)*") = \{$', re.M)


def _keyed(v: Path) -> tuple[set[str], list[tuple[str, str]]]:
    """The keyed tree `verso generate-tf` writes after the migration: the address of every instance it declares, and
    every `moved` of its files but the batch."""
    assert generate_tf.main(["--village", str(v)]) == 0
    instances: set[str] = set()
    moves: list[tuple[str, str]] = []
    for path in sorted(_geni_dir(v).glob("*.tf")):
        text = path.read_text(encoding="utf-8")
        if path.name != r1_migrate.MOVED_FILE:
            moves += _moves(text)
        for local in _LOCAL.finditer(text):
            rtype = f"geni_{local.group(1)}"
            instances |= {address.render(rtype, address.parse(f"{rtype}.x[{lit}]").key or "")
                          for lit in _ENTRY.findall(local.group(2))}
        instances |= {f"{rtype}.{label}" for rtype, label in _HEADER.findall(text)}
    return instances, moves


# --- the batch ----------------------------------------------------------------------------------------------------

def test_every_resource_moves_in_one_batch(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    with _zamanilovka(tmp_path) as v:
        state = _settled(v)
        assert _run(v, state, tmp_path, "--write") == 0
        rows = [line.split("\t") for line in capsys.readouterr().out.splitlines()]
        geni = _geni_dir(v)
        batch = _moves((geni / r1_migrate.MOVED_FILE).read_text(encoding="utf-8"))
        assert sorted(f for f, _ in batch) == sorted(_labels(v)) == sorted(old for old, _ in rows)
        assert batch == sorted(batch)
        assert [line.split("\t") for line in (geni / r1_migrate.MAP_FILE).read_text(encoding="utf-8").splitlines()] \
            == rows
        assert sorted(p.name for p in geni.glob("_moved_*.tf")) == [r1_migrate.MOVED_FILE]
        assert 'addresses = "r1"' in (v / "village.toml").read_text(encoding="utf-8")
        instances, generated = _keyed(v)
    everything = [*generated, *batch]
    for old, new in rows:
        assert _follow(everything, old) == new
        assert new in instances, new
    assert len({new for _, new in rows}) == len(rows)
    assert ("geni_profile.foma_lukich_brjukvin", 'geni_profile.p["foma_lukich_brjukvin"]') in map(tuple, rows)


def test_a_pending_moved_is_followed_to_its_end(tmp_path: Path):
    # The fold is not applied yet: the state holds the keeper under its record's label, the config moves it to the
    # canonical. The keeper moves to the person's key (chained through the generator's own moved from its persona).
    with _zamanilovka(tmp_path) as v:
        state = _state([*(a for a in _labels(v) if a != _FOMA), _FATHER_LABEL])
        assert _run(v, state, tmp_path, "--write") == 0
        batch = _moves((_geni_dir(v) / r1_migrate.MOVED_FILE).read_text(encoding="utf-8"))
        _, generated = _keyed(v)
    assert dict(batch)[_FATHER_LABEL] == address.render("geni_profile", _FATHER)
    assert _follow([*generated, *batch], _FATHER_LABEL) == 'geni_profile.p["foma_lukich_brjukvin"]'
    targets = [to for _, to in [*generated, *batch]]
    assert len(targets) == len(set(targets))                    # no two moved into one address


def test_a_state_address_without_a_pair_is_refused(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    gone = "geni_profile._1850_03_04_nobody_mk_births_9_child"
    with _zamanilovka(tmp_path) as v:
        assert _run(v, _state([*_labels(v), gone]), tmp_path, "--write") == 1
        assert not (_geni_dir(v) / r1_migrate.MOVED_FILE).exists()
        assert (_geni_dir(v) / "_moved_consolidated_profiles.tf").exists()
    err = capsys.readouterr().err
    assert gone in err
    assert capsys.readouterr().out == ""


def test_two_state_addresses_into_one_are_refused(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    # The canonical and its keeper both in the state: both would move to the person's key.
    with _zamanilovka(tmp_path) as v:
        assert _run(v, _state([*_labels(v), _FATHER_LABEL]), tmp_path) == 1
    err = capsys.readouterr().err
    assert 'geni_profile.p["foma_lukich_brjukvin"]' in err and _FATHER_LABEL in err and _FOMA in err


def test_a_data_source_moves_nowhere(tmp_path: Path):
    with _zamanilovka(tmp_path) as v:
        migration = r1_migrate.migrate(v, _settled(v))
    assert migration.refusals == []
    assert not any("data." in f or "geni_project" in f for f, _ in migration.moves)


def test_a_pending_removed_of_a_state_address_is_refused(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    with _zamanilovka(tmp_path) as v:
        assert _run(v, _state([*_labels(v), _GROOM_LABEL]), tmp_path) == 1
    err = capsys.readouterr().err
    assert _GROOM_LABEL in err


def test_a_key_the_tree_cannot_build_is_refused(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    # The person's two mentions given to two persons: the canonical is reached by both — no key.
    with _zamanilovka(tmp_path) as v:
        persons = v / "persons" / "brjukvin.py"
        text = persons.read_text(encoding="utf-8")
        persons.write_text(text.replace(
            '       mention("r1:Заманиловка/12-3-46/1850/birth/m7/father", "foma_lukich_brjukvin"),\n', "") +
            '\nperson("foma_brjukvin_2",\n       mention("r1:Заманиловка/12-3-46/1850/birth/m7/father", '
            '"foma_lukich_brjukvin"))\n', encoding="utf-8")
        assert _run(v, _settled(v), tmp_path, "--write") == 1
        assert not (_geni_dir(v) / r1_migrate.MOVED_FILE).exists()
    assert "r1:Заманиловка/12-3-46/1850/birth/m7/father" in capsys.readouterr().err


def test_a_village_that_does_not_load_is_refused(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    with _zamanilovka(tmp_path) as v:
        state = _settled(v)
        (v / "1850" / "zamanilovka_broken_1850.py").write_text("from verso.ru.dsl import nothing_of_the_kind\n",
                                                               encoding="utf-8")
        assert _run(v, state, tmp_path, "--write") == 1
        assert not (_geni_dir(v) / r1_migrate.MOVED_FILE).exists()
    assert "zamanilovka_broken_1850.py" in capsys.readouterr().err


_MANAGED = '''\
# Нил и Анна: союз, который держат вручную.
resource "geni_union" "nil_and_anna_managed" {
  partners = [
    geni_profile._1850_00_00_nil_ignatevich_brjukvin_rs_4_1_family_member.id,
    "profile-1001",
  ]
  children = [
    geni_profile.foma_lukich_brjukvin.id,
  ]
}
'''


def test_managed_unions_are_keyed_and_moved(tmp_path: Path):
    with _zamanilovka(tmp_path, _PIN) as v:
        (_geni_dir(v) / "managed.tf").write_text(_MANAGED, encoding="utf-8")
        assert r1_migrate.migrate(v, _settled(v)).refusals == []
        state = _settled(v)
        assert "geni_union.nil_and_anna_managed" in _labels(v)
        assert _run(v, state, tmp_path, "--write") == 0
        managed = (_geni_dir(v) / "managed.tf").read_text(encoding="utf-8")
        batch = dict(_moves((_geni_dir(v) / r1_migrate.MOVED_FILE).read_text(encoding="utf-8")))
        instances, _ = _keyed(v)
    key = "nil_and_anna_managed#managed"
    assert batch["geni_union.nil_and_anna_managed"] == address.render("geni_union", key)
    assert managed.startswith("locals {\n  geni_union_managed = {\n")
    assert f"    {address.hcl_string(key)} = {{" in managed
    assert 'geni_profile.p["r1:Заманиловка/12-3-47/1850/household/4/member1"].id,' in managed
    assert f"{address.pinned('foma_lukich_brjukvin')}.id," in managed          # a pinned profile's own resource
    assert '"profile-1001",' in managed and "# Нил и Анна" in managed
    assert address.render("geni_union", key) in instances


def test_a_pinned_profile_ends_at_its_own_resource(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    with _zamanilovka(tmp_path, _PIN) as v:
        assert _run(v, _settled(v), tmp_path, "--write") == 0
        rows = dict(line.split("\t") for line in capsys.readouterr().out.splitlines())
    assert rows[_FOMA] == address.pinned("foma_lukich_brjukvin")


@pytest.mark.parametrize("pending", [False, True], ids=["settled", "pending"])
def test_the_reverse_batch_gives_the_old_addresses_back(tmp_path: Path, capsys: pytest.CaptureFixture[str],
                                                        pending: bool):
    # Applied to the migrated state beside the config's commit reverted (its `_moved_*.tf` back), the batch back
    # takes every address where it was — where the config takes it on (a pending moved).
    with _zamanilovka(tmp_path, _PIN) as v:
        state = _state([*(a for a in _labels(v) if a != _FOMA), _FATHER_LABEL]) if pending else _settled(v)
        before = {p.name: p.read_text(encoding="utf-8") for p in _geni_dir(v).glob("_moved_*.tf")}
        assert _run(v, state, tmp_path, "--write") == 0
        rows = [line.split("\t") for line in capsys.readouterr().out.splitlines()]
        back = _moves((_geni_dir(v) / r1_migrate.REVERSE_FILE).read_text(encoding="utf-8"))
    config = [m for text in before.values() for m in _moves(text)]
    reverted = [*config, *back]
    targets = [to for _, to in reverted]
    assert len(targets) == len(set(targets))
    olds = {old for old, _ in rows}
    for old, new in rows:
        assert _follow(reverted, new) == _follow(config, old)
    assert olds == {a for a in _state_addresses(state)}


def _state_addresses(state: dict[str, Any]) -> list[str]:
    return [f"{r['type']}.{r['name']}" for r in state["resources"] if r["mode"] == "managed"]


# --- the pins -----------------------------------------------------------------------------------------------------

def test_a_union_of_two_sources_is_pinned_and_a_second_write_is_the_same(tmp_path: Path):
    with _zamanilovka(tmp_path) as v:
        state = _settled(v)
        assert _run(v, state, tmp_path, "--write") == 0
        written = {p.relative_to(v).as_posix(): p.read_bytes() for p in v.rglob("*") if p.is_file()}
        pins = (_geni_dir(v) / "union_keys.tsv").read_text(encoding="utf-8")
        assert _run(v, state, tmp_path, "--write") == 0
        assert {p.relative_to(v).as_posix(): p.read_bytes() for p in v.rglob("*") if p.is_file()} == written
        assert generate_tf.main(["--village", str(v)]) == 0
        after = {p.relative_to(v).as_posix(): p.read_bytes() for p in v.rglob("*") if p.is_file()}
        assert _run(v, state, tmp_path, "--write") == 0
        assert {p.relative_to(v).as_posix(): p.read_bytes() for p in v.rglob("*") if p.is_file()} == after
    lines = [line for line in pins.splitlines() if not line.startswith("#")]
    assert lines == [f"{_UNION_KEY}\t{_UNION_SOURCES}"]
    assert pins.startswith("# ")


def test_a_pin_already_written_wins():
    key, sources = "r1:V/1/1850/birth/m3#parents", ("r1:V/1/1850/birth/m3#parents", "r1:V/1/1850/birth/m9#parents")
    kept = f"{key}\t{sources[0]}\n"
    assert r1_migrate.pins([(key, sources)], {key: (sources[0],)}, kept) == (None, [])
    text, refused = r1_migrate.pins([(key, sources)], {"r1:V/1/1850/birth/m9#parents": (sources[1],)}, "x")
    assert text is None
    assert [r.kind for r in refused] == ["pin_conflict"]
    assert key in refused[0].text and "m9#parents" in refused[0].text
    text, refused = r1_migrate.pins([(key, sources), ("r1:V/1/1849/marriage/1#couple", ("a", "b"))], {},
                                    "# kept\nr1:Other#x\tr1:Other#x;r1:Other#y")
    assert refused == []
    assert text == ("# kept\nr1:Other#x\tr1:Other#x;r1:Other#y\n"
                    "r1:V/1/1849/marriage/1#couple\ta;b\n"
                    f"{key}\t{';'.join(sources)}\n")


_DEATH = '''\
from verso.ru.dsl import Gender, Month, Relationship, death, death_month, death_records, person, relative

# An invented book: the people, the days, the numbers and the archive are made up.
zamanilovka_deaths_1895 = death_records(
    "ГА Глуповской области", "12", "3", "44", "Заманиловка", "Никольская", 1895,
    *death_month(Month.MARCH,
                 death(1, Gender.MALE, 2, 4,
                       deceased=person("Фома", "Лукин", "Брюквин"), age=67,
                       relatives=[relative(person("Агафья", "Петрова", "Брюквина"), Relationship.WIFE)])),
)
'''
_DEATH_ID = "r1:Заманиловка/12-3-44/1895/death/m1"


def _union_entry(v: Path, key: str) -> str:
    text = (_geni_dir(v) / "consolidated_unions.tf").read_text(encoding="utf-8")
    entry = re.search(rf"^    {re.escape(address.hcl_string(key))} = \{{\n.*?^    \}}$", text, re.M | re.S)
    assert entry is not None, text
    return entry.group(0)


def test_a_source_of_a_smaller_key_joining_a_pinned_union_moves_no_key(tmp_path: Path):
    # After the migration a death of 1895 in a book of a smaller fund joins the couple's union: unpinned its key would
    # be the smallest of the sources', the death's; pinned, the union keeps the migration's key and its body.
    with _zamanilovka(tmp_path) as v:
        assert _run(v, _settled(v), tmp_path, "--write") == 0
        assert generate_tf.main(["--village", str(v)]) == 0
        before = _union_entry(v, _UNION_KEY)
        (v / "1895").mkdir()
        (v / "1895" / "zamanilovka_deaths_1895.py").write_text(_DEATH, encoding="utf-8")
        persons = v / "persons" / "brjukvin.py"
        text = persons.read_text(encoding="utf-8")
        text = text.replace('       mention("r1:Заманиловка/12-3-46/1850/birth/m7/father", "foma_lukich_brjukvin"),\n',
                            '       mention("r1:Заманиловка/12-3-46/1850/birth/m7/father", "foma_lukich_brjukvin"),\n'
                            f'       mention("{_DEATH_ID}/deceased", "foma_lukich_brjukvin"),\n')
        text = text.replace('       mention("r1:Заманиловка/12-3-46/1850/birth/m7/mother", "agafija_petrovna_brjukvina"),\n',
                            '       mention("r1:Заманиловка/12-3-46/1850/birth/m7/mother", "agafija_petrovna_brjukvina"),\n'
                            f'       mention("{_DEATH_ID}/relative1", "agafija_petrovna_brjukvina"),\n')
        persons.write_text(text, encoding="utf-8")
        geni = _GENI.replace('             "_1850_03_04_foma_lukich_brjukvin_mk_births_7_father"],',
                             '             "_1850_03_04_foma_lukich_brjukvin_mk_births_7_father",\n'
                             '             "_1895_03_02_foma_lukich_brjukvin_mk_deaths_1_deceased"],')
        geni = geni.replace('             "_1850_03_04_agafija_petrovna_brjukvina_mk_births_7_mother"])',
                            '             "_1850_03_04_agafija_petrovna_brjukvina_mk_births_7_mother",\n'
                            '             "_1895_03_02_agafija_petrovna_brjukvina_mk_deaths_1_relative"])')
        geni = geni.replace('                        "foma_lukich_brjukvin_and_agafija_petrovna_brjukvina_7_1850"],',
                            '                        "foma_lukich_brjukvin_and_agafija_petrovna_brjukvina_7_1850",\n'
                            '                        "foma_lukich_brjukvin_and_agafija_petrovna_brjukvina_d1_1895"],')
        assert geni.count("1895") == 3
        (v / "geni.py").write_text(geni, encoding="utf-8")
        assert generate_tf.main(["--village", str(v)]) == 0
        after = _union_entry(v, _UNION_KEY)
        pins = _geni_dir(v) / "union_keys.tsv"
        pins.unlink()
        assert generate_tf.main(["--village", str(v)]) == 0
        unpinned = (_geni_dir(v) / "consolidated_unions.tf").read_text(encoding="utf-8")
    assert after == before
    assert address.hcl_string(_UNION_KEY) not in unpinned
    assert f'"{_DEATH_ID}#deceased_relative" = {{' in unpinned


# --- village.toml -------------------------------------------------------------------------------------------------

@pytest.mark.parametrize(("before", "after"), [
    ("", 'schema = 1\n\n[geni]\naddresses = "r1"\n'),
    ("schema = 1\n", 'schema = 1\n\n[geni]\naddresses = "r1"\n'),
    ('schema = 1\n[geni]\nprojects = ["x"]\n', 'schema = 1\n[geni]\naddresses = "r1"\nprojects = ["x"]\n'),
    ('[geni]\naddresses = "res_name"\n', '[geni]\naddresses = "r1"\n'),
    ('[geni]\naddresses = "r1"\n', '[geni]\naddresses = "r1"\n'),
])
def test_switch_on(before: str, after: str):
    assert r1_migrate.switch_on(before) == after


# --- terraform ----------------------------------------------------------------------------------------------------

_TERRAFORM = shutil.which("terraform")
_PROVIDER = os.environ.get("VERSO_TERRAFORM_PROVIDER")
_PROVIDERS = '''\
terraform {
  required_providers {
    geni = {
      source  = "dmalch/genealogy"
      version = "0.26.8"
    }
  }
}
provider "geni" {
  access_token    = "not-a-token"
  use_sandbox_env = true
}
'''
_PROVIDER_ADDRESS = 'provider["registry.terraform.io/dmalch/genealogy"]'


def _tf(directory: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run([str(_TERRAFORM), f"-chdir={directory}", *args], capture_output=True, text=True,
                          env={**os.environ, "TF_IN_AUTOMATION": "1"})


def _workdir(source: Path, into: Path, *, also: Iterable[Path] = ()) -> Path:
    """A copy of a tree's `.tf` (and `also`) beside a provider block, initialized offline; the project a data source
    reads on Geni written as its id."""
    shutil.rmtree(into, ignore_errors=True)
    into.mkdir(parents=True)
    for path in [*source.glob("*.tf"), *also]:
        text = path.read_text(encoding="utf-8").replace("data.geni_project.zamanilovka.id", '"project-1"')
        (into / path.name).write_text(text, encoding="utf-8")
    (into / "providers.tf").write_text(_PROVIDERS, encoding="utf-8")
    init = ["init", "-backend=false", "-input=false"]
    if _PROVIDER != "registry":
        init.append(f"-plugin-dir={_PROVIDER}")
    done = _tf(into, *init)
    assert done.returncode == 0, done.stdout + done.stderr
    return into


def _plan(directory: Path) -> dict[str, Any]:
    done = _tf(directory, "plan", "-refresh=false", "-input=false", "-lock=false", "-no-color", "-out=p.bin")
    assert done.returncode == 0, done.stdout + done.stderr
    shown = _tf(directory, "show", "-json", "p.bin")
    assert shown.returncode == 0, shown.stderr
    return json.loads(shown.stdout)


_COMPUTED = {"id": "x", "guid": "g", "created_at": "t", "updated_at": "t", "url": "u", "unions": [], "deleted": False,
             "labels": [], "profiles": [], "content_type": "image/jpeg"}


def _fill(after: Any, unknown: Any, path: str = "") -> Any:
    """A planned value with what is known only after apply invented."""
    if unknown is True:
        leaf = path.rsplit(".", 1)[-1]
        return f"fake-{uuid.uuid4().hex[:8]}" if leaf == "id" else _COMPUTED.get(leaf)
    if isinstance(unknown, dict):
        out = dict(after or {})
        for k, u in unknown.items():
            out[k] = _fill((after or {}).get(k), u, f"{path}.{k}")
        return out
    if isinstance(unknown, list) and isinstance(after, list):
        return [] if any(unknown) else after
    return after


def _settle(directory: Path) -> dict[str, Any]:
    """A state the tree plans no change over: its plan's values, the unknown invented, again until nothing moves."""
    instances: dict[tuple[str, str, Any], Any] = {}
    for _ in range(4):
        state = _tfstate(instances)
        (directory / "terraform.tfstate").write_text(json.dumps(state, ensure_ascii=False), encoding="utf-8")
        plan = _plan(directory)
        changed = [c for c in plan.get("resource_changes", []) if c["mode"] == "managed"
                   and c["change"]["actions"] != ["no-op"]]
        if not changed:
            return state
        for c in changed:
            instances[(c["type"], c["name"], c.get("index"))] = _fill(c["change"]["after"],
                                                                       c["change"]["after_unknown"])
    raise AssertionError("the state did not settle")


def _tfstate(instances: dict[tuple[str, str, Any], Any]) -> dict[str, Any]:
    by: dict[tuple[str, str], dict[str, Any]] = {}
    for (rtype, name, index), attrs in instances.items():
        held = by.setdefault((rtype, name), {"mode": "managed", "type": rtype, "name": name,
                                             "provider": _PROVIDER_ADDRESS, "instances": []})
        held["instances"].append({"schema_version": 1 if rtype == "geni_profile" else 0, "attributes": attrs,
                                  "sensitive_attributes": []} | ({} if index is None else {"index_key": index}))
    return {"version": 4, "terraform_version": "1.17.0", "serial": 1, "lineage": str(uuid.uuid4()), "outputs": {},
            "resources": list(by.values())}


def _moved_state(state: dict[str, Any], rows: dict[str, str]) -> dict[str, Any]:
    """`state` with every instance at the address the map moves it to."""
    instances: dict[tuple[str, str, Any], Any] = {}
    for resource in state["resources"]:
        for instance in resource["instances"]:
            old = f"{resource['type']}.{resource['name']}"
            new = address.parse(rows[old])
            instances[(new.rtype, new.label, new.key)] = instance["attributes"]
    return _tfstate(instances)


@pytest.mark.skipif(_TERRAFORM is None or not _PROVIDER,
                    reason="terraform plan needs terraform on PATH and VERSO_TERRAFORM_PROVIDER")
def test_the_migration_plans_moves_alone_and_back(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    """`terraform plan -refresh=false` (0.26.8 offline, a fake token, no apply) of Заманиловка with a pinned profile
    and a hand-written union: the res_name tree settled over an invented state; the keyed tree with the batch over it
    plans moves alone (`verify-plan --moves-only` passes); the res_name tree with the batch back over the moved state
    plans moves alone back to the labels."""
    with _zamanilovka(tmp_path, _PIN) as v:
        geni = _geni_dir(v)
        (geni / "managed.tf").write_text(_MANAGED, encoding="utf-8")
        before = _workdir(geni, tmp_path / "tf" / "res_name")
        state = _settle(before)
        reverted = tmp_path / "reverted"
        shutil.copytree(geni, reverted)
        assert _run(v, state, tmp_path, "--write") == 0
        rows = dict(line.split("\t") for line in capsys.readouterr().out.splitlines())
        assert generate_tf.main(["--village", str(v)]) == 0
        after = _workdir(geni, tmp_path / "tf" / "r1")
        (after / "terraform.tfstate").write_text(json.dumps(state, ensure_ascii=False), encoding="utf-8")
        plan = _plan(after)
        back = geni / r1_migrate.REVERSE_FILE
    moved = [c for c in plan["resource_changes"] if c.get("previous_address")]
    assert {c["change"]["actions"][0] for c in plan["resource_changes"] if c["mode"] == "managed"} == {"no-op"}
    assert len(moved) == len(rows)
    assert check_plan(plan, moves_only=True) == []
    rollback = _workdir(reverted, tmp_path / "tf" / "back")
    shutil.copy(back, rollback / "_moved_r1_reverse.tf")
    (rollback / "terraform.tfstate").write_text(json.dumps(_moved_state(state, rows), ensure_ascii=False),
                                                encoding="utf-8")
    plan = _plan(rollback)
    assert {c["change"]["actions"][0] for c in plan["resource_changes"] if c["mode"] == "managed"} == {"no-op"}
    assert {c["previous_address"] for c in plan["resource_changes"] if c.get("previous_address")} == \
        set(rows.values())
    assert check_plan(plan, moves_only=True) == []


# --- a migration already written, a state already keyed, what the command does not read ------------------------

_CHILD = "geni_profile._1850_03_04_savva_fomich_brjukvin_mk_births_7_child"


def test_a_second_write_whose_map_differs_is_refused(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    # The batch back is written against the res_name config, which the first write removed: a second run that would
    # move more (or else) than the map written cannot write its way back, so it is refused, the files left as they are.
    with _zamanilovka(tmp_path) as v:
        labels = _labels(v)
        assert _CHILD in labels
        assert _run(v, _state([a for a in labels if a != _CHILD]), tmp_path, "--write") == 0
        written = {p.relative_to(v).as_posix(): p.read_bytes() for p in v.rglob("*") if p.is_file()}
        capsys.readouterr()
        assert _run(v, _state(labels), tmp_path, "--write") == 1
        assert {p.relative_to(v).as_posix(): p.read_bytes() for p in v.rglob("*") if p.is_file()} == written
    err = capsys.readouterr().err
    assert _CHILD in err and r1_migrate.MAP_FILE in err


def test_a_state_already_keyed_is_refused_as_migrated(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    with _zamanilovka(tmp_path, _PIN) as v:
        assert _run(v, _settled(v), tmp_path, "--write") == 0
        rows = [line.split("\t") for line in capsys.readouterr().out.splitlines()]
        assert generate_tf.main(["--village", str(v)]) == 0
        keyed = _state([new for _, new in rows])
        capsys.readouterr()
        assert _run(v, keyed, tmp_path) == 1
    err = capsys.readouterr().err
    # A pinned profile ends at its own resource, `geni_profile.pinned_<hash>`: a form of the keyed tree too.
    pinned = [new for _, new in rows if new.startswith("geni_profile.pinned_")]
    assert pinned
    assert str(r1_migrate.t("cli.r1_migrate.already", count=len(rows))) in err
    assert str(r1_migrate.t("cli.r1_migrate.class.chain")) not in err


def test_a_resource_of_a_module_is_refused(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    with _zamanilovka(tmp_path) as v:
        state = _settled(v)
        for resource in state["resources"]:
            if resource["name"] == "agafija_petrovna_brjukvina":
                resource["module"] = "module.old"
        migration = r1_migrate.migrate(v, state)
    assert [r.kind for r in migration.refusals] == ["unpaired"]
    assert "module.old" in migration.refusals[0].text
    assert not any("agafija_petrovna_brjukvina" in old for old, _ in migration.rows)


def test_a_block_of_a_module_in_the_config_is_refused_not_raised(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    with _zamanilovka(tmp_path) as v:
        (_geni_dir(v) / "_moved_manual_profiles.tf").write_text(
            "removed {\n  from = module.old\n  lifecycle {\n    destroy = false\n  }\n}\n", encoding="utf-8")
        assert _run(v, _settled(v), tmp_path) == 1
    err = capsys.readouterr().err
    assert "_moved_manual_profiles.tf" in err and "module.old" in err


def test_the_keeper_pin_warnings_are_said(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    # The fold's keeper changed since the migration was written: the keyed tree's generator warns, and so does the
    # command, beside its refusal.
    keeper = '     keeper="_1850_03_04_foma_lukich_brjukvin_mk_births_7_father",\n'
    assert keeper in _GENI
    with _zamanilovka(tmp_path) as v:
        state = _written_state(tmp_path, _settled(v))
        assert r1_migrate.main(["--village", str(v), "--state", str(state), "--write"]) == 0
        assert generate_tf.main(["--village", str(v)]) == 0
        (v / "geni.py").write_text(_GENI.replace(keeper, ""), encoding="utf-8")
        capsys.readouterr()
        # The fold's moved would now come from the groom, and the canonical go where the keeper's persona is released.
        assert r1_migrate.main(["--village", str(v), "--state", str(state)]) == 1
    err = capsys.readouterr().err
    assert "keeper-pin" in err
    assert str(r1_migrate.t("cli.r1_migrate.pending_removed", address=_FOMA)) in err


def _written_state(tmp_path: Path, state: dict[str, Any]) -> Path:
    path = tmp_path / "state.json"
    path.write_text(json.dumps(state, ensure_ascii=False), encoding="utf-8")
    return path


def test_a_union_of_two_records_by_coincidence_is_to_be_pinned_by_hand(tmp_path: Path,
                                                                     capsys: pytest.CaptureFixture[str]):
    from tests.test_geni_keys import _oblomovka
    with _oblomovka(tmp_path) as v:
        (v / "terraform" / "geni" / "union_keys.tsv").unlink()
        assert _run(v, _state([]), tmp_path) == 1
    err = capsys.readouterr().err
    assert "union_keys.tsv" in err and ("by hand" in err or "вручную" in err)


@pytest.mark.parametrize("lost", [r1_migrate.REVERSE_FILE, r1_migrate.MAP_FILE])
def test_a_migration_written_by_half_is_refused(tmp_path: Path, capsys: pytest.CaptureFixture[str], lost: str):
    # The batch back cannot be rebuilt once the res_name config is gone, and the map without it (or it without the
    # map) is no migration to run again over: one refusal, the files left as they are.
    with _zamanilovka(tmp_path) as v:
        state = _settled(v)
        assert _run(v, state, tmp_path, "--write") == 0
        (_geni_dir(v) / lost).unlink()
        written = {p.relative_to(v).as_posix(): p.read_bytes() for p in v.rglob("*") if p.is_file()}
        capsys.readouterr()
        assert _run(v, state, tmp_path, "--write") == 1
        assert {p.relative_to(v).as_posix(): p.read_bytes() for p in v.rglob("*") if p.is_file()} == written
        migration = r1_migrate.migrate(v, state)
    assert [r.kind for r in migration.refusals] == ["half_written"]
    assert lost in capsys.readouterr().err


def test_a_state_keyed_by_pinned_profiles_alone_is_refused_as_migrated(tmp_path: Path):
    # `geni_profile.pinned_<hash>` is a form of the keyed tree alone.
    with _zamanilovka(tmp_path) as v:
        labels = [a for a in _labels(v) if a != _FOMA]
        migration = r1_migrate.migrate(v, _state([*labels, address.pinned("foma_lukich_brjukvin")]))
    assert [r.kind for r in migration.refusals] == ["already"]
    assert migration.refusals[0].text == str(r1_migrate.t("cli.r1_migrate.already", count=1))


def test_a_legacy_stub_no_implied_names_is_refused_before_the_switch(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    """A legacy string folding a household's head stub its person names by no `implied(…)`: the keyed tree's
    generate-tf would refuse it, so the migration refuses it first, writing nothing."""
    stub = "_1850_00_00_unknown_rs_4_not_recorded_head_of_family"
    geni = _GENI.replace('''             "_1850_03_04_foma_lukich_brjukvin_mk_births_7_father"],''',
                         f'''             "_1850_03_04_foma_lukich_brjukvin_mk_births_7_father",
             "{stub}"],''').replace(f'geni("ignatij_brjukvin", legacy=["{stub}"])\n', "")
    assert geni.count(stub) == 1
    with folds_fixture.village(tmp_path / "village") as v:
        (v / "geni.py").write_text(geni, encoding="utf-8")
        persons = v / "persons" / "brjukvin.py"
        text = persons.read_text(encoding="utf-8")
        persons.write_text(text[:text.index("# Отец Нила и Фомы")], encoding="utf-8")
        assert generate_tf.main(["--village", str(v)]) == 0
        assert _run(v, _settled(v), tmp_path, "--write") == 1
        assert not (_geni_dir(v) / r1_migrate.MOVED_FILE).exists()
        assert not (v / "village.toml").exists()
    assert 'implied("r1:Заманиловка/12-3-47/1850/household/4", "head", "nil_ignatevich_brjukvin")' in \
        capsys.readouterr().err
