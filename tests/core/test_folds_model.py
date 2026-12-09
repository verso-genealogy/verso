"""The fold model: mentions by r1 id with a slug, persons of one mention or more, the error's site."""
from __future__ import annotations

import pytest

from verso.core.folds import Different, FoldError, FoldErrors, Implied, Mention, Person, Site

M1 = "r1:Село/1-2-3/1850/note/4/who"
M2 = "r1:Село/1-2-3/1851/note/9/who"


def test_mention_requires_r1_scheme():
    with pytest.raises(FoldError, match="r1"):
        Mention("r0:Село/1-2-3/1850/note/4/who", "anna")
    with pytest.raises(FoldError):
        Mention("anna_petrova", "anna")
    with pytest.raises(FoldError, match="persona"):
        Mention("r1:Село/1-2-3/1850/note/4", "anna")      # a record's id, not a persona's


def test_mention_requires_slug():
    for slug in ("", " anna", "anna petrova", None):
        with pytest.raises(FoldError, match="slug"):
            Mention(M1, slug)  # type: ignore[arg-type]


def test_person_with_one_mention_is_allowed():
    person = Person("anna", (Mention(M1, "anna"),))
    assert person.mentions == (Mention(M1, "anna"),) and not person.derived


def test_person_with_no_mentions_is_refused():
    with pytest.raises(FoldError, match="no mention"):
        Person("anna", ())


def test_fold_error_str_names_site():
    assert str(FoldError(Site("persons/a.py", 7), "нет записи")) == "persons/a.py:7: нет записи"
    assert str(FoldError(None, "нет записи")) == "нет записи"


def test_fold_errors_sort_by_site():
    group = FoldErrors([FoldError(Site("persons/b.py", 1), "x"), FoldError(Site("persons/a.py", 9), "y"),
                        FoldError(Site("persons/a.py", 2), "z")])
    assert str(group).splitlines() == ["persons/a.py:2: z", "persons/a.py:9: y", "persons/b.py:1: x"]
    assert isinstance(group, FoldError)


def test_implied_names_a_record_and_a_role():
    implied = Implied("r1:Село/1-2-3/1850/note/4", "head", "anna")
    person = Person("ivan", (implied,))
    assert person.derived and implied.key == ("r1:Село/1-2-3/1850/note/4", "head")
    with pytest.raises(FoldError, match="record"):
        Implied(M1, "head", "anna")


def test_options_are_kept_unread_and_frozen():
    person = Person("anna", (Mention(M1, "anna"),), {"name": object()})
    with pytest.raises(TypeError):
        person.options["x"] = 1  # type: ignore[index]


def test_different_needs_two_items():
    assert Different((Mention(M1, "anna"), "ivan")).items[1] == "ivan"
    with pytest.raises(FoldError):
        Different((Mention(M2, "anna"),))
