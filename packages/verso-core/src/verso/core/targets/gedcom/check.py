"""A structural check of a written GEDCOM file.

Reads the bytes back and tests what a reader's first pass would: lines parse; levels step down
freely but up by one; every pointer resolves to a record of the right kind; and the tags follow
a table, per standard, of parent structure -> allowed children with their cardinality, for every
structure the writers emit (GEDCOM 7.0's structure definitions; the 5.5.1 grammar). An extension
tag passes with any children: any `_`-tag in 5.5.1, a tag HEAD.SCHMA declares in 7. The 5.5.1
field-length limits are warnings: the `r1` id in `REFN` exceeds 20 on purpose.

The table covers what the writers emit, not the whole standards: a tag it does not know is a
problem here even where a standard allows it.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from verso.core.targets.gedcom.lines import LIMIT_551, Standard

_LINE = re.compile(r"(\d+) (?:(@[^@\s]+@) )?([A-Za-z0-9_]+)(?: (.*))?")
_POINTER = re.compile(r"@[^@#\s][^@]*@")
_ANY = "ANY"  # a structure whose children are not examined

# structure -> {tag: (min, max or None, child structure)}
_Table = dict[str, dict[str, tuple[int, int | None, str]]]


@dataclass(frozen=True)
class Warned:
    """A warning: the line it is on, its kind — what is wrong, the same on every line it is wrong on — and its text."""
    line: int
    kind: str
    text: str

    def __str__(self) -> str:
        return self.text


@dataclass(frozen=True)
class Checked:
    problems: tuple[str, ...]
    warnings: tuple[Warned, ...]

    @property
    def valid(self) -> bool:
        return not self.problems

    def kinds(self) -> tuple[tuple[str, int, int], ...]:
        """The warnings by kind, in the order first met: (kind, how many, the first line). A village's every
        `REFN` over 5.5.1's 20 is one kind."""
        found: dict[str, tuple[int, int]] = {}
        for w in self.warnings:
            count, first = found.get(w.kind, (0, w.line))
            found[w.kind] = (count + 1, min(first, w.line))
        return tuple((kind, count, first) for kind, (count, first) in found.items())


@dataclass
class _Node:
    number: int
    level: int
    xref: str
    tag: str
    value: str
    children: list[_Node] = field(default_factory=list)


def _spec(text: str) -> dict[str, tuple[int, int | None, str]]:
    """`TAG` = 1:1, `TAG?` = 0:1, `TAG*` = 0:M, `TAG+` = 1:M, each optionally `=STRUCTURE`."""
    out: dict[str, tuple[int, int | None, str]] = {}
    for token in text.split():
        token, _, child = token.partition("=")
        mark = token[-1]
        lo, hi = {"?": (0, 1), "*": (0, None), "+": (1, None)}.get(mark, (1, 1))
        out[token.rstrip("?*+")] = (lo, hi, child)
    return out


_INDI_EVENTS = ("BIRT", "CHR", "DEAT", "BURI", "CENS", "RESI", "CAST", "EVEN")
_FAM_EVENTS = ("MARR", "DIV", "CENS", "EVEN")


def _table(standard: Standard) -> _Table:
    v7 = standard == "7"
    ref = "EXID*=EXID" if v7 else "REFN*=REFN"
    snote = " SNOTE*" if v7 else ""

    def events(tags: tuple[str, ...], kind: str) -> str:
        return " ".join(f"{t}*={'EVENT_' + kind + '_EVEN' if t == 'EVEN' and v7 else 'EVENT_' + kind}"
                        for t in tags)

    detail = ("DATE?=DATE PLAC?=PLAC AGNC? CAUS? ADDR? SOUR*=CITE NOTE*" + snote
              + (" AGE?=AGE ASSO*=ASSO" if v7 else " AGE?"))
    t: _Table = {
        "ROOT": _spec("HEAD=HEAD SUBM*=SUBM INDI*=INDI FAM*=FAM SOUR*=SOURCE REPO*=REPO TRLR"
                      + (" SNOTE*" if v7 else " NOTE*")),
        "HEAD": _spec(("SOUR?" if v7 else "SOUR") + "=HEAD_SOUR GEDC=GEDC DEST? DATE?=HEAD_DATE COPR? LANG? "
                      "PLAC?=HEAD_PLAC NOTE?" + (" SCHMA?=SCHMA SUBM?" if v7 else " SUBM CHAR FILE? SUBN?")),
        "HEAD_SOUR": _spec("VERS? NAME? CORP?=ANY DATA?=ANY"),
        "HEAD_DATE": _spec("TIME?"),
        "HEAD_PLAC": _spec("FORM"),
        "GEDC": _spec("VERS" if v7 else "VERS FORM=GEDC_FORM"),
        "GEDC_FORM": _spec("VERS?"),
        "SCHMA": _spec("TAG*"),
        "SUBM": _spec("NAME NOTE*" + snote),
        "INDI": _spec("RESN? NAME*=NAME SEX? " + events(_INDI_EVENTS, "I")
                      + " FAMC*=FAMC FAMS*=FAMS ASSO*=ASSO " + ref + " SOUR*=CITE NOTE*" + snote
                      + (" UID*" if v7 else "")),
        "NAME": _spec("TYPE?" + ("=NAME_TYPE" if v7 else "")
                      + " NPFX? GIVN? NICK? SPFX? SURN? NSFX? SOUR*=CITE NOTE*" + snote),
        "NAME_TYPE": _spec("PHRASE?"),
        "FAMC": _spec("PEDI? STAT? NOTE*" + snote),
        "FAMS": _spec("NOTE*" + snote),
        "ASSO": (_spec("PHRASE? ROLE=ROLE SOUR*=CITE NOTE*" + snote) if v7
                 else _spec("RELA SOUR*=CITE NOTE*")),
        "ROLE": _spec("PHRASE?"),
        "REFN": _spec("TYPE?"),
        "EXID": _spec("TYPE?"),
        "FAM": _spec("HUSB? WIFE? CHIL* " + events(_FAM_EVENTS, "F") + " NCHI? SOUR*=CITE NOTE* "
                     + ref + snote + (" UID*" if v7 else "")),
        "SOURCE": _spec("TITL? TEXT? AUTH? ABBR? PUBL? DATA?=ANY REPO" + ("*" if v7 else "?")
                        + "=SOURCE_REPO " + ref + " NOTE*" + snote),
        "SOURCE_REPO": _spec("CALN*" + ("=CALN" if not v7 else "") + " NOTE*" + snote),
        "CALN": _spec("MEDI?"),
        "REPO": _spec("NAME NOTE*" + snote),
        "CITE": _spec("PAGE? QUAY? EVEN?=ANY DATA?=ANY NOTE*" + snote),
        "DATE": _spec("TIME? PHRASE?" if v7 else ""),
        "PLAC": _spec("FORM? MAP?=MAP NOTE*" + snote + (" LANG* TRAN* EXID*" if v7 else " SOUR*=CITE")),
        "MAP": _spec("LATI LONG"),
        "AGE": _spec("PHRASE?" if v7 else ""),
        "PARTNER_AGE": _spec("AGE=AGE"),
    }
    for kind, owner in (("I", "TYPE? "), ("F", "TYPE? HUSB?=PARTNER_AGE WIFE?=PARTNER_AGE ")):
        t[f"EVENT_{kind}"] = _spec(owner + detail)
        t[f"EVENT_{kind}_EVEN"] = _spec(owner.replace("TYPE?", "TYPE") + detail)
    return t


_TABLES: dict[Standard, _Table] = {"5.5.1": _table("5.5.1"), "7": _table("7")}

# the kind of record a pointer under a tag must point to
_TARGETS = {
    "HUSB": {"INDI"}, "WIFE": {"INDI"}, "CHIL": {"INDI"}, "ASSO": {"INDI"}, "FAMC": {"FAM"},
    "FAMS": {"FAM"}, "SOUR": {"SOUR"}, "REPO": {"REPO"}, "SUBM": {"SUBM"}, "NOTE": {"NOTE"},
    "SNOTE": {"SNOTE"},
}

# 5.5.1 field-length limits, by (parent tag, tag); "*" = under any parent
_LIMITS = {
    ("*", "REFN"): 20, ("REFN", "TYPE"): 40, ("ASSO", "RELA"): 25, ("INDI", "CAST"): 90,
    ("INDI", "EVEN"): 90, ("*", "NAME"): 120, ("NAME", "GIVN"): 120, ("NAME", "SURN"): 120,
    ("SUBM", "NAME"): 60, ("REPO", "NAME"): 90, ("SOUR", "TITL"): 248, ("SOUR", "PAGE"): 248,
    ("*", "PLAC"): 120, ("*", "CALN"): 120, ("*", "AGE"): 12, ("*", "DATE"): 90,
}


def check(data: bytes, standard: Standard) -> Checked:
    problems: list[str] = []
    warnings: list[Warned] = []
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError as exc:
        return Checked((f"not UTF-8: {exc}",), ())
    text = text.removeprefix("﻿")
    roots = _parse(text.split("\n"), standard, problems)
    xrefs: dict[str, str] = {}
    for n in roots:
        if n.xref:
            if n.xref in xrefs:
                problems.append(f"line {n.number}: {n.xref} is defined twice")
            xrefs[n.xref] = n.tag
    table = _TABLES[standard]
    if not roots or roots[0].tag != "HEAD":
        problems.append("the file does not begin with 0 HEAD")
    if roots and roots[-1].tag != "TRLR":
        problems.append("the file does not end with 0 TRLR")
    want = "7.0" if standard == "7" else "5.5.1"
    for head in (n for n in roots if n.tag == "HEAD"):
        for gedc in (c for c in head.children if c.tag == "GEDC"):
            for vers in (c for c in gedc.children if c.tag == "VERS" and c.value != want):
                problems.append(f"line {vers.number}: HEAD.GEDC.VERS is {vers.value}, not {want}")
    declared = _declared(roots)
    _children(table, standard, "ROOT", "", roots, "", problems, xrefs, declared, warnings, top=True)
    return Checked(tuple(problems), tuple(warnings))


def _parse(lines: list[str], standard: Standard, problems: list[str]) -> list[_Node]:
    roots: list[_Node] = []
    stack: list[_Node] = []
    if lines and lines[-1] == "":
        lines = lines[:-1]
    for number, raw in enumerate(lines, 1):
        line = raw.removesuffix("\r")
        m = _LINE.fullmatch(line)
        if m is None:
            problems.append(f"line {number}: not a GEDCOM line: {line[:40]!r}")
            continue
        if standard == "5.5.1" and len(line) > LIMIT_551:
            problems.append(f"line {number}: {len(line)} characters, the 5.5.1 limit is {LIMIT_551} "
                            "(255 with the line's end)")
        level = int(m.group(1))
        if level > len(stack):
            problems.append(f"line {number}: level {level} follows level {len(stack) - 1}")
            level = len(stack)
        node = _Node(number, level, m.group(2) or "", m.group(3), m.group(4) or "")
        del stack[level:]
        if level == 0:
            roots.append(node)
        else:
            stack[-1].children.append(node)
        stack.append(node)
    return roots


def _declared(roots: list[_Node]) -> set[str]:
    """The extension tags HEAD.SCHMA declares (7)."""
    out: set[str] = set()
    for head in (n for n in roots if n.tag == "HEAD"):
        for schma in (c for c in head.children if c.tag == "SCHMA"):
            out.update(c.value.split(" ")[0] for c in schma.children if c.tag == "TAG")
    return out


def _children(table: _Table, standard: Standard, struct: str, path: str, nodes: list[_Node],
              parent_tag: str, problems: list[str], xrefs: dict[str, str], declared: set[str],
              warnings: list[Warned], *, top: bool = False) -> None:
    rules = table[struct]
    counts: dict[str, int] = {}
    for n in nodes:
        here = f"{path}.{n.tag}" if path else n.tag
        if n.xref and not top:
            problems.append(f"line {n.number}: {here} carries a pointer {n.xref}")
        if top and not n.xref and n.tag not in ("HEAD", "TRLR"):
            problems.append(f"line {n.number}: record {n.tag} has no pointer")
        if n.tag in ("CONT", "CONC") and not top:
            if n.tag == "CONC" and standard == "7":
                problems.append(f"line {n.number}: CONC does not exist in GEDCOM 7 ({here})")
            elif n.children:
                problems.append(f"line {n.number}: {here} has children")
            continue
        if n.tag.startswith("_"):
            if standard == "7" and n.tag not in declared:
                problems.append(f"line {n.number}: extension tag {n.tag} is not declared in HEAD.SCHMA")
            continue
        rule = rules.get(n.tag)
        if rule is None:
            problems.append(f"line {n.number}: {n.tag} is not allowed under {path or 'the file'}"
                            f" in {standard}")
            continue
        counts[n.tag] = counts.get(n.tag, 0) + 1
        if rule[1] is not None and counts[n.tag] > rule[1]:
            problems.append(f"line {n.number}: {here} occurs more than {rule[1]} time(s)")
        _value(standard, n, here, parent_tag or "*", problems, xrefs, warnings)
        child = rule[2]
        if child == _ANY:
            continue
        if child == "":
            _leaf(standard, n, here, problems)
        else:
            _children(table, standard, child, here, n.children, n.tag, problems, xrefs, declared,
                      warnings)
    for tag, (lo, _hi, _c) in rules.items():
        if lo and counts.get(tag, 0) < lo:
            problems.append(f"{path or 'the file'} lacks {tag}")


def _leaf(standard: Standard, n: _Node, here: str, problems: list[str]) -> None:
    for c in n.children:
        if c.tag == "CONC" and standard == "7":
            problems.append(f"line {c.number}: CONC does not exist in GEDCOM 7 ({here})")
        if c.tag in ("CONT", "CONC") or c.tag.startswith("_"):
            continue
        problems.append(f"line {c.number}: {c.tag} is not allowed under {here} in {standard}")


def _value(standard: Standard, n: _Node, here: str, parent: str, problems: list[str],
           xrefs: dict[str, str], warnings: list[Warned]) -> None:
    if _POINTER.fullmatch(n.value):
        if n.value == "@VOID@" and standard == "7":
            return  # 7's void pointer, allowed wherever a pointer is
        kind = xrefs.get(n.value)
        if kind is None:
            problems.append(f"line {n.number}: {here} points to {n.value}, which no record defines")
        elif n.tag in _TARGETS and kind not in _TARGETS[n.tag]:
            problems.append(f"line {n.number}: {here} points to {n.value}, a {kind}, not a "
                            f"{'/'.join(sorted(_TARGETS[n.tag]))}")
    if standard != "5.5.1":
        return
    for key in ((parent, n.tag), ("*", n.tag)):
        limit = _LIMITS.get(key)
        if limit is not None and len(n.value) > limit:
            warnings.append(Warned(n.number, f"{here} over the 5.5.1 limit of {limit} characters",
                                   f"line {n.number}: {here} is {len(n.value)} characters, the 5.5.1 "
                                   f"limit is {limit}"))
            break
