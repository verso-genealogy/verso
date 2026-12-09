"""The advice for a book's defaults (`verso.ru.records.defaults_advice`): what making a value the default «as is» does.

Two kinds of test. Books made by hand, whose answer is read off the records (five fathers write «крестьянин», one
stands on the book's «солдат»: the change takes five values off and writes one, a gain of four). And the oracle: every
value of every field of books made at random is counted by `advise_defaults` and by `_dry_run` below — the change made
the slow way, as the App's book edit makes it on records JSON (the whole set replayed at each step, every person
compared, the redundancy rules linted on the whole file, a value taken off only where the record replayed alone says
the same without it) — and the two agree on every count. The fast path reads the persons who stand on a default off
one replay with the field set to a value no record writes; the oracle never does.

The people, places and shelfmarks are invented."""
from __future__ import annotations

import copy
import json
import random
from calendar import Month
from collections import Counter
from collections.abc import Callable
from typing import Any

import pytest

from verso.core.records import FormatError
from verso.core.records.encode import encode_namespace, encode_value
from verso.core.records.fields import vocabulary
from verso.core.records.ids import Ids
from verso.core.records.replay import replay_file
from verso.ru.domain import Gender, RecordDefaults, page, person
from verso.ru.domain.causes_of_death import FEVER, NATURAL
from verso.ru.domain.status import Status
from verso.ru.dsl.records.births import birth, birth_records
from verso.ru.dsl.records.census import CensusRole, census_records, household, member
from verso.ru.dsl.records.deaths import death, death_records
from verso.ru.dsl.records.divorces import divorce, divorce_records
from verso.ru.dsl.records.external_sources import external_source_records, wwi_record
from verso.ru.dsl.records.marriages import marriage, marriage_records
from verso.ru.linters.on_json import Unsupported, lint_records
from verso.ru.records import defaults_advice as advice
from verso.ru.records.defaults_advice import CODES, Candidate, FieldAdvice, Memo, advise_defaults, fields_of
from verso.ru.relationship import Relationship, relative

HEAD = ("ЦГА", "47", "9", "755", "Маниловка", "Церковь", 1900)
PEASANT = Status("крестьянин", Gender.MALE)
PEASANT_W = Status("крестьянка", Gender.FEMALE)
PEASANT_WIFE = Status("крестьянская жена", Gender.FEMALE)
BURGHER = Status("мещанин", Gender.MALE)
BURGHER_W = Status("мещанка", Gender.FEMALE)
SOLDIER = "солдат"          # a literal: no sex of its own
MEN = ("Иванъ", "Петръ", "Василій", "Ѳедоръ")
WOMEN = ("Марья", "Анна", "Агафья")


def _file(variable: str, record_set: Any) -> dict[str, Any]:
    doc = encode_namespace({variable: record_set}, village="Маниловка", file="1900/f.py", sha256="0" * 64, ids=Ids())
    return json.loads(json.dumps(doc, ensure_ascii=False))


def _births(fathers: list[Any], defaults: RecordDefaults | None) -> dict[str, Any]:
    records = [birth(n, Gender.MALE, 1, 2, b_month=Month.MARCH, child=person("Иванъ"),
                     father=person("Петръ", "Ивановъ", status=status), mother=person("Марья", "Петрова"))
               for n, status in enumerate(fathers, start=1)]
    return _file("births", birth_records(*HEAD, *page("1", *records), defaults=defaults))


def _roll(heads: list[Any], defaults: RecordDefaults | None) -> dict[str, Any]:
    houses = [household(str(n), member(1, person("Иванъ", "Петровъ", status=status), CensusRole.HEAD, age=40))
              for n, status in enumerate(heads, start=1)]
    return _file("census", census_records("ГАРО", "735", "265", "53", "Маниловка", 1858, *page("80", *houses),
                                          defaults=defaults))


def _value(found: dict[str, FieldAdvice], field: str, text: str) -> Candidate:
    return next(c for c in found[field].candidates if advice._text(c.value) == text)


# --- books made by hand ------------------------------------------------------------------------------------

def test_five_written_one_standing():
    """Five heads of a roll write «крестьянин», one stands on the book's «солдат»: «крестьянин» as the default takes
    the five off and writes «солдат» onto the sixth — four fewer."""
    data = _roll([PEASANT] * 5 + [None], RecordDefaults(status_male=SOLDIER))
    found = advise_defaults(data, document=0)
    best = _value(found, "status_male", "крестьянин")
    assert (best.written, best.stripped, best.pinned, best.newly_set, best.followers) == (5, 5, 1, 0, 0)
    assert best.gain == 4 and found["status_male"].best(3) == best
    assert found["status_male"].standing == 1
    assert found["status_male"].best(5) is None              # a gain of four is under five


def test_a_value_of_the_default_itself_is_no_candidate():
    data = _roll([PEASANT] * 4, RecordDefaults(status_male=PEASANT))
    assert found_values(advise_defaults(data, document=0), "status_male") == []


def test_a_constant_and_a_literal_of_the_same_words_are_one_value():
    """Three heads write «крестьянин» as a status of its sex, two as plain words: one candidate written five times,
    tried as the form most of them write. The rules take off the three that write that form — a literal under a
    status of a sex is another value — and the count is the dry run's."""
    data = _roll([PEASANT] * 3 + ["крестьянин"] * 2 + [None], RecordDefaults(status_male=SOLDIER))
    found = advise_defaults(data, document=0)
    assert found_values(found, "status_male") == ["крестьянин"]
    best = found["status_male"].candidates[0]
    assert isinstance(best.value, dict) and (best.written, best.stripped, best.pinned) == (5, 3, 1)
    got, want = _compared(best, _dry_run(data, 0, "status_male", best.value))
    assert got == want


def found_values(found: dict[str, FieldAdvice], field: str) -> list[str | None]:
    return [advice._text(c.value) for c in found[field].candidates]


def test_a_default_never_set_would_give_a_value():
    """No `status_male` yet, and a father who writes none: the change cannot leave him without one, so it has no gain
    (he is newly set), however many write it out."""
    data = _roll([PEASANT] * 4 + [None], None)
    best = _value(advise_defaults(data, document=0), "status_male", "крестьянин")
    assert best.newly_set == 1 and best.gain is None and best.records


def test_a_newborn_follows_its_father():
    """A newborn's status is its father's to give (`child_status_for`): a father of «однодворец» has none to give, so
    his son stands on the book's male default — and a new one would move it. The father is pinned; the son follows."""
    data = _births([PEASANT] * 4 + [None], RecordDefaults(status_male="однодворец", status_mother=PEASANT_WIFE))
    best = _value(advise_defaults(data, document=0), "status_male", "крестьянин")
    assert best.followers >= 1 and best.gain is None


def test_a_father_the_newborn_rests_on_stays_written():
    """A father's status his newborn's is derived from stays written (the rules call it load-bearing, VSR001): the five
    fathers' «крестьянин» does not come off, and the change only writes the sixth's «солдат» onto him."""
    data = _births([PEASANT] * 5 + [None], RecordDefaults(status_male=SOLDIER, status_mother=PEASANT_WIFE))
    best = _value(advise_defaults(data, document=0), "status_male", "крестьянин")
    assert (best.stripped, best.gain) == (0, -1) or best.gain is None


def test_tries_and_least():
    """Only the most written values are tried, and only those written at least `least` times; the others are ranked."""
    data = _roll([PEASANT] * 3 + [BURGHER] * 2 + [SOLDIER], RecordDefaults(status_male="однодворец"))
    found = advise_defaults(data, document=0, tries=1)
    assert [(advice._text(c.value), c.written, c.tried) for c in found["status_male"].candidates] == [
        ("крестьянин", 3, True), ("мещанин", 2, False), ("солдат", 1, False)]
    found = advise_defaults(data, document=0, tries=5, least=2)
    assert [c.tried for c in found["status_male"].candidates] == [True, True, False]


def test_best_is_none_on_a_tie():
    tie = FieldAdvice("status_male", None, 0, (Candidate("a", 5, tried=True, stripped=5),
                                               Candidate("b", 5, tried=True, stripped=5)))
    assert tie.best(1) is None
    one = FieldAdvice("status_male", None, 0, (Candidate("a", 5, tried=True, stripped=5),
                                               Candidate("b", 5, tried=True, stripped=4)))
    assert one.best(1) == one.candidates[0] and one.best(6) is None
    assert Candidate("c", 9).gain is None                                 # not tried
    assert Candidate("c", 9, tried=True, stripped=9, refused=True).gain is None


def _deaths(cause: Any) -> dict[str, Any]:
    return _file("deaths", death_records(*HEAD, *page("3", *[
        death(n, Gender.MALE, 2, 4, Month.MARCH, Month.MARCH, deceased=person("Иванъ"), age=40,
              cause_of_death=c) for n, c in enumerate([cause] * 4 + [None], start=1)]),
        defaults=RecordDefaults(cause_of_death=NATURAL)))


def test_a_cause_stands_on_the_book_for_a_death_that_states_none():
    """Four deaths name FEVER, one stands on the book's NATURAL: FEVER as the default takes the four off and writes
    NATURAL onto the fifth."""
    best = _value(advise_defaults(_deaths(FEVER), document=0), "cause_of_death", "горячка")
    assert (best.stripped, best.pinned, best.gain) == (4, 1, 3)


def test_a_newborn_follows_a_father_newly_given_one():
    """No `status_male`, and fathers who write none: a default would give each father one (newly set) and each son
    would follow him — in records where nothing is pinned too. The counts are the dry run's."""
    records = [birth(n, Gender.MALE, 1, 2, b_month=Month.MARCH, child=person("Иванъ"),
                     father=person("Петръ", "Ивановъ"), mother=person("Марья", "Петрова"),
                     god_parent1=person("Василій", "Петровъ", "Сидоровъ", status=BURGHER))
               for n in range(1, 6)]
    data = _file("births", birth_records(*HEAD, *page("1", *records),
                                         defaults=RecordDefaults(status_female=PEASANT_W, status_mother=PEASANT_WIFE)))
    best = _value(advise_defaults(data, document=0), "status_male", "мещанин")
    got, want = _compared(best, _dry_run(data, 0, "status_male", best.value))
    assert got == want and best.followers and best.gain is None


def test_words_a_catalog_names_are_tried_as_its_constant():
    """Four deaths write «горячка» as plain words: a book's dialog writes those words as the catalog's FEVER, so FEVER
    is what is tried — and it takes none of the four off, which are another value. The advice never counts a change
    the dialog cannot make."""
    best = _value(advise_defaults(data := _deaths("горячка"), document=0), "cause_of_death", "горячка")
    assert isinstance(best.value, dict) and best.value.get("type") == "cause"
    assert (best.written, best.stripped, best.pinned, best.gain) == (4, 0, 1, -1)
    got, want = _compared(best, _dry_run(data, 0, "cause_of_death", best.value))
    assert got == want


def test_the_fields_a_kind_reads():
    assert fields_of("census") == ("status_male", "status_female")
    assert "status_mother" in fields_of("births") and "cause_of_death" in fields_of("deaths")
    assert fields_of("name_list") == ()


def test_a_book_that_does_not_replay_gets_no_candidates():
    data = _roll([PEASANT] * 4, RecordDefaults(status_male=SOLDIER))
    head = data["documents"][0]["pages"][0]["records"][0]["persons"][0]
    head["written"]["status"] = {"text": "крестьянка", "gender": "female"}       # a woman's status on «Иванъ»
    found = advise_defaults(data, document=0)
    assert all(not a.candidates for a in found.values())


# --- the records the App's book edit passes over: a divorce, an external card ------------------------------------
#
# The App's book edit passes over the records its page has no kind for (a divorce, an external card) when it plans a
# change and strips what it made redundant. That is safe only while a change it makes can never reach one: their record
# sets have no field the dialog sets (a divorces set does take a residence default in the DSL, but `fills` offers none),
# a set whose defaults are set holding one gets nothing counted, and a set beside them in the file is advised as alone.

def _divorces(defaults: RecordDefaults | None = None) -> Any:
    return divorce_records(*HEAD, *page("2", divorce(1, husband=person("Петръ", "Ивановъ", status=PEASANT),
                                                     wife=person("Анна", "Петрова"))), defaults=defaults)


def _cards() -> Any:
    return external_source_records("Маниловка", wwi_record(person("Петръ", "Ивановъ", status=PEASANT),
                                                           source_url="https://example.org/card/1"))


@pytest.mark.parametrize("kind", ["divorces", "external_sources"])
def test_a_divorce_and_a_card_have_no_field_to_advise(kind: str):
    """Their record sets have no field the dialog sets (`fills`): the advice has none for them — a divorces set's own
    residence default (the DSL's `divorce_records(defaults=)`) included."""
    assert fields_of(kind) == ()
    data = _file("other", _divorces(RecordDefaults(residence="Маниловка")) if kind == "divorces" else _cards())
    assert data["documents"][0]["kind"] == kind
    if kind == "divorces":
        assert data["documents"][0]["written"]["defaults"] == {"residence": "Маниловка"}
    assert advise_defaults(data, document=0) == {}


@pytest.mark.parametrize("defaults", [RecordDefaults(status_male=SOLDIER), None], ids=["defaults", "none"])
@pytest.mark.parametrize("kind", ["divorces", "external_sources"])
def test_a_set_holding_a_divorce_or_a_card_gets_nothing_counted(kind: str, defaults: RecordDefaults | None):
    """A divorce or a card among a births set's records: once the set has a default, the record does not replay (the
    App's book edit rebuilds through the replay, so refuses the change), and the advice counts nothing — whether the
    set has defaults yet or not."""
    data = _births([PEASANT] * 3, defaults)
    other = _file("other", _divorces() if kind == "divorces" else _cards())
    data["documents"][0]["pages"][0]["records"].append(other["documents"][0]["pages"][0]["records"][0])
    if defaults is not None:
        with pytest.raises(FormatError):
            replay_file(data)
    found = advise_defaults(data, document=0)
    assert found and all(not a.candidates and a.standing == 0 for a in found.values())


def test_a_set_beside_a_divorce_and_a_card_is_advised_as_alone():
    """A file of a births set, a divorces set with a residence default and a set of cards, whose persons write the
    births' candidate «крестьянин»: the births' advice is what it is in a file of its own — the other sets' persons are
    neither written nor standing."""
    fathers = [PEASANT] * 4 + [None]
    alone = _births(fathers, RecordDefaults(status_male=SOLDIER))
    together = json.loads(json.dumps(encode_namespace(
        {"births": birth_records(*HEAD, *page("1", *[
            birth(n, Gender.MALE, 1, 2, b_month=Month.MARCH, child=person("Иванъ"),
                  father=person("Петръ", "Ивановъ", status=status), mother=person("Марья", "Петрова"))
            for n, status in enumerate(fathers, start=1)]), defaults=RecordDefaults(status_male=SOLDIER)),
         "divorces": _divorces(RecordDefaults(residence="Маниловка")), "cards": _cards()},
        village="Маниловка", file="1900/f.py", sha256="0" * 64, ids=Ids()), ensure_ascii=False))
    assert [d["kind"] for d in together["documents"]] == ["births", "divorces", "external_sources"]
    found = advise_defaults(together, document=0)
    assert found == advise_defaults(alone, document=0)
    peasant = _value(found, "status_male", "крестьянин")
    assert peasant.tried and peasant.written == 4                      # the four fathers: not the divorce, not the card


def test_the_memo_replays_nothing_again(monkeypatch: pytest.MonkeyPatch):
    data = _roll([PEASANT] * 5 + [None], RecordDefaults(status_male=SOLDIER))
    memo = Memo()
    first = advise_defaults(data, document=0, memo=memo)
    calls: list[int] = []
    real = advice.replay_record

    def counted(*args: Any, **kwargs: Any) -> Any:
        calls.append(1)
        return real(*args, **kwargs)
    monkeypatch.setattr(advice, "replay_record", counted)
    assert advise_defaults(data, document=0, memo=memo) == first
    assert calls == []


def test_the_memo_is_bounded():
    memo = Memo(size=2)
    for k in range(3):
        memo.put(("h", str(k), None, k), object())
    assert memo.get(("h", "0", None, 0)) is None and memo.get(("h", "2", None, 2)) is not None


# --- the oracle: the change made the slow way ------------------------------------------------------------------

def _snapshot(data: dict[str, Any], index: int) -> dict[advice.Spot, str | None]:
    """Every value the defaults may give, of every record of the set, the whole file replayed."""
    built = replay_file(data, context=True)
    doc = data["documents"][index]
    record_set = built[doc["variable"]]
    records = getattr(record_set, vocabulary().specs[type(record_set)].records_attr or "")
    out: dict[advice.Spot, str | None] = {}
    for i, record in enumerate(records):
        for spot, value in advice._values(i, record).items():
            out[spot] = None if value is None else str(value)
    return out


def _nodes(data: dict[str, Any], index: int) -> list[dict[str, Any]]:
    return [r for run in data["documents"][index]["pages"] for r in run["records"]]


def _alone(data: dict[str, Any], index: int, i: int, node: dict[str, Any]) -> object:
    """What the record says, replayed in a set that holds it alone (`replay_file`, not the fast path's
    `replay_record`)."""
    one = copy.deepcopy(data)
    doc = one["documents"][index]
    sheet = next(run["page"] for run in data["documents"][index]["pages"] for r in run["records"]
                 if r is _nodes(data, index)[i])
    doc["pages"] = [{"page": sheet, "records": [node]}]
    one["documents"] = [doc]
    built = replay_file(one, context=True)
    record_set = built[doc["variable"]]
    return advice._says(getattr(record_set, vocabulary().specs[type(record_set)].records_attr or "")[0])


def _lint(data: dict[str, Any], index: int, kind: str) -> list[Any]:
    one = {**data, "documents": [data["documents"][index]]}
    try:
        return lint_records(one, codes=CODES[kind])
    except Unsupported as refusal:
        return list(refusal.findings)


def _dry_run(data: dict[str, Any], index: int, name: str, value: Any) -> dict[str, Any]:
    """`value` made the default of `name` «as is», as the App's book edit does it on a folder (its `book_edit` and
    `strip`), counted as its summary counts it."""
    kind = advice._kind_of(name)
    was = _snapshot(data, index)
    working = copy.deepcopy(data)
    working["documents"][index].setdefault("written", {})["defaults"] = {
        **(data["documents"][index].get("written", {}).get("defaults") or {}), name: value}
    nodes = _nodes(working, index)
    kinds = [str(n.get("kind")) for n in nodes]

    def follower(spot: advice.Spot, table: dict[str, str]) -> bool:
        return spot[3] == "status" and table.get(kinds[spot[0]]) == spot[1]

    def moving(snap: dict[advice.Spot, str | None]) -> set[advice.Spot]:
        return {k for k, v in was.items() if snap.get(k) != v and (v is not None or k[3] == "cause_of_death")
                and not follower(k, advice._NEVER_PINNED)}

    original = _nodes(data, index)
    ids = Ids()
    del ids
    built0 = replay_file(data, context=True)
    record_set0 = built0[data["documents"][index]["variable"]]
    objects0 = getattr(record_set0, vocabulary().specs[type(record_set0)].records_attr or "")

    def pin(keys: set[advice.Spot]) -> list[advice.Spot]:
        done: list[advice.Spot] = []
        for s in sorted(keys, key=str):
            old = advice._values(s[0], objects0[s[0]])[s]
            advice._write(nodes[s[0]], s, advice._encoded(old, s[3]) if old is not None
                          else {"text": "", "type": "cause"}, "cause_of_death")
            done.append(s)
        return done
    refusal = {"stripped": 0, "pinned": 0, "newly_set": 0, "followers": 0, "refused": True}
    try:
        first = {k for k in moving(_snapshot(working, index)) if not follower(k, advice._FOLLOWERS)}
        pinned = pin(first)
        again = {k for k in moving(_snapshot(working, index)) if k not in first}
        pinned += pin(again)
        _snapshot(working, index)
    except FormatError:                         # a record that no longer builds: the book edit refuses
        return refusal
    had = _lint(data, index, kind)
    taken: list[advice.Spot] = []
    refused = False
    for rounds in range(advice._ROUNDS + 1):
        found = advice._new(had, _lint(working, index, kind))
        if not found:
            break
        by_id = {str(n.get("id")): i for i, n in enumerate(nodes)}
        removing: list[tuple[int, advice.Spot]] = []
        for rid in dict.fromkeys(f.record for f in found):
            i = by_id[rid]
            need: Counter[str | None] = Counter()
            for code in {f.code for f in found if f.record == rid}:
                counts: Counter[str | None] = Counter()
                for f in found:
                    if f.record == rid and f.code == code:
                        words = advice._flagged(f, advice._constants())
                        counts[None if words is None else "\0".join(sorted(words))] += 1
                for k, n in counts.items():
                    need[k] = max(need[k], n)
            here: list[tuple[advice.Spot, str | None, bool]] = []
            for spot in _snapshot(working, index):
                if spot[0] != i or spot[3] != kind:
                    continue
                wrote, written = advice._written_at(nodes[i], spot, "cause_of_death")
                if not wrote or written is None:
                    continue
                text = advice._text(written)
                if not any(w is None or text in w.split("\0") for w in need):
                    continue
                stood, before = advice._written_at(original[i], spot, "cause_of_death")
                if stood and json.dumps(before, sort_keys=True) == json.dumps(written, sort_keys=True) and \
                        _alone(data, index, i, original[i]) == _alone(data, index, i, advice._drop(original[i], spot,
                                                                                                  "cause_of_death")):
                    continue
                neutral = _alone(working, index, i, nodes[i]) == _alone(working, index, i,
                                                                       advice._drop(nodes[i], spot, "cause_of_death"))
                here.append((spot, text, neutral))
            for w, wanted in need.items():
                if w is not None and sum(1 for h in here if h[1] in w.split("\0") and h[2]) < wanted:
                    refused = True
            removing += [(i, h[0]) for h in here if h[2]]
        if refused or rounds == advice._ROUNDS or not removing:
            refused = True
            break
        before = {i: _alone(working, index, i, nodes[i]) for i, _ in removing}
        for i, spot in removing:
            dropped = advice._drop(nodes[i], spot, "cause_of_death")
            nodes[i].clear()
            nodes[i].update(dropped)
        if any(_alone(working, index, i, nodes[i]) != said for i, said in before.items()):
            refused = True
            break
        taken += [s for _, s in removing]
    final = _snapshot(working, index)
    followers = [k for k, v in was.items() if final.get(k) != v and follower(k, advice._FOLLOWERS)]
    newly = [k for k, v in was.items() if final.get(k) != v and not follower(k, advice._FOLLOWERS) and v is None]
    return {"stripped": len(taken), "pinned": len([k for k in pinned if k not in set(taken)]),
            "newly_set": len(newly), "followers": len(followers), "refused": refused}


def _compared(c: Candidate, want: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    got = {"stripped": c.stripped, "pinned": c.pinned, "newly_set": c.newly_set, "followers": c.followers,
           "refused": c.refused}
    if c.newly_set or c.followers or want["newly_set"] or want["followers"]:
        keys: tuple[str, ...] = ("newly_set", "followers")        # the advice stops counting where a value moves
    elif c.refused or want["refused"]:
        keys = ("refused",)
    else:
        keys = tuple(got)
    return {k: got[k] for k in keys}, {k: want[k] for k in keys}


# --- books made at random -----------------------------------------------------------------------------------

def _maybe(rng: random.Random, *choices: Any, none: float = 0.3) -> Any:
    return None if rng.random() < none else rng.choice(choices)


def _random_births(rng: random.Random) -> Any:
    records = []
    for n in range(1, 13):
        sex = rng.choice((Gender.MALE, Gender.FEMALE))
        records.append(birth(
            n, sex, 1, 2, b_month=Month.MARCH,
            child=person(rng.choice(MEN if sex == Gender.MALE else WOMEN)),
            father=person(rng.choice(MEN), "Ивановъ", status=_maybe(rng, PEASANT, PEASANT, BURGHER, SOLDIER),
                          residence=_maybe(rng, "Маниловка", "Спесивая", none=0.6)),
            mother=person(rng.choice(WOMEN), "Петрова", status=_maybe(rng, PEASANT_WIFE, PEASANT_W, BURGHER_W),
                          residence=_maybe(rng, "Маниловка", "Скупка", none=0.7)),
            god_parent1=person(rng.choice(MEN), status=_maybe(rng, PEASANT, SOLDIER, none=0.5),
                               residence=_maybe(rng, "Маниловка", "Спесивая", none=0.5)),
            god_parent2=person(rng.choice(WOMEN), status=_maybe(rng, PEASANT_W, BURGHER_W, none=0.5))))
    return birth_records(*HEAD, *page("1", *records), defaults=RecordDefaults(
        residence=_maybe(rng, "Маниловка", "Спесивая"), status_male=_maybe(rng, PEASANT, SOLDIER),
        status_female=_maybe(rng, PEASANT_W, BURGHER_W), status_mother=_maybe(rng, PEASANT_WIFE, none=0.6)))


def _random_marriages(rng: random.Random) -> Any:
    records = [marriage(n, 9, Month.JANUARY,
                        groom=person(rng.choice(MEN), "Петровъ", status=_maybe(rng, PEASANT, BURGHER, SOLDIER),
                                     residence=_maybe(rng, "Маниловка", "Спесивая", none=0.5)),
                        bride=person(rng.choice(WOMEN), "Иванова", status=_maybe(rng, PEASANT_W, BURGHER_W)),
                        witness1=person(rng.choice(MEN), status=_maybe(rng, PEASANT, SOLDIER, none=0.5)),
                        witness2=person(rng.choice(MEN), residence=_maybe(rng, "Маниловка", none=0.5)))
               for n in range(1, 11)]
    return marriage_records(*HEAD, *page("2", *records), defaults=RecordDefaults(
        residence=_maybe(rng, "Маниловка"), status_male=_maybe(rng, PEASANT, SOLDIER),
        status_female=_maybe(rng, PEASANT_W), status_groom=_maybe(rng, BURGHER, none=0.7),
        status_bride=_maybe(rng, BURGHER_W, none=0.7)))


def _random_deaths(rng: random.Random) -> Any:
    records = []
    for n in range(1, 13):
        sex = rng.choice((Gender.MALE, Gender.FEMALE))
        kin = [relative(person(rng.choice(MEN), status=_maybe(rng, PEASANT, SOLDIER),
                               residence=_maybe(rng, "Маниловка", "Скупка", none=0.6)), Relationship.FATHER)] \
            if rng.random() < 0.5 else []
        records.append(death(n, sex, 2, 4, Month.MARCH, Month.MARCH,
                             deceased=person(rng.choice(MEN if sex == Gender.MALE else WOMEN),
                                             status=_maybe(rng, *((PEASANT, SOLDIER) if sex == Gender.MALE
                                                                  else (PEASANT_W, BURGHER_W)), none=0.5)),
                             age=rng.choice((1, 40, 70)), relatives=kin,
                             cause_of_death=_maybe(rng, "горячка", "горячка", NATURAL, none=0.4)))
    return death_records(*HEAD, *page("3", *records), defaults=RecordDefaults(
        residence=_maybe(rng, "Маниловка"), status_male=_maybe(rng, PEASANT, SOLDIER),
        status_female=_maybe(rng, PEASANT_W), cause_of_death=_maybe(rng, NATURAL, "горячка")))


def _random_census(rng: random.Random) -> Any:
    houses = []
    for h in range(1, 9):
        members = [member(1, person(rng.choice(MEN), "Петровъ", status=_maybe(rng, PEASANT, PEASANT, SOLDIER)),
                          CensusRole.HEAD, age=40),
                   member(2, person(rng.choice(WOMEN), status=_maybe(rng, PEASANT_W, PEASANT_W, BURGHER_W)),
                          CensusRole.WIFE, age=35),
                   member(3, person(rng.choice(MEN)), CensusRole.SON, ref_member=1, age=6)]
        houses.append(household(str(h), *members))
    return census_records("ГАРО", "735", "265", "53", "Маниловка", 1858, *page("80", *houses),
                          defaults=RecordDefaults(status_male=_maybe(rng, PEASANT, SOLDIER),
                                                  status_female=_maybe(rng, PEASANT_W)))


BOOKS: dict[str, Callable[[random.Random], Any]] = {"births": _random_births, "marriages": _random_marriages,
                                                    "deaths": _random_deaths, "census": _random_census}


@pytest.mark.parametrize("seed", range(6))
@pytest.mark.parametrize("kind", sorted(BOOKS))
def test_the_advice_is_the_dry_run(kind: str, seed: int):
    """Every value tried counts what the change made the slow way counts."""
    rng = random.Random(f"{kind}-{seed}")
    data = _file(kind, BOOKS[kind](rng))
    found = advise_defaults(data, document=0, tries=9, least=1)
    tried = 0
    for name, field_advice in found.items():
        for c in field_advice.candidates:
            assert c.tried
            got, want = _compared(c, _dry_run(data, 0, name, c.value))
            assert got == want, (name, c.value)
            tried += 1
    assert tried, "a book made to have something to advise"


def test_the_records_fixture_too():
    """The library's own records fixture: the births and the deaths that set defaults."""
    from records_fixture import namespace
    ns = namespace()
    for variable in ("births", "hlestakovka_deaths_1913"):
        data = _file(variable, ns[variable])
        for name, field_advice in advise_defaults(data, document=0, tries=9, least=1).items():
            for c in field_advice.candidates:
                got, want = _compared(c, _dry_run(data, 0, name, c.value))
                assert got == want, (variable, name, c.value)


def test_encoded_pins_are_what_the_export_writes():
    """A pin is the value the record holds, as the records JSON writes it: a constant with its sex, a literal as text."""
    assert advice._encoded(PEASANT, "status") == encode_value(PEASANT, "status")
    assert advice._encoded("Маниловка", "residence") == "Маниловка"
