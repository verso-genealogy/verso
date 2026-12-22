"""Records v1: which held lists hold a record (`listed`, beside `review`).

`review` says reviewed / held / on_geni, as it always did. A record that a list other than Geni's holds (Familio's,
`verso.core.targets.familio.held`) also writes `listed`: every list whose mark it carries, in the order of
`ratchet.HELD_LISTS`. A record on Geni's list alone writes none, so an export of a village without another list is
byte for byte what it was."""
from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import Any

import pytest

import records_fixture as fixture
import village_fixture
from verso.core import ratchet
from verso.core.pipeline import records
from verso.core.pipeline.load import load_module, village_modules
from verso.core.pipeline.records import StaleRecords, export_village
from verso.core.records import FormatError
from verso.core.records.decode import decode_file
from verso.core.records.encode import HELD_MARKS, encode_namespace
from verso.core.records.ids import Ids
from verso.core.records.replay import replay_file
from verso.core.records.schema import build_schema
from verso.core.targets.familio.held import LIST_FILE as FAMILIO_FILE
from verso.core.targets.familio.held import ON_FAMILIO
from verso.core.targets.geni.held import ON_GENI


def _encode(ns: dict[str, Any]) -> dict[str, Any]:
    return encode_namespace(ns, village="Маниловка", file="1900/fixture.py", sha256="0" * 64, ids=Ids())


def _births(doc: dict[str, Any]) -> list[dict[str, Any]]:
    return [r for p in doc["documents"][0]["pages"] for r in p["records"]]


def _marked() -> dict[str, Any]:
    """The fixture with its held births marked: [1] on Familio's list alone, [2] on both (it is on Geni's already)."""
    ns = fixture.namespace()
    vars(ns["births"].records[1])[ON_FAMILIO] = True
    vars(ns["births"].records[2])[ON_FAMILIO] = True
    return ns


def _json(doc: dict[str, Any]) -> dict[str, Any]:
    return json.loads(json.dumps(doc, ensure_ascii=False))


# --- the encoder ---------------------------------------------------------------------------------------------------


def test_the_marks_are_the_ratchets_lists_in_its_order() -> None:
    assert HELD_MARKS == tuple((h.target, h.mark) for h in ratchet.HELD_LISTS.values())


def test_a_record_on_familios_list_alone_is_held_and_lists_familio() -> None:
    record = _births(_encode(_marked()))[1]
    assert record["review"] == "held" and record["listed"] == ["familio"]


def test_a_record_on_both_lists_is_on_geni_and_lists_both() -> None:
    record = _births(_encode(_marked()))[2]
    assert record["review"] == "on_geni" and record["listed"] == ["geni", "familio"]


def test_geni_alone_writes_no_listed_and_the_export_is_as_before() -> None:
    plain = _encode(fixture.namespace())
    assert not any("listed" in r for r in _births(plain))
    assert _births(plain)[2]["review"] == "on_geni"


def test_listed_stands_right_after_review() -> None:
    keys = list(_births(_encode(_marked()))[1])
    assert keys[keys.index("review") + 1] == "listed"


def test_familios_mark_on_a_reviewed_record_is_refused() -> None:
    ns = fixture.namespace()
    vars(ns["births"].records[0])[ON_FAMILIO] = True
    with pytest.raises(FormatError, match="on_familio"):
        _encode(ns)


def test_the_schema_takes_listed_and_refuses_an_unknown_list() -> None:
    import jsonschema

    doc = _encode(_marked())
    jsonschema.validate(doc, build_schema())
    bad = copy.deepcopy(doc)
    _births(bad)[1]["listed"] = ["familio", "ancestry"]
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate(bad, build_schema())


# --- decode and replay --------------------------------------------------------------------------------------------


def _flags(ns: dict[str, Any]) -> list[tuple[bool, bool]]:
    return [(ON_GENI in vars(r), ON_FAMILIO in vars(r)) for r in ns["births"].records]


def test_decode_puts_each_mark_back_where_it_was() -> None:
    ns = _marked()
    back = decode_file(_json(_encode(ns)))
    assert _flags(back) == _flags(ns) == [(False, False), (False, True), (True, True), (False, False), (False, False)]


def test_a_decoded_file_encodes_byte_for_byte_again() -> None:
    doc = _json(_encode(_marked()))
    assert _encode(decode_file(copy.deepcopy(doc))) == doc


def test_replay_puts_each_mark_back_where_it_was() -> None:
    ns = _marked()
    back = replay_file(_json(_encode(ns)), context=False)
    assert _flags(back) == _flags(ns)


@pytest.mark.parametrize(("index", "review", "listed"), [
    (1, "held", ["ancestry"]),                 # a list the library does not know
    (1, "held", ["geni"]),                     # Geni's alone is `review: on_geni`, never `listed`
    (1, "held", ["geni", "familio"]),          # Geni's list holds it, so its review is on_geni
    (2, "on_geni", ["familio"]),               # on_geni, yet `listed` leaves Geni's out
    (2, "on_geni", ["familio", "geni"]),       # out of order
    (1, "held", ["familio", "familio"]),       # twice
    (1, "held", []),                           # empty
    (0, "reviewed", ["familio"]),              # a reviewed record is on no list
    (1, "held", [["familio"]]),                # not a list's name at all
    (1, "held", "familio"),                    # not an array
])
def test_decode_refuses_a_listed_that_does_not_agree(index: int, review: str, listed: list[str]) -> None:
    doc = _json(_encode(_marked()))
    node = _births(doc)[index]
    node["review"], node["listed"] = review, listed
    with pytest.raises(FormatError):
        decode_file(doc)


# --- the export and JSON mode -------------------------------------------------------------------------------------


@pytest.fixture
def village(tmp_path: Path) -> Path:
    return village_fixture.root(tmp_path) / "Маниловка"


BIRTHS = "1900/manilovka_births_1900.py"


def _held_line(village: Path) -> tuple[int, ratchet.Entry]:
    """The first held record of the fixture's births, as a list's line."""
    path = village / BIRTHS
    module = load_module(path)
    k, p = next((k, p) for k, (r, p) in enumerate(ratchet.pair(path.read_text(encoding="utf-8"), module))
                if ratchet.unreviewed(r))
    return k, ratchet.Entry(BIRTHS, p.fingerprint, p.label)


def _list_familio(village: Path) -> int:
    k, line = _held_line(village)
    (village / FAMILIO_FILE).write_text(ratchet.format_list([line], header=ratchet.FAMILIO.header), encoding="utf-8")
    return k


def _exported_births(rec: Path) -> list[dict[str, Any]]:
    doc = json.loads((rec / "Маниловка" / "1900" / "manilovka_births_1900.json").read_text(encoding="utf-8"))
    return [r for d in doc["documents"] if "pages" in d for p in d["pages"] for r in p["records"]]


def test_the_export_writes_familios_list(village: Path, tmp_path: Path) -> None:
    k = _list_familio(village)
    export_village(village, tmp_path / "rec")
    record = _exported_births(tmp_path / "rec")[k]
    assert record["review"] == "held" and record["listed"] == ["familio"]


def test_familios_list_is_an_input_only_where_it_stands(village: Path, tmp_path: Path) -> None:
    export_village(village, tmp_path / "a")
    index = json.loads((tmp_path / "a" / "Маниловка" / "index.json").read_text(encoding="utf-8"))
    assert FAMILIO_FILE not in index["inputs"]
    _list_familio(village)
    export_village(village, tmp_path / "b")
    index = json.loads((tmp_path / "b" / "Маниловка" / "index.json").read_text(encoding="utf-8"))
    assert index["inputs"][FAMILIO_FILE]


def test_a_changed_familio_list_makes_the_export_stale(village: Path, tmp_path: Path) -> None:
    _list_familio(village)
    export_village(village, tmp_path / "rec")
    (village / FAMILIO_FILE).write_text(ratchet.FAMILIO.header, encoding="utf-8")
    with records.use(tmp_path / "rec"), pytest.raises(StaleRecords, match=FAMILIO_FILE.replace(".", r"\.")):
        load_module(village / BIRTHS)


def _familio(module: object) -> list[bool]:
    return [ON_FAMILIO in vars(r) for r in ratchet.runtime_records(vars(module))]


def test_json_mode_hands_familios_mark_only_to_a_walk_that_asks_for_it(village: Path, tmp_path: Path) -> None:
    """Geni's translation reads every admitted record (`admitted` takes either mark), so a record on Familio's list
    alone must not reach it from the JSON: the mark is the walk's to set, as from the DSL."""
    k = _list_familio(village)
    export_village(village, tmp_path / "rec")
    path = village / BIRTHS
    dsl_geni = dict(village_modules(village))[path]
    dsl_both = dict(village_modules(village, lists=("geni", "familio")))[path]
    assert _familio(dsl_geni)[k] is False and _familio(dsl_both)[k] is True
    with records.use(tmp_path / "rec"):
        assert _familio(load_module(path))[k] is False
        assert _familio(dict(village_modules(village))[path]) == _familio(dsl_geni)
        assert _familio(dict(village_modules(village, lists=("geni", "familio")))[path]) == _familio(dsl_both)
