"""A person's answers written into a village's folds (`verso.ru.consolidation.fold_decisions`): each answer reads back
from the folds as given, taken back it leaves the files as they were, and one that cannot be written leaves them alone.
The village is the folds' invented one, addressed by its records' ids."""
from __future__ import annotations

from collections.abc import Generator
from contextlib import contextmanager
from pathlib import Path

import pytest

from tests.ru.folds_fixture import village
from verso.core.folds.codec import decode, encode
from verso.core.folds.identity import Identity
from verso.core.folds.load import read_folds
from verso.core.pipeline.folds import village_identity, village_index
from verso.ru.consolidation.fold_decisions import Accept, Answer, Choose, Decision, Outcome, Pair, Status, decide
from verso.ru.folds.calls import options_of
from verso.ru.folds.check import findings
from verso.ru.folds.vocabulary import Accepted, Baptism, Birth, Date, Death, Event

WITNESS = "r1:Заманиловка/12-3-45/1849/marriage/3/witness1"
GROOM = "r1:Заманиловка/12-3-45/1849/marriage/3/groom"
GODPARENT = "r1:Заманиловка/12-3-46/1850/birth/m7/godparent1"
ANNA = "r1:Заманиловка/12-3-46/1850/birth/m7/godparent2"
FATHER = "r1:Заманиловка/12-3-46/1850/birth/m7/father"
CHILD = "r1:Заманиловка/12-3-46/1850/birth/m7/child"
FOMA_RS = "r1:Заманиловка/12-3-47/1850/household/4/member2"
BRIDE = "r1:Заманиловка/12-3-45/1849/marriage/3/bride"
UNREAD = "r1:Заманиловка/12-3-48/1851/birth/m1/godparent1"
UNREAD_CHILD = "r1:Заманиловка/12-3-48/1851/birth/m1/child"

_SAVVA = "savva_kuzmich_chernilkin"
_FOMA = "foma_lukich_brjukvin"

_PENDING = '''from verso.ru.dsl import Gender, Month, birth, birth_month, birth_records, person

zamanilovka_births_1851 = birth_records(
    "ГА Глуповской области", "12", "3", "48", "Заманиловка", "Никольская", 1851,
    *birth_month(Month.MAY,
                 birth(1, Gender.MALE, 9, 9, reviewed=False,
                       child=person("Прокопий"),
                       father=person("Фома", "Лукинъ", "Брюквинъ"),
                       mother=person("Агафья", "Петрова"),
                       god_parent1=person("Савва", "Кузьминъ", "Чернилкинъ"))),
)
'''

_CARD = '''from verso.ru.dsl import external_source_records, person, wwi_record

zamanilovka_external_1915 = external_source_records(
    "Заманиловка", wwi_record(person("Савва", "Кузьминъ", "Чернилкинъ"), source_url="https://example.org/card/111/"))
'''


@contextmanager
def _village(tmp: Path, *, tree: bool = False) -> Generator[Path]:
    from tests.ru.test_fold_writer import _r1  # pyright: ignore[reportPrivateUsage]
    with village(tmp) as v:
        _r1(v, legacy=False)
        (v / "1851").mkdir()
        (v / "1851" / "births_1851.py").write_text(_PENDING, encoding="utf-8")
        if tree:
            (v / "terraform" / "geni").mkdir(parents=True)
        yield v


def _files(v: Path) -> dict[str, str]:
    return {str(p.relative_to(v)): p.read_text(encoding="utf-8")
            for p in sorted([*(v / "persons").glob("*.py"), v / "geni.py"]) if p.is_file()}


def _decide(v: Path, decision: Decision) -> Outcome:
    outcome, = decide(v, [decision])
    return outcome


def _written(v: Path, decision: Decision) -> Outcome:
    """The decision written; the folds pass the whole check, and the same decision again changes nothing."""
    outcome = _decide(v, decision)
    assert (outcome.status, outcome.why) == (Status.WRITTEN, "")
    errors, _ = findings(v, translate=True)
    assert [str(e) for e in errors] == []
    after = _files(v)
    assert _decide(v, decision).status is Status.ALREADY
    assert _files(v) == after
    return outcome


def _refused(v: Path, decision: Decision) -> str:
    before = _files(v)
    outcome = _decide(v, decision)
    assert outcome.status is Status.REFUSED and outcome.files == ()
    assert _files(v) == before
    return outcome.why


def _add(v: Path, src: str, *, imports: str = "different, mention, person") -> None:
    (v / "persons" / "added.py").write_text(f"from verso.ru.dsl.persons import {imports}\n\n{src}\n", encoding="utf-8")


def _identity(v: Path) -> Identity:
    return village_identity(v)


# ── one person ──────────────────────────────────────────────────────────────────────────────────────────────────

def test_two_mentions_become_a_person_and_taken_back_leave_no_trace(tmp_path: Path) -> None:
    """With no Geni tree the entry of geni.py says nothing of a profile."""
    with _village(tmp_path) as v:
        before = _files(v)
        outcome = _written(v, Pair(GODPARENT, WITNESS, Answer.ONE))
        assert outcome.files == ("geni.py", "persons/chernilkin.py")
        assert f'geni("{_SAVVA}")\n' in _files(v)["geni.py"]
        assert _identity(v).of(WITNESS) == _identity(v).of(GODPARENT) == _SAVVA
        _written(v, Pair(GODPARENT, WITNESS, Answer.UNKNOWN))
        assert _files(v) == before


@pytest.mark.parametrize("pair", [(GODPARENT, WITNESS), (WITNESS, GODPARENT)])
def test_with_a_geni_tree_the_earlier_record_keeps_its_profile(tmp_path: Path, pair: tuple[str, str]) -> None:
    with _village(tmp_path, tree=True) as v:
        before = _files(v)
        _written(v, Pair(*pair, Answer.ONE))
        assert f'geni("{_SAVVA}",\n     keeper="{WITNESS}",\n     moved=True)' in _files(v)["geni.py"]
        _written(v, Pair(*pair, Answer.UNKNOWN))
        assert _files(v) == before


@pytest.mark.parametrize("pair", [(FATHER, FOMA_RS), (FOMA_RS, FATHER)])
def test_a_mention_joins_the_fold_of_the_other(tmp_path: Path, pair: tuple[str, str]) -> None:
    with _village(tmp_path) as v:
        before = _files(v)
        _written(v, Pair(*pair, Answer.ONE))
        assert _identity(v).members(_FOMA) == (GROOM, FATHER, FOMA_RS)
        _written(v, Pair(FATHER, FOMA_RS, Answer.UNKNOWN))
        assert _files(v) == before


def test_two_folds_are_not_joined(tmp_path: Path) -> None:
    with _village(tmp_path) as v:
        assert "agafija_petrovna_brjukvina" in _refused(v, Pair(GROOM, BRIDE, Answer.ONE))


def test_a_record_not_read_yet_joins_by_its_mention_and_two_of_them_wait(tmp_path: Path) -> None:
    with _village(tmp_path, tree=True) as v:
        before = _files(v)
        outcome = _decide(v, Pair(UNREAD, UNREAD_CHILD, Answer.ONE))
        assert (outcome.status, outcome.files) == (Status.WAITS, ()) and outcome.why
        assert _files(v) == before
        _written(v, Pair(UNREAD, WITNESS, Answer.ONE))
        assert _identity(v).members(_SAVVA) == (WITNESS, UNREAD)
        assert f'keeper="{WITNESS}"' in _files(v)["geni.py"]
        _written(v, Pair(GODPARENT, UNREAD, Answer.ONE))
        assert _identity(v).members(_SAVVA) == (WITNESS, UNREAD, GODPARENT)


def test_what_is_no_mention_of_a_person_is_refused(tmp_path: Path) -> None:
    with _village(tmp_path) as v:
        assert "m99" in _refused(v, Pair(WITNESS, "r1:Заманиловка/12-3-46/1850/birth/m99/child", Answer.ONE))
        assert _refused(v, Pair(WITNESS, WITNESS, Answer.APART))


def test_a_card_has_no_year_and_never_keeps_the_profile(tmp_path: Path) -> None:
    with _village(tmp_path, tree=True) as v:
        (v / "1915").mkdir()
        (v / "1915" / "external_1915.py").write_text(_CARD, encoding="utf-8")
        card = next(p for p, _ in village_index(v).items() if "/card/" in p)
        _written(v, Pair(card, WITNESS, Answer.ONE))
        assert f'keeper="{WITNESS}"' in _files(v)["geni.py"]


def test_with_no_tree_a_person_of_an_unread_record_takes_a_read_one(tmp_path: Path) -> None:
    """There is no profile to ask after: the entry says only that Geni's side of the fold is there."""
    with _village(tmp_path) as v:
        _add(v, f'person("savva", mention("{UNREAD}", "{_SAVVA}"))', imports="mention, person")
        _written(v, Pair(UNREAD, WITNESS, Answer.ONE))
        assert _identity(v).members("savva") == (UNREAD, WITNESS)
        assert 'geni("savva")\n' in _files(v)["geni.py"]


def test_what_is_not_written_out_is_refused_and_the_rest_go_on(tmp_path: Path) -> None:
    """A call made in a loop, under another name, or beside another on its line: nothing the writer can edit."""
    a, b = (f'mention("{x}", "{_SAVVA}")' for x in (WITNESS, GODPARENT))
    anna = f'mention("{ANNA}", "anna_ivanovna_brjukvina")'
    for case, imports, src in (
            ("loop", "different, mention", f"for _ in range(1):\n    different({a}, {b})"),
            ("one line", "different, mention", f"different({a}, {b}); different({a}, {anna})"),
            ("other name", "mention, person as p", f'p("savva", {a}, {b})\n')):
        with _village(tmp_path / case) as v:
            _add(v, src, imports=imports)
            before = _files(v)
            pair = Pair(WITNESS, UNREAD if case == "other name" else GODPARENT, Answer.ONE)
            first, second = decide(v, [pair, Pair(GROOM, ANNA, Answer.APART)])
            assert (first.status, second.status) == (Status.REFUSED, Status.WRITTEN), case
            assert first.why and _files(v)["persons/added.py"] == before["persons/added.py"], case


# ── two people ──────────────────────────────────────────────────────────────────────────────────────────────────

def test_two_people_are_said_and_taken_back(tmp_path: Path) -> None:
    with _village(tmp_path) as v:
        before = _files(v)
        outcome = _written(v, Pair(WITNESS, GODPARENT, Answer.APART))
        assert outcome.files == ("persons/chernilkin.py",)
        assert _files(v)["persons/chernilkin.py"] == (
            "# Заманиловка: person folds.\nfrom verso.ru.dsl.persons import different, mention\n\n"
            f'different(mention("{WITNESS}", "{_SAVVA}"),\n          mention("{GODPARENT}", "{_SAVVA}"))\n')
        assert _identity(v).apart(GODPARENT, WITNESS)
        _written(v, Pair(GODPARENT, WITNESS, Answer.UNKNOWN))
        assert _files(v) == before


def test_a_new_answer_takes_the_place_of_the_old(tmp_path: Path) -> None:
    with _village(tmp_path) as v:
        _written(v, Pair(WITNESS, GODPARENT, Answer.APART))
        _written(v, Pair(WITNESS, GODPARENT, Answer.ONE))
        assert "different" not in "".join(_files(v).values())
        _written(v, Pair(WITNESS, GODPARENT, Answer.APART))
        assert "person(" not in _files(v)["persons/chernilkin.py"]
        assert _identity(v).of(WITNESS) == WITNESS


def test_a_mention_said_to_be_another_leaves_the_fold(tmp_path: Path) -> None:
    with _village(tmp_path) as v:
        _written(v, Pair(FATHER, FOMA_RS, Answer.ONE))
        _written(v, Pair(FATHER, FOMA_RS, Answer.APART))
        now = _identity(v)
        assert now.members(_FOMA) == (GROOM, FATHER)
        assert now.apart(GROOM, FOMA_RS), "apart from the person, whichever of its mentions is asked of"


def test_a_mention_first_in_its_call_leaves_the_others_written_as_they_were(tmp_path: Path) -> None:
    with _village(tmp_path) as v:
        _written(v, Pair(FATHER, GROOM, Answer.UNKNOWN))
        assert _files(v)["persons/brjukvin.py"].splitlines()[3:6] == [
            f'person("{_FOMA}",', f'       mention("{FATHER}", "{_FOMA}"),',
            '       name=Name(surname="Брюквин", aliases=["Брюквинъ"]),']


def test_the_mention_whose_profile_the_fold_keeps_stays(tmp_path: Path) -> None:
    with _village(tmp_path, tree=True) as v:
        assert _FOMA in _refused(v, Pair(GROOM, FATHER, Answer.APART))


def test_what_someone_wrote_a_comment_on_stays(tmp_path: Path) -> None:
    with _village(tmp_path) as v:
        said = f'different(mention("{WITNESS}", "{_SAVVA}"), mention("{GODPARENT}", "{_SAVVA}"))'
        _add(v, f"# Дядя и племянник.\n{said}")
        assert "added.py:4" in _refused(v, Pair(WITNESS, GODPARENT, Answer.ONE))
        assert _refused(v, Pair(WITNESS, GODPARENT, Answer.UNKNOWN))
        _add(v, f'person("savva",\n       mention("{WITNESS}", "{_SAVVA}"),\n'
                f'       mention("{GODPARENT}", "{_SAVVA}"),  # тот же сват\n       mention("{UNREAD}", "{_SAVVA}"))')
        assert GODPARENT in _refused(v, Pair(WITNESS, GODPARENT, Answer.APART))
        assert _decide(v, Pair(WITNESS, UNREAD, Answer.UNKNOWN)).status is Status.WRITTEN


def test_a_person_of_one_mention_stays_where_it_holds_something(tmp_path: Path) -> None:
    """A comment above it or above its Geni side, a fact of it, its id named elsewhere, its profile live under its id."""
    pair = f'person("savva",\n       mention("{WITNESS}", "{_SAVVA}"),\n       mention("{GODPARENT}", "{_SAVVA}")%s)'
    said = {"comment": "# Кум Фомы.\n" + pair % "",
            "fact": pair % ',\n       name=Name(given="Савва")',
            "named": pair % "" + f'\n\ndifferent("savva", mention("{ANNA}", "anna_ivanovna_brjukvina"))',
            "alone": pair % "", "geni comment": pair % ""}
    for case, src in said.items():
        with _village(tmp_path / case) as v:
            _add(v, src, imports="Name, different, mention, person")
            geni = v / "geni.py"
            above = "\n# Профиль ведёт другой участник." if case == "geni comment" else ""
            geni.write_text(geni.read_text(encoding="utf-8") + f'{above}\ngeni("savva")\n', encoding="utf-8")
            _written(v, Pair(WITNESS, GODPARENT, Answer.UNKNOWN))
            assert ("savva" in {p.id for p in _identity(v).persons()}) == (case != "alone"), case
            assert ('geni("savva")' in _files(v)["geni.py"]) == (case != "alone"), case


def test_a_person_whose_profile_is_live_keeps_its_id(tmp_path: Path) -> None:
    with _village(tmp_path, tree=True) as v:
        assert _decide(v, Pair(WITNESS, GODPARENT, Answer.ONE)).status is Status.WRITTEN
        outcome, = decide(v, [Pair(WITNESS, GODPARENT, Answer.UNKNOWN)], held=[_SAVVA])
        assert outcome.status is Status.WRITTEN
        assert _identity(v).members(_SAVVA) == (WITNESS,)


def test_a_different_of_three_is_for_its_author(tmp_path: Path) -> None:
    with _village(tmp_path) as v:
        _add(v, f'different(mention("{WITNESS}", "{_SAVVA}"), mention("{GODPARENT}", "{_SAVVA}"),\n'
                f'          mention("{UNREAD}", "{_SAVVA}"))', imports="different, mention")
        assert _decide(v, Pair(UNREAD, WITNESS, Answer.APART)).status is Status.ALREADY
        assert "added.py:3" in _refused(v, Pair(UNREAD, WITNESS, Answer.UNKNOWN))


# ── a disagreement known ────────────────────────────────────────────────────────────────────────────────────────

def test_a_disagreement_is_accepted_and_taken_back(tmp_path: Path) -> None:
    with _village(tmp_path) as v:
        before = _files(v)
        outcome = _written(v, Accept("father", (GROOM, FATHER)))
        assert outcome.files == ("persons/brjukvin.py",)
        assert f'\n       accepted=[Accepted("father", "{GROOM}", "{FATHER}")])' in _files(v)["persons/brjukvin.py"]
        assert _decide(v, Accept("father", (FATHER, GROOM))).status is Status.ALREADY
        _written(v, Accept("order", (GROOM, FATHER)))
        person = _identity(v).person(_FOMA)
        assert person is not None
        assert options_of(person).accepted == (Accepted("father", GROOM, FATHER), Accepted("order", GROOM, FATHER))
        _written(v, Accept("father", (GROOM, FATHER), accepted=False))
        _written(v, Accept("order", (GROOM, FATHER), accepted=False))
        assert _files(v) == before


def _accepted(v: Path) -> tuple[Accepted, ...]:
    person = _identity(v).person(_FOMA)
    assert person is not None
    return options_of(person).accepted


def test_the_reason_is_written_with_it_and_another_replaces_it(tmp_path: Path) -> None:
    with _village(tmp_path) as v:
        _written(v, Accept("order", (GROOM, FATHER)))
        kept = _files(v)
        _written(v, Accept("father", (GROOM, FATHER), why="описка: \"Лукин\"\n  вместо Ильин"))
        assert _accepted(v) == (Accepted("order", GROOM, FATHER), Accepted("father", GROOM, FATHER, why="описка: \"Лукин\" вместо Ильин"))
        _written(v, Accept("father", (FATHER, GROOM), why="жена та же"))
        assert [(a.check, a.why) for a in _accepted(v)] == [("order", None), ("father", "жена та же")]
        assert _decide(v, Accept("father", (GROOM, FATHER))).status is Status.ALREADY, "a reason not named stays"
        _written(v, Accept("father", (GROOM, FATHER), why=""))
        assert [(a.check, a.why) for a in _accepted(v)] == [("order", None), ("father", None)]
        _written(v, Accept("father", (GROOM, FATHER), why="жена та же"))
        _written(v, Accept("father", (GROOM, FATHER), accepted=False))
        assert _files(v) == kept


def test_a_reason_may_hold_a_hash_and_the_answer_is_still_the_programs(tmp_path: Path) -> None:
    with _village(tmp_path) as v:
        _written(v, Pair(GROOM, FOMA_RS, Answer.ONE))
        _written(v, Accept("father", (GROOM, FATHER), why="запись #5, https://example.org/#a"))
        _written(v, Accept("father", (GROOM, FATHER), why="то же # снова"))
        _written(v, Accept("born", (GROOM, FOMA_RS), why="лист #2"))
        _written(v, Pair(GROOM, FOMA_RS, Answer.APART))
        assert [a.check for a in _accepted(v)] == ["father"]
        _written(v, Accept("father", (GROOM, FATHER), accepted=False))
        assert _accepted(v) == ()


def test_another_reason_stands_where_the_first_stood(tmp_path: Path) -> None:
    """The comments beside `accepted=` stay with it, and what a person wrote inside it is not the program's to change."""
    with _village(tmp_path) as v:
        _written(v, Accept("father", (GROOM, FATHER), why="описка"))
        _written(v, Accept("born", (GROOM, FATHER)))
        rel, = (p for p in (v / "persons").glob("*.py") if "Accepted(" in p.read_text(encoding="utf-8"))
        text, end = rel.read_text(encoding="utf-8"), f'"{FATHER}")])'
        assert text.count(end) == 1
        noted = text.replace(end, end.removesuffix(")") + ",  # помета\n       )")
        rel.write_text(noted, encoding="utf-8")
        outcome = _decide(v, Accept("father", (GROOM, FATHER), why="жена та же"))
        assert outcome.status is Status.WRITTEN, outcome.why
        assert rel.read_text(encoding="utf-8") == noted.replace('why="описка"', 'why="жена та же"')


def test_an_answer_written_twice_is_one_after_another_reason(tmp_path: Path) -> None:
    with _village(tmp_path) as v:
        _written(v, Accept("father", (GROOM, FATHER)))
        rel, = (p for p in (v / "persons").glob("*.py") if "Accepted(" in p.read_text(encoding="utf-8"))
        text, one = rel.read_text(encoding="utf-8"), f'Accepted("father", "{GROOM}", "{FATHER}")'
        rel.write_text(text.replace(one, f"{one}, {one}"), encoding="utf-8")
        _written(v, Accept("father", (GROOM, FATHER), why="описка"))
        assert _accepted(v) == (Accepted("father", GROOM, FATHER, why="описка"),)


def test_a_reason_the_program_cannot_read_is_left_alone(tmp_path: Path) -> None:
    with _village(tmp_path) as v:
        _written(v, Accept("father", (GROOM, FATHER), why="описка"))
        rel, = (p for p in (v / "persons").glob("*.py") if "Accepted(" in p.read_text(encoding="utf-8"))
        rel.write_text(rel.read_text(encoding="utf-8").replace('why="описка"', 'why=str("описка")'), encoding="utf-8")
        _refused(v, Accept("father", (GROOM, FATHER), why="другая"))
        _refused(v, Accept("father", (GROOM, FATHER), accepted=False))


def test_the_reports_hear_what_was_accepted(tmp_path: Path) -> None:
    """Through the village's files: the folds, the translation and the report of `verso facts --check birth-claims`."""
    from verso.ru.cli.facts import birth_claims
    from verso.ru.cli.facts_snapshot import findings_snapshot

    def counted() -> str:
        return next(line for line in findings_snapshot(v).splitlines() if line.split()[:1] == ["birth-claims"])
    with _village(tmp_path) as v:
        births = v / "1850" / "zamanilovka_births_1850.py"      # the groom is 22 in 1849
        text, father = births.read_text(encoding="utf-8"), 'father=person("Фома", "Лукинъ", "Брюквинъ")'
        assert text.count(father) == 1
        births.write_text(text.replace(father, f"{father}, father_age=60"), encoding="utf-8")
        report, code = birth_claims(v)
        assert code == 1 and "Фома" in report
        before = counted()
        assert _decide(v, Accept("born", (GROOM, FATHER), why="описка")).status is Status.WRITTEN
        assert birth_claims(v)[1] == 0 and counted() != before


def test_what_was_accepted_of_a_mention_goes_with_it(tmp_path: Path) -> None:
    with _village(tmp_path) as v:
        _written(v, Pair(GROOM, FOMA_RS, Answer.ONE))
        _written(v, Accept("born", (GROOM, FOMA_RS)))
        _written(v, Accept("father", (GROOM, FATHER)))
        _written(v, Pair(GROOM, FOMA_RS, Answer.APART))
        person = _identity(v).person(_FOMA)
        assert person is not None and options_of(person).accepted == (Accepted("father", GROOM, FATHER),)


def test_a_disagreement_of_two_people_is_not_accepted(tmp_path: Path) -> None:
    with _village(tmp_path) as v:
        assert WITNESS in _refused(v, Accept("father", (GROOM, WITNESS)))
        assert "age" in _refused(v, Accept("age", (GROOM, FATHER)))
        assert _decide(v, Accept("father", (GROOM, WITNESS), accepted=False)).status is Status.ALREADY


def test_accepted_is_on_the_persons_own_mentions(tmp_path: Path) -> None:
    with _village(tmp_path) as v:
        _add(v, f'person("savva", mention("{WITNESS}", "{_SAVVA}"),\n'
                f'       accepted=[Accepted("born", "{WITNESS}", "{GODPARENT}")])', imports="Accepted, mention, person")
        _, errors = read_folds(v)
        assert [GODPARENT in str(e) for e in errors] == [True]


def test_accepted_survives_the_folds_json_and_moves_nothing_translated(tmp_path: Path) -> None:
    from verso.ru.targets.geni.legacy_config import legacy_config, structure
    with _village(tmp_path) as v:
        config = structure(legacy_config(v).profiles_to_consolidate)
        _written(v, Accept("father", (GROOM, FATHER)))
        _written(v, Accept("born", (GROOM, FATHER), why="описка"))
        folds, _ = read_folds(v)
        doc = encode(folds, v, {})
        person = next(p for p in doc["persons"] if p["id"] == _FOMA)  # pyright: ignore
        assert person["written"]["accepted"] == [  # pyright: ignore
            {"kind": "Accepted", "check": "father", "mentions": [GROOM, FATHER]},
            {"kind": "Accepted", "check": "born", "mentions": [GROOM, FATHER], "why": "описка"}]
        back = next(p for p in decode(doc).persons if p.id == _FOMA)
        assert options_of(back).accepted == (Accepted("father", GROOM, FATHER), Accepted("born", GROOM, FATHER, why="описка"))
        assert structure(legacy_config(v).profiles_to_consolidate) == config


# ── a run of them ───────────────────────────────────────────────────────────────────────────────────────────────

def test_one_that_cannot_be_written_leaves_the_others_written(tmp_path: Path) -> None:
    with _village(tmp_path) as v:
        outcomes = decide(v, [Pair(WITNESS, GODPARENT, Answer.ONE), Pair(GROOM, BRIDE, Answer.ONE),
                              Pair(ANNA, WITNESS, Answer.APART)])
        assert [o.status for o in outcomes] == [Status.WRITTEN, Status.REFUSED, Status.WRITTEN]
        assert _identity(v).of(WITNESS) == _SAVVA and _identity(v).apart(ANNA, GODPARENT)


def test_folds_that_do_not_load_take_no_decision(tmp_path: Path) -> None:
    with _village(tmp_path) as v:
        _add(v, f'person("savva", mention("{WITNESS}", "savva"))')
        assert "added.py" in _refused(v, Pair(WITNESS, GODPARENT, Answer.ONE))


def test_a_village_folding_by_res_names_takes_no_decision(tmp_path: Path) -> None:
    with village(tmp_path) as v:
        assert _refused(v, Pair(WITNESS, GODPARENT, Answer.ONE))


def test_a_disagreement_is_accepted_by_the_codes_it_is_told_with() -> None:
    """All the contradictions between records but the one the record itself answers (`source_age_error=`)."""
    from verso.ru.facts import across
    from verso.ru.folds import vocabulary
    assert vocabulary.CHECKS == tuple(c for c in across.CHECKS if c not in across.ANSWERS)


# ── the right reading ───────────────────────────────────────────────────────────────────────────────────────────

_BRJUKVIN = "persons/brjukvin.py"
_BRIDES = 'name=Name(patronymic="Ильинична")'


def test_a_chosen_name_is_written_and_taken_out(tmp_path: Path) -> None:
    """Where the person says nothing yet, and where it says other words of the name: they stay."""
    with _village(tmp_path, tree=True) as v:
        before = _files(v)
        assert _written(v, Choose(BRIDE, "patronymic", "Ильинична")).files == (_BRJUKVIN,)
        assert f'\n       {_BRIDES})' in _files(v)[_BRJUKVIN]
        _written(v, Choose(BRIDE, "patronymic", None))
        assert _files(v) == before
        _written(v, Choose(GROOM, "patronymic", "Ильич"))
        _written(v, Choose(FATHER, "given", "Фома"))
        assert 'name=Name(given="Фома", patronymic="Ильич", surname="Брюквин", aliases=["Брюквинъ"]),' in _files(v)[_BRJUKVIN]
        _written(v, Choose(GROOM, "patronymic", "Лукич"))
        _written(v, Choose(GROOM, "patronymic", None))
        _written(v, Choose(GROOM, "given", None))
        assert _files(v) == before


def test_a_name_chosen_is_no_other_form_of_itself(tmp_path: Path) -> None:
    with _village(tmp_path) as v:
        _written(v, Choose(GROOM, "surname", "Брюквинъ"))
        assert 'name=Name(surname="Брюквинъ"),' in _files(v)[_BRJUKVIN]


def _fixed(v: Path, person: str = _FOMA) -> tuple[object, ...]:
    held = _identity(v).person(person)
    assert held is not None
    return options_of(held).fixed


def test_chosen_days_are_written_and_taken_out(tmp_path: Path) -> None:
    with _village(tmp_path, tree=True) as v:
        before = _files(v)
        both: tuple[Event, ...] = (Birth(Date(1829, 5, 2)), Baptism(Date(1829, 5, 4)))
        _written(v, Choose(GROOM, "birth", both))
        assert 'fixed=[Residence("Заманиловка"), Birth(Date(1829, 5, 2)), Baptism(Date(1829, 5, 4))])' in _files(v)[_BRJUKVIN]
        _written(v, Choose(GROOM, "birth", (Birth(Date(1830, circa=True)),)))
        assert _fixed(v)[1:] == (Birth(Date(1830, circa=True)),), "the baptism went with the other day"
        _written(v, Choose(GROOM, "death", (Death(after=1890),)))
        assert "Death(after=1890)" in _files(v)[_BRJUKVIN]
        _written(v, Choose(GROOM, "death", (Death(Date(1890, 3, range="between", end_year=1891)),)))
        assert 'Death(Date(1890, 3, range="between", end_year=1891))' in _files(v)[_BRJUKVIN]
        _written(v, Choose(GROOM, "death", None))
        _written(v, Choose(GROOM, "birth", None))
        assert _files(v) == before


def test_a_place_stays_when_the_day_is_chosen(tmp_path: Path) -> None:
    with _village(tmp_path) as v:
        text = _files(v)[_BRJUKVIN]
        said = text.replace('fixed=[Residence("Заманиловка")]', 'fixed=[Birth(place="Заманиловка"), Residence("Заманиловка")]')
        (v / _BRJUKVIN).write_text(said.replace("import Death", "import Birth, Death"), encoding="utf-8")
        before = _files(v)
        _written(v, Choose(GROOM, "birth", (Birth(Date(1829)),)))
        assert 'Birth(Date(1829), place="Заманиловка")' in _files(v)[_BRJUKVIN]
        _written(v, Choose(GROOM, "birth", None))
        assert _files(v) == before


def test_a_choice_that_is_not_written(tmp_path: Path) -> None:
    with _village(tmp_path) as v:
        assert _decide(v, Choose(WITNESS, "given", None)).status is Status.ALREADY
        for wrong in (Choose(WITNESS, "given", "Савва"), Choose(GROOM, "maiden", "Брюквин"), Choose(GROOM, "given", " "),
                      Choose(GROOM, "given", (Birth(Date(1829)),)), Choose(GROOM, "birth", "1829"), Choose(GROOM, "birth", ()),
                      Choose(GROOM, "birth", (Death(Date(1829)),)), Choose(GROOM, "birth", (Birth(Date(1829), "Заманиловка"),)),
                      Choose(GROOM, "birth", (Birth(Date(1829)), Birth(Date(1830))))):
            _refused(v, wrong)
        (v / _BRJUKVIN).write_text(_files(v)[_BRJUKVIN].replace(
            'fixed=[Residence("Заманиловка")]', 'fixed=[  # по рассказам семьи\n              Residence("Заманиловка")]'), encoding="utf-8")
        assert "fixed=" in _refused(v, Choose(GROOM, "birth", (Birth(Date(1829)),)))
        _written(v, Choose(GROOM, "given", "Фома"))


def test_options_a_helper_builds_are_a_hand_s(tmp_path: Path) -> None:
    with _village(tmp_path) as v:
        text = _files(v)[_BRJUKVIN].replace('name=Name(surname="Брюквин", aliases=["Брюквинъ"])', "name=BRJUKVIN").replace(
            'fixed=[Residence("Заманиловка")]', "fixed=HOME").replace(
            "\n\n", '\n\nBRJUKVIN = Name(surname="Брюквин")\nHOME = [Residence("Заманиловка")]\n\n', 1)
        (v / _BRJUKVIN).write_text(text, encoding="utf-8")
        assert "name=" in _refused(v, Choose(GROOM, "given", "Фома"))
        assert "fixed=" in _refused(v, Choose(GROOM, "birth", (Birth(Date(1829)),)))


def test_a_note_beside_an_option_is_not_parted_from_it(tmp_path: Path) -> None:
    with _village(tmp_path) as v:
        option = 'name=Name(surname="Брюквин", aliases=["Брюквинъ"])'
        text = _files(v)[_BRJUKVIN]
        end = text.index(option) + len(option)
        tail = text[end:end + 1]
        (v / _BRJUKVIN).write_text(f"{text[:end]}{tail if tail == ',' else ','}  # по метрике\n       {text[end + (tail == ','):].lstrip()}", encoding="utf-8")
        assert "name=" in _refused(v, Choose(GROOM, "surname", None))
        assert "name=" in _refused(v, Choose(GROOM, "given", "Фома"))


def test_the_translation_takes_the_chosen_reading(tmp_path: Path) -> None:
    """The profile the village's translation gives the person says it, whichever record says another."""
    from verso.ru.pipeline.translate import translate_village
    with _village(tmp_path, tree=True) as v:
        _written(v, Choose(GROOM, "patronymic", "Ильич"))
        _written(v, Choose(GROOM, "birth", (Birth(Date(1829, 5, 2)),)))
        profile = translate_village(v)[0].canonical_profiles()[_FOMA]
        assert profile.birth is not None and profile.birth.date is not None
        assert (profile.middle_name, profile.birth.date.year) == ("Ильич", 1829)
