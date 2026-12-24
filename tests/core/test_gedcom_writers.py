"""The GEDCOM model, its pointers, the line emitter and the 7.0 and 5.5.1 writers."""
from __future__ import annotations

from verso.core.targets.gedcom.date import Date
from verso.core.targets.gedcom.lines import Lines
from verso.core.targets.gedcom.model import (
    Age, Association, Child, Citation, Event, ExternalId, Family, Gedcom, Individual, Name, Note,
    Place, Repository, SharedNote, Source,
)
from verso.core.targets.gedcom.check import check
from verso.core.targets.gedcom.write_551 import write_551
from verso.core.targets.gedcom.write_7 import write_7
from verso.core.targets.gedcom.xref import Pointers, uid_of

URI = "https://example.org/verso/exid"
PATR = "https://example.org/verso/_PATR"


def _gedcom(**over) -> Gedcom:
    godp = Association("GODP", "godparent")
    void = Association("OFFICIATOR", None, phrase="Fr. Test, priest")
    chr_ = Event("CHR", date=Date("julian", 1850, 5, 12), associations=(godp, void),
                 citations=(Citation("src", page="f. 1, no. 2", quality=3, shared=("n1",)),))
    father = Individual("father", (Name("Ivan Petr", "Sidorov", patronymic="Petr"),), "M",
                        ids=(ExternalId("r1:abc", URI),))
    mother = Individual("mother", (Name("Maria", "Sidorova"),), "F")
    child = Individual("child", (Name("Anna", "Sidorova"),), "F", events=(chr_,))
    godparent = Individual("godparent", (Name("Pavel", "Ivanov"),), "M")
    fam = Family("fam", ("father", "mother"), (Child("child"),))
    src = Source("src", "A book", repository="repo", call_number="F. 1, op. 2", text="entry",
                 shared=("n1",), ids=(ExternalId("r1:src", URI),))
    return Gedcom(
        "Tester", (father, mother, child, godparent), (fam,), (src,), (Repository("repo", "Arch"),),
        (SharedNote("n1", "a shared note"),), {"_PATR": PATR, **over})


def _text(g: Gedcom | None = None, patronymic_tag: bool = True) -> str:
    return write_7(g or _gedcom(), patronymic_tag=patronymic_tag).decode("utf-8")


def _lines(g: Gedcom | None = None, **kw) -> list[str]:
    return _text(g, **kw).lstrip("﻿").split("\n")


def test_head_7():
    t = _text()
    assert t.startswith("﻿0 HEAD\n1 GEDC\n2 VERS 7.0\n")
    assert "1 SOUR VERSO\n" in t and "2 VERS" not in t.split("1 SOUR VERSO")[1].split("\n0 ")[0]
    assert "1 SCHMA\n2 TAG _PATR " + PATR + "\n" in t
    head = t.split("\n0 ")[0]
    assert "DATE" not in head
    assert t.endswith("0 TRLR\n")
    assert "\r" not in t
    assert "SCHMA" not in _text(patronymic_tag=False)


def test_pointers_in_order():
    g = _gedcom()
    ptr = Pointers.of(g)
    assert ptr.individual("father") == "@I1@" and ptr.individual("godparent") == "@I4@"
    assert ptr.family("fam") == "@F1@" and ptr.source("src") == "@S1@"
    assert ptr.repository("repo") == "@R1@" and ptr.note("n1") == "@N1@"
    lines = _lines()
    assert lines.index("0 @I1@ INDI") < lines.index("0 @F1@ FAM") < lines.index("0 @S1@ SOUR")
    assert write_7(g, patronymic_tag=True) == write_7(_gedcom(), patronymic_tag=True)


def test_uid_of():
    u = uid_of("r1:abc")
    assert len(u) == 32 and u == u.upper() and "-" not in u and u == uid_of("r1:abc")
    assert u != uid_of("r1:abd")


def test_godparent_under_christening():
    lines = _lines()
    i = lines.index("0 @I3@ INDI")
    chr_at = lines.index("1 CHR", i)
    asso = lines.index("2 ASSO @I4@", chr_at)
    assert lines[asso + 1] == "3 ROLE GODP"
    assert "2 DATE JULIAN 12 MAY 1850" in lines[chr_at:asso]


def test_void_officiator():
    lines = _lines()
    v = lines.index("2 ASSO @VOID@")
    assert lines[v + 1:v + 3] == ["3 PHRASE Fr. Test, priest", "3 ROLE OFFICIATOR"]


def test_exid():
    lines = _lines()
    i = lines.index("0 @I1@ INDI")
    assert lines[lines.index("1 EXID r1:abc", i) + 1] == "2 TYPE " + URI


def test_family_lines():
    lines = _lines()
    i = lines.index("0 @F1@ FAM")
    assert lines[i + 1:i + 4] == ["1 HUSB @I1@", "1 WIFE @I2@", "1 CHIL @I3@"]
    assert "1 FAMS @F1@" in lines and "1 FAMC @F1@" in lines
    g = _gedcom()
    fam = Family("fam", ("father", "mother"), (Child("child", "FOSTER"),))
    g2 = Gedcom(g.submitter, g.individuals, (fam,), g.sources, g.repositories, g.notes, g.extensions)
    lines = _lines(g2)
    i = lines.index("0 @I3@ INDI")
    f = lines.index("1 FAMC @F1@", i)
    assert lines[f + 1] == "2 PEDI FOSTER"


def _with_event(ev: Event) -> list[str]:
    g = _gedcom()
    child = Individual("child", (Name("Anna", "Sidorova"),), "F", events=(ev,))
    people = tuple(child if p.key == "child" else p for p in g.individuals)
    return _lines(Gedcom(g.submitter, people, g.families, g.sources, g.repositories, g.notes,
                         g.extensions))


def test_age_phrase_7():
    lines = _with_event(Event("DEAT", ages=(Age("полгода"),)))
    a = lines.index("2 AGE")
    assert lines[a + 1] == "3 PHRASE полгода"
    assert "2 AGE 15y 6m" in _with_event(Event("DEAT", ages=(Age("15y 6m"),)))


def test_family_event_ages_under_partner():
    g = _gedcom()
    marr = Event("MARR", ages=(Age("20y", "HUSB"), Age("18y", "WIFE")))
    fam = Family("fam", ("father", "mother"), (Child("child"),), events=(marr,))
    lines = _lines(Gedcom(g.submitter, g.individuals, (fam,), g.sources, g.repositories, g.notes,
                          g.extensions))
    m = lines.index("1 MARR")
    assert lines[m + 1:m + 5] == ["2 HUSB", "3 AGE 20y", "2 WIFE", "3 AGE 18y"]


def test_kin_role_phrase_7():
    g = _gedcom()
    kin = Association("OTHER", "child", role_phrase="grandson")
    father = Individual("father", g.individuals[0].names, "M", associations=(kin,))
    lines = _lines(Gedcom(g.submitter, (father, *g.individuals[1:]), g.families, g.sources,
                          g.repositories, g.notes, g.extensions))
    a = lines.index("1 ASSO @I3@")
    assert lines[a + 1:a + 3] == ["2 ROLE OTHER", "3 PHRASE grandson"]


def test_shared_note_7():
    lines = _lines()
    assert "0 @N1@ SNOTE a shared note" in lines
    assert "3 SNOTE @N1@" in lines  # under a citation
    s = lines.index("0 @S1@ SOUR")
    assert "1 SNOTE @N1@" in lines[s:]
    assert "1 REPO @R1@" in lines and "2 CALN F. 1, op. 2" in lines
    assert "0 @R1@ REPO" in lines and "1 NAME Arch" in lines


def test_name_pieces_7():
    g = Gedcom("T", (Individual("p", (
        Name("Ivan Petrov", "Sidorov", patronymic="Petrov"),
        Name("Ivan", "Sidorovv", patronymic="Petrovv", primary=False, phrase="as written")), "M"),),
        (), (), (), (), {"_PATR": PATR})
    lines = _lines(g)
    n = lines.index("1 NAME Ivan Petrov /Sidorov/")
    assert lines[n + 1:n + 4] == ["2 GIVN Ivan Petrov", "2 SURN Sidorov", "2 _PATR Petrov"]
    o = lines.index("1 NAME Ivan /Sidorovv/")
    assert lines[o + 1:o + 3] == ["2 TYPE OTHER", "3 PHRASE as written"]
    assert "2 _PATR Petrovv" in lines[o:]
    assert not any(ln.startswith("2 _PATR") for ln in _lines(g, patronymic_tag=False))


def test_nameless_person_and_no_custom_tag_under_indi():
    g = Gedcom("T", (Individual("p", (), "U"),), (), (), (), (), {})
    lines = _lines(g)
    assert "0 @I1@ INDI" in lines and "1 SEX U" in lines
    g2 = Gedcom("T", (Individual("p", (Name("", ""),), "U"),), (), (), (), (), {})
    assert "1 NAME //" in _lines(g2)
    assert not any(ln.startswith("1 _") for ln in _lines())


def test_place_and_map():
    lines = _with_event(Event("BIRT", place=Place("A village", 52.5, -12.25)))
    p = lines.index("2 PLAC A village")
    assert lines[p + 1:p + 4] == ["3 MAP", "4 LATI N52.5", "4 LONG W12.25"]


def test_lines_text_rules():
    ln = Lines()
    ln.add(0, "INDI", xref="@I1@")
    ln.add(1, "NOTE", "a\r\nb\rc\x01d\n\ne")
    ln.add(1, "NOTE", "@x @y")
    assert ln.render("7") == ("0 @I1@ INDI\n1 NOTE a\n2 CONT b\n2 CONT c�d\n2 CONT\n2 CONT e\n"
                              "1 NOTE @@x @y\n")
    assert ln.render("5.5.1").endswith("1 NOTE @@x @@y\n")


def test_lines_conc_551():
    ln = Lines()
    ln.add(1, "NOTE", "word " * 120)
    out = ln.render("5.5.1").split("\n")[:-1]
    assert all(len(x) <= 255 for x in out)
    assert out[1].startswith("2 CONC ") and not out[1].startswith("2 CONC  ")
    joined = out[0][len("1 NOTE "):] + "".join(x[len("2 CONC "):] for x in out[1:])
    assert joined == "word " * 120
    ln2 = Lines()
    ln2.add(1, "NOTE", "@" * 300)
    assert all(len(x) <= 255 for x in ln2.render("5.5.1").split("\n"))
    rebuilt = "".join(x.split(" ", 2)[2] for x in ln2.render("5.5.1").split("\n")[:-1])
    assert rebuilt == "@@" * 300


def _conc_551(value: str) -> list[str]:
    ln = Lines()
    ln.add(1, "NOTE", value)
    return ln.render("5.5.1").split("\n")[:-1]


def test_lines_conc_never_at_a_space_551():
    """5.5.1 counts the terminator in its 255: a line holds 254 characters. A split never leaves a space at the end
    of a line nor at the start of a CONC (readers trim the one and the other glues words)."""
    for value in ("x" * 247 + " " + "y" * 10, "word " * 120 + "end", "мир труд " * 60):
        out = _conc_551(value)
        assert len(out) > 1 and all(len(x) <= 254 for x in out), value[:20]
        assert all(not x.endswith(" ") for x in out[:-1])
        assert all(not x[len("2 CONC "):].startswith(" ") for x in out[1:])
        assert out[0][len("1 NOTE "):] + "".join(x[len("2 CONC "):] for x in out[1:]) == value
    out = _conc_551("x" * 247 + " " + "y" * 10)
    assert out == ["1 NOTE " + "x" * 246, "2 CONC x " + "y" * 10]


def test_lines_raw_not_escaped():
    ln = Lines()
    ln.add(2, "DATE", "@#DJULIAN@ 1850", raw=True)
    ln.add(2, "ASSO", "@I1@", raw=True)
    assert ln.render("7") == "2 DATE @#DJULIAN@ 1850\n2 ASSO @I1@\n"
    assert ln.render("5.5.1") == "2 DATE @#DJULIAN@ 1850\n2 ASSO @I1@\n"


def test_age_grammar_7():
    for text in ("<", ">", "15y6m", "<3y", "", "3y  6m", "6m 1y"):
        lines = _with_event(Event("DEAT", ages=(Age(text),)))
        a = lines.index("2 AGE")  # no payload: the exact line, then a phrase
        assert lines[a + 1] == f"3 PHRASE {text}".rstrip(" ") or lines[a + 1] == "3 PHRASE", text
    for text in ("< 3y", "> 1y 2m", "6m 2w 1d", "4d", "2w"):
        assert f"2 AGE {text}" in _with_event(Event("DEAT", ages=(Age(text),)))


def test_patr_written_only_if_declared():
    g = Gedcom("T", (Individual("p", (Name("Ivan", "S", patronymic="P"),), "M"),),
               (), (), (), (), {})
    t = _text(g, patronymic_tag=True)
    assert "_PATR" not in t and "SCHMA" not in t
    g2 = Gedcom("T", g.individuals, (), (), (), (), {"_PATR": PATR})
    t2 = _text(g2, patronymic_tag=True)
    assert "2 _PATR P" in t2 and "2 TAG _PATR" in t2


# -- 5.5.1 ------------------------------------------------------------------------------------


def _text551(g: Gedcom | None = None, patronymic_tag: bool = True) -> str:
    return write_551(g or _gedcom(), patronymic_tag=patronymic_tag).decode("utf-8")


def _lines551(g: Gedcom | None = None, **kw) -> list[str]:
    return _text551(g, **kw).lstrip("\ufeff").split("\n")


def _with_event551(ev: Event) -> list[str]:
    g = _gedcom()
    child = Individual("child", (Name("Anna", "Sidorova"),), "F", events=(ev,))
    people = tuple(child if p.key == "child" else p for p in g.individuals)
    return _lines551(Gedcom(g.submitter, people, g.families, g.sources, g.repositories, g.notes,
                            g.extensions))


def test_head_551():
    t = _text551()
    assert t.startswith("\ufeff0 HEAD\n1 SOUR VERSO\n1 GEDC\n2 VERS 5.5.1\n2 FORM LINEAGE-LINKED\n")
    head = t.split("\n0 ")[0]
    assert "1 CHAR UTF-8" in head and "1 SUBM @U1@" in head and "DATE" not in head and "SCHMA" not in head
    lines = _lines551()
    u = lines.index("0 @U1@ SUBM")
    assert lines[u + 1] == "1 NAME Tester"
    assert "0 @N1@ NOTE a shared note" in lines and "3 NOTE @N1@" in lines
    assert "1 NOTE @N1@" in lines[lines.index("0 @S1@ SOUR"):]
    assert "SNOTE" not in t and "EXID" not in t and "\r" not in t and t.endswith("0 TRLR\n")
    assert "0 @U1@ SUBM\n1 NAME VERSO\n" in _text551(
        Gedcom("", (), (), (), (), (), {}))  # a neutral default submitter


def test_godparent_551():
    lines = _lines551()
    i = lines.index("0 @I3@ INDI")
    asso = lines.index("1 ASSO @I4@", i)
    assert lines[asso + 1] == "2 RELA Godparent"
    chr_at = lines.index("1 CHR", i)
    assert not any("ASSO" in x for x in lines[chr_at:chr_at + 6])
    kin = Association("OTHER", "child", role_phrase="grandson")
    g = _gedcom()
    father = Individual("father", g.individuals[0].names, "M", associations=(kin,))
    lines = _lines551(Gedcom(g.submitter, (father, *g.individuals[1:]), g.families, g.sources,
                             g.repositories, g.notes, g.extensions))
    a = lines.index("1 ASSO @I3@")
    assert lines[a + 1] == "2 RELA grandson"
    phrase = Association("GODP", "godparent", role_phrase="sponsor")
    lines = _with_event551(Event("CHR", associations=(phrase,)))
    assert "2 RELA sponsor" in lines


def test_family_event_association_551():
    g = _gedcom()
    wit = Association("WITN", "godparent", role_phrase="Witness of the groom", holders=("father",))
    allp = Association("WITN", "godparent", role_phrase="W")
    marr = Event("MARR", associations=(wit, allp))
    fam = Family("fam", ("father", "mother"), (Child("child"),), events=(marr,))
    lines = _lines551(Gedcom(g.submitter, g.individuals, (fam,), g.sources, g.repositories, g.notes,
                             g.extensions))
    f = lines.index("1 MARR")
    assert not any("ASSO" in x for x in lines[f:f + 3])
    father = lines.index("0 @I1@ INDI")
    mother = lines.index("0 @I2@ INDI")
    assert lines[father:mother].count("1 ASSO @I4@") == 2  # the holder's, and each partner's
    assert lines[mother:].index("1 ASSO @I4@") < lines[mother:].index("0 @I3@ INDI")
    assert "2 RELA Witness of the groom" not in lines[mother:lines.index("0 @I3@ INDI")]


def test_void_officiator_551():
    lines = _lines551()
    assert not any("ASSO @VOID@" in x or "ROLE" in x for x in lines)
    c = lines.index("1 CHR")
    assert "2 NOTE Fr. Test, priest" in lines[c:c + 8]


def test_ids_551():
    lines = _lines551()
    i = lines.index("0 @I1@ INDI")
    r = lines.index("1 REFN r1:abc", i)
    assert lines[r + 1] == "2 TYPE r1" and lines[r + 2] == "1 _UID " + uid_of("r1:abc")
    assert not any(x.startswith("1 _") and not x.startswith("1 _UID") for x in lines)
    s = lines.index("0 @S1@ SOUR")
    assert "1 REFN r1:src" in lines[s:] and "_UID" not in "\n".join(lines[s:])
    assert "2 TYPE r1" not in lines[s:]  # a reader takes it under an individual's REFN alone


def test_status_type_551():
    status = Event("CAST", value="peasant", type="Status")
    lines = _with_event551(status)
    assert "1 CAST peasant" in lines and "2 TYPE Status" not in lines
    assert "2 TYPE Status" in _with_event(status)
    assert "2 TYPE moved" in _with_event551(Event("EVEN", type="moved"))


def test_age_551():
    assert "2 AGE 45y" in _with_event551(Event("DEAT", ages=(Age("45y"),)))
    lines = _with_event551(Event("DEAT", ages=(Age("\u043f\u043e\u043b\u0433\u043e\u0434\u0430"),)))
    assert "2 NOTE \u043f\u043e\u043b\u0433\u043e\u0434\u0430" in lines and "2 AGE" not in lines
    for ok in ("<3y", "> 1y".replace(" ", ""), "6m 12d", "INFANT", "15y 6m", "4d"):
        assert f"2 AGE {ok}" in _with_event551(Event("DEAT", ages=(Age(ok),))), ok
    for weeks, days in (("6w", "42d"), ("1w 3d", "10d"), ("1y 2m 3w", "1y 2m 21d"), ("2m 1w 1d", "2m 8d")):  # no weeks in 5.5.1
        assert f"2 AGE {days}" in _with_event551(Event("DEAT", ages=(Age(weeks),))), weeks
    for bad in ("< 3y", "<6w", "143w", "15y6m", "1d 2y", ""):
        lines = _with_event551(Event("DEAT", ages=(Age(bad),)))
        assert "2 AGE" not in " ".join(x[:5] for x in lines), bad
    g = _gedcom()
    marr = Event("MARR", ages=(Age("20y", "HUSB"), Age("a young woman", "WIFE")))
    fam = Family("fam", ("father", "mother"), (Child("child"),), events=(marr,))
    lines = _lines551(Gedcom(g.submitter, g.individuals, (fam,), g.sources, g.repositories, g.notes,
                             g.extensions))
    m = lines.index("1 MARR")
    assert lines[m + 1:m + 4] == ["2 HUSB", "3 AGE 20y", "2 NOTE a young woman"]
    # the caller's words for an age 5.5.1 cannot state: the note says whose it is
    marr = Event("MARR", ages=(Age("20y", "HUSB", note="unused"), Age("a young woman", "WIFE", note="bride: young")))
    fam = Family("fam", ("father", "mother"), (Child("child"),), events=(marr,))
    lines = _lines551(Gedcom(g.submitter, g.individuals, (fam,), g.sources, g.repositories, g.notes,
                             g.extensions))
    m = lines.index("1 MARR")
    assert lines[m + 1:m + 4] == ["2 HUSB", "3 AGE 20y", "2 NOTE bride: young"]
    assert "4 PHRASE a young woman" in _lines(Gedcom(g.submitter, g.individuals, (fam,), g.sources,
                                                     g.repositories, g.notes, g.extensions))


def test_dates_and_places_551():
    lines = _with_event551(Event("BIRT", date=Date("julian", 1850, 5, 12),
                                 place=Place("A village", 52.5, -12.25)))
    assert "2 DATE @#DJULIAN@ 12 MAY 1850" in lines
    p = lines.index("2 PLAC A village")
    assert lines[p + 1:p + 4] == ["3 MAP", "4 LATI N52.5", "4 LONG W12.25"]


def test_names_and_pedigree_551():
    g = Gedcom("T", (
        Individual("p", (Name("Ivan", "Sidorov", patronymic="Petrov", birth_surname="Yshtymov"),
                         Name("Ivan", "Sidorovv", primary=False, phrase="as written")), "M"),
        Individual("c", (Name("Anna", "S"),), "F")),
        (Family("f", ("p",), (Child("c", "FOSTER"),)),), (), (), (), {"_PATR": PATR})
    lines = _lines551(g)
    n = lines.index("1 NAME Ivan /Sidorov/")
    assert lines[n + 1:n + 4] == ["2 GIVN Ivan", "2 SURN Sidorov", "2 _PATR Petrov"]
    assert lines[lines.index("1 NAME Ivan /Yshtymov/") + 1] == "2 TYPE birth"
    o = lines.index("1 NAME Ivan /Sidorovv/")
    assert lines[o + 1:o + 3] == ["2 TYPE aka", "2 NOTE as written"]
    c = lines.index("0 @I2@ INDI")
    assert lines[lines.index("1 FAMC @F1@", c) + 1] == "2 PEDI foster"
    assert "_PATR" not in _text551(g, patronymic_tag=False)
    assert check(write_551(g, patronymic_tag=True), "5.5.1").problems == ()


def test_cause_of_death():
    death = Event("DEAT", date=Date("julian", 1850), cause="fever")
    for lines, standard in ((_with_event551(death), "5.5.1"), (_with_event(death), "7")):
        d = lines.index("1 DEAT")
        assert "2 CAUS fever" in lines[d:d + 4], standard
        assert check("\n".join(lines).encode(), standard).problems == ()  # type: ignore[arg-type]
    assert not any("CAUS" in x for x in _with_event551(Event("DEAT")))


def test_birth_surname_from_any_name():
    """The birth surname is written from whichever name carries it, primary or not, and once."""
    other = Name("Anna", "Sidorova", birth_surname="Yshtymova", primary=False, phrase="modern")
    for names in ((Name("Anna", "Sidorov"), other),
                  (Name("Anna", "Sidorova", birth_surname="Yshtymova"), other)):
        g = Gedcom("T", (Individual("p", names, "F"),), (), (), (), (), {})
        for text, word in ((_text551(g), "birth"), (_text(g), "BIRTH")):
            assert text.count("1 NAME Anna /Yshtymova/\n2 TYPE " + word + "\n") == 1, text
            assert check(text.encode(), "5.5.1" if word == "birth" else "7").problems == ()


def test_multiline_and_at_sign_text():
    note = "@a b@c\r\nx\ry" + "\u044f" * 300 + "\x07"
    g = Gedcom("T", (Individual("p", (Name("A", "B"),), "M",
                                notes=(Note(note),)),), (), (), (), (), {})
    t = _text551(g)
    lines = t.lstrip("\ufeff").split("\n")
    n = lines.index("1 NOTE @@a b@@c")
    assert lines[n + 1:n + 3] == ["2 CONT x", "2 CONT y" + "\u044f" * (254 - len("2 CONT y"))]
    assert lines[n + 3].startswith("2 CONC ") and "\ufffd" in t
    assert all(len(x) <= 254 for x in lines)
    t7 = _text(g)
    assert "1 NOTE @@a b@c\n2 CONT x\n2 CONT y" in t7 and "CONC" not in t7 and "\ufffd" in t7
    assert check(t.encode(), "5.5.1").problems == () and check(t7.encode(), "7").problems == ()


def test_both_writers_pass_check():
    assert check(write_7(_gedcom(), patronymic_tag=True), "7").problems == ()
    assert check(write_551(_gedcom(), patronymic_tag=True), "5.5.1").problems == ()
