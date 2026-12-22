"""A hand batch (`_moved_*.tf`) read whole: every `moved` and `removed` of it, wherever a person put a comment, or the
block named in a refusal. A block passed over is a move forgotten by `verso r1-migrate`'s map and batch back, a state
block `verso generate-tf` chains nothing after, and a block struck from a file a command writes anew
(`_moved_person_ids.tf`, `_moved_r1_fix.tf`). The village is the folds' Заманиловка (`tests/ru/folds_fixture.py`,
invented)."""
from __future__ import annotations

from pathlib import Path

import pytest

from tests.ru.folds_fixture import village
from tests.ru.test_folds_tools import AGAFIJA, CHERNILKINA, PERSON_IDS
from tests.ru.test_folds_tools import _keyed as _keyed_folds
from tests.ru.test_folds_tools import _rename, _texts
from tests.test_r1_migrate import _geni_dir, _run, _settled, _zamanilovka
from tests.test_r1_migrate import _no_fmt  # noqa: F401 — the fixture, by its name
from verso.core.targets.geni import address
from verso.ru.cli import generate_tf, r1_finish, r1_migrate, stale_moved
from verso.ru.consolidation import fold_writer
from verso.ru.targets.geni import batches

A, B = 'geni_profile.p["r1:x/1/birth/m7#parents"]', 'geni_profile.p["b // c { }"]'


@pytest.mark.parametrize("text", [
    f"moved {{\n  from = {A}\n  to   = {B}\n}}\n",
    f"moved {{ # union-1001\n  from = {A}\n  to   = {B}\n}}\n",
    f"moved {{ // union-1001\n  from = {A} # the old\n  to   = {B} // the new\n}} # done\n",
    f"moved {{\n  # why\n  from = {A}\n\n  /* a note {{\n     of two lines */\n  to = {B}\n}}\n",
    f"moved {{ /* one */\n  to   = {B}\n  from = {A}\n}}\n",
    f"moved\n{{\n  from = {A}\n  to   = {B}\n}}",
    f"\ufeffmoved {{\r\n  from = {A}\r\n  to   = {B}\r\n}}\r\n",
])
def test_a_moved_is_read_wherever_its_comments_stand(text: str):
    assert batches.read(text) == batches.Blocks([(A, B)], [], [])


@pytest.mark.parametrize("text", [
    f"removed {{\n  from = {A}\n  lifecycle {{\n    destroy = false\n  }}\n}}\n",
    f"removed {{ # struck\n  from = {A} # by hand\n  lifecycle {{ # keep it on Geni\n    destroy = false\n  }}\n}}\n",
    f"removed {{\n  lifecycle {{\n    destroy = false\n  }}\n  from = {A}\n}}\n",
])
def test_a_removed_is_read_wherever_its_comments_stand(text: str):
    assert batches.read(text) == batches.Blocks([], [A], [])


@pytest.mark.parametrize("before", [
    "locals {\n  note = <<-EOT\n    see scans/* for these\n    moved { it }\n  EOT\n}\n",
    'locals {\n  n = "${join("/*", ["a"])}"\n}\n',
    'locals {\n  n = "%{ if true }{ # \\" %{ endif }$${ {"\n}\n',
    # A heredoc in a template of one of the same marker ends itself alone.
    "locals {\n  n = <<EOT\n${upper(<<EOT\nx\nEOT\n)}\nscans/*\nEOT\n}\n# see */ above\n",
    "locals {\n  n = <<-\u0435\u0306\n  /*\n  \u0435\u0306\n}\n# */\n",
    'resource "x" "moved" {\n  removed = { a = "}" }\n}\n',
])
def test_what_a_string_holds_hides_no_block_after_it(before: str):
    assert batches.read(f"{before}moved {{\n  from = {A}\n  to   = {B}\n}}\n") == batches.Blocks([(A, B)], [], [])


def test_a_key_under_a_label_of_ones_own_keeps_it(tmp_path: Path):
    own = 'geni_profile.kin["a"]', 'geni_profile.kin["b"]'
    text = f"moved {{\n  from = {own[0]}\n  to   = {own[1]}\n}}\n"
    assert batches.read(text) == batches.Blocks([own], [], [])
    with village(tmp_path) as v:
        _r1(v)
        (v / PERSON_IDS).write_text(text, encoding="utf-8")
        assert _rename(v, f"{AGAFIJA}={CHERNILKINA}") == 0
        assert own in batches.read((v / PERSON_IDS).read_text(encoding="utf-8")).moved


def test_a_removed_is_read_past_its_provisioners():
    assert batches.read(f"""removed {{
  from = {A}
  lifecycle {{
    destroy = true
  }}
  provisioner remote-exec {{
    inline = ["true"]
  }}
  provisioner "local-exec" {{ # said to someone
    when    = destroy
    command = "echo {{ from"
    environment = {{
      from = "x"
    }}
    connection {{
      host = "h"
    }}
  }}
}}
""") == batches.Blocks([], [A], [])


def test_an_address_of_many_letters_that_is_none_is_refused_at_once():
    found = batches.read(f"moved {{\n  from = geni_profile.{'іоанновичъ' * 20}[0]\n  to = {B}\n}}\n")
    assert len(found.unread) == 1


def test_a_block_in_a_comment_is_none():
    text = f"# moved {{\n#   from = {A}\n#   to   = {B}\n# }}\n/* removed {{\n  from = {A}\n}} */\n// moved {{ }}\n"
    assert batches.read(text) == batches.Blocks([], [], [])


@pytest.mark.parametrize(("text", "named"), [
    (f"moved {{\n  from = {A}\n}}\n", f"moved {{ from = {A} }}"),                              # no `to`
    (f"moved {{\n  from = {A}\n  from = {B}\n  to = {B}\n}}\n", "moved {"),                      # two of one
    (f"moved {{\n  from = module.old\n  to   = {B}\n}}\n", "module.old"),
    (f"moved {{\n  from = module.old.geni_profile.x\n  to   = {B}\n}}\n", "module.old.geni_profile.x"),
    (f"moved {{\n  from = {A}\n  to   = geni_profile.p[0]\n}}\n", "geni_profile.p[0]"),
    (f"moved {{\n  from = {A}\n  to   = {B}\n  why  = \"x\"\n}}\n", "why"),
    ("removed {\n  lifecycle {\n    destroy = false\n  }\n}\n", "removed {"),
    (f"moved {{\n  from = {A}\n  to   = {B}\n", "moved {"),                                     # never closed
    (f"/* never closed\nmoved {{\n  from = {A}\n  to   = {B}\n}}\n", "/* never closed moved {"),
    (f'x = "never closed\nmoved {{\n  from = {A}\n  to   = {B}\n}}\n', 'x = "never closed moved {'),
    (f"x = <<EOT\nmoved {{\n  from = {A}\n  to   = {B}\n}}\n", "x = <<EOT moved {"),
    ('moved {\n  from = module.old["k"]\n  to   = module.new["k"]\n}\n', 'module.old["k"]'),
    ('moved {\n  from = data.geni_profile["k"]\n  to   = data.geni_profile["l"]\n}\n', "data.geni_profile"),
    (f'moved {{\n  from = geni_profile.p["и\u0306"]\n  to   = {B}\n}}\n', "geni_profile.p["),   # not in NFC
    (f'moved {{\n  from = geni_profile.p["a\\nb"]\n  to   = {B}\n}}\n', "geni_profile.p["),
    (f"removed {{\n  from = {A}\n  why = {{\n    a = 1\n  }}\n}}\n", "why"),
])
def test_a_block_it_cannot_read_is_named_and_the_others_read(text: str, named: str):
    found = batches.read(f"moved {{\n  from = {B}\n  to   = {A}\n}}\n{text}")
    assert found.moved == [(B, A)] and found.removed == []
    assert len(found.unread) == 1 and named in found.unread[0]


_LABELS = ("geni_profile.staraja_metka", "geni_profile.foma_lukich_brjukvin")


def test_the_batch_back_ends_where_a_commented_moved_starts(tmp_path: Path):
    # `staraja_metka → foma…` stands in the config, its comment on the opening line: the batch back must not lead a
    # second address into foma… beside it — Terraform refuses two («ambiguous move statements»).
    old, now = _LABELS
    with _zamanilovka(tmp_path) as v:
        (_geni_dir(v) / "_moved_manual_profiles.tf").write_text(
            f"moved {{ # 2024\n  from = {old}\n  to   = {now}\n}}\n", encoding="utf-8")
        assert _run(v, _settled(v), tmp_path, "--write") == 0
        back = {to for _, to in batches.read(
            (_geni_dir(v) / r1_migrate.REVERSE_FILE).read_text(encoding="utf-8")).moved}
    assert old in back and now not in back


def test_a_migration_refuses_a_block_it_cannot_read(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    with _zamanilovka(tmp_path) as v:
        (_geni_dir(v) / "_moved_manual_profiles.tf").write_text(
            f"moved {{\n  from = {_LABELS[0]}\n}}\n", encoding="utf-8")
        before = _texts(v)
        assert _run(v, _settled(v), tmp_path, "--write") == 1
        assert _texts(v) == before
    err = capsys.readouterr().err
    assert "_moved_manual_profiles.tf" in err and _LABELS[0] in err


def _r1(v: Path) -> None:
    _keyed_folds(v)
    _geni_dir(v).mkdir(parents=True, exist_ok=True)


def _p(key: str) -> str:
    return address.render("geni_profile", key)


def test_the_generator_refuses_a_block_it_cannot_read(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    with village(tmp_path) as v:
        _r1(v)
        (_geni_dir(v) / "_moved_by_hand.tf").write_text(f"moved {{\n  from = {_p('x')}\n}}\n", encoding="utf-8")
        assert generate_tf.main(["--village", str(v)]) == 2
    assert "_moved_by_hand.tf" in capsys.readouterr().err


def test_a_rename_keeps_a_commented_moved_of_its_file(tmp_path: Path):
    with village(tmp_path) as v:
        _r1(v)
        (v / PERSON_IDS).write_text(f"moved {{ # 2024\n  from = {_p('foma')}\n  to   = {_p('foma_l')}\n}}\n",
                                    encoding="utf-8")
        assert _rename(v, f"{AGAFIJA}={CHERNILKINA}") == 0
        assert batches.read((v / PERSON_IDS).read_text(encoding="utf-8")).moved == [
            (_p(AGAFIJA), _p(CHERNILKINA)), (_p("foma"), _p("foma_l"))]


@pytest.mark.parametrize("name", ["_moved_person_ids.tf", "_moved_by_hand.tf", "_moved_r1.tf"])
def test_a_rename_refuses_a_block_it_cannot_read(tmp_path: Path, capsys: pytest.CaptureFixture[str], name: str):
    with village(tmp_path) as v:
        _r1(v)
        (_geni_dir(v) / name).write_text(f"moved {{\n  from = {_p('foma')}\n}}\n", encoding="utf-8")
        before = _texts(v)
        assert _rename(v, f"{AGAFIJA}={CHERNILKINA}") == 1
        assert _texts(v) == before
    assert name in capsys.readouterr().err


@pytest.mark.parametrize(("name", "said"), [("_moved_person_ids.tf", "removed"), ("_moved_r1.tf", "миграции")])
def test_a_rename_refuses_a_removed_it_would_drop(tmp_path: Path, capsys: pytest.CaptureFixture[str], name: str,
                                                  said: str):
    with village(tmp_path) as v:
        _r1(v)
        (_geni_dir(v) / name).write_text(f"removed {{\n  from = {_p('foma')}\n}}\n", encoding="utf-8")
        before = _texts(v)
        assert _rename(v, f"{AGAFIJA}={CHERNILKINA}") == 1
        assert _texts(v) == before
    err = capsys.readouterr().err
    assert name in err and said in err


@pytest.mark.parametrize("name", ["_moved_person_ids.tf", "_moved_r1.tf"])
def test_a_prune_refuses_a_removed_it_would_drop(tmp_path: Path, name: str):
    (tmp_path / name).write_text(f"removed {{\n  from = {_p('foma')}\n}}\n", encoding="utf-8")
    with pytest.raises(SystemExit, match=name):
        stale_moved._read(tmp_path)  # pyright: ignore[reportPrivateUsage]


def test_a_finish_refuses_a_migration_it_cannot_read(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    with village(tmp_path) as v:
        _r1(v)
        (_geni_dir(v) / r1_migrate.MOVED_FILE).write_text(f"moved {{\n  from = {_p('foma')}\n}}\n", encoding="utf-8")
        assert r1_finish.main(["--village", str(v)]) == 1
    assert r1_migrate.MOVED_FILE in capsys.readouterr().err


def test_a_new_persons_id_is_not_chosen_past_a_block_it_cannot_read(tmp_path: Path):
    with village(tmp_path) as v:
        _r1(v)
        (_geni_dir(v) / "_moved_by_hand.tf").write_text(f"moved {{\n  from = {_p('foma')}\n}}\n", encoding="utf-8")
        writer = fold_writer._Writer(v, fold_writer.village_map(v), ())  # pyright: ignore[reportPrivateUsage]
        with pytest.raises(fold_writer.Refused, match=r"_moved_by_hand\.tf"):
            writer.fresh("_1850_03_04_marfa_ivanovna_mk_births_9_god_parent_2")
