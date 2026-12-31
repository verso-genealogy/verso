"""A person's answers about people written into a village's folds: one person, two people, a disagreement known, the
right reading chosen.

The review page's «Люди» asks about two mentions of the records and keeps the answer; the corpus's sync hands the
answers here. Each is one of

- `Pair(a, b, ONE)` — one person: the mention that no fold names joins the other's `person(…)`, or the two make a new
  one (`fold_writer`: in a village with a Geni tree the entry of `geni.py` keeps the earlier record's profile). Two
  people folded already are never joined: that is a merge of two `person(…)`, written by hand;
- `Pair(a, b, APART)` — two people: `different(mention(…), mention(…))`, and where one fold holds both, `b`'s mention
  is taken out of it first;
- `Pair(a, b, UNKNOWN)` — neither said: `b`'s mention taken out of the fold that holds both, or the `different(…)` of
  the two struck;
- `Accept(check, mentions)` — the records of one person disagree and the disagreement is known:
  `accepted=[Accepted("born", "r1:…", …, why="…")]` in the `person(…)` of the mentions; another reason replaces the one
  written, `accepted=False` takes it back;
- `Choose(mention, part, value)` — which reading is the right one: a part of the name goes into the `name=Name(…)` of
  the `person(…)` that folds the mention, the days of the birth or of the death into its `fixed=[Birth(Date(…))]`; a
  value said there before is replaced, its other words — the other parts, the aliases, a place — stay, and `None` takes
  the choice out.

**One at a time.** Each decision is written, the folds loaded, and what does not load is taken back before the next, so
one that cannot be written leaves the files as the ones before it left them. What the folds say already is `ALREADY`:
the same decisions again change nothing. A decision that contradicts what someone wrote by hand is not written and says
why (`REFUSED`): a comment stands on the call that would go, the mention taken out is the one whose profile the fold
keeps. One that only has to wait — neither record is read yet, so the translation gives neither a profile — is `WAITS`.

**What a mention taken out leaves.** Every `Accepted` it was found on goes with it: whether the others still disagree
is the check's to ask again. The fold's entry in `geni.py` as it is: a `moved=True` and a `keeper=` written when
the mention joined an applied fold move nothing without it, and `verso stale-moved --prune` retires them. A person of one mention goes too, unless it would take something with it: what
`person(…)` or `geni(…)` say beside the mentions, a comment, a profile keyed by the person's id, a file that names the
person. The village must be addressed by its records' ids and fold by its mentions (`[geni] addresses = "r1"`, no
`legacy=`): the ids are what a decision names.
"""
from __future__ import annotations

import ast
import io
import tokenize
from collections.abc import Callable, Collection, Iterable, Sequence
from dataclasses import dataclass, field
from enum import StrEnum
from pathlib import Path

from verso.core.folds.codec import fold_notes
from verso.core.folds.identity import Identity
from verso.core.folds.index import IdIndex
from verso.core.folds.model import Different, FoldErrors, Mention
from verso.core.pipeline.folds import village_index
from verso.core.targets.geni.layer import GENI_FILE
from verso.ru.consolidation import fold_writer as fw
from verso.ru.consolidation.fold_writer import Refused
from verso.ru.folds.calls import options_of
from verso.ru.folds.text import NO_SURNAME, file_of_slug, named_by_familio, person_literals, q
from verso.ru.folds.vocabulary import CHECKS, Baptism, Birth, Burial, Date, Death, Event, Options
from verso.ru.messages import t


class Answer(StrEnum):
    ONE = "one"
    APART = "apart"
    UNKNOWN = "none"


@dataclass(frozen=True, slots=True)
class Pair:
    """An answer about two mentions (`r1` ids). Where it parts them, `b` is the one that leaves the fold: to take back
    an answer that joined a mention to a fold, `b` is that mention — the folds do not say which of the two came last."""
    a: str
    b: str
    answer: Answer


@dataclass(frozen=True, slots=True)
class Accept:
    """A disagreement of one person's records that is known: the check's code, the mentions it was found on and why
    they disagree; `accepted=False` takes the answer back. `why=None` leaves the reason as the folds have it, an empty
    one takes it out."""
    check: str
    mentions: tuple[str, ...]
    accepted: bool = True
    why: str | None = None


#: The events a choice of the birth or of the death is of.
_EVENTS: dict[str, tuple[type[Event], ...]] = {"birth": (Birth, Baptism), "death": (Death, Burial)}
NAME_PARTS = ("given", "patronymic", "surname")
PARTS = (*NAME_PARTS, *_EVENTS)


@dataclass(frozen=True, slots=True)
class Choose:
    """The right reading of one thing about the person who folds `mention`: `part` (`PARTS`) of the name in its modern
    form, or the days of the birth or of the death as events with a date and no place — a baptism beside the birth, a
    burial beside the death; a day of the two not named is said no more. None takes the choice out."""
    mention: str
    part: str
    value: str | tuple[Event, ...] | None


Decision = Pair | Accept | Choose


class Status(StrEnum):
    WRITTEN = "written"
    ALREADY = "already"
    WAITS = "waits"
    REFUSED = "refused"


@dataclass(frozen=True, slots=True)
class Outcome:
    """What became of a decision: the files written, or why none was."""
    decision: Decision
    status: Status
    why: str = ""
    files: tuple[str, ...] = ()


class _Already(Exception):
    """The folds say so already."""


class _Waits(Exception):
    """Not yet: nothing is wrong with the decision, and a later run may write it."""


@dataclass
class _Village:
    """What every decision of a run reads: the index of the village's personas, and its translation, made once and
    only where two mentions are to be one person."""
    path: Path
    index: IdIndex
    held: Collection[str] | None
    vmap: fw.VillageMap | None = None
    order: dict[str, int] = field(default_factory=dict[str, int])

    @property
    def tree(self) -> bool:
        """Whether the village keeps a Geni tree, so that a fold has a profile to keep."""
        return (self.path / "terraform" / "geni").is_dir()

    def translated(self) -> fw.VillageMap:
        if self.vmap is None:
            self.vmap = fw.village_map(self.path)
        return self.vmap

    def mention(self, persona: str) -> Mention:
        entry = self.index.get(persona)
        if entry is None:
            raise Refused(str(t("folds.decisions.no_mention", id=persona)))
        if not entry.slug:
            raise Refused(str(t("folds.decisions.nameless", id=persona)))
        if not entry.person:
            raise Refused(str(t("folds.decisions.no_person", id=persona)))
        return Mention(persona, entry.slug)

    def earlier(self, persona: str) -> tuple[int, int]:
        """Which of two records comes first: by the year its id says — a card and a book cited without one stand after
        every record that has a year —, then as the village's files are read."""
        if not self.order:
            self.order = {pid: i for i, (pid, _) in enumerate(self.index.items())}
        year = persona.split("/")[2]
        return (int(year) if year.isdigit() else 9999, self.order[persona])


def decide(village: Path, decisions: Iterable[Decision], *, held: Collection[str] | None = None,
           index: IdIndex | None = None, vmap: fw.VillageMap | None = None) -> list[Outcome]:
    """Write each decision into the village's folds, in turn; what became of each, in their order. `held`: the keys of
    the profiles the Geni state holds (None: those the tree on disk declares stand for them). `index`, `vmap`: the
    village's, where the caller has them."""
    wanted = list(decisions)
    if not wanted:
        return []
    index = index if index is not None else village_index(village)
    broken = fw.load_errors(village, index)
    if broken:
        why = str(t("folds.decisions.broken", errors="\n".join(broken)))
        return [Outcome(d, Status.REFUSED, why) for d in wanted]
    of = _Village(village, index, held, vmap)
    return [_decided(of, d) for d in wanted]


def _decided(of: _Village, decision: Decision) -> Outcome:
    try:
        written = _Deed(of, needs_map=isinstance(decision, Pair) and decision.answer is Answer.ONE).do(decision)
    except _Already:
        return Outcome(decision, Status.ALREADY)
    except _Waits as why:
        return Outcome(decision, Status.WAITS, str(why))
    except (Refused, FoldErrors) as why:
        return Outcome(decision, Status.REFUSED, str(why))
    if written.errors:
        return Outcome(decision, Status.REFUSED, "\n".join(written.errors))
    return Outcome(decision, Status.WRITTEN, files=tuple(written.files))


class _Deed:
    """One decision over the folds as they stand."""

    def __init__(self, of: _Village, *, needs_map: bool) -> None:
        self.of = of
        self.needs_map = needs_map
        self.writer = fw._Writer(of.path, fw.VillageMap(), (), (), of.held)  # pyright: ignore[reportPrivateUsage]
        self.writer.tree = of.tree
        if not self.writer.by_mentions:
            raise Refused(str(t("folds.decisions.by_names", village=of.path.name)))
        self.files = self.writer.files
        self.state = self.writer.state
        self.identity = Identity(self.state.folds, IdIndex({}))

    def do(self, decision: Decision) -> fw.Written:
        if isinstance(decision, Accept):
            self.accept(decision)
        elif isinstance(decision, Choose):
            self.choose(decision)
        elif decision.a == decision.b:
            raise Refused(str(t("folds.decisions.one_mention", id=decision.a)))
        elif decision.answer is Answer.ONE:
            self.one(decision.a, decision.b)
        else:
            self.apart(decision.a, decision.b, said=decision.answer is Answer.APART)
        self._tidy()
        return fw._finish(self.of.path, self.files, fw.Written(), self.of.index)  # pyright: ignore[reportPrivateUsage]

    # ── one person ──────────────────────────────────────────────────────────────────────────────────────────────

    def one(self, a: str, b: str) -> None:
        mentions = {m.id: m for m in (self.of.mention(a), self.of.mention(b))}
        first, second = self.state.owner.get(a), self.state.owner.get(b)
        if first is not None and first == second:
            raise _Already
        if first is not None and second is not None:
            raise Refused(str(t("folds.decisions.both_folded", a=first, b=second)))
        self.writer.vm = self.of.translated()
        loose = [p for p in (a, b) if self.state.owner.get(p) is None]
        minted = sorted((p for p in loose if p in self.writer.vm.minted), key=self.of.earlier)
        for p in minted:
            shared = self.writer.vm.personas[self.writer.vm.minted[p]]
            if len(shared) > 1:             # the profile's other mentions would come along unasked
                raise Refused(str(t("folds.decisions.shared", id=p, others=", ".join(x for x in shared if x != p))))
        person = first or second
        if person is None and not minted:
            raise _Waits(str(t("folds.decisions.unread")))
        if person is not None:              # what the writer extends must stand written out
            self._person_call(self.state.persons[person].file, person)
            self._entry_call(person)
        self._strike_different(a, b)
        if minted:
            person, _ = self.writer.fold(person or minted[0], minted)
        assert person is not None
        unread = [mentions[p] for p in loose if p not in minted]
        if unread:                          # the translation has no profile of theirs: the mention is all there is
            self.writer._mention_in(self.state.persons[person].file, person, unread)  # pyright: ignore[reportPrivateUsage]

    # ── two people ──────────────────────────────────────────────────────────────────────────────────────────────

    def apart(self, a: str, b: str, *, said: bool) -> None:
        """`a` and `b` no more one person; with `said`, two people from now on."""
        person = self.state.owner.get(a)
        together = person is not None and person == self.state.owner.get(b)
        if said:
            here, there = self.of.mention(a), self.of.mention(b)
            if together:
                rel = self.state.persons[person or ""].file
                self._take_out(person or "", b)
            elif self.identity.apart(a, b):
                raise _Already
            else:
                rel = self._file_for(here, there)
            self._write_different(rel, here, there)
        elif together:
            self._take_out(person or "", b)
        elif not self._strike_different(a, b):
            raise _Already

    def _file_for(self, *mentions: Mention) -> str:
        """The persons file a `different(…)` of the two goes to: a fold's of either, else one by a surname of theirs."""
        for m in mentions:
            person = self.state.owner.get(m.id)
            if person is not None:
                return self.state.persons[person].file
        stems = [file_of_slug(m.slug) for m in mentions]
        return f"{fw.PERSONS_DIR}/{next((s for s in stems if s != NO_SURNAME), NO_SURNAME)}.py"

    def _write_different(self, rel: str, a: Mention, b: Mention) -> None:
        text = self.files.get(rel)
        if not text.strip():
            text = fw.persons_header(self.of.path)
        pad = " " * len("different(")
        text = fw.append_statement(text, f"different({fw.mention_src(a)},\n{pad}{fw.mention_src(b)})")
        self.files.set(rel, fw.ensure_import(text, fw.PERSONS_MODULE, ["different", "mention"]))

    def _strike_different(self, a: str, b: str) -> bool:
        """Every `different(…)` that keeps the two apart struck; whether there was one."""
        def owned(item: Mention | str) -> str:
            id_ = item if isinstance(item, str) else item.id
            return self.state.owner.get(id_, id_)
        pair = {owned(a), owned(b)}
        found = [d for d in self.state.folds.different if pair <= {owned(i) for i in d.items}] if len(pair) == 2 else []
        for d in found:
            if len(d.items) > 2:
                raise Refused(str(t("folds.decisions.different_many", site=d.site)))
        for d in sorted(found, key=_line, reverse=True):      # from the end: the lines above hold
            assert d.site is not None
            text = self.files.get(d.site.path)
            stmt = next((s for s in ast.parse(text).body if s.lineno == d.site.line and isinstance(s, ast.Expr)
                         and isinstance(s.value, ast.Call)), None)
            if stmt is None:
                raise Refused(str(t("folds.decisions.different_unwritten", site=d.site)))
            if _noted(text, stmt):
                raise Refused(str(t("folds.decisions.different_noted", site=d.site)))
            self._remove(d.site.path, stmt)
        return bool(found)

    # ── a mention out of its fold ───────────────────────────────────────────────────────────────────────────────

    def _take_out(self, person: str, persona: str) -> None:
        held = self.state.persons[person]
        rest = [m for m in held.mentions if not (isinstance(m, Mention) and m.id == persona)]
        rel = held.file
        text = self.files.get(rel)
        stmt, call = self._person_call(rel, person)
        if len(rest) == 1 and isinstance(rest[0], Mention) and self._bare(person, stmt, persona):
            self._remove(rel, stmt)
            entry_call = self._entry_call(person)
            if entry_call is not None:
                self._remove(GENI_FILE, entry_call)
            return
        entry = self.state.entries.get(person)
        if entry is not None and entry.keeper == persona:
            raise Refused(str(t("folds.decisions.keeper", id=persona, person=person)))
        if not rest:
            raise Refused(str(t("folds.decisions.last", id=persona, person=person)))
        node = next((x for x in call.args[1:] if isinstance(x, ast.Call) and x.args and _literal(x.args[0]) == persona),
                    None)
        if node is None:
            raise Refused(str(t("folds.decisions.unwritten", id=persona, person=person)))
        if _commented(text, node):
            raise Refused(str(t("folds.decisions.mention_noted", id=persona, person=person)))
        self.files.set(rel, fw.drop_item(text, call, node))
        self._keep_accepted(rel, person, lambda _, mentions: persona not in mentions)

    def _bare(self, person: str, stmt: ast.stmt, leaving: str) -> bool:
        """Whether the person says nothing but its mentions, so that with one mention left it can go (the module's
        docstring)."""
        village = self.of.path
        p = next(p for p in self.state.folds.persons if p.id == person)
        o = options_of(p)
        entry = self.state.entries.get(person)
        if o.name is not None or o.reject or o.known or o.fixed or any(leaving not in a.mentions for a in o.accepted):
            return False
        if entry is not None and (entry.options or (self.of.tree and person in self.writer.live)):
            return False
        geni = self._entry_call(person)
        if (_noted(self.files.get(self.state.persons[person].file), stmt)
                or (geni is not None and _noted(self.files.get(GENI_FILE), geni))):
            return False
        named = sum(len(person_literals(path, person, None)[0]) for path in self._fold_files())
        return named == (1 if entry is None else 2) and named_by_familio(village, person) is None

    def _fold_files(self) -> list[Path]:
        geni = self.of.path / GENI_FILE
        return [*sorted((self.of.path / fw.PERSONS_DIR).glob("*.py")), *([geni] if geni.is_file() else [])]

    def _entry_call(self, person: str) -> ast.stmt | None:
        """The person's `geni(…)` statement, None for a person without one."""
        if person not in self.state.entries:
            return None
        found = fw.calls(self.files.get(GENI_FILE), "geni").get(person)
        if found is None:
            raise Refused(str(t("folds.decisions.no_entry", person=person)))
        return found[0]

    def _remove(self, rel: str, stmt: ast.stmt) -> None:
        """A statement's lines out of its file; refused where another statement shares them."""
        text = self.files.get(rel)
        last = stmt.end_lineno or stmt.lineno
        if any(s.lineno <= last and (s.end_lineno or s.lineno) >= stmt.lineno
               for s in ast.parse(text).body if (s.lineno, s.col_offset) != (stmt.lineno, stmt.col_offset)):
            raise Refused(str(t("folds.decisions.shared_line", file=rel, line=stmt.lineno)))
        self.files.set(rel, fw.remove_statement(text, stmt))

    # ── a disagreement known ────────────────────────────────────────────────────────────────────────────────────

    def accept(self, decision: Accept) -> None:
        if decision.check not in CHECKS:
            raise Refused(str(t("folds.vocabulary.check", check=repr(decision.check), checks=", ".join(CHECKS))))
        ids = tuple(dict.fromkeys(decision.mentions))
        owners = {self.state.owner.get(m) for m in ids}
        person = next(iter(owners), None) if len(owners) == 1 else None
        wanted = (decision.check, frozenset(ids))
        why = None if decision.why is None else " ".join(decision.why.split())
        said = next((a for p in self.state.folds.persons if p.id == person for a in options_of(p).accepted
                     if (a.check, frozenset(a.mentions)) == wanted), None)
        if (said is not None and why in (None, said.why or "")) if decision.accepted else said is None:
            raise _Already
        if person is None:
            if not decision.accepted:       # no one person holds them, so none accepts it
                raise _Already
            raise Refused(str(t("folds.decisions.no_one_person", ids=", ".join(ids))))
        rel = self.state.persons[person].file
        reason = [f"why={q(why)}"] if why else []
        src = f"Accepted({', '.join([*(q(x) for x in (decision.check, *(said.mentions if said else ids))), *reason])})"
        if said is not None:        # taken back, or said again with another reason
            self._keep_accepted(rel, person, lambda check, mentions: (check, frozenset(mentions)) != wanted,
                                src if decision.accepted else None)
            return
        text = self.files.get(rel)
        _, call = self._person_call(rel, person)
        if any(k.arg == "accepted" for k in call.keywords):
            text = fw.extend_list(text, call, "accepted", [src])
        else:
            text = fw.append_keyword(text, call, "accepted", f"[{src}]")
        self.files.set(rel, fw.ensure_import(text, fw.PERSONS_MODULE, ["Accepted"]))

    def _keep_accepted(self, rel: str, person: str, keep: Callable[[str, Sequence[str]], bool], instead: str | None = None
                       ) -> None:
        """The person's `accepted=` with only the items `keep` says yes to, and `instead` in the place of the others;
        the keyword goes with the last of them."""
        text = self.files.get(rel)
        _, call = self._person_call(rel, person)
        kw = next((k for k in call.keywords if k.arg == "accepted"), None)
        if kw is None:
            return
        if not isinstance(kw.value, ast.List) or _has_comment(ast.get_source_segment(text, kw.value) or ""):
            raise Refused(str(t("folds.decisions.accepted_by_hand", person=person)))
        kept: list[str] = []
        gone: list[ast.expr] = []
        for item in kw.value.elts:
            said = [_literal(x) for x in item.args] if isinstance(item, ast.Call) else [None]
            if None in said or any(k.arg != "why" or _literal(k.value) is None for k in getattr(item, "keywords", ())):
                raise Refused(str(t("folds.decisions.accepted_by_hand", person=person)))
            check, *mentions = (str(x) for x in said)
            if keep(check, mentions):
                kept.append(ast.get_source_segment(text, item) or "")
            else:
                if instead is not None and not gone:
                    kept.append(instead)
                gone.append(item)
        if not gone:
            return
        if instead is not None and len(gone) == 1:
            self.files.set(rel, fw.replace_node(text, gone[0], instead))
            return
        if not kept:
            self.files.set(rel, fw.drop_keyword(text, call, "accepted"))
            return
        pad = ",\n" + " " * fw._column(text, kw.value.elts[0])  # pyright: ignore[reportPrivateUsage]
        self.files.set(rel, fw.set_keyword(text, call, "accepted", f"[{pad.join(kept)}]"))

    # ── the right reading ───────────────────────────────────────────────────────────────────────────────────────

    def choose(self, decision: Choose) -> None:
        if decision.part not in PARTS:
            raise Refused(str(t("folds.decisions.part", part=repr(decision.part), parts=", ".join(PARTS))))
        person = self.state.owner.get(decision.mention)
        if person is None:
            if decision.value is None:
                raise _Already
            raise Refused(str(t("folds.decisions.not_folded", id=decision.mention)))
        if decision.part in NAME_PARTS:
            self._choose_name(person, decision.part, decision.value)
        else:
            self._choose_days(person, _EVENTS[decision.part], decision.value)

    def _choose_name(self, person: str, part: str, value: object) -> None:
        said = self._options(person).name
        if value is not None and not (isinstance(value, str) and value.strip() and value.isprintable()):
            raise Refused(str(t("folds.decisions.value", value=repr(value))))
        if value == (getattr(said, part) if said is not None else None):
            raise _Already
        text, kw = self._option(person, "name")
        words: dict[str, str] = {}
        if kw is not None:
            if not isinstance(kw.value, ast.Call) or kw.value.args or any(k.arg is None for k in kw.value.keywords):
                raise Refused(str(t("folds.decisions.option_by_hand", person=person, option="name")))
            words = {str(k.arg): ast.get_source_segment(text, k.value) or "" for k in kw.value.keywords}
        if value is None:
            words.pop(part, None)
        else:
            words[part] = q(value)
            if said is not None and value in said.aliases:      # no other form of the name any more
                rest = [q(a) for a in said.aliases if a != value]
                words.pop("aliases")
                words |= {"aliases": f"[{', '.join(rest)}]"} if rest else {}
        order = (*NAME_PARTS, "maiden", "aliases")
        src = ", ".join(f"{k}={words[k]}" for k in sorted(words, key=order.index))
        self._put_option(person, "name", f"Name({src})" if words else None, ["Name"])

    def _choose_days(self, person: str, kinds: tuple[type[Event], ...], value: object) -> None:
        given = value if isinstance(value, tuple) else ()
        days = {type(e): e.date for e in given if isinstance(e, kinds) and e.date is not None and e.place is None}
        if value is not None and not (days and len(days) == len(given)):
            raise Refused(str(t("folds.decisions.value", value=repr(value))))
        fixed = self._options(person).fixed
        if days == {type(f): f.date for f in fixed if isinstance(f, kinds) and f.date is not None}:
            raise _Already
        text, kw = self._option(person, "fixed")
        items = kw.value.elts if kw is not None and isinstance(kw.value, ast.List) else []
        if kw is not None and [_called(i) for i in items] != [type(f).__name__ for f in fixed]:
            raise Refused(str(t("folds.decisions.option_by_hand", person=person, option="fixed")))
        out: list[str] = []
        for item, fact in zip(items, fixed, strict=True):
            if isinstance(fact, kinds):
                date = days.pop(type(fact), None)
                if date is not None or fact.place is not None:
                    out.append(_event_src(type(fact), date, fact.place))
            else:
                out.append(ast.get_source_segment(text, item) or "")
        out += [_event_src(kind, days[kind], None) for kind in kinds if kind in days]
        self._put_option(person, "fixed", f"[{', '.join(out)}]" if out else None, ["Date", *(k.__name__ for k in kinds)])

    def _options(self, person: str) -> Options:
        return options_of(next(p for p in self.state.folds.persons if p.id == person))

    def _option(self, person: str, option: str) -> tuple[str, ast.keyword | None]:
        """The text of the person's file, and the option of its `person(…)`; refused where a comment stands in it or at the end of its line."""
        rel = self.state.persons[person].file
        text = self.files.get(rel)
        _, call = self._person_call(rel, person)
        if any(k.arg is None for k in call.keywords):
            raise Refused(str(t("folds.decisions.option_by_hand", person=person, option=option)))
        kw = next((k for k in call.keywords if k.arg == option), None)
        if kw is not None and (_has_comment(ast.get_source_segment(text, kw.value) or "") or _noted_after(text, kw.value)):
            raise Refused(str(t("folds.decisions.option_noted", person=person, option=option)))
        return text, kw

    def _put_option(self, person: str, option: str, src: str | None, names: Collection[str]) -> None:
        """The option written as `src` in the person's call, or gone; what of `names` it calls is imported."""
        rel = self.state.persons[person].file
        text, kw = self._option(person, option)
        _, call = self._person_call(rel, person)
        if src is None:
            self.files.set(rel, fw.drop_keyword(text, call, option))
            return
        text = fw.append_keyword(text, call, option, src) if kw is None else fw.set_keyword(text, call, option, src)
        used = {n.func.id for n in ast.walk(ast.parse(src)) if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)}
        self.files.set(rel, fw.ensure_import(text, fw.PERSONS_MODULE, used & set(names)))

    # ── the files ───────────────────────────────────────────────────────────────────────────────────────────────

    def _person_call(self, rel: str, person: str) -> tuple[ast.stmt, ast.Call]:
        found = fw.calls(self.files.get(rel), "person").get(person)
        if found is None:
            raise Refused(str(t("folds.decisions.no_call", person=person, file=rel)))
        return found

    def _tidy(self) -> None:
        """What an edit leaves unused goes: blank lines at a file's end, a name no call uses any more from the import, and a file of the writer's
        own with nothing in it but its first line."""
        heads = {GENI_FILE: (fw.geni_header(self.of.path), (fw.LAYER_MODULE, fw.GENI_MODULE))}
        for rel in self.files.changed():
            head, modules = heads.get(rel, (fw.persons_header(self.of.path), (fw.PERSONS_MODULE,)))
            text = self.files.get(rel)
            for module in modules:
                text = fw.trim_import(text, module, self.files.original[rel] or "")
            self.files.set(rel, "" if text.strip() == head.strip() else text.rstrip("\n") + "\n")


def _line(d: Different) -> int:
    return d.site.line if d.site is not None else 0


def _literal(node: ast.expr) -> str | None:
    return node.value if isinstance(node, ast.Constant) and isinstance(node.value, str) else None


def _noted_after(text: str, node: ast.expr) -> bool:
    """Whether nothing but a comment follows the value to the end of its line."""
    line = text.splitlines()[(node.end_lineno or 1) - 1].encode()
    return line[node.end_col_offset or 0:].decode().lstrip(" \t,)]").startswith("#")


def _called(node: ast.expr) -> str | None:
    return node.func.id if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) else None


def _event_src(kind: type[Event], date: Date | None, place: str | None) -> str:
    """An event as a fold writes it: `Birth(Date(1849, 5, 2))`, `Death(after=1874)`."""
    args: list[str] = []
    if date is not None:
        if place is None and date.range in ("after", "before") and date == Date(date.year, range=date.range) and date.year:
            return f"{kind.__name__}({date.range}={date.year})"
        parts = [repr(v) for v in (date.year, date.month, date.day)]
        while parts and parts[-1] == "None":
            parts.pop()
        parts += [f"{name}={v if not isinstance(v, str) else q(v)}" for name in (
            "circa", "range", "end_year", "end_month", "end_day", "end_circa") if (v := getattr(date, name))]
        args.append(f"Date({', '.join(parts)})")
    if place is not None:
        args.append(f"place={q(place)}")
    return f"{kind.__name__}({', '.join(args)})"


def _noted(text: str, stmt: ast.stmt) -> bool:
    """Whether a comment is bound to the statement, as the folds' JSON binds it: inside it, or above it."""
    return stmt.lineno in fold_notes(text, [stmt.lineno])[0]


def _has_comment(src: str) -> bool:
    """Whether an expression's source holds a comment; a `#` inside a string is none."""
    return any(x.type == tokenize.COMMENT for x in tokenize.generate_tokens(io.StringIO(f"({src}\n)").readline))


def _commented(text: str, node: ast.expr) -> bool:
    """Whether a comment stands on an argument's lines or above them, blank lines aside."""
    lines = text.split("\n")
    first, last = node.lineno, node.end_lineno or node.lineno
    above = next((x for x in reversed(lines[:first - 1]) if x.strip()), "")
    return any(x.type == tokenize.COMMENT and first <= x.start[0] <= last
               for x in tokenize.generate_tokens(io.StringIO(text).readline)) or above.lstrip().startswith("#")


__all__ = ["PARTS", "Accept", "Answer", "Choose", "Decision", "Outcome", "Pair", "Status", "decide"]
