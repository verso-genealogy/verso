"""The page's look: its colours and its fonts, as the CSS they are inlined as.

The look is the review App's (verso-app, docs/look.md): the same tokens under the same names, the same fonts. A colour is
one row of `TOKENS`, light and dark, and is written three times from it: flat and light, which every browser reads; flat
and dark for one without `light-dark()`; and as a `light-dark()` pair for the rest, so the page turns whole with the
system's theme or a viewer's `data-theme`. Paper is always light. `assets/page.css` names no colour of its own.
"""
from __future__ import annotations

import base64
from importlib import resources

TOKENS: dict[str, tuple[str, str]] = {
    "bg": ("#f4f3ef", "#07090f"),
    "panel": ("#ffffff", "#121622"),
    "chip": ("#e8ecf4", "#1c2333"),
    "text": ("#121520", "#e9ecf4"),
    "muted": ("#575c6b", "#9aa1b4"),
    "faint": ("#626879", "#8890a5"),
    "line": ("rgb(18 21 32 / 11%)", "rgb(233 236 244 / 10%)"),
    "input": ("#ffffff", "#0d1019"),
    "field-line": ("#8a877f", "#737479"),
    "accent": ("#2a55e0", "#7fa2ff"),
    "accent-text": ("#ffffff", "#0b1020"),
    "accent-soft": ("rgb(42 85 224 / 12%)", "rgb(127 162 255 / 16%)"),
    "ok": ("#1a6e42", "#6fd39b"),
    "ok-bg": ("rgb(26 110 66 / 12%)", "rgb(111 211 155 / 14%)"),
    "warn": ("#8a5a00", "#f0c060"),
    "warn-bg": ("rgb(240 180 40 / 18%)", "rgb(240 192 96 / 13%)"),
    "err": ("#a8322a", "#ef8a80"),
    "err-bg": ("rgb(168 50 42 / 11%)", "rgb(239 138 128 / 14%)"),
}

_PAIRS = "(color:light-dark(#000,#fff))"

# family, weights, file, the characters it is asked for: Onest the text, JetBrains Mono the labels, and of Noto Sans the
# pre-reform letters neither of them draws.
_FONTS = (("Onest", "400 700", "onest.woff2", ""),
          ("JetBrains Mono", "400 700", "jetbrains-mono.woff2", ""),
          ("Verso Old Letters", "400 700", "noto-sans-old.woff2", "unicode-range:U+0462-0463,U+046E-046F,U+0472-0475;"))


def _flat(theme: int) -> str:
    return ";".join(f"--{name}:{pair[theme]}" for name, pair in TOKENS.items())


def theme_css() -> str:
    """The tokens, light and dark, for a browser that knows `light-dark()` and for one that does not."""
    pairs = ";".join(f"--{name}:light-dark({light},{dark})" for name, (light, dark) in TOKENS.items())
    dark = _flat(1)
    return "\n".join((
        f":root{{{_flat(0)}}}",
        f"@supports not {_PAIRS}{{",
        f"@media screen and (prefers-color-scheme:dark){{:root:not([data-theme=light]){{{dark}}}}}",
        f"@media screen{{:root[data-theme=dark]{{{dark}}}}}",
        "}",
        f"@supports {_PAIRS}{{:root{{{pairs}}}}}"))


def fonts_css() -> str:
    """The fonts within the page itself: a sheet is one file, and asks nobody for anything."""
    faces: list[str] = []
    for family, weight, name, more in _FONTS:
        data = resources.files("verso.core.proofsheet").joinpath("assets", "fonts", name).read_bytes()
        faces.append(f'@font-face{{font-family:"{family}";font-style:normal;font-weight:{weight};font-display:swap;{more}'
                     f'src:url(data:font/woff2;base64,{base64.b64encode(data).decode("ascii")}) format("woff2")}}')
    return "\n".join(faces)
