#!/usr/bin/env -S -u VIRTUAL_ENV uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pymupdf>=1.24", "python-docx>=1.1", "fonttools>=4.40"]
# ///
"""Extract local literature to LLM-friendly Markdown in literature/text/<key>.md.

For every note with ``in_corpus: true`` whose file is present locally:

* PDF  -> one section per page, each preceded by
          ``<!-- pdf-page N | printed-page M -->`` (printed page only when a
          bare page number is detected at the top or bottom of the page), so
          claims can cite the page number printed in the source. Text follows
          MuPDF's native reading order (columns are not interleaved) and
          ligatures are expanded ("fi", not U+FB01).
* DOCX -> paragraphs (headings as '#') and tables as Markdown tables.
* Sources with ``text_fix: mycotaxon-glyph-substitution`` are decoded with
  decode_mycotaxon.py (raw glyph mode).

Glyphs without a usable Unicode mapping. Older Elsevier/Springer PDFs set math
symbols and accents in "Adv*" fonts whose codes are re-encoded per paper, so
MuPDF returns control codes (or wrong letters such as 'þ' for '+'). Plain
extraction turns those into spaces and silently drops minus signs. Here each
such glyph is identified by its name in the embedded font (stable across
papers) and mapped with ``GLYPH_FIXES``; every entry was checked against
rendered glyphs in several papers. Floating accents are composed with the
letter that follows, or with the letter they overstrike (a cedilla drawn
after its 'c'). Anything still unmapped becomes a visible U+FFFD and is
counted in the header (``unmapped_glyphs``), never a space.

Outputs are LOCAL ONLY (gitignored). Each file starts with a header recording
the source SHA-256 and the extractor version; a text is re-extracted when
either changes, or with --force.

Usage:
    ./scripts/lit/extract.py                 # all present sources
    ./scripts/lit/extract.py --keys morera2024phd bonet2012foreco --force
    ./scripts/lit/extract.py --list          # what would be extracted / is missing
"""
from __future__ import annotations

import argparse
import collections
import datetime as dt
import io
import re
import sys
import unicodedata
from pathlib import Path
from typing import NamedTuple

from _lib import (EXTRACTOR_VERSION, REPO, TEXT_DIR, load_notes, local_file, origin_key, page_markers,
                  printed_page, sha256, text_header)

UNKNOWN = "\ufffd"

# Glyph name in the embedded font -> character, per font (subset prefix removed).
# Verified on rendered glyphs (contact sheets, 2026-10-19) in the papers listed.
_MATH_PI = {  # agreda2014/2015, alday2017, bonet2004/2010/2012, buntgen2015, castano2017, demiguel2014,
    # gassibe2014, liu2016, martinezdearagon2007, martinezpena2012, taye2016
    "C0": "−", "C1": "·", "C2": "×", "C6": "±", "C14": "°", "C15": "•", "C20": "≤", "C21": "≥",
    "C24": "∼", "C25": "≈", "C138": "]", "thorn": "+", "eth": "(", "Thorn": ")", "onequarter": "=",
    "onehalf": "[", "f": "{", "g": "}", "j": "|", "p": "√",
}
_MATH_ITALIC = {"colon": ".", "semicolon": ","}  # TeX math-italic layout: decimal point and comma
_ACCENTS = {  # floating accents, placed before their base letter
    "C18": "\u0300", "C19": "\u0301", "C20": "\u030C", "C23": "\u030A", "Euro": "\u0308",
    "asciitilde": "\u0303", "asciicircum": "\u0302",
}
GLYPH_FIXES: dict[str, dict[str, str]] = {
    "AdvP4C4E74": _MATH_PI,
    "AdvP400E74": _MATH_PI,
    "AdvP4C4E46": {"C0": "(", "C1": ")", "C12": "|", "C16": "(", "C17": ")", "C20": "[", "C21": "]",
                   "X": "∑", "q": "√", "ffi": ""},  # large delimiters; 'ffi' is the radical's overbar
    "AdvP4C4E51": _MATH_ITALIC,
    "AdvP400E51": _MATH_ITALIC,
    "AdvP4C4E59": _ACCENTS,
    "AdvP4C4E5E": _ACCENTS,
    "AdvP4C4E3A": {"exclamdown": "−"},
    "AdvSPSASORT": {"C223": "\u0327"},  # agreda2015gcb: bare cedilla (outline below baseline) overstruck on 'c'
    # Greek/relation fonts whose glyphs carry Latin or ASCII names (not Symbol encoding: 'r' is sigma here).
    "AdvPSMP10": {"b": "\u03b2", "e": "\u03b5", "p": "\u03c0", "r": "\u03c3"},  # demiguel2014, gassibe2014
    "AdvPSMP13": {"D": "\u0394", "l": "\u03bc"},  # agreda2015gcb (\u0394AICc), liu2016 (\u03bcL)
    "AdvPSMP4": {"backslash": "<", "bracketleft": ">"},  # gassibe2014 (P < 0.05, >100)
    "AdvP3F4C13": {"D": "Δ", "a": "α", "m": "μ", "p": "π"},  # alday2017, castano2017
    "AdvP4721B4": {"a": "α", "b": "β", "p": "π"},  # taye2016 (alpha/beta next to Latin a/b in the equations)
    "AdvPS44A44B": {"e": "–", "dollar": "·"},  # alday2017, buntgen2015, castano2017, taye2016 ("1997–2001")
    "AdvPS3FDD77": {"w": "∼", "bracketleft": "="},  # buntgen2015 ("∼9.5", "*** = p < 0.01")
    "AdvPS480274": {"V": "€"},  # buntgen2015, castano2017
    "AdvPS7DED": {"three": "×"},  # buntgen2015 ("0.25° × 0.25°")
    "AdvPi2": {"H": "√"},  # bonet2010
    "AdvP400E46": {"b": "\u0302", "p": "√", "ffi": ""},  # bonet2010: wide hat over u (û), radical hook and bar
    "AdvTT9dad6fe4.I": {"a": "α", "b": "β", "three": "ε", "p": "π", "s": "σ"},  # bonet2010 (β0 + β1, α1 × Y1996, εij)
    "AdvPi3": {"numbersign": "©", "one": "®"},  # agreda2014, bonet2004, martinezdearagon2007
    "AdvP0005": {"ampersand": "•"},  # agreda2014 (author line)
    "AdvPSSym": {"C176": "°", "C210": "®", "C211": "©", "ordfeminine": "©"},
    "AdvTir_symb": {"hyphen": "−", "nine": "×", "question": "+"},
    "txex": {"summationdisplay": "∑"},
}
OVERSTRIKE_TOL = 0.5  # pt: a mark this close to the previous letter's origin is drawn over it (e.g. c + cedilla)
# Spacing accents that TeX fonts emit before the letter they belong to ("C´aceres").
_TEX_ACCENTS = {"´": "\u0301", "`": "\u0300", "¨": "\u0308", "˜": "\u0303", "ˆ": "\u0302", "ˇ": "\u030C",
                "˚": "\u030A"}
# Adobe Symbol encoding for the private-use codes (U+F0xx) that MuPDF returns for Symbol fonts.
_SYMBOL_PUA = {0x28: "(", 0x29: ")", 0x2B: "+", 0x2D: "−", 0x3D: "=", 0x44: "Δ", 0x61: "α", 0x62: "β",
               0x63: "χ", 0x6D: "μ", 0x73: "σ", 0xA3: "≤", 0xB0: "°", 0xB1: "±", 0xB3: "≥", 0xB4: "×",
               0xB6: "∂", 0xB7: "•", 0xD7: "⋅"}


def fix_char(font: str, c: str, name: str | None, stats: collections.Counter) -> str:
    """Return the character to emit for glyph ``c`` of ``font`` (``name``: glyph name, if known)."""
    table = GLYPH_FIXES.get(font)
    if table is not None and name in table:
        stats["glyphs_fixed"] += 1
        return table[name]
    o = ord(c)
    if 0xF000 <= o <= 0xF0FF and "Symbol" in font and (o - 0xF000) in _SYMBOL_PUA:
        stats["glyphs_fixed"] += 1
        return _SYMBOL_PUA[o - 0xF000]
    if (o < 0x20 and c not in "\t\n") or 0xE000 <= o <= 0xF8FF:
        stats["unmapped_glyphs"] += 1
        return UNKNOWN
    return c


class Glyph(NamedTuple):
    """One output character (after glyph fixes and accent composition) with its position on the page."""
    c: str
    bbox: tuple[float, float, float, float]
    origin: tuple[float, float]


def glyph_lines(rawdict: dict, names: dict, stats: collections.Counter) -> list[list[Glyph]]:
    """Fixed glyphs of each rawdict line, in native order; ``names`` maps glyph origin -> glyph name."""
    out: list[list[Glyph]] = []
    for block in rawdict["blocks"]:
        for line in block.get("lines", []):
            text: list[Glyph] = []
            pending: tuple[str, Glyph] | None = None  # (combining mark, glyph to emit if it cannot attach)
            for span in line["spans"]:
                font = span["font"]
                table = GLYPH_FIXES.get(font, {})
                prev_fixed = False
                for ch in span["chars"]:
                    if prev_fixed and ch["bbox"][2] - ch["bbox"][0] == 0:
                        continue  # zero-width tail of a fixed glyph that MuPDF expanded as a ligature
                    name = names.get(origin_key(ch["origin"]))
                    prev_fixed = name in table
                    c = fix_char(font, ch["c"], name, stats)
                    if not c:
                        continue
                    g = Glyph(c, tuple(ch["bbox"]), tuple(ch["origin"]))
                    if font.startswith("TeX_CM") and c in _TEX_ACCENTS:
                        pending = (_TEX_ACCENTS[c], g)
                        continue
                    if unicodedata.combining(c):
                        last = text[-1] if text else None
                        if (last is not None and last.c.isalpha()
                                and abs(ch["origin"][0] - last.origin[0]) < OVERSTRIKE_TOL):
                            text[-1] = last._replace(c=unicodedata.normalize("NFC", last.c + c))  # mark after base
                            stats["accents_composed"] += 1
                        else:
                            pending = (c, g)
                        continue
                    if pending:
                        mark, fallback = pending
                        pending = None
                        if c.isalpha():
                            g = g._replace(c=unicodedata.normalize("NFC", c + mark))
                            stats["accents_composed"] += 1
                        else:
                            text.append(fallback)
                    text.append(g)
            if pending:
                text.append(pending[1])
            out.append(text)
    return out


def line_text(glyphs: list[Glyph]) -> str:
    return "".join(g.c for g in glyphs).rstrip()


def page_lines(rawdict: dict, names: dict, stats: collections.Counter) -> list[str]:
    """Lines of one page from PyMuPDF ``rawdict``; ``names`` maps glyph origin -> glyph name."""
    return [line_text(g) for g in glyph_lines(rawdict, names, stats)]


def _charset(doc, xref: int) -> list[str]:
    from fontTools.cffLib import CFFFontSet

    _name, ext, _type, buf = doc.extract_font(xref)
    if ext != "cff" or not buf:
        return []
    cff = CFFFontSet()
    cff.decompile(io.BytesIO(buf), None)
    return list(cff[cff.fontNames[0]].charset)


def glyph_names(doc, page, cache: dict[int, list[str]], stats: collections.Counter) -> dict:
    """Origin -> glyph name for the glyphs of ``GLYPH_FIXES`` fonts on this page."""
    xrefs = collections.defaultdict(set)
    for f in page.get_fonts(full=True):
        xrefs[f[3].split("+")[-1]].add(f[0])
    names = {}
    for span in page.get_texttrace():
        font = span["font"]
        if font not in GLYPH_FIXES:
            continue
        if len(xrefs.get(font, ())) != 1:
            stats["fonts_ambiguous"] += 1
            continue
        xref = next(iter(xrefs[font]))
        if xref not in cache:
            cache[xref] = _charset(doc, xref)
        charset = cache[xref]
        for _u, gid, origin, _bbox in span["chars"]:
            if 0 <= gid < len(charset):
                names[origin_key(origin)] = charset[gid]
    return names


# ---------------------------------------------------------------------------------------------------------------
# Tables. PyMuPDF's find_tables() only proposes candidates; its cell text (MuPDF Unicode) would bring back the
# lost minus signs and its columns follow rule-segment ends, so the grid is rebuilt here from the *fixed* glyphs:
#   region  = between the top and bottom full-width horizontal rules around the candidate
#   header  = text above the first full rule below the top one
#   rows    = one per printed line (baselines), columns = x-gaps that no body text crosses
# A candidate that fails any gate in _build_table stays in the plain-text flow, so no text is ever dropped.
CAPTION = re.compile(r"^\s*(Table|TABLE|Tab\.)\s*(S?\d+|[IVXL]+)\b")
RULE_MAX_H = 1.5  # pt: thicker filled rectangles are shading, not rules


class Table(NamedTuple):
    rect: tuple[float, float, float, float]  # x0, top rule y, x1, bottom rule y
    rows: list[list[str]]  # rows[0] is the header


def h_rules(drawings: list[dict]) -> list[tuple[float, float, float]]:
    """Horizontal rules (y, x0, x1) from page.get_drawings(); collinear touching segments are merged."""
    segs = []
    for d in drawings:
        ink = d.get("fill") if "f" in d.get("type", "") else d.get("color")
        if ink is None or min(ink) > 0.9:  # invisible or white
            continue
        for item in d["items"]:
            if item[0] == "l":
                a, b = item[1], item[2]
                if abs(a.y - b.y) <= 0.5 and abs(a.x - b.x) > 3:
                    segs.append(((a.y + b.y) / 2, min(a.x, b.x), max(a.x, b.x)))
            elif item[0] == "re":
                r = item[1]
                if r.width <= 3:
                    continue
                if r.height <= RULE_MAX_H:
                    segs.append(((r.y0 + r.y1) / 2, r.x0, r.x1))
                elif d.get("type") == "s":  # stroked box: its top and bottom edges are rules
                    segs += [(r.y0, r.x0, r.x1), (r.y1, r.x0, r.x1)]
    rules: list[list[float]] = []
    for y, x0, x1 in sorted(segs):
        for r in rules:
            if abs(r[0] - y) <= 1.0 and x0 <= r[2] + 2 and x1 >= r[1] - 2:
                r[1], r[2] = min(r[1], x0), max(r[2], x1)
                break
        else:
            rules.append([y, x0, x1])
    return [tuple(r) for r in rules]


def _region(bbox, rules) -> tuple[float, float, float, float, list[float]] | None:
    """Table area around a find_tables bbox: full-width rules within it (±25 pt). Returns x0, y0, x1, y1, rule ys.

    Rules at the same height count together (a header rule broken under column groups is still full width)."""
    bx0, by0, bx1, by1 = bbox
    near = sorted(r for r in rules
                  if by0 - 25 <= r[0] <= by1 + 25 and min(r[2], bx1) - max(r[1], bx0) > 0.5 * (r[2] - r[1]))
    rows: list[list] = []  # [y, x0, x1, covered length]
    for y, x0, x1 in near:
        if rows and y - rows[-1][0] <= 1.0:
            rows[-1][1:] = [min(rows[-1][1], x0), max(rows[-1][2], x1), rows[-1][3] + x1 - x0]
        else:
            rows.append([y, x0, x1, x1 - x0])
    if not rows:
        return None
    width = max(r[2] - r[1] for r in rows)
    if width < 0.8 * (bx1 - bx0):
        return None
    full = [r for r in rows if r[2] - r[1] >= 0.9 * width and r[3] >= 0.9 * (r[2] - r[1])]
    ys: list[float] = []
    for r in full:
        if not ys or r[0] - ys[-1] > 2.5:  # a double rule counts once
            ys.append(r[0])
    return min(r[1] for r in full), ys[0], max(r[2] for r in full), ys[-1], ys


def _median(xs: list[float]) -> float:
    xs = sorted(xs)
    return xs[len(xs) // 2]


def _cell_text(glyphs: list[Glyph], h: float) -> str:
    """Text of glyphs on one printed line, left to right; a space where the PDF has one or a gap."""
    ink = sorted((g for g in glyphs if not g.c.isspace()), key=lambda g: g.bbox[0])
    spaces = [(g.bbox[0] + g.bbox[2]) / 2 for g in glyphs if g.c.isspace()]
    out: list[str] = []
    right = None  # right edge of the ink so far (a ligature tail has zero width inside its base)
    for g in ink:
        if right is not None and (g.bbox[0] - right > 0.12 * h
                                  or any(right - 0.5 <= s <= g.bbox[0] + 0.5 for s in spaces)):
            out.append(" ")
        out.append(g.c)
        right = g.bbox[2] if right is None else max(right, g.bbox[2])
    return "".join(out)


def _build_table(units: list[list[Glyph]], rule_ys: list[float], why: collections.Counter) -> list[list[str]] | None:
    """Rows (header first) from the glyphs of a table area, or None if a quality gate fails (reason in ``why``)."""
    def fail(reason: str) -> None:
        why[reason] += 1

    inked = [[g for g in u if not g.c.isspace()] for u in units]
    heights = [g.bbox[3] - g.bbox[1] for u in inked for g in u]
    if not heights:
        return fail("empty")
    h = _median(heights)
    gap = 0.4 * h  # a wider horizontal gap separates cells; inter-word spaces are ~0.25 em
    # printed lines: units (rawdict lines) whose vertical extents overlap by at least half
    vlines: list[dict] = []
    for u, ink in sorted(((u, i) for u, i in zip(units, inked) if i),
                         key=lambda p: sum(g.bbox[1] + g.bbox[3] for g in p[1]) / len(p[1])):
        y0, y1 = min(g.bbox[1] for g in ink), max(g.bbox[3] for g in ink)
        best, best_ov = None, 0.0
        for vl in vlines:
            ov = min(y1, vl["y1"]) - max(y0, vl["y0"])
            if ov >= 0.5 * min(y1 - y0, vl["y1"] - vl["y0"]) and ov > best_ov:
                best, best_ov = vl, ov
        if best is None:
            vlines.append({"y0": y0, "y1": y1, "glyphs": list(u)})
        else:
            best["glyphs"] += u
            if y1 - y0 > best["y1"] - best["y0"]:
                best["y0"], best["y1"] = y0, y1
    vlines.sort(key=lambda vl: vl["y0"])
    # clusters of ink on each printed line
    for vl in vlines:
        ink = sorted((g for g in vl["glyphs"] if not g.c.isspace()), key=lambda g: g.bbox[0])
        solid = [g for g in ink if g.bbox[2] - g.bbox[0] > 0.3]  # zero-width ligature tails can't collide
        for a, b in zip(solid, solid[1:]):
            overlap = a.bbox[2] - b.bbox[0]
            if overlap > 0.5 * min(a.bbox[2] - a.bbox[0], b.bbox[2] - b.bbox[0]) and overlap > 0.5:
                return fail("overlapping glyphs")  # two text lines merged, or text drawn twice
        clusters: list[list[Glyph]] = []
        for g in ink:
            if clusters and g.bbox[0] - max(c.bbox[2] for c in clusters[-1]) < gap:
                clusters[-1].append(g)
            else:
                clusters.append([g])
        vl["clusters"] = [(min(g.bbox[0] for g in c), max(g.bbox[2] for g in c), c) for c in clusters]
        vl["header"] = (vl["y0"] + vl["y1"]) / 2 < rule_ys[1]
    head = [vl for vl in vlines if vl["header"]]
    body = [vl for vl in vlines if not vl["header"]]
    if not head or len(body) < 2:
        return fail("no header or < 2 body rows")
    # columns: x ranges separated by gaps that no body cluster crosses
    spans = sorted((x0, x1) for vl in body for x0, x1, _ in vl["clusters"])
    cols = [list(spans[0])]
    for x0, x1 in spans[1:]:
        if x0 - cols[-1][1] >= gap:
            cols.append([x0, x1])
        else:
            cols[-1][1] = max(cols[-1][1], x1)
    ncol = len(cols)
    if ncol < 2:
        return fail("< 2 columns")

    def col_of(x0: float, x1: float) -> int:
        hit = [j for j, (c0, c1) in enumerate(cols) if min(x1, c1) - max(x0, c0) > 0]
        if hit:
            return hit[0]  # a header spanning several columns goes to the first one
        return min(range(ncol), key=lambda j: abs((cols[j][0] + cols[j][1]) / 2 - (x0 + x1) / 2))

    def row_cells(vl: dict) -> tuple[list[str], int]:
        parts: list[list[list[Glyph]]] = [[] for _ in range(ncol)]
        for x0, x1, c in vl["clusters"]:
            parts[col_of(x0, x1)].append(c)
        spaces = [g for g in vl["glyphs"] if g.c.isspace()]
        cells = [" ".join(_cell_text(c + spaces, h) for c in p) for p in parts]
        return cells, sum(len(p) > 1 for p in parts)

    header = [""] * ncol
    for vl in head:
        for j, t in enumerate(row_cells(vl)[0]):
            header[j] = (header[j] + " " + t).strip()
    rows, multi = [], 0
    for vl in body:
        cells, m = row_cells(vl)
        rows.append(cells)
        multi += m > 0
    placed = sum(len(c) for vl in vlines for _, _, c in vl["clusters"])
    if placed != sum(len(i) for i in inked):
        return fail("glyphs not placed exactly once")
    if sum(bool(c) for c in header) < max(2, ncol / 2):
        return fail("header fills < half the columns")
    if len(head) > 6 or any(len(re.findall(r"\d\.\d", c)) >= 2 for c in header):
        return fail("data above the header rule")  # the first full rule is not the one under the header
    if any(not any(r[j] for r in rows) for j in range(ncol)):
        return fail("empty column")
    if sum(bool(c) for r in rows for c in r) < 0.35 * ncol * len(rows):
        return fail("sparse (< 35% cells filled)")
    if multi > 0.2 * len(rows):
        return fail("columns merged (> 20% rows with two clusters in one cell)")
    if any(_median([len(r[j]) for r in rows if r[j]]) > 60 for j in range(ncol)):
        return fail("prose column")
    return [header] + rows


def find_page_tables(page, lines: list[list[Glyph]], stats: collections.Counter) -> list[tuple[Table, set]]:
    """Accepted tables of a page, each with the ids (line index, glyph index) of the glyphs it takes over."""
    texts = [line_text(g) for g in lines]
    if not any(CAPTION.match(t) for t in texts):
        return []
    try:
        candidates = page.find_tables(strategy="lines").tables
    except Exception:  # noqa: BLE001 - table detection is best effort; the text flow is unaffected
        return []
    if not candidates:
        return []
    rules = h_rules(page.get_drawings())
    out: list[tuple[Table, set]] = []
    seen = set()
    for cand in candidates:
        stats["table_candidates"] += 1
        reg = _region(cand.bbox, rules)
        why = stats  # rejection reasons are counted as table_rejected:<reason>
        if reg is None or len(reg[4]) < 3:
            stats["table_rejected:no full-width rules"] += 1
            continue
        x0, y0, x1, y1, ys = reg
        key = (round(x0), round(y0), round(x1), round(y1))
        if key in seen:
            stats["table_candidates"] -= 1
            continue
        seen.add(key)
        if page.rotation:
            stats["table_rejected:rotated page"] += 1
            continue
        ids, units = set(), []
        for i, ln in enumerate(lines):
            u: list[Glyph] = []
            for k, g in enumerate(ln):
                cx, cy = (g.bbox[0] + g.bbox[2]) / 2, (g.bbox[1] + g.bbox[3]) / 2
                if x0 - 2 <= cx <= x1 + 2 and y0 < cy < y1:
                    ids.add((i, k))
                    if u and g.bbox[2] - g.bbox[0] <= 0.05:  # ligature tail ("fi" -> f, i): keep it right after
                        x = u[-1].bbox[0] + 0.001        # its base when cells are sorted left to right
                        g = g._replace(bbox=(x, g.bbox[1], x, g.bbox[3]))
                    u.append(g)
            if u:
                units.append(u)
        # caption: a "Table N" line just above the top rule, overlapping the table horizontally
        above = [t for t, ln in zip(texts, lines) if ln and y0 - 90 < min(g.bbox[1] for g in ln) < y0
                 and min(g.bbox[0] for g in ln) < x1 and max(g.bbox[2] for g in ln) > x0]
        if not any(CAPTION.match(t) for t in above):
            stats["table_rejected:no caption above"] += 1
            continue
        reasons: collections.Counter = collections.Counter()
        rows = _build_table(units, ys, reasons)
        if rows is None:
            for r in reasons:
                why["table_rejected:" + r] += 1
            continue
        stats["tables"] += 1
        out.append((Table((x0, y0, x1, y1), rows), ids))
    return out


def page_text(lines: list[list[Glyph]], tables: list[tuple[Table, set]]) -> list[str]:
    """Flow lines with each table's glyphs replaced by the table, placed where its first glyph was."""
    owner = {gid: n for n, (_t, ids) in enumerate(tables) for gid in ids}
    emitted: set[int] = set()
    out: list[str] = []
    for i, ln in enumerate(lines):
        keep = []
        for k, g in enumerate(ln):
            n = owner.get((i, k))
            if n is None:
                keep.append(g)
            elif n not in emitted:
                emitted.add(n)
                if keep:
                    out.append(line_text(keep))
                    keep = []
                out += ["", _md_table(tables[n][0].rows), ""]
        if keep or not any((i, k) in owner for k in range(len(ln))):
            out.append(line_text(keep))
    return out


def pdf_to_md(path: Path, stats: collections.Counter) -> str:
    import pymupdf  # PyMuPDF

    flags = pymupdf.TEXTFLAGS_TEXT & ~pymupdf.TEXT_PRESERVE_LIGATURES
    texts, printed = [], []
    cache: dict[int, list[str]] = {}
    with pymupdf.open(path) as doc:
        for page in doc:
            raw = page.get_text("rawdict", flags=flags)
            fonts = {span["font"] for b in raw["blocks"] for ln in b.get("lines", []) for span in ln["spans"]}
            names = glyph_names(doc, page, cache, stats) if fonts & GLYPH_FIXES.keys() else {}
            glines = glyph_lines(raw, names, stats)
            lines = page_text(glines, find_page_tables(page, glines, stats))
            texts.append(re.sub(r"\n{3,}", "\n\n", "\n".join(lines).strip()))
            printed.append(printed_page([line_text(g) for g in glines]))
    return "\n\n".join(m + "\n" + t for m, t in zip(page_markers(printed), texts))


def _md_table(rows: list[list[str]]) -> str:
    if not rows:
        return ""
    width = max(len(r) for r in rows)
    rows = [[c.replace("|", "\\|").replace("\n", " ").strip() for c in r] + [""] * (width - len(r)) for r in rows]
    out = ["| " + " | ".join(rows[0]) + " |", "|" + "---|" * width]
    out += ["| " + " | ".join(r) + " |" for r in rows[1:]]
    return "\n".join(out)


def docx_to_md(path: Path) -> str:
    import docx  # python-docx
    from docx.table import Table
    from docx.text.paragraph import Paragraph

    document = docx.Document(str(path))
    out = []
    for child in document.element.body.iterchildren():
        tag = child.tag.rsplit("}", 1)[-1]
        if tag == "p":
            para = Paragraph(child, document)
            text = para.text.strip()
            if not text:
                continue
            style = (para.style.name or "").lower() if para.style is not None else ""
            level = re.search(r"heading (\d)", style)
            out.append(("#" * int(level.group(1)) + " " if level else "") + text)
        elif tag == "tbl":
            table = Table(child, document)
            out.append(_md_table([[cell.text for cell in row.cells] for row in table.rows]))
    return "\n\n".join(out)


def extract(note, src: Path) -> tuple[str, collections.Counter]:
    stats: collections.Counter = collections.Counter()
    if note.meta.get("text_fix") == "mycotaxon-glyph-substitution":
        from decode_mycotaxon import decode_pdf
        body = decode_pdf(src, stats)
    elif src.suffix.lower() == ".pdf":
        body = pdf_to_md(src, stats)
        stats["table_candidates"] += 0  # the header reports tables for every PDF, even with none
    elif src.suffix.lower() == ".docx":
        body = docx_to_md(src)
    else:
        raise ValueError(f"unsupported file type: {src.name}")
    rejected = sum(v for k, v in stats.items() if k.startswith("table_rejected:"))
    header = "\n".join([
        "---",
        f"key: {note.key}",
        "title: \"" + str(note.meta.get("title", "")).replace('"', '\\"') + "\"",
        f"source: {src.relative_to(REPO).as_posix()}",
        f"source_sha256: {sha256(src)}",
        f"extractor: {EXTRACTOR_VERSION}",
        f"extracted: {dt.date.today().isoformat()}",
        f"glyphs_fixed: {stats['glyphs_fixed']}",
        f"unmapped_glyphs: {stats['unmapped_glyphs']}  # shown as U+FFFD",
        *([f"tables: {stats['tables']}  # rebuilt as Markdown; {rejected} candidates left as plain text"]
          if "table_candidates" in stats else []),
        f"note: {note.path.relative_to(REPO).as_posix()}",
        "local_only: true  # third-party text: never commit (docs/adr/0002)",
        "---",
    ])
    return header + "\n\n" + body + "\n", stats


def is_current(dest: Path, src: Path) -> bool:
    if not dest.exists():
        return False
    head = text_header(dest)
    return head.get("extractor") == str(EXTRACTOR_VERSION) and head.get("source_sha256") == sha256(src)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--keys", nargs="*", help="only these citekeys")
    ap.add_argument("--force", action="store_true", help="re-extract even if source and extractor are unchanged")
    ap.add_argument("--list", action="store_true", help="list status and exit")
    args = ap.parse_args()

    notes = [n for n in load_notes() if n.in_corpus and n.kind != "dataset"]
    if args.keys:
        wanted = set(args.keys)
        unknown = wanted - {n.key for n in notes}
        if unknown:
            print("unknown or not in corpus:", ", ".join(sorted(unknown)), file=sys.stderr)
            return 2
        notes = [n for n in notes if n.key in wanted]

    TEXT_DIR.mkdir(parents=True, exist_ok=True)
    done = skipped = missing = failed = 0
    for note in notes:
        src = local_file(note.key, note.kind)
        dest = TEXT_DIR / f"{note.key}.md"
        if src is None:
            missing += 1
            print(f"missing  {note.key} (run scripts/lit/import.py first)")
            continue
        if args.list:
            state = "current" if is_current(dest, src) else "stale" if dest.exists() else "no text"
            print(f"present  {note.key} <- {src.name}  [{state}]")
            continue
        if not args.force and is_current(dest, src):
            skipped += 1
            continue
        try:
            text, stats = extract(note, src)
            dest.write_text(text, encoding="utf-8")
            done += 1
            extra = ", ".join(f"{k}={v}" for k, v in sorted(stats.items()) if v)
            print(f"wrote    {dest.relative_to(REPO).as_posix()}" + (f"  ({extra})" if extra else ""))
        except Exception as exc:  # keep going; report at the end
            failed += 1
            print(f"FAILED   {note.key}: {exc}", file=sys.stderr)
    if not args.list:
        print(f"\nextracted {done}, unchanged {skipped}, missing {missing}, failed {failed}")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
