#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = ["fonttools==4.67.0", "brotli==1.2.0"]
# ///
"""Build the animated README hero, assets/homebrew-tap-readme-hero.svg.

The banner follows the soakes/cv README hero: the tap's mark, a two-line headline, a short body
and a meta row on the left, and a generated scene on the right.

The same script draws the social cards and, when the repo has a website, the docs site's mark
and icons: website/src/assets/mark.svg for the header, and favicon.svg, apple-touch-icon.png and
favicon.ico in website/public. They all share the mark's geometry in MARK_GLASS, MARK_HEAD and
MARK_BUBBLES.

Edit the copy, layout or timing here and run `uv run .github/scripts/build_readme_hero.py` rather
than editing the generated SVG. The headline is positioned from measured advances (see ADVANCE); if you change its words,
measure them again with measure_headline.py. Inter and JetBrains Mono (SIL Open Font License 1.1)
are the Google Fonts builds, kept on assets.netspeedy.io and pinned by checksum in FAMILIES.
They're subset here to the characters the finished SVG renders and embedded, so the hero renders
the same on every platform, and because fontTools is pinned too, a rebuild gives the same bytes. It
runs under `uv run`, which installs that fontTools, and the first run needs network access to
download the fonts.
"""

from __future__ import annotations

import base64
import hashlib
import io
import math
import os
import random
import shutil
import struct
import subprocess
import tempfile
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

from fontTools import subset
from fontTools.ttLib import TTFont

ROOT = Path(__file__).resolve().parents[2]
OUTPUT = ROOT / "assets" / "homebrew-tap-readme-hero.svg"
# assets.netspeedy.io's Cloudflare zone turns away urllib's default user agent.
USER_AGENT = "netspeedy-readme-hero"

# The same blue, cyan and amber and the same inks as the soakes/cv hero.
BG = "#060B13"
INK = "#F1F5FA"
INK_2 = "#B5C0CD"
INK_3 = "#808D9E"
BLUE = "#18A8FF"
CYAN = "#4BD8FF"
CYAN_2 = "#A8ECFF"
AMBER = "#F5B841"
AMBER_2 = "#FDE1A7"
GREEN = "#38D99F"

# Fonts: css class -> (source font, its sha256, weight range, embedded family name). The
# sources are the Google Fonts builds of Inter 4.001 and JetBrains Mono 2.211, kept on
# assets.netspeedy.io and cached after the first download. A new version goes up there
# under a new filename, so these files never change.
FONT_HOST = "https://assets.netspeedy.io/versioned/fonts"
FONT_CACHE = Path.home() / ".cache" / "netspeedy-fonts"
FAMILIES = {
    "sans": (
        "inter-opsz-wght.4.001.ttf",
        "29160a80ff49ddcab2c97711247e08b1fab27a484a329ce8b813d820dc559031",
        "400 800",
        "Hero Sans",
    ),
    "mono": (
        "jetbrains-mono-wght.2.211.ttf",
        "48715a42ec242c21e9f02692891e147d022299a52e48d5e413e1a942193ffeda",
        "400 700",
        "Hero Mono",
    ),
}
FONT_CSS = (
    ".sans{font-family:'Hero Sans',-apple-system,'Segoe UI','Helvetica Neue',Arial,sans-serif;"
    "font-optical-sizing:auto;}"
    ".mono{font-family:'Hero Mono','SF Mono',Menlo,Consolas,monospace;}"
)
TWINKLE_CSS = (
    ".tw{animation:tw 5.2s ease-in-out infinite;transform-box:fill-box;transform-origin:center}"
    ".tw1{animation-duration:6.4s}.tw2{animation-duration:4.6s}.tw3{animation-duration:7.3s}"
    "@keyframes tw{0%,100%{opacity:.85}50%{opacity:.15}}"
)

# Starfield: seeded, so rebuilding gives the same sky. No star sits behind the copy.
STAR_SEED = 11
STARS = 110
TWINKLING = 16
COPY_BOX = (36, 30, 520, 340)

# Headline advances in px, measured by measure_headline.py on Inter 800 at 44px (opsz 32,
# letter-spacing -1.3). The swash and the gradients are placed from these.
ADVANCE = {
    "Small tools, ": 231.46,
    "on tap": 122.95,
    "Small tools, on tap.": 364.31,
    "Poured from releases.": 427.67,
}


# Fonts


def fetch(url: str) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=30) as response:
        return response.read()


def font_source(name: str, sha256: str) -> bytes:
    """A pinned source font from FONT_HOST, checked against its sha256 and cached."""
    cached = FONT_CACHE / name
    if cached.exists():
        data = cached.read_bytes()
        if hashlib.sha256(data).hexdigest() == sha256:
            return data
    data = fetch(f"{FONT_HOST}/{name}")
    if hashlib.sha256(data).hexdigest() != sha256:
        raise SystemExit(f"{FONT_HOST}/{name} doesn't match its pinned sha256")
    FONT_CACHE.mkdir(parents=True, exist_ok=True)
    cached.write_bytes(data)
    return data


def subset_font(source: bytes, text: str) -> bytes:
    """The variable font cut down to the given characters, as woff2.

    Every axis is kept: trimming them with fontTools' instancer moved the headline's
    pixels. The source's head timestamp is kept too, so the same text always gives the
    same bytes.
    """
    font = TTFont(io.BytesIO(source), recalcTimestamp=False)
    options = subset.Options()
    options.hinting = False
    subsetter = subset.Subsetter(options)
    subsetter.populate(text=text)
    subsetter.subset(font)
    font.flavor = "woff2"
    out = io.BytesIO()
    font.save(out)
    return out.getvalue()


def collect_chars(svg: str) -> dict[str, set[str]]:
    """Characters rendered by each font class, inherited through groups."""
    chars: dict[str, set[str]] = {name: set() for name in FAMILIES}

    def family_of(element: ET.Element, inherited: str | None) -> str | None:
        for cls in (element.get("class") or "").split():
            if cls in FAMILIES:
                return cls
        return inherited

    def walk(element: ET.Element, inherited: str | None, in_text: bool) -> None:
        tag = element.tag.split("}")[-1]
        family = family_of(element, inherited)
        if tag in ("style", "title", "desc", "script"):
            return
        is_text = in_text or tag in ("text", "tspan", "textPath")
        if is_text and tag in ("text", "tspan", "textPath") and element.text:
            if family is None:
                raise SystemExit(f"text without a font class: {element.text!r}")
            chars[family].update(element.text)
        for child in element:
            walk(child, family, is_text)
            if is_text and child.tail and child.tail.strip():
                chars[family or "sans"].update(child.tail)

    walk(ET.fromstring(svg), None, False)
    return chars


def font_faces(svg: str) -> str:
    """One @font-face per family, subset to exactly the characters the SVG renders."""
    chars = collect_chars(svg)
    faces = []
    for cls, (name, sha256, weights, local) in FAMILIES.items():
        used = chars[cls]
        if not used:
            continue
        text = "".join(sorted((used - set("\n\t\r")) | {" "}))
        data = base64.b64encode(subset_font(font_source(name, sha256), text)).decode()
        faces.append(
            f"@font-face{{font-family:'{local}';font-weight:{weights};"
            f"font-style:normal;src:url(data:font/woff2;base64,{data}) "
            "format('woff2');}"
        )
    return "".join(faces)


# Small helpers


def esc(text: str) -> str:
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def num(value: float) -> str:
    """One decimal place, without a trailing .0."""
    text = f"{value:.1f}"
    return text[:-2] if text.endswith(".0") else text


def mono_width(chars: int, size: float, spacing: float = 0.0) -> float:
    """JetBrains Mono advances exactly 0.6 em; letter-spacing applies per glyph."""
    return chars * (size * 0.6 + spacing)


def gradient(kind: str, attrs: str, stops: list[tuple[str, str, str]]) -> list[str]:
    lines = [f"    <{kind} {attrs}>"]
    for offset, colour, opacity in stops:
        alpha = f' stop-opacity="{opacity}"' if opacity else ""
        lines.append(f'      <stop offset="{offset}" stop-color="{colour}"{alpha} />')
    return [*lines, f"    </{kind}>"]


def poly(points: list[tuple[float, float]]) -> str:
    return "M" + "L".join(f"{num(x)} {num(y)}" for x, y in points)


def path_length(points: list[tuple[float, float]]) -> float:
    return sum(math.dist(a, b) for a, b in zip(points, points[1:]))


def cubic_points(p0, p1, p2, p3, steps: int = 80) -> list[tuple[float, float]]:
    pts = []
    for i in range(steps + 1):
        t = i / steps
        mt = 1 - t
        x = mt**3 * p0[0] + 3 * mt**2 * t * p1[0] + 3 * mt * t**2 * p2[0] + t**3 * p3[0]
        y = mt**3 * p0[1] + 3 * mt**2 * t * p1[1] + 3 * mt * t**2 * p2[1] + t**3 * p3[1]
        pts.append((x, y))
    return pts


def chip_width(label: str, size: float = 10.5, spacing: float = 1.2) -> float:
    return mono_width(len(label), size, spacing) - spacing + 16


def chip(x: float, y: float, label: str, colour: str) -> str:
    """A mono label in a small outlined box; (x, y) is the box's top-left corner."""
    width = chip_width(label)
    return (
        f'<g><rect x="{num(x)}" y="{num(y)}" width="{num(width)}" height="20" rx="4" '
        f'fill="#0A0F18" fill-opacity="0.92" stroke="{colour}" stroke-opacity="0.45" />'
        f'<text class="mono" x="{num(x + width / 2)}" y="{num(y + 13.8)}" text-anchor="middle" '
        f'font-size="10.5" letter-spacing="1.2" fill="{colour}">{esc(label)}</text></g>'
    )


def packet(
    d: str,
    length: float,
    colour: str,
    dur: float,
    delay: float,
    rest: float,
    seg: float,
    width: float,
    name: str,
) -> tuple[str, str]:
    """A dash travelling along a path, as (element, keyframes).

    The dash runs from just before the start to just past the end once per cycle. Its
    stroke-dashoffset attribute puts it `rest` of the way along, which is where it sits when
    animation is off.
    """
    keyframes = (
        f"@keyframes {name}{{from{{stroke-dashoffset:{num(seg)}}}"
        f"to{{stroke-dashoffset:{num(-length)}}}}}"
    )
    element = (
        f'<path d="{d}" fill="none" stroke="{colour}" stroke-width="{width}" '
        f'stroke-linecap="butt" stroke-dasharray="{num(seg)} {num(length + seg)}" '
        f'stroke-dashoffset="{num(-length * rest)}" '
        f'style="animation:{name} {dur:.2f}s linear infinite;animation-delay:{delay:.2f}s" />'
    )
    return element, keyframes


# Shared card


def starfield(free: list[tuple[float, float, float, float]]) -> tuple[list[str], list[str]]:
    """Background gradient and nebula defs, plus the body: base, glows and seeded stars."""
    rng = random.Random(STAR_SEED)
    stars = []
    tries = 0
    while len(stars) < STARS and tries < STARS * 50:
        tries += 1
        x, y = rng.uniform(8, 1192), rng.uniform(8, 392)
        if any(x0 <= x <= x1 and y0 <= y <= y1 for x0, y0, x1, y1 in free):
            continue
        radius = rng.choice([0.55, 0.6, 0.7, 0.8, 0.9, 1.0, 1.15])
        stars.append((x, y, radius, rng.uniform(0.18, 0.6)))
    twinkling = [
        f'<circle class="tw tw{i % 4}" cx="{num(x)}" cy="{num(y)}" r="{num(r + 0.25)}" '
        f'fill="#DDF2FF" opacity="{o + 0.25:.2f}" '
        f'style="animation-delay:-{rng.uniform(0, 6):.1f}s" />'
        for i, (x, y, r, o) in enumerate(stars[:TWINKLING])
    ]
    plain = "".join(
        f'<circle cx="{num(x)}" cy="{num(y)}" r="{num(r)}" opacity="{o:.2f}" />'
        for x, y, r, o in stars[TWINKLING:]
    )
    defs = [
        '    <linearGradient id="spaceBg" x1="0" y1="0" x2="0.35" y2="1">',
        '      <stop offset="0" stop-color="#081020" />',
        f'      <stop offset="0.55" stop-color="{BG}" />',
        '      <stop offset="1" stop-color="#0B1424" />',
        "    </linearGradient>",
        *gradient(
            "radialGradient",
            'id="nebA" cx="0.5" cy="0.5" r="0.5"',
            [("0", BLUE, "0.3"), ("1", BLUE, "0")],
        ),
        *gradient(
            "radialGradient",
            'id="nebB" cx="0.5" cy="0.5" r="0.5"',
            [("0", "#3B4BB8", "0.3"), ("1", "#3B4BB8", "0")],
        ),
    ]
    body = [
        '    <rect width="1200" height="400" fill="url(#spaceBg)" />',
        '    <ellipse cx="190" cy="-30" rx="520" ry="260" fill="url(#nebB)" />',
        '    <ellipse cx="920" cy="430" rx="560" ry="300" fill="url(#nebA)" opacity="0.5" />',
        f'    <g fill="#CFE6FF">{plain}</g>',
        f'    <g>{"".join(twinkling)}</g>',
    ]
    return defs, body


# The mark: a pint glass in the brand gradient, with its head and two bubbles, on a dark tile.
MARK_GLASS = "M16 12L21 53H43L48 12"
MARK_HEAD = "M18.5 22C23 19 27 25 32 22S41 19 45.5 22"
MARK_BUBBLES = "M30 36v.01M36 43v.01"
MARK_INK = "#F4F8FF"
TILE = "#0F1218"


def mark_gradient(gradient_id: str) -> str:
    return (
        f'<linearGradient id="{gradient_id}" x1="10" y1="8" x2="54" y2="56" '
        'gradientUnits="userSpaceOnUse">'
        f'<stop stop-color="{BLUE}" /><stop offset="0.56" stop-color="{CYAN}" />'
        f'<stop offset="1" stop-color="{AMBER}" /></linearGradient>'
    )


def mark_paths(gradient_id: str, ink: str = MARK_INK) -> str:
    return (
        f'<path d="{MARK_GLASS}" fill="none" stroke="url(#{gradient_id})" stroke-width="5.5" '
        'stroke-linecap="round" stroke-linejoin="round" />'
        f'<path d="{MARK_HEAD}" fill="none" stroke="{ink}" stroke-width="4" '
        'stroke-linecap="round" opacity="0.9" />'
        f'<path d="{MARK_BUBBLES}" fill="none" stroke="{ink}" stroke-width="4.5" '
        'stroke-linecap="round" opacity="0.9" />'
    )


def mark_symbols() -> list[str]:
    """The tap's mark, without its tile."""
    return [
        f"    {mark_gradient('markG')}",
        f'    <symbol id="mark" viewBox="0 0 64 64">{mark_paths("markG")}</symbol>',
    ]


def lockup() -> list[str]:
    return [
        f'  <rect x="48.5" y="38.5" width="33" height="33" rx="8" fill="{TILE}" '
        'stroke="#3B4A5F" stroke-width="1.2" />',
        '  <use href="#mark" x="49" y="39" width="32" height="32" />',
        f'  <text class="sans" x="94" y="52.5" font-size="15" font-weight="600" '
        f'fill="{INK}">homebrew-tap</text>',
        f'  <text class="sans" x="94" y="69.5" font-size="12" fill="{INK_3}">'
        "soakes · Homebrew formulae</text>",
    ]


def headline(prefix: str, word: str, suffix: str, second: str) -> tuple[list[str], list[str]]:
    """Two lines at 44px: line one with a highlighted word and an amber swash under it."""
    x = 46.0
    first = prefix + word + suffix
    start = x + ADVANCE[prefix]
    end = start + ADVANCE[word.rstrip(",.")]
    defs = [
        *gradient(
            "linearGradient",
            f'id="titleWhite" gradientUnits="userSpaceOnUse" x1="{num(x)}" y1="0" '
            f'x2="{num(x + ADVANCE[first])}" y2="0"',
            [("0", "#FFFFFF", ""), ("1", "#DCE6FF", "")],
        ),
        *gradient(
            "linearGradient",
            f'id="hl" gradientUnits="userSpaceOnUse" x1="{num(start)}" y1="0" '
            f'x2="{num(end)}" y2="0"',
            [("0", CYAN_2, ""), ("0.5", "#F4F7FA", ""), ("1", AMBER, "")],
        ),
        *gradient(
            "linearGradient",
            f'id="titleTwo" gradientUnits="userSpaceOnUse" x1="{num(x)}" y1="0" '
            f'x2="{num(x + ADVANCE[second])}" y2="0"',
            [("0", CYAN_2, ""), ("0.5", CYAN, ""), ("1", AMBER, "")],
        ),
        *gradient(
            "linearGradient",
            'id="uline" x1="0" y1="0" x2="1" y2="0"',
            [("0", AMBER, "0.35"), ("0.5", AMBER, ""), ("1", AMBER, "0.5")],
        ),
    ]
    span = end - start
    els = [
        f'  <text class="sans" x="{num(x)}" y="160" font-size="44" font-weight="800" '
        'letter-spacing="-1.3" xml:space="preserve">'
        f'<tspan fill="url(#titleWhite)">{esc(prefix)}</tspan>'
        f'<tspan fill="url(#hl)">{esc(word)}</tspan>'
        f'<tspan fill="url(#titleWhite)">{esc(suffix)}</tspan></text>',
        f'  <path d="M{num(start + 2)} 172.5q{num(span * 0.5)} -6.5 {num(span - 6)} -1.5" '
        'fill="none" stroke="url(#uline)" stroke-width="2.6" stroke-linecap="round" />',
        f'  <text class="sans" x="{num(x)}" y="212" font-size="44" font-weight="800" '
        f'letter-spacing="-1.3" fill="url(#titleTwo)">{esc(second)}</text>',
    ]
    return defs, els


def body(lines: list[list[tuple[str, bool]]]) -> list[str]:
    out = [f'  <text class="sans" font-size="15.5" fill="{INK_2}" xml:space="preserve">']
    for i, segments in enumerate(lines):
        spans = "".join(
            (
                f'<tspan class="mono" font-size="14" fill="{CYAN_2}">{esc(text)}</tspan>'
                if mono
                else esc(text)
            )
            for text, mono in segments
        )
        out.append(f'    <tspan x="48" y="{254 + 23 * i}">{spans}</tspan>')
    out.append("  </text>")
    return out


def meta_row(labels: list[str]) -> str:
    x = 48.0
    parts = []
    for i, label in enumerate(labels):
        if i:
            parts.append(f'<circle cx="{num(x + 9)}" cy="318.3" r="2.1" fill="{AMBER}" />')
            x += 19
        parts.append(f'<text x="{num(x)}" y="322">{esc(label)}</text>')
        x += mono_width(len(label), 11.5, 1.5)
    return (
        f'  <g class="mono" font-size="11.5" letter-spacing="1.5" fill="{INK_3}">'
        f'{"".join(parts)}</g>'
    )


# Animation timelines


def keyframes(name: str, frames: list[tuple[float, tuple]], fmt) -> str:
    """@keyframes from (fraction of the cycle, values) pairs, formatted by fmt(*values)."""
    steps = "".join(f"{t * 100:.2f}%{{{fmt(*values)}}}" for t, values in frames)
    return f"@keyframes {name}{{{steps}}}"


# Scene: a keg cellar

# Each tool's mark, copied from its own banner with its ids prefixed by the tool's name. Update an
# entry here when a tool's mark changes, and add one, with a keg in KEG_XS, when a formula joins
# the tap.
TOOLS = [
    (
        "zquota",
        '<linearGradient id="zquota-markBar" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#00A592" /><stop offset="1" stop-color="#00897B" /></linearGradient><symbol id="zquota-mark" viewBox="0 0 64 64"><rect x="14" y="32" width="7" height="14" rx="2" fill="url(#zquota-markBar)" /><rect x="24" y="24" width="7" height="22" rx="2" fill="url(#zquota-markBar)" /><rect x="34" y="18" width="7" height="28" rx="2" fill="#FFB300" /><rect x="44" y="28" width="7" height="18" rx="2" fill="url(#zquota-markBar)" opacity="0.4" /><path d="M14 50 L50 50" stroke="#30414F" stroke-width="1.5" stroke-linecap="round" /></symbol>\n    ',
    ),
    (
        "drydock",
        '<linearGradient id="drydock-markG" x1="10" y1="8" x2="54" y2="56" gradientUnits="userSpaceOnUse"><stop offset="0" stop-color="#18A8FF" /><stop offset="0.56" stop-color="#4BD8FF" /><stop offset="1" stop-color="#F5B841" /></linearGradient><symbol id="drydock-mark" viewBox="0 0 64 64"><path d="M14 15V37c0 7 5 12 12 12h12c7 0 12-5 12-12V15" fill="none" stroke="url(#drydock-markG)" stroke-width="7" stroke-linecap="round" /><path d="M23 29l3 7h12l3-7" fill="none" stroke="#F4F8FF" stroke-width="7" stroke-linecap="round" opacity="0.9" /></symbol>\n    ',
    ),
    (
        "ansible-tools",
        '<linearGradient id="ansible-tools-markG" x1="10" y1="10" x2="54" y2="54" gradientUnits="userSpaceOnUse"><stop offset="0" stop-color="#9B8CFF" /><stop offset="1" stop-color="#3FE0A6" /></linearGradient><symbol id="ansible-tools-mark" viewBox="0 0 64 64"><circle cx="32" cy="32" r="22" fill="none" stroke="url(#ansible-tools-markG)" stroke-width="5" /><path d="M32 32L22.8 22.8" stroke="#F4F8FF" stroke-width="4" stroke-linecap="round" opacity="0.92" /><circle cx="21.7" cy="21.7" r="3.6" fill="#F4F8FF" /><path d="M32 32L41.2 22.8" stroke="#F4F8FF" stroke-width="4" stroke-linecap="round" opacity="0.92" /><circle cx="42.3" cy="21.7" r="3.6" fill="#F4F8FF" /><path d="M32 32L41.2 41.2" stroke="#F4F8FF" stroke-width="4" stroke-linecap="round" opacity="0.92" /><circle cx="42.3" cy="42.3" r="3.6" fill="#F4F8FF" /><path d="M32 32L22.8 41.2" stroke="#F4F8FF" stroke-width="4" stroke-linecap="round" opacity="0.92" /><circle cx="21.7" cy="42.3" r="3.6" fill="#F4F8FF" /><circle cx="32" cy="32" r="5.2" fill="#FFB300" /></symbol>\n    ',
    ),
]


def tool_tile(name: str, cx: float, cy: float, size: float) -> str:
    inner = size * 0.72
    return (
        f'<rect x="{num(cx - size / 2)}" y="{num(cy - size / 2)}" width="{num(size)}" '
        f'height="{num(size)}" rx="{num(size * 0.24)}" fill="{TILE}" stroke="#3B4A5F" '
        'stroke-width="1.2" />'
        f'<use href="#{name}-mark" x="{num(cx - inner / 2)}" y="{num(cy - inner / 2)}" '
        f'width="{num(inner)}" height="{num(inner)}" />'
    )


CYCLE = 7.0 * len(TOOLS)
KEG_XS = (690, 824, 958)
KEG_TOP, FLOOR = 112, 262
TOWER_X = 1140
NOZZLE = (1086, 172)


def timeline(i: int, local: list[tuple[float, tuple]], off: tuple) -> list[tuple[float, tuple]]:
    """A tool's points, as fractions of its share of the cycle, placed in the whole cycle."""
    return [(0.0, off), *(((i + h) / len(TOOLS), v) for h, v in local), (1.0, off)]


def every_turn(local: list[tuple[float, tuple]], off: tuple) -> list[tuple[float, tuple]]:
    """The same points in each tool's turn, for what the tap does whichever keg pours."""
    points = [((i + h) / len(TOOLS), v) for i in range(len(TOOLS)) for h, v in local]
    return [(0.0, off), *points, (1.0, off)]


def on_off(start: float, stop: float, fade: float = 0.03) -> list[tuple[float, tuple]]:
    return [
        (max(start - fade, 0.001), (0,)),
        (start, (1,)),
        (stop, (1,)),
        (min(stop + fade, 0.999), (0,)),
    ]


def anim(name: str, timing: str = "linear") -> str:
    return f'style="animation:{name} {CYCLE:.0f}s {timing} infinite"'


def opacity(o: float) -> str:
    return f"opacity:{o:.2f}"


def terminal(css: list[str], x0: float, y0: float, width: float) -> str:
    """The install command for each tool in turn; the rest frame shows the first."""
    prompt = "brew install soakes/tap/"
    px, base = x0 + 20, y0 + 30
    head = mono_width(len("$ " + prompt), 15)
    parts = [
        f'<rect x="{num(x0)}" y="{num(y0)}" width="{num(width)}" height="48" rx="12" '
        'fill="#0A0F18" fill-opacity="0.9" stroke="#1F2C3F" stroke-width="1.2" />',
        f'<text class="mono" x="{num(px)}" y="{num(base)}" font-size="15" fill="{INK_2}" '
        f'xml:space="preserve"><tspan fill="{GREEN}">$</tspan> {esc(prompt)}</text>',
    ]
    for i, (name, _) in enumerate(TOOLS):
        css.append(keyframes(f"cmd{i}", timeline(i, on_off(0.02, 0.97, 0.01), (0,)), opacity))
        parts.append(
            f'<g opacity="{1 if i == 0 else 0}" {anim(f"cmd{i}")}>'
            f'<text class="mono" x="{num(px + head)}" y="{num(base)}" font-size="15" '
            f'fill="{AMBER}">{esc(name)}</text>'
            f'<rect class="cur" x="{num(px + head + mono_width(len(name), 15) + 3)}" '
            f'y="{num(base - 13)}" width="8" height="17" fill="{CYAN_2}" /></g>'
        )
    css.append(
        ".cur{animation:cur 1.1s steps(1) infinite}@keyframes cur{0%{opacity:1}50%{opacity:0}}"
    )
    return "".join(parts)


def glass(css: list[str], cx: float, top: float, bottom: float) -> tuple[list[str], str]:
    """A pint glass that fills during each pour and empties before the next."""
    half_top, half_bottom = 27, 21
    outline = (
        f"M{num(cx - half_top)} {num(top)}L{num(cx - half_bottom)} {num(bottom)}"
        f"H{num(cx + half_bottom)}L{num(cx + half_top)} {num(top)}"
    )
    defs = [
        f'    <clipPath id="glassIn"><path d="{outline}Z" /></clipPath>',
        *gradient(
            "linearGradient",
            'id="ale" x1="0" y1="0" x2="0" y2="1"',
            [("0", "#FDE1A7", ""), ("0.18", AMBER, ""), ("1", "#C9821C", "")],
        ),
        *gradient(
            "linearGradient",
            'id="glassSheen" x1="0" y1="0" x2="1" y2="0"',
            [("0", "#CFE6FF", "0.22"), ("0.4", "#CFE6FF", "0.04"), ("1", "#CFE6FF", "0.12")],
        ),
    ]
    fill = every_turn(
        [
            (0.40, (0.0, 1.0)),
            (0.80, (1.0, 1.0)),
            (0.93, (1.0, 1.0)),
            (0.985, (1.0, 0.0)),
            (0.99, (0.0, 0.0)),
        ],
        (0.0, 0.0),
    )
    css.append(keyframes("fill", fill, lambda s, o: f"transform:scaleY({s:.3f});opacity:{o:.2f}"))
    body = (
        f'<path d="{outline}" fill="#0A0F18" fill-opacity="0.55" />'
        f'<g clip-path="url(#glassIn)"><g style="animation:fill {CYCLE:.0f}s linear infinite;'
        'transform-box:fill-box;transform-origin:50% 100%">'
        f'<rect x="{num(cx - half_top)}" y="{num(top + 8)}" width="{2 * half_top}" '
        f'height="{num(bottom - top - 8)}" fill="url(#ale)" />'
        f'<rect x="{num(cx - half_top)}" y="{num(top + 3)}" width="{2 * half_top}" height="8" '
        'rx="3" fill="#F4F8FF" opacity="0.92" /></g></g>'
        f'<path d="{outline}Z" fill="url(#glassSheen)" />'
        f'<path d="{outline}" fill="none" stroke="#A9C3DE" stroke-opacity="0.7" '
        'stroke-width="1.6" stroke-linejoin="round" />'
        f'<path d="M{num(cx - half_top + 6)} {num(top + 10)}L{num(cx - half_bottom + 5)} '
        f'{num(bottom - 8)}" stroke="#FFFFFF" stroke-opacity="0.25" stroke-width="2" '
        'stroke-linecap="round" />'
    )
    return defs, body


def stream(css: list[str], x: float, y0: float, y1: float) -> str:
    frames = every_turn([(0.37, (0.0,)), (0.42, (1.0,)), (0.78, (1.0,)), (0.82, (0.0,))], (0.0,))
    css.append(keyframes("pour", frames, lambda s: f"transform:scaleY({s:.3f})"))
    return (
        f'<rect x="{num(x - 2.2)}" y="{num(y0)}" width="4.4" height="{num(y1 - y0)}" rx="2.2" '
        f'fill="url(#ale)" transform="scale(1 0)" style="animation:pour {CYCLE:.0f}s linear '
        'infinite;transform-box:fill-box;transform-origin:50% 0" />'
    )


def installed_chips(css: list[str], right: float, y: float) -> str:
    """Once a glass is poured, a chip says which tool is now installed."""
    parts = []
    for i, (name, _) in enumerate(TOOLS):
        label = f"{name} installed"
        css.append(keyframes(f"chip{i}", timeline(i, on_off(0.80, 0.97), (0,)), opacity))
        parts.append(
            f'<g opacity="{1 if i == 0 else 0}" {anim(f"chip{i}")}>'
            f"{chip(right - chip_width(label), y, label, GREEN)}</g>"
        )
    return "".join(parts)


def keg(name: str, x: float, i: int, css: list[str]) -> str:
    """A steel keg with the tool's mark on it, ringed while it's the one pouring."""
    w = 104
    left = x - w / 2
    css.append(keyframes(f"ring{i}", timeline(i, on_off(0.06, 0.93), (0,)), opacity))
    band = 'fill="url(#steel)" stroke="#3A4E6A" stroke-width="1.1"'
    slots = "".join(
        f'<rect x="{num(sx)}" y="{KEG_TOP + 6}" width="26" height="8" rx="4" fill="#060A12" '
        'stroke="#2A3A52" stroke-width="0.8" />'
        for sx in (left + 14, left + w - 40)
    )
    return (
        f'<rect x="{num(left - 9)}" y="{KEG_TOP - 9}" width="{w + 18}" '
        f'height="{FLOOR - KEG_TOP + 14}" rx="24" fill="none" stroke="{AMBER}" '
        f'stroke-width="1.6" opacity="{1 if i == 0 else 0}" {anim(f"ring{i}")} />'
        f'<rect x="{num(left + 2)}" y="{KEG_TOP + 14}" width="{w - 4}" '
        f'height="{FLOOR - KEG_TOP - 28}" fill="url(#steel)" stroke="#2C3D56" '
        'stroke-width="1.1" />'
        f'<rect x="{num(left)}" y="{KEG_TOP}" width="{w}" height="20" rx="8" {band} />'
        + slots
        + f'<rect x="{num(left)}" y="{FLOOR - 16}" width="{w}" height="16" rx="7" {band} />'
        f'<rect x="{num(left - 3)}" y="{KEG_TOP + 34}" width="{w + 6}" height="8" rx="4" '
        f"{band} />"
        f'<rect x="{num(left - 3)}" y="{FLOOR - 42}" width="{w + 6}" height="8" rx="4" '
        f"{band} />"
        f'<rect x="{num(x - 10)}" y="{KEG_TOP - 13}" width="20" height="14" rx="4" '
        'fill="#1B2A40" stroke="#3B4A5F" stroke-width="1.1" />'
        + tool_tile(name, x, (KEG_TOP + FLOOR) / 2 + 2, 44)
        + f'<text class="mono" x="{num(x)}" y="{FLOOR + 25}" text-anchor="middle" '
        f'font-size="10.5" letter-spacing="1.4" fill="{INK_3}">{esc(name)}</text>'
    )


def pipe(i: int, x: float, css: list[str]) -> str:
    """The line from a keg to the tower, lit while it pours, with the beer running along it."""
    y = 64 + 10 * i
    d = (
        f"M{num(x)} {KEG_TOP - 13}V{y + 10}Q{num(x)} {y} {num(x + 10)} {y}"
        f"H{TOWER_X - 10}Q{TOWER_X} {y} {TOWER_X} {y + 10}V108"
    )
    # Two straight runs, the drop into the tower and two quarter turns of radius 10.
    length = (KEG_TOP - 13 - (y + 10)) + (TOWER_X - 10 - (x + 10)) + (108 - (y + 10)) + 31.4
    seg = 46.0
    lit = timeline(i, on_off(0.16, 0.86, 0.04), (0,))
    css.append(keyframes(f"lit{i}", lit, lambda o: f"opacity:{0.55 * o:.2f}"))
    flow = timeline(
        i,
        [(0.14, (seg, 0)), (0.16, (seg, 1)), (0.38, (-length, 1)), (0.40, (-length, 0))],
        (seg, 0),
    )
    css.append(
        keyframes(f"flow{i}", flow, lambda o, a: f"stroke-dashoffset:{num(o)};opacity:{a:.2f}")
    )
    return (
        f'<path d="{d}" fill="none" stroke="#1C2A3E" stroke-width="5" stroke-linecap="round" '
        'stroke-linejoin="round" />'
        f'<path d="{d}" fill="none" stroke="{AMBER}" stroke-width="2" stroke-linecap="round" '
        f'stroke-linejoin="round" opacity="{0.55 if i == 0 else 0}" {anim(f"lit{i}")} />'
        f'<path d="{d}" fill="none" stroke="#FDE1A7" stroke-width="3" stroke-linecap="round" '
        f'stroke-dasharray="{num(seg)} {num(length + seg)}" stroke-dashoffset="{num(seg)}" '
        f'opacity="0" {anim(f"flow{i}")} />'
    )


def tower(css: list[str]) -> str:
    """The tap: a tower, its faucet and a lever pulled for each pour."""
    lever = every_turn([(0.30, (0.0,)), (0.38, (-32.0,)), (0.80, (-32.0,)), (0.88, (0.0,))], (0.0,))
    css.append(keyframes("lever", lever, lambda a: f"transform:rotate({num(a)}deg)"))
    nx, ny = NOZZLE
    return (
        f'<rect x="{TOWER_X - 14}" y="100" width="28" height="{FLOOR - 100}" rx="9" '
        'fill="url(#steel)" stroke="#33465F" stroke-width="1.2" />'
        f'<rect x="{TOWER_X - 20}" y="94" width="40" height="13" rx="6.5" fill="#18263A" '
        'stroke="#3A4E6A" stroke-width="1.1" />'
        f'<path d="M{TOWER_X - 6} 116V{FLOOR - 10}" stroke="{CYAN}" stroke-opacity="0.18" '
        'stroke-width="2" stroke-linecap="round" />'
        f'<rect x="{nx - 6}" y="146" width="{TOWER_X - nx + 6}" height="13" rx="6.5" '
        'fill="#1B2A40" stroke="#3B4A5F" stroke-width="1.1" />'
        f'<rect x="{nx - 6}" y="150" width="12" height="{ny - 150}" rx="4" fill="#1B2A40" '
        'stroke="#3B4A5F" stroke-width="1.1" />'
        f'<g style="animation:lever {CYCLE:.0f}s ease-in-out infinite;transform-box:fill-box;'
        f'transform-origin:50% 100%"><rect x="{nx + 18}" y="104" width="12" height="44" '
        'rx="6" fill="url(#lever)" /></g>'
    )


def scene_kegs() -> tuple[list[str], str, str, list[tuple[float, float, float, float]]]:
    """A keg for each tool, piped to one tap. As each install command is typed, that keg's line
    lights, the lever pulls and a glass is poured. The rest frame is zquota's glass, poured."""
    css: list[str] = []
    glass_defs, glass_el = glass(css, NOZZLE[0], 194, FLOOR)
    parts = [
        '<ellipse cx="900" cy="200" rx="330" ry="200" fill="url(#aura)" />',
        f'<path d="M624 {FLOOR + 0.5}H1176" stroke="{INK_3}" stroke-opacity="0.35" />',
        *(pipe(i, x, css) for i, x in enumerate(KEG_XS)),
        tower(css),
        *(keg(name, x, i, css) for i, ((name, _), x) in enumerate(zip(TOOLS, KEG_XS))),
        stream(css, NOZZLE[0], NOZZLE[1], FLOOR - 4),
        glass_el,
        f'<rect x="{NOZZLE[0] - 40}" y="{FLOOR - 3}" width="80" height="6" rx="3" '
        'fill="#18263A" stroke="#3A4E6A" stroke-width="1" />',
        installed_chips(css, 1176, 24),
        terminal(css, 624, 296, 552),
    ]
    defs = [
        "".join(f"    {markup}\n" for _, markup in TOOLS),
        *gradient(
            "radialGradient",
            'id="aura" cx="0.5" cy="0.5" r="0.5"',
            [("0", BLUE, "0.18"), ("1", BLUE, "0")],
        ),
        *glass_defs,
        *gradient(
            "linearGradient",
            'id="steel" x1="0" y1="0" x2="1" y2="0"',
            [
                ("0", "#0D1625", ""),
                ("0.2", "#22334A", ""),
                ("0.34", "#2C405B", ""),
                ("0.55", "#16223A", ""),
                ("1", "#0A111C", ""),
            ],
        ),
        *gradient(
            "linearGradient",
            'id="lever" x1="0" y1="0" x2="0" y2="1"',
            [("0", AMBER, ""), ("0.5", CYAN, ""), ("1", BLUE, "")],
        ),
    ]
    return defs, "".join(css), "".join(parts), [(600, 60, 1190, 345)]


# Copy

CARD = {
    "title": "homebrew-tap - small tools, on tap",
    "desc": "Three kegs, zquota, drydock and ansible-tools, piped to one tap that pours a glass "
    "as each one's install command is typed.",
    "headline": ("Small tools, ", "on tap", ".", "Poured from releases."),
    "body": [
        [("Homebrew formulae for my command-line tools, written", False)],
        [("by each stable release. Install with ", False), ("brew install", True), (".", False)],
    ],
    "meta": ["TRUST", "INSTALL", "UPGRADE", "UNTAP"],
    "scene": scene_kegs,
}


def build_svg(spec: dict = CARD) -> str:
    scene_defs, scene_css, scene, free = spec["scene"]()
    star_defs, star_body = starfield([COPY_BOX, *free])
    head_defs, head_els = headline(*spec["headline"])
    lines = [
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 400" width="960" height="320" '
        'role="img" aria-labelledby="title desc">',
        f'  <title id="title">{esc(spec["title"])}</title>',
        f'  <desc id="desc">{esc(spec["desc"])}</desc>',
        "",
        "  <defs>",
        "    <style>",
        "      /* Inter and JetBrains Mono, SIL Open Font License 1.1, subset to the glyphs used "
        "here. */",
        "      __FONT_FACES__",
        f"      {FONT_CSS}",
        f"      {TWINKLE_CSS}",
        f"      {scene_css}",
        "      @media (prefers-reduced-motion: reduce){",
        "        *{animation:none !important}",
        "      }",
        "    </style>",
        *star_defs,
        *mark_symbols(),
        *head_defs,
        *scene_defs,
        '    <clipPath id="frame"><rect x="1" y="1" width="1198" height="398" rx="20" />'
        "</clipPath>",
        "  </defs>",
        "",
        '  <g clip-path="url(#frame)">',
        *star_body,
        f"    {scene}",
        "  </g>",
        '  <rect x="0.75" y="0.75" width="1198.5" height="398.5" rx="20" fill="none" '
        'stroke="#1A2638" stroke-width="1.5" />',
        "",
        "  <!-- Left: brand and headline -->",
        *lockup(),
        "",
        *head_els,
        *body(spec["body"]),
        meta_row(spec["meta"]),
        "</svg>",
    ]
    return "\n".join(lines) + "\n"


# Social cards

# Both cards are the hero recomposed and frozen at its rest frame. The website's og:image is
# 1200x630, the size link previews expect, and is only written when the repo has a website.
# The GitHub social preview is 1280x640 and is uploaded by hand under Settings > General >
# Social preview, since GitHub has no API for it.
REPO = "homebrew-tap"
OG_CARD = ROOT / "website" / "public" / "og-image"
SOCIAL_CARD = ROOT / "assets" / f"{REPO}-social-card"
SVG_NS = "http://www.w3.org/2000/svg"
CHROME_CANDIDATES = (
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Chromium.app/Contents/MacOS/Chromium",
    "google-chrome",
    "chromium",
    "chromium-browser",
)


def build_social_svg(hero: str, width: int, height: int) -> str:
    """The hero's copy column on the left and its scene on the right, scaled to fill the card."""
    ET.register_namespace("", SVG_NS)
    root = ET.fromstring(hero)

    def tag(name: str) -> str:
        return f"{{{SVG_NS}}}{name}"

    children = list(root)
    defs = root.find(tag("defs"))
    style = defs.find(tag("style"))
    style.text = (style.text or "") + "  *{animation:none !important}\n    "
    frame = next(c for c in children if c.get("clip-path") == "url(#frame)")
    # Everything after the clipped group, bar the frame's outline, is the copy column.
    copy_els = [
        c
        for c in children[children.index(frame) + 1 :]
        if not (c.tag == tag("rect") and c.get("fill") == "none")
    ]
    background = list(frame)
    nebulae = [c for c in background[1:3] if c.tag == tag("ellipse")]
    scene_els = background[5:]  # after the base, the two nebulae and the two star groups

    wide = width >= 1280
    s_copy, s_scene = (1.2, 1.04) if wide else (1.12, 0.98)
    margin = 60 if wide else 56
    card = ET.Element(
        tag("svg"),
        {
            "viewBox": f"0 0 {width} {height}",
            "width": str(width),
            "height": str(height),
            "role": "img",
            "aria-labelledby": "title desc",
        },
    )
    card.extend([root.find(tag("title")), root.find(tag("desc")), defs])
    ET.SubElement(
        card, tag("rect"), {"width": str(width), "height": str(height), "fill": "url(#spaceBg)"}
    )
    glow = ET.SubElement(
        card, tag("g"), {"transform": f"scale({width / 1200:.4f} {height / 400:.4f})"}
    )
    glow.extend(nebulae)
    rng = random.Random(STAR_SEED)
    stars = ET.SubElement(card, tag("g"), {"fill": "#CFE6FF"})
    placed = 0
    while placed < 150:
        x, y = rng.uniform(6, width - 6), rng.uniform(6, height - 6)
        if 40 <= x <= 680 and 110 <= y <= 530:  # keep the copy column clear
            continue
        placed += 1
        radius = rng.choice([0.6, 0.7, 0.8, 0.9, 1.0, 1.2])
        opacity = f"{rng.uniform(0.2, 0.65):.2f}"
        ET.SubElement(
            stars, tag("circle"), {"cx": num(x), "cy": num(y), "r": num(radius), "opacity": opacity}
        )
    scene_x = width - 12 - 1200 * s_scene
    scene_y = (height - 400 * s_scene) / 2 + 6
    scene = ET.SubElement(
        card, tag("g"), {"transform": f"translate({num(scene_x)} {num(scene_y)}) scale({s_scene})"}
    )
    scene.extend(scene_els)
    copy_x = margin - 46 * s_copy
    copy_y = (height - 300 * s_copy) / 2 - 30 * s_copy - 8
    column = ET.SubElement(
        card, tag("g"), {"transform": f"translate({num(copy_x)} {num(copy_y)}) scale({s_copy})"}
    )
    column.extend(copy_els)
    footer = ET.SubElement(
        card,
        tag("text"),
        {
            "class": "mono",
            "x": str(margin),
            "y": str(height - 44),
            "font-size": "15",
            "letter-spacing": "1.5",
            "fill": "#808D9E",
        },
    )
    footer.text = f"github.com/soakes/{REPO}"
    return ET.tostring(card, encoding="unicode") + "\n"


def render_png(
    svg_path: Path, png_path: Path, width: int, height: int, transparent: bool = False
) -> None:
    """Screenshot an SVG in headless Chrome, which renders the embedded fonts exactly."""
    chrome = os.environ.get("CHROME") or next(
        (c for c in CHROME_CANDIDATES if Path(c).exists() or shutil.which(c)), None
    )
    if not chrome:
        raise SystemExit("the social cards and icons need Chrome or Chromium to render; set CHROME")
    background = ["--default-background-color=00000000"] if transparent else []
    with tempfile.TemporaryDirectory() as profile:
        subprocess.run(
            [
                chrome,
                "--headless=new",
                "--disable-gpu",
                "--hide-scrollbars",
                *background,
                f"--user-data-dir={profile}",
                f"--window-size={width},{height}",
                f"--screenshot={png_path}",
                svg_path.resolve().as_uri(),
            ],
            check=True,
            capture_output=True,
        )


def write_social_cards(hero: str) -> None:
    cards = [(SOCIAL_CARD, 1280, 640, False)]
    if (ROOT / "website").is_dir():
        cards.insert(0, (OG_CARD, 1200, 630, True))
    for base, width, height, keep_svg in cards:
        svg = build_social_svg(hero, width, height)
        svg = svg.replace("__FONT_FACES__", font_faces(svg))
        ET.fromstring(svg)
        base.parent.mkdir(parents=True, exist_ok=True)
        png = base.with_suffix(".png")
        with tempfile.TemporaryDirectory() as tmp:
            svg_path = base.with_suffix(".svg") if keep_svg else Path(tmp) / "card.svg"
            svg_path.write_text(svg, encoding="utf-8")
            render_png(svg_path, png, width, height)
        print(f"Wrote {png.relative_to(ROOT)} ({width}x{height})")


# Written into the website, so they're only made when the repo has one. The header mark draws its
# loop in currentColor, so the page's theme can colour it; the favicon is the tile the README's
# lockup uses; the Apple touch icon fills its square because iOS rounds the corners itself; and
# favicon.ico carries 16, 32 and 48 px PNGs for clients that ignore the SVG.
ICON_DIR = ROOT / "website" / "public"
SITE_MARK = ROOT / "website" / "src" / "assets" / "mark.svg"


def icon_svg(size: int | None = None, square: bool = False) -> str:
    dims = f' width="{size}" height="{size}"' if size else ""
    radius = 0 if square else 14
    inset = (
        '<g transform="translate(6.4 6.4) scale(0.8)">' + mark_paths("g") + "</g>"
        if square
        else mark_paths("g")
    )
    return (
        f'<svg xmlns="{SVG_NS}" viewBox="0 0 64 64"{dims}><title>homebrew-tap</title>'
        f"<defs>{mark_gradient('g')}</defs>"
        f'<rect width="64" height="64" rx="{radius}" fill="{TILE}" />{inset}</svg>\n'
    )


def ico(images: list[tuple[int, bytes]]) -> bytes:
    """An ICO file holding PNG images, which every current client reads."""
    header = struct.pack("<HHH", 0, 1, len(images))
    entries, data = b"", b""
    offset = 6 + 16 * len(images)
    for size, png in images:
        entries += struct.pack("<BBBBHHII", size % 256, size % 256, 0, 0, 1, 32, len(png), offset)
        data += png
        offset += len(png)
    return header + entries + data


def write_icons() -> None:
    if not (ROOT / "website").is_dir():
        return
    SITE_MARK.parent.mkdir(parents=True, exist_ok=True)
    SITE_MARK.write_text(
        f'<svg xmlns="{SVG_NS}" viewBox="0 0 64 64" aria-hidden="true" focusable="false">'
        f"<defs>{mark_gradient('ns-mark-g')}</defs>{mark_paths('ns-mark-g', 'currentColor')}</svg>\n",
        encoding="utf-8",
    )
    print(f"Wrote {SITE_MARK.relative_to(ROOT)}")
    ICON_DIR.mkdir(parents=True, exist_ok=True)
    favicon = ICON_DIR / "favicon.svg"
    favicon.write_text(icon_svg(), encoding="utf-8")
    print(f"Wrote {favicon.relative_to(ROOT)}")
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)

        def png(size: int, square: bool = False) -> bytes:
            src, out = work / f"icon-{size}.svg", work / f"icon-{size}.png"
            src.write_text(icon_svg(size, square), encoding="utf-8")
            render_png(src, out, size, size, transparent=not square)
            return out.read_bytes()

        touch = ICON_DIR / "apple-touch-icon.png"
        touch.write_bytes(png(180, square=True))
        print(f"Wrote {touch.relative_to(ROOT)} (180x180)")
        fallback = ICON_DIR / "favicon.ico"
        fallback.write_bytes(ico([(16, png(16)), (32, png(32)), (48, png(48))]))
        print(f"Wrote {fallback.relative_to(ROOT)} (16, 32 and 48 px)")


def main() -> None:
    hero = build_svg()
    svg = hero.replace("__FONT_FACES__", font_faces(hero))
    if "http://" in svg.replace("http://www.w3.org/2000/svg", "") or "https://" in svg:
        raise SystemExit("external reference found in the hero SVG")
    ET.fromstring(svg)  # well-formed, or this raises
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(svg, encoding="utf-8")
    print(f"Wrote {OUTPUT.relative_to(ROOT)} ({len(svg.encode()) / 1024:.1f} KiB)")
    write_social_cards(hero)
    write_icons()


if __name__ == "__main__":
    main()
