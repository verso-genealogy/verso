"""An act of divorce with no number: `divorce(None, …)`, as `birth()` and `death()` take one.

An act the register left unnumbered is read all the same: the records JSON writes and reads it back, its id is
made, the Familio CSV leaves the number's cell empty, and the facts cite it as «none».
"""
from __future__ import annotations

import json
from calendar import Month
from typing import Any

from jsonschema import Draft202012Validator

from verso.core.records.decode import decode_file
from verso.core.records.encode import encode_namespace
from verso.core.records.graph import first_difference
from verso.core.records.ids import Ids
from verso.core.records.replay import replay_file
from verso.core.records.schema import build_schema
from verso.ru.domain import person
from verso.ru.dsl.records.divorces import divorce, divorce_records
from verso.ru.exporters.csv_familio import DivorceRecordsCsvFamilioExporter
from verso.ru.facts.extract.divorces import facts_from_divorces
from verso.ru.facts.model import AssertionSet, SpouseOf


def _divorces() -> Any:
    return divorce_records("ГА Глуповской области", "10", "4", "4071", "Маниловка", "", 1925,
                           divorce(None, 3, Month.JULY, husband=person("Иванъ"), wife=person("Анна"), husband_age=24),
                           divorce(2, 5, Month.JULY, husband=person("Петръ"), wife=person("Марія")))


def test_an_unnumbered_divorce_writes_and_reads_back():
    ns = {"divorces": _divorces()}
    data = json.loads(json.dumps(encode_namespace(ns, village="Маниловка", file="1925/f.py", sha256="0" * 64, ids=Ids()),
                                 ensure_ascii=False))
    assert not list(Draft202012Validator(build_schema()).iter_errors(data))
    first, second = data["documents"][0]["pages"][0]["records"]
    assert first["written"]["number"] is None and second["written"]["number"] == 2
    assert first["id"] and first["id"] != second["id"]
    assert first_difference(ns, decode_file(data)) is None
    assert first_difference(ns, replay_file(data)) is None


def test_an_unnumbered_divorce_has_an_empty_number_in_the_csv_and_is_cited_as_none():
    records = _divorces()
    table = DivorceRecordsCsvFamilioExporter().table(records)
    first, second = table.text_rows()
    number = table.headers.index("№ записи")
    assert (first[number], second[number]) == ("", "2")
    facts = AssertionSet(facts_from_divorces([(r, "divorces_1925.py") for r in records.records], village="Маниловка"))
    assert {a.cite.record_num for a in facts.of(SpouseOf)} == {"none", "2"}
