"""The structural check of a written GEDCOM file."""
from __future__ import annotations

from verso.core.targets.gedcom.check import check

_HEAD_551 = "0 HEAD\n1 SOUR VERSO\n1 GEDC\n2 VERS 5.5.1\n2 FORM LINEAGE-LINKED\n1 CHAR UTF-8\n1 SUBM @U1@\n"
_SUBM = "0 @U1@ SUBM\n1 NAME T\n"
_HEAD_7 = "0 HEAD\n1 GEDC\n2 VERS 7.0\n"


def _p(body: str, standard: str = "5.5.1", head: str | None = None):
    head = head if head is not None else (_HEAD_551 if standard == "5.5.1" else _HEAD_7)
    tail = _SUBM if standard == "5.5.1" else ""
    return check((head + tail + body + "0 TRLR\n").encode(), standard)  # type: ignore[arg-type]


def _has(result, *words: str) -> bool:
    return any(all(w in p for w in words) for p in result.problems)


def test_minimal_files_are_valid():
    assert _p("0 @I1@ INDI\n1 SEX M\n").problems == ()
    assert _p("0 @I1@ INDI\n1 SEX M\n", "7").problems == ()
    assert _p("", "7", head="0 HEAD\n1 GEDC\n2 VERS 7.0\n1 SCHMA\n2 TAG _X https://x.org/x\n").valid


def test_check_finds():
    assert _has(_p("0 @I1@ INDI\n2 SEX M\n"), "level 2")
    assert _has(_p("0 @I1@ INDI\n1 FAMS @F9@\n"), "@F9@")
    assert _has(_p("0 @I1@ INDI\n1 EXID abc\n2 TYPE x\n"), "EXID", "not allowed")
    assert _has(_p("0 @I1@ INDI\n1 CHR\n2 ASSO @I1@\n3 RELA x\n"), "ASSO", "not allowed")
    assert _has(_p("0 @I1@ INDI\n1 DEAT\n2 AGE 3y\n2 AGE 4y\n"), "AGE", "more than 1")
    assert _has(_p("0 @I1@ INDI\n0 @I2@ INDI\n0 @F1@ FAM\n1 HUSB @I1@\n1 HUSB @I2@\n"), "HUSB", "more than 1")
    assert _has(_p("0 @I1@ INDI\n1 ASSO @I1@\n"), "lacks RELA")
    r = check((_HEAD_551.replace("1 SOUR VERSO\n", "") + _SUBM + "0 TRLR\n").encode(), "5.5.1")
    assert _has(r, "HEAD lacks SOUR")
    assert not _has(check((_HEAD_7 + "0 TRLR\n").encode(), "7"), "SOUR")  # 0:1 in 7
    long = _p("0 @I1@ INDI\n1 REFN " + "r" * 30 + "\n1 CAST " + "c" * 100 + "\n")
    assert long.problems == () and len(long.warnings) == 2
    assert any("REFN" in str(w) for w in long.warnings) and any("CAST" in str(w) for w in long.warnings)


def test_warnings_by_kind():
    """A warning has its line and its kind; `kinds()` counts them by kind, in the order first met."""
    body = "".join(f"0 @I{n}@ INDI\n1 REFN {'r' * 30}\n" for n in (1, 2, 3)) + "0 @S1@ SOUR\n1 REFN " + "s" * 25 + "\n"
    found = _p(body)
    assert found.valid and len(found.warnings) == 4
    first = found.warnings[0]
    assert str(first) == f"line {first.line}: INDI.REFN is 30 characters, the 5.5.1 limit is 20"
    assert found.warnings[1].kind == first.kind != found.warnings[3].kind
    assert found.kinds() == ((first.kind, 3, first.line), (found.warnings[3].kind, 1, found.warnings[3].line))
    assert "INDI.REFN" in first.kind and "20" in first.kind and "30" not in first.kind


def test_pointers_and_records():
    assert _has(_p("0 @I1@ INDI\n1 FAMS @I1@\n"), "FAM")
    assert _has(_p("0 @I1@ INDI\n0 @I1@ INDI\n"), "defined twice")
    assert _has(_p("0 @I1@ INDI\n1 ASSO @VOID@\n2 RELA x\n"), "@VOID@")  # not in 5.5.1
    assert _p("0 @I1@ INDI\n1 ASSO @VOID@\n2 ROLE OTHER\n", "7").problems == ()
    assert _has(_p("0 INDI\n"), "no pointer")


def test_extensions():
    assert _p("0 @I1@ INDI\n1 NAME A /B/\n2 _PATR C\n3 WHATEVER x\n").valid
    assert _has(_p("0 @I1@ INDI\n1 NAME A /B/\n2 _PATR C\n", "7"), "_PATR", "SCHMA")
    head = _HEAD_7 + "1 SCHMA\n2 TAG _PATR https://x.org/p\n"
    assert _p("0 @I1@ INDI\n1 NAME A /B/\n2 _PATR C\n3 ANY x\n", "7", head=head).valid


def test_versions_and_lines():
    assert _has(_p("", "7", head=_HEAD_7.replace("7.0", "5.5.1")), "HEAD.GEDC.VERS")
    assert _has(_p("0 @I1@ INDI\n1 NOTE a\n2 CONC b\n", "7"), "CONC")
    assert _has(_p("0 @I1@ INDI\n1 NOTE " + "x" * 260 + "\n"), "255")
    assert _has(_p("0 @I1@ INDI\n1 NOTE " + "x" * 248 + "\n"), "254")  # the terminator is the 255th
    assert _p("0 @I1@ INDI\n1 NOTE " + "x" * 247 + "\n").valid
    assert _has(check(b"garbage\n", "7"), "not a GEDCOM line")
    assert _has(check(b"0 HEAD\n", "7"), "TRLR")
    assert _has(_p("0 @I1@ INDI\n1 EVEN\n2 DATE 1850\n", "7"), "lacks TYPE")
    assert check("﻿".encode() + (_HEAD_7 + "0 TRLR\n").encode(), "7").valid
