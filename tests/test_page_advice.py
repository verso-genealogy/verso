"""What a remark on a household advises on the page (`ui.finding.*`) clears it: each case is a household the rule finds, and
the same household as someone leaves it who did what the text says. The linters of its members then say nothing."""
from __future__ import annotations

import pytest

from test_linters_on_json_samples import load_sample
from verso.core.pipeline.load import record_namespace
from verso.core.records.encode import encode_namespace
from verso.core.records.ids import Ids
from verso.ru.linters import on_json

#: The codes of who is whose in a household, and of the age 0.
CODES = [c for c in on_json.SUPPORTED if c.startswith(("CPL", "PM", "HID")) or c == "CAI003"]

HEAD = 'member(1, person("Лука", "Ивановъ"), CensusRole.HEAD, age=50)'
SON = 'member(2, person("Фома", "Лукинъ"), CensusRole.SON, ref_member=1, age=30)'
WIFE = 'member(3, person("Анна", "Петрова"), CensusRole.DAUGHTER_IN_LAW, {} age=28)'
GRANDSON = 'member(3, person("Петръ", "Ѳоминъ"), CensusRole.GRANDSON, {} age=4)'


def _hidden(number: int, name: str, links: str = "") -> str:
    return f'member({number}, person("{name}"), {links} hidden=True)'


CASES: dict[str, tuple[str, list[str], list[str]]] = {
    "the father is written here: his number": (
        "CPL002", [HEAD, SON, GRANDSON.format("")], [HEAD, SON, GRANDSON.format("parent_member=2,")]),
    "the father is not here: a hidden row": (
        "CPL002", [HEAD, GRANDSON.format("")], [HEAD, GRANDSON.format("parent_member=4,"), _hidden(4, "Фома")]),
    "the husband is written here: his number": (
        "CPL003", [HEAD, SON, WIFE.format("")], [HEAD, SON, WIFE.format("ref_member=2,")]),
    "the husband is not here: a hidden row with no role": (
        "CPL003", [HEAD, WIFE.format("")], [HEAD, WIFE.format(""), _hidden(4, "Фома", "ref_member=3, spouse_member=3,")]),
    "a hidden father in «to member no.»: to «parent no.»": (
        "CPL006", [HEAD, GRANDSON.format("ref_member=4,"), _hidden(4, "Фома")],
        [HEAD, GRANDSON.format("parent_member=4,"), _hidden(4, "Фома")]),
    "a hidden husband in «to member no.»: her number in his row": (
        "CPL006", [HEAD, WIFE.format("ref_member=4,"), _hidden(4, "Фома")],
        [HEAD, WIFE.format(""), _hidden(4, "Фома", "ref_member=3, spouse_member=3,")]),
    "a link with no role: the parent": (
        "CPL007", [HEAD, 'member(2, person("Фома"), ref_member=1, age=30)'],
        [HEAD, 'member(2, person("Фома"), ref_member=1, parent_member=1, age=30)']),
    "a son's second reference to his father: it goes": (
        "CPL008", [HEAD, SON.replace("age=30", "secondary_role=CensusRole.SON, secondary_ref_member=1, age=30")], [HEAD, SON]),
    "a number the household lacks: it goes": (
        "CPL009", [HEAD, 'member(2, person("Марья"), CensusRole.DAUGHTER, ref_member=1, parent_member=9, age=30)'],
        [HEAD, 'member(2, person("Марья"), CensusRole.DAUGHTER, ref_member=1, age=30)']),
    "one person in two fields: «parent no.» goes": (
        "PM001", [HEAD, SON.replace("age=30", "parent_member=1, age=30")], [HEAD, SON]),
    "the age 0 of an infant: in months": (
        "CAI003", [HEAD, SON.replace("age=30", "age=0")], [HEAD, SON.replace("age=30", 'age="6 мес"')]),
    "«absent from the roll» and not hidden: the mark": (
        "HID002", [HEAD, SON.replace("age=30", 'comment="Отсутствует в РС"')],
        [HEAD, SON.replace("age=30", 'comment="Отсутствует в РС", hidden=True')]),
}


def _found(members: list[str]) -> set[str]:
    module = load_sample('sample = census_records("ГАВО", "431", "1", "100", "Горюхино", 1858, household("1", '
                         f'{", ".join(members)}))')
    assert module is not None, members
    doc = encode_namespace(record_namespace(module), village="Горюхино", file="roll.py", sha256="-", ids=Ids())
    return {f.code for f in on_json.lint_records(doc, codes=CODES)}


@pytest.mark.parametrize("case", CASES)
def test_the_advice_clears_the_remark(case: str):
    code, before, after = CASES[case]
    assert code in _found(before)
    assert _found(after) == set()
