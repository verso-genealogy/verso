"""Tests of verso.core.proofsheet.prose: two marks, everything else text."""
from __future__ import annotations

from verso.core.proofsheet.prose import prose


def test_prose_is_escaped():
    html = prose('<script>alert(1)</script> & **b** `c` [x](javascript:y)')
    assert "&lt;script&gt;" in html and "&amp;" in html
    assert "<b>b</b>" in html and "<code>c</code>" in html
    assert "<a" not in html and "<script" not in html
    assert "javascript:" in html  # as text only
    assert "<" not in html.replace("<b>", "").replace("</b>", "").replace("<code>", "").replace("</code>", "") \
        .replace("<p>", "").replace("</p>", "")


def test_blank_line_makes_paragraphs():
    assert prose("one\n\ntwo") == "<p>one</p><p>two</p>"


def test_marks_do_not_cross_code():
    assert prose("`a **b** c`") == "<p><code>a **b** c</code></p>"
