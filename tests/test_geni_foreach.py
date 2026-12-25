"""The tree of a village addressed by its records' ids (`[geni] addresses = "r1"`, `translator/foreach.py`): the
resources of a generated file as the locals of their types, keyed by `GeniKeys`, and `resources.tf`'s three `for_each`
blocks over them. With the switch off the tree is today's byte for byte (`tests/golden/geni`)."""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import textwrap
import warnings
from collections.abc import Generator
from contextlib import contextmanager
from pathlib import Path

import pytest

from tests.test_geni_keys import (_BIRTHS, _BOOK, _M3, _M7, GOLDEN, OBLOMOVKA, _births, _keys, _minted, _oblomovka,
                                  _persons, _village)
from tests.ru import folds_fixture
from verso.core.targets.geni import address
from verso.core.targets.geni.date import GeniDate
from verso.core.targets.geni.event import GeniEvent
from verso.core.targets.geni.profile import GeniProfile
from verso.core.targets.geni.union import GeniUnion, is_geni_id
from verso.ru.cli import generate_tf
from verso.ru.cli.generate_familio_tf import main as familio_main
from verso.ru.targets.geni.translator import foreach
from verso.ru.targets.geni.translator.keys import GenerationError
from verso.ru.targets.geni.translator.resources import _document_resource

R1 = 'schema = 1\n[geni]\naddresses = "r1"\n'
_KEYED_REF = re.compile(r'local\.profile_id\[("(?:[^"\\]|\\.)*")\]')
_LABEL_REF = re.compile(r"(?<![\w.])geni_profile\.(?!p\[)[^\s.\[]+\.id")
_TOP_LEVEL = re.compile(r"^  ([a-z_]+)\s+=", re.M)
_BLOCK = re.compile(r'^resource "(geni_[a-z_]+)" "[^"]+" \{\n(.*?)^\}', re.M | re.S)


def _generate(village: Path, out: Path, *more: str) -> int:
    return generate_tf.main(["--village", str(village), "--output-dir", str(out), *more])


@pytest.fixture
def no_fmt(monkeypatch: pytest.MonkeyPatch) -> None:
    """`generate-tf` without its best-effort `terraform fmt`, so what it writes is what the translator wrote."""
    def unformatted(_directory: Path) -> None:
        return None
    monkeypatch.setattr(generate_tf, "_terraform_fmt", unformatted)


class _Keys:
    """`GeniKeys` of a hand-written module: (file, type, label, key) of each declaration."""

    def __init__(self, declared: list[tuple[str, str, str, str]]) -> None:
        self._declared = declared

    def declared(self) -> list[tuple[str, str, str, str]]:
        return self._declared

    def ref(self, rtype: str, label: str) -> str:
        found = [k for _, t, written, k in self._declared if t == rtype and written == label]
        if not found:
            raise KeyError(label)
        return found[0]


# --- the files --------------------------------------------------------------------------------------------------

@pytest.mark.usefixtures("no_fmt")
def test_r1_mode_emits_locals_and_one_resource(tmp_path: Path):
    with _oblomovka(tmp_path) as v:
        (v / "village.toml").write_text(R1, encoding="utf-8")
        assert _generate(v, tmp_path / "out") == 0
    files = {p.name: p.read_text(encoding="utf-8") for p in (tmp_path / "out").glob("*.tf")}
    assert set(files) == {p.name for p in (GOLDEN / OBLOMOVKA).iterdir()} | {foreach.RESOURCES_FILE}
    for name, text in files.items():
        if name != foreach.RESOURCES_FILE:
            assert 'resource "' not in text, name
            assert text.startswith("locals {\n"), name
            assert not _LABEL_REF.search(text), name
    resources = files[foreach.RESOURCES_FILE]
    assert re.findall(r'^resource "(\w+)" "(\w+)"', resources, re.M) == [
        ("geni_profile", "p"), ("geni_union", "u"), ("geni_document", "d")]
    assert "lifecycle" not in resources and "prevent_destroy" not in resources
    assert "local.geni_profile_mk_1850_birth," in resources and "local.geni_union_rs_1858_1," in resources
    birth = files["mk_1850_birth.tf"]
    child = "r1:Обломовка/21-4-62/1850/birth/m3/child"
    assert f'    # geni_profile.p["{child}"] Илия Захарович Лежебокин\n    "{child}" = {{\n      gender = "male"' in birth
    assert f'        local.profile_id["{child}"],' in birth          # the parents' union's child


def test_ref_external_exact():
    def key(name: str) -> str:
        return name
    assert foreach.profile_reference("profile-123", key) == '"profile-123"'
    assert foreach.profile_reference("data.geni_profile.ivan", key) == "data.geni_profile.ivan.id"
    # A key holding «profile-» is a resource of the module: only `profile-<digits>` is an id on Geni.
    assert foreach.profile_reference("r1:Village/profile-1/birth/m1/child", key) == \
        'local.profile_id["r1:Village/profile-1/birth/m1/child"]'
    assert [is_geni_id(n) for n in ("profile-1", "profile-g1", "x_profile-1", "profile-1a")] == \
        [True, False, False, False]


def test_a_union_naming_a_label_the_res_names_read_as_an_id_references_its_key():
    # `_ref` of the res_name addresses writes a label holding «profile-» as a string; the keyed tree references it.
    union = GeniUnion(res_name="u1", partner_1="x_profile-2", partner_2="profile-77", children={"data.geni_profile.k"})
    content = GeniProfile(res_name="x_profile-2", gender="male").to_terraform() + union.to_terraform()
    assert '"x_profile-2",' in content
    keys = _Keys([("f.tf", "geni_profile", "x_profile-2", "r1:V/1/birth/m1/father"),
                  ("f.tf", "geni_union", "u1", "r1:V/1/birth/m1#parents")])
    out = foreach.render_files([("f.tf", content)], keys).files["f.tf"]
    assert 'local.profile_id["r1:V/1/birth/m1/father"],' in out
    assert '"profile-77",' in out and "data.geni_profile.k.id," in out


@pytest.mark.usefixtures("no_fmt")
def test_res_name_mode_bytes(tmp_path: Path):
    with _oblomovka(tmp_path) as v:
        assert _generate(v, tmp_path / "out") == 0
    assert {p.name: p.read_text(encoding="utf-8") for p in (tmp_path / "out").glob("*.tf")} == \
        {p.name: p.read_text(encoding="utf-8") for p in (GOLDEN / OBLOMOVKA).iterdir()}


@pytest.mark.parametrize("village", [OBLOMOVKA, "Заманиловка"])
def test_every_body_is_kept_but_its_references(tmp_path: Path, village: str):
    """Line for line, each resource's body in its local is the body of today's block: the same text at another depth,
    a reference to a profile its key's for its label's."""
    context = _oblomovka(tmp_path) if village == OBLOMOVKA else folds_fixture.village(tmp_path)
    with context as v:
        gen, keys = _keys(v)
        rendered = foreach.render_files(gen.iter_outputs(), keys).files
    label_of = {key: label for _, rtype, label, key in keys.declared() if rtype == "geni_profile"}

    def today(match: re.Match[str]) -> str:
        return f"geni_profile.{label_of[address.parse(f'geni_profile.p[{match.group(1)}]').key]}.id"  # type: ignore[index]
    for name, content in gen.iter_outputs():
        bodies = [body for _, body in _BLOCK.findall(content)]
        entries = re.findall(r'^    "(?:[^"\\]|\\.)*" = \{\n(.*?)^    \}$', rendered[name], re.M | re.S)
        assert len(entries) == len(bodies)
        written = sorted([ln.strip() for ln in _KEYED_REF.sub(today, e).splitlines()] for e in entries)
        assert written == sorted([ln.strip() for ln in b.splitlines()] for b in bodies), name


def test_a_key_reads_back_from_its_declaration_and_its_reference():
    key = 'r1:V/a"b\\c${x}%{y}/birth/m1/child'
    content = GeniProfile(res_name="c", gender="male").to_terraform() + \
        GeniUnion(res_name="u", partner_1="c").to_terraform()
    out = foreach.render_files([("f.tf", content)], _Keys([("f.tf", "geni_profile", "c", key),
                                                           ("f.tf", "geni_union", "u", "r1:V#u")])).files["f.tf"]
    declared = re.search(r'^    ("(?:[^"\\]|\\.)*") = \{$', out, re.M)
    referenced = _KEYED_REF.search(out)
    assert declared is not None and referenced is not None
    assert declared.group(1) == referenced.group(1) == address.hcl_string(key)
    assert address.parse(f"geni_profile.p[{declared.group(1)}]").key == key
    assert address.parse(f"geni_profile.p[{referenced.group(1)}]").key == key
    assert not re.search(r"(?<!\$)\$\{x\}|(?<!%)%\{y\}", out)          # no template left to read


def test_a_profile_with_a_lifecycle_is_a_resource_of_its_own():
    profile = GeniProfile(res_name="c", gender="male")
    profile.lifecycle_ignore_changes = ["projects"]
    content = profile.to_terraform() + GeniUnion(res_name="u", partner_1="c").to_terraform()
    tree = foreach.render_files([("f.tf", content)], _Keys([("f.tf", "geni_profile", "c", "r1:V/c"),
                                                            ("f.tf", "geni_union", "u", "r1:V#u")]))
    own = address.pinned("r1:V/c")
    assert tree.pinned == ("r1:V/c",)
    out = tree.files["f.tf"]
    assert "geni_profile_f" not in out and f'resource "geni_profile" "{own.split(".")[1]}" {{\n  gender = "male"' in out
    assert "  lifecycle {\n    ignore_changes = [projects]\n  }\n}" in out
    assert f"        {own}.id," in out


def test_a_reference_nothing_declares_is_refused():
    content = GeniUnion(res_name="u", partner_1="nobody").to_terraform()
    with pytest.raises(GenerationError, match="nobody"):
        foreach.render_files([("f.tf", content)], _Keys([("f.tf", "geni_union", "u", "r1:V#u")]))


def test_an_attribute_the_keyed_resource_does_not_read_is_refused():
    # `resources.tf` reads a body's attributes by `ATTRIBUTES`: one it does not list would be dropped without a word.
    content = 'resource "geni_profile" "a" {\n  gender = "male"\n  nickname = "x"\n  names = {\n    "ru" = {}\n  }\n}\n'
    with pytest.raises(GenerationError, match=r"f\.tf: a: .*nickname"):
        foreach.render_files([("f.tf", content)], _Keys([("f.tf", "geni_profile", "a", "r1:V/a")]))
    # A pinned profile is a resource of its own: it reads its body as written.
    pinned = content.replace("}\n}\n", "}\n  lifecycle {\n    ignore_changes = [projects]\n  }\n}\n")
    assert "nickname" in foreach.render_files([("f.tf", pinned)], _Keys([("f.tf", "geni_profile", "a", "r1:V/a")])).files["f.tf"]


def test_a_file_id_is_its_stem():
    assert foreach.local_name("geni_union", "consolidated_profiles_1.tf") == "geni_union_consolidated_profiles_1"
    assert foreach.local_name("geni_profile", "mk_1850-a.tf") == "geni_profile_mk_1850-a"
    with pytest.raises(GenerationError):
        foreach.local_name("geni_profile", "mk 1850.tf")
    # Letters of any script and a stem's leading digit: the local's name is what must be an HCL identifier.
    assert foreach.local_name("geni_profile", "rs_1811_99-9-999-Тридевятово_1.tf") == \
        "geni_profile_rs_1811_99-9-999-Тридевятово_1"
    assert foreach.local_name("geni_document", "1811.tf") == "geni_document_1811"
    for wrong in ("mk.1850.tf", "mk,1850.tf", "mk\u00a01850.tf"):
        with pytest.raises(GenerationError):
            foreach.local_name("geni_profile", wrong)


def test_two_files_of_one_local_are_refused():
    # One name in NFC and in NFD: two files to the file system, one identifier to Terraform.
    profile = GeniProfile(res_name="c", gender="male").to_terraform()
    nfc, nfd = "rs_Сокольй.tf", "rs_Сокольи\u0306.tf"
    assert nfc != nfd
    keys = _Keys([(nfc, "geni_profile", "c", "r1:V/a"), (nfd, "geni_profile", "c", "r1:V/b")])
    with pytest.raises(GenerationError, match="rs_"):
        foreach.render_files([(nfc, profile), (nfd, profile)], keys)
    tree = foreach.render_files([("rs_Тридевятово_1.tf", profile)], _Keys([("rs_Тридевятово_1.tf", "geni_profile", "c",
                                                                            "r1:V/a")]))
    assert foreach.locals_declared(tree.files["rs_Тридевятово_1.tf"]) == ["geni_profile_rs_Тридевятово_1"]


# --- resources.tf -----------------------------------------------------------------------------------------------

def _attributes(text: str) -> set[str]:
    return {a for body in _BLOCK.findall(text) for a in _TOP_LEVEL.findall(body[1])}


def test_the_attribute_lists_are_the_writers():
    """Every top-level attribute a writer can write, and nothing else, is in `ATTRIBUTES`: a profile, a union and the
    two kinds of a document with every field set, and every body of the golden trees."""
    event = GeniEvent(date=GeniDate(day=1, month=2, year=1850), location='city = "x"')
    profile = GeniProfile(res_name="p", gender="male", first_name="Иван", middle_name="Петрович", last_name="Сидоров",
                          birth_last_name="Петрова", nicknames=["Ваня"], alive=True, birth=event, baptism=event,
                          death=event, burial=event, cause_of_death="x", current_residence='city = "x"',
                          occupation="x", projects=["data.geni_project.x.id"], about="x")
    union = GeniUnion(res_name="u", partner_1="a", partner_2="b", children={"c"}, foster_children={"d"},
                      marriage=event)
    common = dict(title="t", description="d", text="x", date_day=1, date_month=2, date_year=1850, labels=["l"],
                  location='city = "x"', profiles=["p"], projects=["data.geni_project.x.id"])
    documents = _document_resource(res_name="a", source_url="https://example.org/x", content_type="text/html",
                                   **common) + \
        _document_resource(res_name="b", file="scans/x.jpg", file_name="x.jpg", content_type="image/jpeg", **common)
    profile_written = _attributes(profile.to_terraform())
    assert profile_written == set(foreach.ATTRIBUTES["geni_profile"])
    assert _attributes(union.to_terraform()) == set(foreach.ATTRIBUTES["geni_union"])
    assert _attributes(documents) == set(foreach.ATTRIBUTES["geni_document"])
    for village in GOLDEN.iterdir():
        for tf in village.iterdir():
            text = tf.read_text(encoding="utf-8")
            for rtype, body in _BLOCK.findall(text):
                assert set(_TOP_LEVEL.findall(body)) <= set(foreach.ATTRIBUTES[rtype]), (tf.name, rtype)


def test_a_type_no_file_declares_is_a_for_each_over_nothing():
    text = foreach.resources_tf({"mk_1850_birth.tf": ["geni_profile_mk_1850_birth"]})
    assert "  all_geni_profile = merge(\n    local.geni_profile_mk_1850_birth,\n  )" in text
    assert "  for_each = local.all_geni_profile\n" in text and text.count("  for_each = {}") == 2
    assert foreach.is_generated_resources(text)


@pytest.mark.usefixtures("no_fmt")
@pytest.mark.parametrize("village", [OBLOMOVKA, "Заманиловка"])
def test_no_map_of_the_module_is_built_an_instance_at_a_time(tmp_path: Path, village: str):
    """What a plan pays for: Terraform evaluates a block again for every instance, its `for_each` too, and builds the
    whole `geni_profile.p` for every local that names it. So `for_each` is a local and each attribute reads `each.value`
    alone, never a call over a map of the module, and the one expression over `geni_profile.p` is `local.profile_id`."""
    with _keyed_tree(tmp_path, village) as out:
        files = {p.name: p.read_text(encoding="utf-8") for p in out.glob("*.tf")}
    resources = files[foreach.RESOURCES_FILE]
    blocks = re.findall(r'^resource "(\w+)" "\w" \{\n(.*?)^\}$', resources, re.M | re.S)
    assert [rtype for rtype, _ in blocks] == list(foreach.TYPES)
    for rtype, body in blocks:
        each, *attributes = [" ".join(line.split()) for line in body.splitlines() if line.strip()]
        assert each in (f"for_each = local.all_{rtype}", "for_each = {}")
        assert attributes == [f"{name} = try(each.value.{name}, null)" for name in foreach.ATTRIBUTES[rtype]]
    whole = [(name, line.strip()) for name, text in files.items() if not name.startswith("_moved_")
             for line in text.splitlines() if not line.lstrip().startswith("#")
             and "geni_profile.p" in re.sub(r"geni_profile\.pinned_[0-9a-f]{12}\b", "", line)]
    assert whole == [(foreach.RESOURCES_FILE, "profile_id = { for key, profile in geni_profile.p : key => profile.id }")]
    assert _KEYED_REF.search("".join(files.values()))


@pytest.mark.usefixtures("no_fmt")
def test_managed_union_map_merged(tmp_path: Path):
    with _oblomovka(tmp_path) as v:
        (v / "village.toml").write_text(R1, encoding="utf-8")
        out = tmp_path / "out"
        out.mkdir()
        assert _generate(v, out) == 0
        assert "geni_union_managed" not in (out / "resources.tf").read_text(encoding="utf-8")
        (out / "managed.tf").write_text(textwrap.dedent('''\
            locals {
              geni_union_managed = {
                "managed:godparents" = {
                  partners = ["profile-1", "profile-2"]
                }
              }
            }
        '''), encoding="utf-8")
        assert _generate(v, out) == 0
    resources = (out / "resources.tf").read_text(encoding="utf-8")
    assert "    local.geni_union_rs_1858_1,\n    local.geni_union_managed,\n  )" in resources
    # Merged once, and its keys listed with the generated ones (the plan fails on a key both hold).
    assert resources.count("local.geni_union_managed") == 3 and "    keys(local.geni_union_managed),\n" in resources


@pytest.mark.usefixtures("no_fmt")
def test_a_year_run_keeps_the_other_files_locals(tmp_path: Path):
    with _oblomovka(tmp_path) as v:
        (v / "village.toml").write_text(R1, encoding="utf-8")
        out = tmp_path / "out"
        assert _generate(v, out) == 0
        full = (out / "resources.tf").read_text(encoding="utf-8")
        assert _generate(v, out, "--year", "1850") == 0
        assert (out / "resources.tf").read_text(encoding="utf-8") == full
        # Back to the res_name addresses: the generated resources.tf goes, a hand-written one would stay.
        (v / "village.toml").write_text("schema = 1\n", encoding="utf-8")
        assert _generate(v, out) == 0
        assert not (out / "resources.tf").exists()


_CARD_1942 = """\
from verso.ru.dsl import EventDate, Month, external_source_records, person, wwii_record

# An invented card: the person, the address and the date are made up.
oblomovka_cards_1942 = external_source_records(
    "Обломовка",
    wwii_record(person("Семен", "Ильич", "Сонин", residence="Обломовка"),
                source_url="https://example.org/cards/person-1001",
                date=EventDate(1942, Month.JULY, 3), age=21),
)
"""


_UNDATED = ('    wwii_record(person("Яков", "Глебович", "Ворчунов", residence="Обломовка"),\n'
            '                source_url="https://example.org/cards/person-1009"),\n)\n')


@pytest.mark.usefixtures("no_fmt")
@pytest.mark.parametrize(("village", "year"), [(OBLOMOVKA, "1858"), (OBLOMOVKA, "1941"), (OBLOMOVKA, "1850"),
                                              ("Заманиловка", "1850")])
def test_an_r1_year_run_writes_the_full_runs_files(tmp_path: Path, village: str, year: str):
    # A year's unions reference profiles of other years (Обломовка 1858: a father named by an 1849 marriage), its
    # folds sources of other years (Заманиловка): the year run translates the whole village and writes its year's
    # files and resources.tf as the full run writes them — with an undated card's `ext_undated.tf`, which a year
    # run writes in neither mode, merged into resources.tf all the same.
    full, out = tmp_path / "full", tmp_path / "out"
    context = _oblomovka(tmp_path) if village == OBLOMOVKA else _zamanilovka(tmp_path)
    with context as v:
        (v / "village.toml").write_text(R1, encoding="utf-8")
        if village == OBLOMOVKA:
            cards = v / "1941" / "oblomovka_cards_1941.py"
            cards.write_text(cards.read_text(encoding="utf-8").removesuffix(")\n") + _UNDATED, encoding="utf-8")
        assert _generate(v, full) == 0
        assert _generate(v, out) == 0
        (out / "resources.tf").unlink()
        assert _generate(v, out, "--year", year) == 0
    written = {f.name: f.read_text(encoding="utf-8") for f in out.glob("*.tf")}
    assert written == {f.name: f.read_text(encoding="utf-8") for f in full.glob("*.tf")}
    if village == OBLOMOVKA:
        assert "local.geni_profile_ext_undated," in written["resources.tf"]


def test_a_year_run_counts_the_whole_villages_ids(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    # A card's book states no year: a year run counting its cards among its own year's alone would make a card of
    # the same address in 1942 first there — the 1941 card's key. It counts the whole village, as a full run does:
    # the 1942 card is `person-1001~2`, refused.
    with _oblomovka(tmp_path) as v:
        (v / "village.toml").write_text(R1, encoding="utf-8")
        out = tmp_path / "out"
        assert _generate(v, out) == 0
        before = {f.name: f.read_text(encoding="utf-8") for f in out.glob("*.tf")}
        (v / "1942").mkdir()
        (v / "1942" / "oblomovka_cards_1942.py").write_text(_CARD_1942, encoding="utf-8")
        capsys.readouterr()
        assert _generate(v, out, "--year", "1942") == 2
    said = capsys.readouterr().err
    assert "1942/oblomovka_cards_1942.py: r1:Обломовка/card/wwii/person-1001~2, " in said
    assert {f.name: f.read_text(encoding="utf-8") for f in out.glob("*.tf")} == before      # nothing written


def test_familio_names_unchanged_in_r1_mode(tmp_path: Path):
    with _oblomovka(tmp_path) as v:
        (v / "familio_kin.py").write_text(textwrap.dedent('''\
            KIN = {
                "_1850_03_04_zaharija_trofimovich_lezhebokin_mk_births_3_father": None,
                "_1850_03_04_anisija_ilinichna_lezhebokina_mk_births_3_mother": None,
                "_1850_03_04_ilija_zaharovich_lezhebokin_mk_births_3_child": None,
            }
        '''), encoding="utf-8")
        assert familio_main(["--village", str(v), "--strict", "--output-dir", str(tmp_path / "res_name")]) == 0
        (v / "village.toml").write_text(R1, encoding="utf-8")
        assert _generate(v, tmp_path / "geni") == 0
        assert familio_main(["--village", str(v), "--strict", "--output-dir", str(tmp_path / "r1")]) == 0
    before = {p.name: p.read_bytes() for p in (tmp_path / "res_name").iterdir()}
    assert "_1850_03_04_ilija_zaharovich_lezhebokin_mk_births_3_child" in before["familio_persons.tf"].decode()
    assert {p.name: p.read_bytes() for p in (tmp_path / "r1").iterdir()} == before


# --- terraform --------------------------------------------------------------------------------------------------

_TERRAFORM = shutil.which("terraform")


@pytest.mark.skipif(_TERRAFORM is None, reason="terraform is not on PATH")
def test_the_r1_tree_is_hcl_terraform_formats(tmp_path: Path):
    """`terraform fmt` reads every file of the keyed tree — it refuses one that does not parse, and `generate-tf`'s
    own, best-effort, would leave it as written — and `resources.tf` is written as it formats it."""
    with _oblomovka(tmp_path) as v:
        (v / "village.toml").write_text(R1, encoding="utf-8")
        assert _generate(v, tmp_path / "out") == 0              # its own `terraform fmt` included
    done = subprocess.run([str(_TERRAFORM), "fmt", "-check", "-recursive", str(tmp_path / "out")],
                          capture_output=True, text=True)
    assert done.returncode == 0, done.stdout + done.stderr
    alone = tmp_path / "alone"
    alone.mkdir()
    (alone / "resources.tf").write_text(foreach.resources_tf(
        {"a.tf": ["geni_profile_a", "geni_union_a"], "b.tf": ["geni_document_b"]}, managed_unions=True))
    done = subprocess.run([str(_TERRAFORM), "fmt", "-check", str(alone)], capture_output=True, text=True)
    assert done.returncode == 0, done.stdout + done.stderr


_PROVIDER = os.environ.get("VERSO_TERRAFORM_PROVIDER")


@contextmanager
def _keyed_tree(tmp_path: Path, village: str) -> Generator[Path]:
    """The keyed tree of a fixture village, written by `generate-tf` (`out` under `tmp_path`); Заманиловка with its
    fold and a pin of the canonical's projects."""
    out = tmp_path / "out"
    if village == OBLOMOVKA:
        with _oblomovka(tmp_path) as v:
            (v / "village.toml").write_text(R1, encoding="utf-8")
            assert _generate(v, out) == 0
    else:
        with _zamanilovka(tmp_path, _PIN) as v:
            assert _generate(v, out) == 0
        (out / "data.tf").write_text('data "geni_project" "zamanilovka" {\n  id = "project-1"\n}\n', encoding="utf-8")
    yield out


@pytest.mark.skipif(_TERRAFORM is None or not _PROVIDER,
                    reason="terraform validate needs terraform on PATH and VERSO_TERRAFORM_PROVIDER")
@pytest.mark.parametrize("village", [OBLOMOVKA, "Заманиловка"])
def test_the_r1_tree_validates(tmp_path: Path, village: str):
    """`terraform validate` of the keyed tree with the provider `dmalch/genealogy` 0.26.8 — Обломовка, and Заманиловка
    with a fold and a pin. VERSO_TERRAFORM_PROVIDER is a directory of providers (`terraform init -plugin-dir`), or
    `registry` to let `terraform init` download it."""
    with _keyed_tree(tmp_path, village) as out:
        (out / "providers.tf").write_text(textwrap.dedent('''\
            terraform {
              required_providers {
                geni = {
                  source  = "dmalch/genealogy"
                  version = "0.26.8"
                }
              }
            }
        '''), encoding="utf-8")
        scans = out / "scans"
        scans.mkdir()
        for name in ("card_1001_a.jpg", "card_1001_b.jpg", "list_1917_2.jpg"):
            (scans / name).write_bytes(b"\xff\xd8\xff")
        init = [str(_TERRAFORM), f"-chdir={out}", "init", "-backend=false", "-input=false"]
        if _PROVIDER != "registry":
            init.append(f"-plugin-dir={_PROVIDER}")
        done = subprocess.run(init, capture_output=True, text=True)
        assert done.returncode == 0, done.stdout + done.stderr
        done = subprocess.run([str(_TERRAFORM), f"-chdir={out}", "validate", "-no-color"], capture_output=True,
                              text=True)
        assert done.returncode == 0, done.stdout + done.stderr
        assert "Success! The configuration is valid." in done.stdout


_PLAN_OUTPUTS = Path(__file__).resolve().parent / "data" / "geni_r1_plan_outputs.json"


def test_the_live_gates_pass_a_plan_whose_outputs_alone_change(monkeypatch: pytest.MonkeyPatch,
                                                               capsys: pytest.CaptureFixture[str]):
    """`terraform plan -refresh=false` of Обломовка's keyed tree over its settled state (0.26.8, three of its no-op
    resources kept): the outputs `<type>_keys_once` are its only change. `make tf-apply`'s gate (`check_plan`) and
    `make tf-drift` read the resources alone."""
    import json

    from verso.ru.consolidation import drift
    from verso.ru.consolidation.verify_plan import check_plan
    plan = json.loads(_PLAN_OUTPUTS.read_text(encoding="utf-8"))
    assert {k: v["actions"] for k, v in plan["output_changes"].items()} == {
        f"{t}_keys_once": ["create"] for t in foreach.TYPES}
    assert {c["change"]["actions"][0] for c in plan["resource_changes"]} == {"no-op"}
    assert check_plan(plan) == []

    def served(_arg: str, _file: str) -> dict[str, object]:
        return plan
    monkeypatch.setattr(drift, "_load_plan", served)
    assert drift.main(["x"]) == 0
    assert capsys.readouterr().out == "External drift: none in the plan; planned changes: 0 resource(s)\n\n"


@pytest.mark.skipif(_TERRAFORM is None or not _PROVIDER,
                    reason="terraform plan needs terraform on PATH and VERSO_TERRAFORM_PROVIDER")
@pytest.mark.parametrize("held", [None, "managed", "stale"])
def test_the_plan_fails_on_a_key_two_maps_hold(tmp_path: Path, held: str | None):
    """`terraform plan` (no state, `-refresh=false`, a fake token) of Обломовка's keyed tree: clean, it plans; with a
    hand-written union under a generated union's key, the output `geni_union_keys_once`'s precondition fails naming
    the key and both maps. A stale file holding a generated card's keys beside a year run's tree is merged by none
    (resources.tf is the whole translation's): it plans."""
    out = tmp_path / "out"
    with _oblomovka(tmp_path) as v:
        (v / "village.toml").write_text(R1, encoding="utf-8")
        assert _generate(v, out) == 0
        union = re.search(r'^    "(r1:[^"]*#[^"]*)" = \{', (out / "rs_1858_1.tf").read_text(encoding="utf-8"), re.M)
        assert union is not None
        expected = None if held != "managed" else ("geni_union", union.group(1))
        if held == "managed":
            (out / "managed.tf").write_text(
                f'locals {{\n  geni_union_managed = {{\n    "{union.group(1)}" = {{\n'
                '      partners = ["profile-1", "profile-2"]\n    }\n  }\n}\n', encoding="utf-8")
            assert _generate(v, out) == 0
        elif held == "stale":
            stale = (out / "ext_1941.tf").read_text(encoding="utf-8").replace("_ext_1941 = {", "_ext_1942 = {")
            (out / "ext_1942.tf").write_text(stale, encoding="utf-8")
            assert _generate(v, out, "--year", "1941") == 0
    (out / "providers.tf").write_text(textwrap.dedent('''\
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
    '''), encoding="utf-8")
    scans = out / "scans"
    scans.mkdir()
    for name in ("card_1001_a.jpg", "card_1001_b.jpg", "list_1917_2.jpg"):
        (scans / name).write_bytes(b"\xff\xd8\xff")
    init = [str(_TERRAFORM), f"-chdir={out}", "init", "-backend=false", "-input=false"]
    if _PROVIDER != "registry":
        init.append(f"-plugin-dir={_PROVIDER}")
    done = subprocess.run(init, capture_output=True, text=True)
    assert done.returncode == 0, done.stdout + done.stderr
    done = subprocess.run([str(_TERRAFORM), f"-chdir={out}", "plan", "-refresh=false", "-input=false", "-lock=false",
                           "-no-color"], capture_output=True, text=True)
    said = " ".join((done.stdout + done.stderr).split())
    if expected is None:
        assert done.returncode == 0, said
        return
    rtype, key = expected
    assert done.returncode == 1
    assert f'in output "{rtype}_keys_once"' in said
    assert f"{rtype}: keys held by two of the merged maps: {key} (geni_union_managed, geni_union_rs_1858_1)" in said


# --- the folds' state blocks --------------------------------------------------------------------------------------

_GENI = (folds_fixture.RU / "new" / "geni.py").read_text(encoding="utf-8")
_FATHER = "r1:Заманиловка/12-3-46/1850/birth/m7/father"
_GROOM = "r1:Заманиловка/12-3-45/1849/marriage/3/groom"
_FATHER_LABEL = "_1850_03_04_foma_lukich_brjukvin_mk_births_7_father"
_PIN = _GENI.replace("     moved=True,\n", '     moved=True, lifecycle_ignore_changes=["projects"],\n')
_ADOPT = _GENI.replace("     moved=True,\n", "     moved=True, adopt_external=True,\n")
_BLOCKS = re.compile(r"^moved \{\n  from = (?P<frm>.+)\n  to   = (?P<to>.+)\n\}|^removed \{\n  from = (?P<gone>.+)\n", re.M)
_MOVED_FILE = "_moved_consolidated_profiles.tf"


@contextmanager
def _zamanilovka(tmp_path: Path, geni: str = _GENI, *, r1: bool = True) -> Generator[Path]:
    with folds_fixture.village(tmp_path / "village") as v:
        (v / "geni.py").write_text(geni, encoding="utf-8")
        if r1:
            (v / "village.toml").write_text(R1, encoding="utf-8")
        yield v


def _blocks(text: str) -> list[tuple[str, ...]]:
    return [("moved", m["frm"], m["to"]) if m["frm"] else ("removed", m["gone"]) for m in _BLOCKS.finditer(text)]


def _p(key: str) -> str:
    return address.render("geni_profile", key)


@pytest.mark.usefixtures("no_fmt")
def test_only_a_village_on_res_names_is_warned_that_they_go(tmp_path: Path):
    with _zamanilovka(tmp_path) as v:
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            assert _generate(v, tmp_path / "keyed") == 0
        assert not [w for w in caught if "0.2" in str(w.message)]
    with _zamanilovka(tmp_path / "label", r1=False) as v, pytest.warns(DeprecationWarning, match=r"res_name.*0\.2"):
        assert _generate(v, tmp_path / "labelled") == 0


@pytest.mark.usefixtures("no_fmt")
def test_r1_fold_moved_keeper_to_person(tmp_path: Path):
    with _zamanilovka(tmp_path) as v:
        assert _generate(v, tmp_path / "label") == 0
        # The keeper written as the id of the person's mention: the same blocks.
        (v / "geni.py").write_text(_GENI.replace(f'keeper="{_FATHER_LABEL}"', f'keeper="{_FATHER}"'), encoding="utf-8")
        assert _generate(v, tmp_path / "id") == 0
    by_label = (tmp_path / "label" / _MOVED_FILE).read_text(encoding="utf-8")
    assert ("moved", _p(_FATHER), _p("foma_lukich_brjukvin")) in _blocks(by_label)
    assert (tmp_path / "id" / _MOVED_FILE).read_text(encoding="utf-8") == by_label


def test_a_keeper_by_id_is_a_keyed_villages(tmp_path: Path):
    from verso.core.folds.load import read_folds
    from verso.core.targets.geni.layer import check_layer, read_geni_layer
    with _zamanilovka(tmp_path, _GENI.replace(f'keeper="{_FATHER_LABEL}"', f'keeper="{_FATHER}"'), r1=False) as v:
        layer, _ = read_geni_layer(v)
        folds = read_folds(v)[0]
        assert [e.message for e in check_layer(layer, folds)[0]] != []
        assert check_layer(layer, folds, keyed=True)[0] == []
        wrong = read_geni_layer(_rewrite(v, _GENI.replace(f'keeper="{_FATHER_LABEL}"', 'keeper="r1:Заманиловка/x"')))[0]
        assert check_layer(wrong, folds, keyed=True)[0] != []


def _rewrite(v: Path, geni: str) -> Path:
    (v / "geni.py").write_text(geni, encoding="utf-8")
    return v


@pytest.mark.usefixtures("no_fmt")
def test_r1_absorbed_pair(tmp_path: Path):
    with _zamanilovka(tmp_path) as v:
        assert _generate(v, tmp_path / "out") == 0
    text = (tmp_path / "out" / _MOVED_FILE).read_text(encoding="utf-8")
    gone = address.absorbed("geni_profile", _GROOM)
    assert _blocks(text)[1:] == [("moved", _p(_GROOM), gone), ("removed", gone)]
    assert not re.search(r"^removed \{\n  from = [^\n]*\[", text, re.M)      # never an instance's key


@pytest.mark.usefixtures("no_fmt")
def test_r1_adopt_external_only_pairs(tmp_path: Path):
    with _zamanilovka(tmp_path, _ADOPT) as v:
        assert _generate(v, tmp_path / "out") == 0
    pairs = [_GROOM, _FATHER]
    expected = [b for k in pairs for b in (("moved", _p(k), address.absorbed("geni_profile", k)),
                                           ("removed", address.absorbed("geni_profile", k)))]
    assert sorted(_blocks((tmp_path / "out" / _MOVED_FILE).read_text(encoding="utf-8"))) == sorted(expected)


@pytest.mark.usefixtures("no_fmt")
@pytest.mark.parametrize("geni", [_GENI, _ADOPT], ids=["moved", "adopt_external"])
def test_r1_state_blocks_are_todays_in_keys(tmp_path: Path, geni: str):
    """Block for block, the keyed file is today's with every address translated: a label to its key, a `removed`
    to the pair that moves the instance out and removes it."""
    with _zamanilovka(tmp_path, geni, r1=False) as v:
        assert _generate(v, tmp_path / "res_name") == 0
        _, keys = _keys(v)
        (v / "village.toml").write_text(R1, encoding="utf-8")
        assert _generate(v, tmp_path / "r1") == 0
    expected: list[tuple[str, ...]] = []
    for block in _blocks((tmp_path / "res_name" / _MOVED_FILE).read_text(encoding="utf-8")):
        source = keys.minted_key(address.parse(block[1]).label)
        if block[0] == "moved":
            expected.append(("moved", _p(source), _p(keys.ref("geni_profile", address.parse(block[2]).label))))
        else:
            expected += [("moved", _p(source), address.absorbed("geni_profile", source)),
                         ("removed", address.absorbed("geni_profile", source))]
    assert expected
    assert _blocks((tmp_path / "r1" / _MOVED_FILE).read_text(encoding="utf-8")) == expected


@pytest.mark.usefixtures("no_fmt")
def test_r1_pinned_lifecycle(tmp_path: Path):
    person = "foma_lukich_brjukvin"
    own = address.pinned(person)
    out = tmp_path / "out"
    with _zamanilovka(tmp_path, _PIN) as v:
        assert _generate(v, out) == 0
        profiles = (out / "consolidated_profiles_1.tf").read_text(encoding="utf-8")
        assert f'resource "geni_profile" "{own.split(".")[1]}" {{' in profiles
        assert "ignore_changes = [projects]" in profiles and f'"{person}" = {{' not in profiles
        assert f"{own}.id," in (out / "consolidated_unions.tf").read_text(encoding="utf-8")
        assert _blocks((out / foreach.PINNED_MOVED_FILE).read_text(encoding="utf-8")) == [("moved", _p(person), own)]
        # The pin lifted: the profile goes back into the keyed block, and stays carried back on the next run.
        _rewrite(v, _GENI)
        for _ in range(2):
            assert _generate(v, out) == 0
            # Its fold moves its keeper onto it too: the carry back is chained onto the keeper's (own → keeper → person).
            assert _blocks((out / foreach.PINNED_MOVED_FILE).read_text(encoding="utf-8")) == [("moved", own, _p(_FATHER))]
            assert ("moved", _p(_FATHER), _p(person)) in _blocks((out / _MOVED_FILE).read_text(encoding="utf-8"))
            assert f'    "{person}" = {{' in (out / "consolidated_profiles_1.tf").read_text(encoding="utf-8")


@pytest.mark.usefixtures("no_fmt")
@pytest.mark.parametrize("r1", [False, True])
def test_a_year_run_of_a_fold_with_moved_writes_no_state_blocks(tmp_path: Path, r1: bool):
    # A year run feeds one year's records: its folds' sources of other years have no appearance to key, and the
    # folds' file is corpus-wide — written by a full run alone, in either mode.
    out = tmp_path / "out"
    with _zamanilovka(tmp_path, _PIN, r1=r1) as v:
        assert _generate(v, out) == 0
        moved = {name: (out / name).read_text(encoding="utf-8") for name in (_MOVED_FILE, foreach.PINNED_MOVED_FILE)
                 if (out / name).exists()}
        assert _MOVED_FILE in moved
        assert _generate(v, out, "--year", "1849") == 0
    assert {name: (out / name).read_text(encoding="utf-8") for name in moved} == moved


def test_chain_points_a_later_move_into_one_address_at_the_earlier_ones_source():
    assert foreach.chain([("a", "c"), ("b", "c"), ("d", "c"), ("a", "c"), ("e", "f")]) == [
        ("a", "c"), ("b", "a"), ("d", "b"), ("e", "f")]
    assert foreach.chain([("a", "b"), ("b", "c")]) == [("a", "b"), ("b", "c")]      # a chain already


def test_chain_after_keeps_the_fixed_moves_and_chains_the_others_onto_them():
    assert foreach.chain_after([("k", "p")], [("label", "p"), ("x", "y")]) == [("label", "k"), ("x", "y")]
    with pytest.raises(GenerationError):
        foreach.chain_after([("a", "b")], [("a", "c")])


@pytest.mark.parametrize(("moves", "what"), [([("a", "b"), ("a", "c")], r"^a: .* b .* c$"),
                                              ([("a", "b"), ("b", "a")], r"^a: .*, a → b → a$"),
                                              ([("a", "b"), ("c", "b"), ("b", "c")], r"^a: .*, a → b → c → a$")])
def test_chain_refuses_a_fork_and_a_cycle(moves: list[tuple[str, str]], what: str):
    with pytest.raises(GenerationError, match=what):
        foreach.chain(moves)


@pytest.mark.usefixtures("no_fmt")
def test_r1_a_fold_source_in_the_configs_older_spelling(tmp_path: Path):
    # The fold's legacy spells the res_names as they were minted before a rename (`illarion` → `ilarion`): the
    # consolidation folds them all the same (its spelling aliases), and so the keys find their appearances.
    entries = [m.replace('"Захар", "Лукин"', '"Иларион", "Лукин"') for m in (_M3, _M7)]
    with _village(tmp_path, {_BIRTHS: _births(*entries)}) as v:
        labels, slugs = _minted(v)
        father = {n: f"{_BOOK}/{n}/father" for n in ("m3", "m7")}
        legacy = [labels[father[n]].replace("ilarion", "illarion") for n in ("m3", "m7")]
        (v / "persons").mkdir()
        (v / "persons" / "x.py").write_text(_persons(slugs, ilarion_x=list(father.values())), encoding="utf-8")
        (v / "geni.py").write_text("from verso.core.targets.geni.layer import geni\n\n"
                                   f"geni('ilarion_x', legacy={legacy!r}, moved=True)\n", encoding="utf-8")
        assert _generate(v, tmp_path / "res_name") == 0
        assert legacy[0] in (tmp_path / "res_name" / _MOVED_FILE).read_text(encoding="utf-8")
        (v / "village.toml").write_text(R1, encoding="utf-8")
        assert _generate(v, tmp_path / "r1") == 0
    gone = address.absorbed("geni_profile", father["m7"])
    assert _blocks((tmp_path / "r1" / _MOVED_FILE).read_text(encoding="utf-8")) == [
        ("moved", _p(father["m3"]), _p("ilarion_x")), ("moved", _p(father["m7"]), gone), ("removed", gone)]


@pytest.mark.usefixtures("no_fmt")
def test_r1_state_blocks_chain_after_the_hand_batches(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    """A hand batch beside the keyed tree (`_moved_person_ids.tf`: a person's id renamed, its profile's key moved) and
    the fold's `moved` into that person's new key: Terraform refuses two `moved` into one address, so the fold's is
    chained after the batch, which stays as written (keeper → old id → new id). A `moved` from the batch's own source
    elsewhere cannot be chained: refused, exit 2, its addresses named."""
    out = tmp_path / "out"
    batch = (f'# by hand\nmoved {{\n  from = {_p("foma_brjukvin")}\n  to   = {_p("foma_lukich_brjukvin")}\n}}\n')
    with _zamanilovka(tmp_path) as v:
        out.mkdir()
        (out / "_moved_person_ids.tf").write_text(batch, encoding="utf-8")
        assert _generate(v, out) == 0
        assert (out / "_moved_person_ids.tf").read_text(encoding="utf-8") == batch
        folds = _blocks((out / _MOVED_FILE).read_text(encoding="utf-8"))
        assert ("moved", _p(_FATHER), _p("foma_brjukvin")) in folds
        assert not any(b[0] == "moved" and b[2] == _p("foma_lukich_brjukvin") for b in folds)
        (out / "_moved_r1_fix.tf").write_text(f'moved {{\n  from = {_p(_FATHER)}\n  to   = {_p("x")}\n}}\n',
                                               encoding="utf-8")
        assert _generate(v, tmp_path / "again") == 0             # another directory: its own batches
        assert _generate(v, out) == 2
    assert f"{_p(_FATHER)}: два moved из одного адреса" in capsys.readouterr().err


def test_r1_a_moved_out_of_a_declared_address_is_refused(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    """A `moved` whose `from` the tree declares again (a forget of a key then taken back, a rename into an id a pending
    rename leaves): Terraform refuses the plan, the moved object still existing. `verso generate-tf` says so first,
    exit 2, the block and its file named — of a hand batch or of the tree's own state blocks."""
    out = tmp_path / "out"
    with _zamanilovka(tmp_path) as v:
        out.mkdir()
        (out / "_moved_r1_fix.tf").write_text(
            f'moved {{\n  from = {_p("ignatij_brjukvin")}\n  to   = geni_profile.absorbed_0123456789ab\n}}\n',
            encoding="utf-8")
        capsys.readouterr()
        assert _generate(v, out) == 2
        err = capsys.readouterr().err
        assert _p("ignatij_brjukvin") in err and "_moved_r1_fix.tf" in err and "объявляет этот адрес снова" in err


def test_r1_two_hand_moves_into_one_address_are_refused(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    """Two `moved` of the hand batches into one address: Terraform refuses the plan («Ambiguous move statements»), and
    the chain would only redirect one of them silently. `verso generate-tf` refuses first, exit 2, both named — within
    one file or across two."""
    out = tmp_path / "out"
    into = _p("r1:Заманиловка/12-3-45/1849/marriage/3/witness1")
    with _zamanilovka(tmp_path) as v:
        out.mkdir()
        (out / "_moved_manual_profiles.tf").write_text(
            f"moved {{\n  from = {_p('zz_a')}\n  to   = {into}\n}}\n\nmoved {{\n  from = {_p('zz_b')}\n  to   = {into}\n}}\n",
            encoding="utf-8")
        capsys.readouterr()
        assert _generate(v, out) == 2
        err = capsys.readouterr().err
        assert f"{into}: в него ведут два ручных moved" in err and _p("zz_a") in err and _p("zz_b") in err
        (out / "_moved_manual_profiles.tf").write_text(f"moved {{\n  from = {_p('zz_a')}\n  to   = {into}\n}}\n",
                                                       encoding="utf-8")
        assert _generate(v, out) == 0
        (out / "_moved_r1_fix.tf").write_text(f"moved {{\n  from = {_p('zz_b')}\n  to   = {into}\n}}\n",
                                              encoding="utf-8")
        assert _generate(v, out) == 2
        err = capsys.readouterr().err
        assert "_moved_manual_profiles.tf" in err and "_moved_r1_fix.tf" in err
