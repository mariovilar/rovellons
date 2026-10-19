#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pymupdf>=1.24"]
# ///
"""Decode the glyph-substituted text of Nuytinck & Verbeken (2005), Mycotaxon 92:125–168.

The PDF (BHL part 414542) is a page scan with an invisible OCR text layer set in
a subset of NotoSans (``AAAAAB+NotoSans``, Type0, Identity-H). Its ToUnicode
CMap is an identity map, so extractors return the CID itself, and the CIDs are
the subset's own numbering: a monoalphabetic substitution (A..Z = 0x03..0x1C,
a..z = 0x1D..0x36, punctuation and digits from 0x37). ``GLYPHS`` below is the
full table, read from the rendered glyph outlines (the embedded font has a
corrupt cmap and no glyph names).

Three collisions make plain text extraction lossy:

* CID 0x20 is 'd', but extractors also insert synthetic U+0020 at word gaps.
* CIDs 0x08..0x0D (F, G, H, I, J, K) are control codes; MuPDF collapses them
  to U+0020 in every text mode (rawdict and texttrace alike), so they become
  indistinguishable from 'd'. CID 0x0A ('H') is also a line break elsewhere.
* MuPDF's texttrace reports U+FFFD for many glyphs.

Therefore:

* ``raw`` mode (default, exact) takes the layout (blocks, lines) from
  ``rawdict`` with ``TEXT_INHIBIT_SPACES`` and the code of every glyph from the
  glyph id in ``get_texttrace()``, matched by origin. With Identity-H and no
  CIDToGIDMap, glyph id == CID, so nothing is ambiguous.
* ``text`` mode decodes an already-extracted text file using heuristics
  (CRLF = line break; a space before '>' is resolved with a word list). F..K
  cannot be recovered in this mode. Use it only when the PDF is unavailable.

Limits (not decoder errors): the OCR layer itself has errors, notably on the
dot-leader lines of the identification key (printed pp. 126–127); read those
from the page image. The BHL back page (pdf page 28) uses other font subsets
and is not decoded.

Usage:
    uv run scripts/lit/decode_mycotaxon.py literature/pdf/nuytinck2005mycotaxon.pdf -o out.md
    python scripts/lit/decode_mycotaxon.py --text extracted.txt -o out.md   # heuristic
    python scripts/lit/decode_mycotaxon.py --selftest
"""
from __future__ import annotations

import argparse
import collections
import re
import sys
from pathlib import Path

from _lib import origin_key, page_markers, printed_page

MAIN_FONT = "AAAAAB+NotoSans"

# CID (== glyph id) -> character, for MAIN_FONT. 0x00 (.notdef) and 0x3D (blank) never occur.
GLYPHS: dict[int, str] = {0x01: "&", 0x02: "@"}
GLYPHS |= {0x03 + i: chr(ord("A") + i) for i in range(26)}
GLYPHS |= {0x1D + i: chr(ord("a") + i) for i in range(26)}
GLYPHS |= dict(zip(range(0x37, 0x68), "¢©«°»é� !\"%'()*+,-./0123456789:;<=>?[\\]_|~–—‘’“”´"))
assert len(GLYPHS) == 0x67, "glyph table must cover CIDs 0x01..0x67"
UNKNOWN = "�"

# Common English + domain words used to (a) resolve ' >' in text mode and (b) score quality.
_WORDS = """a about above after all also an and any are as at be been between both but by can
cap close collections common context could described description different distribution do
does each edge especially european examined except few for forests found from fruiting gills
grey habitat has have in into is it its latex less like lower many may more most much near
neutral not of often on only or orange other our pale pileus pine pinus red rather same section
several similar some species spores stipe such than that the their them then there these they
this those through to under up used very was were when where which while white with within
young zonate calcareous soils soil associate associated acidic europe southern northern area
spain catalonia girona taxonomy morphology deliciosus sanguifluus vinosus semisanguifluus
quieticolor salmonicolor deterrimus cyanopus lactarius""".split()
LEXICON = set(_WORDS)
_SYS_DICT = Path("/usr/share/dict/words")
if _SYS_DICT.exists():
    LEXICON |= {w.strip().lower() for w in _SYS_DICT.read_text(errors="ignore").splitlines() if w.strip()}


def decode_char(ch: str) -> str:
    return GLYPHS.get(ord(ch), UNKNOWN)


def decode_raw(glyphs: str) -> str:
    """Exact decoding of a CID stream (one character per glyph, nothing inserted)."""
    return "".join(decode_char(c) for c in glyphs)


def decode_text(text: str) -> str:
    """Heuristic decoding of text extracted by a generic PDF-to-text tool."""
    text = text.replace("\r\n", "\x00")          # protect real line breaks
    text = text.replace("\n\n", "\x00\x00")      # page breaks
    out: list[str] = []
    i = 0
    while i < len(text):
        ch = text[i]
        if ch == "\x00":
            out.append("\n")
        elif ch == " " and i + 1 < len(text) and text[i + 1] == ">":
            # Either an inserted word gap (then '>' is the real space) or a 'd' glyph.
            word = re.search(r"([A-Za-z]+)$", "".join(out))
            w = word.group(1).lower() if word else ""
            wd = w + "d"
            # 'd' wins when it completes a known word that is far more frequent here than the stem
            # ("and" vs "an", "associated" vs "associate"); otherwise treat it as a word gap.
            take_d = bool(w) and wd in LEXICON and (w not in LEXICON or wd == "and" or wd.endswith("ed"))
            out.append("d" if take_d else "")
        else:
            out.append(decode_char(ch))
        i += 1
    return "".join(out)


def quality(decoded: str) -> tuple[float, collections.Counter]:
    """Share of alphabetic tokens found in the lexicon, plus counts of unmapped glyphs."""
    tokens = re.findall(r"[A-Za-z]{2,}", decoded)
    known = sum(t.lower() in LEXICON for t in tokens)
    odd = collections.Counter(c for c in decoded if c == UNKNOWN or not (c.isprintable() or c in "\n\t"))
    return (known / len(tokens) if tokens else 0.0), odd


def page_lines(rawdict: dict, gids: dict[tuple[float, float], int], stats: collections.Counter) -> list[str]:
    """Decode one page: layout from ``rawdict``, codes from ``gids`` (origin -> glyph id).

    Consecutive lines of a block that share a baseline are joined (the OCR layer
    places some words, e.g. in titles, as separate lines). Glyphs without a
    matching origin fall back to their rawdict code and are counted.
    """
    out: list[str] = []
    for block in rawdict["blocks"]:
        groups: list[tuple[float, list[tuple[float, str]]]] = []
        for line in block.get("lines", []):
            chars = [ch for span in line["spans"] for ch in span["chars"]]
            if not chars:
                continue
            text = []
            for ch in chars:
                gid = gids.get(origin_key(ch["origin"]))
                if gid is None:
                    stats["unmatched"] += 1
                    text.append(decode_char(ch["c"]))
                else:
                    text.append(decode_char(chr(gid)))
            baseline, x0 = chars[0]["origin"][1], chars[0]["origin"][0]
            if groups and abs(groups[-1][0] - baseline) < 1.0:
                groups[-1][1].append((x0, "".join(text)))
            else:
                groups.append((baseline, [(x0, "".join(text))]))
        out += ["".join(t for _, t in sorted(pieces)).rstrip() for _, pieces in groups]
    return out


def decode_pdf(pdf: Path, stats: collections.Counter | None = None) -> str:
    import pymupdf  # PyMuPDF

    stats = collections.Counter() if stats is None else stats
    flags = pymupdf.TEXTFLAGS_RAWDICT | pymupdf.TEXT_INHIBIT_SPACES
    texts: list[str | None] = []
    printed: list[str | None] = []
    with pymupdf.open(pdf) as doc:
        for page in doc:
            if MAIN_FONT not in {f[3] for f in page.get_fonts(full=True)}:
                stats["pages_skipped"] += 1
                texts.append(None)
                printed.append(None)
                continue
            gids = {origin_key(o): gid for span in page.get_texttrace() for _u, gid, o, _b in span["chars"]}
            lines = page_lines(page.get_text("rawdict", flags=flags), gids, stats)
            texts.append("\n".join(lines))
            printed.append(printed_page(lines))
    return "\n\n".join(m + "\n" + t if t is not None else m[:-4] + " | not decoded: other font subsets -->"
                       for m, t in zip(page_markers(printed), texts))


def _selftest() -> int:
    raw_cases = {
        # Snippets copied from an extraction of the real PDF (see the note for this source).
        "\u000f+.,$+(+#5>\u001d* >0\u001d4+*+)5": "Morphology and taxonomy",
        "/,!\u001f%!/>+\u001f\u001f1..%*#>+*>*!10.\u001d(>0+>\u001f\u001d(\u001f\u001d.!+1/>/+%(":
            "species occurring on neutral to calcareous soil",
        "\u0007),+. \u001dG>\u0018\u001d((H((+\u001e.!#\u001dG>LKK>)": "Emporda, Vall-llobrega, 100 m",
        # Codes from the glyph table: F..K (collapsed to U+0020 by MuPDF), é, em dash, &.
        "\u0008%#I>\u0009$!*0>\u000a\u000b\u000c\u000d": "Fig. Ghent HIJK",
        "\u0012<.!6>\u0001>\u0003,.%(b\u000c1*!": "Pérez & April—June",
    }
    ok = True
    for enc, want in raw_cases.items():
        got = decode_raw(enc)
        ok &= got == want
        print(f"{'ok ' if got == want else 'BAD'} raw : {got!r}")
    # glyph ids win over the collapsed rawdict code; same-baseline lines are joined in x order
    def ch(c, x, y=10.0):
        return {"c": c, "origin": (x, y)}
    rawdict = {"blocks": [{"lines": [
        {"spans": [{"chars": [ch(" ", 0), ch("%", 5), ch("#", 9)]}]},       # 'F' 'i' 'g' collapsed
        {"spans": [{"chars": [ch(">", 30), ch("\u001d", 34)]}]},            # ' a' on the same baseline
        {"spans": [{"chars": [ch(" ", 0, 22.0)]}]},                         # next line, real 'd'
    ]}]}
    gids = {(0.0, 10.0): 0x08, (5.0, 10.0): 0x25, (9.0, 10.0): 0x23, (30.0, 10.0): 0x3E,
            (34.0, 10.0): 0x1D, (0.0, 22.0): 0x20}
    got = page_lines(rawdict, gids, collections.Counter())
    print(f"{'ok ' if got == ['Fig a', 'd'] else 'BAD'} page: {got!r}")
    ok &= got == ["Fig a", "d"]
    # text mode: word-gap space before '>' after a complete word, 'd' glyph before '>' in "and"
    got = decode_text("\u000f+.,$+(+#5 >\u001d* >0\u001d4+*+)5")
    print(f"{'ok ' if got == 'Morphology and taxonomy' else 'BAD'} text: {got!r}")
    ok &= got == "Morphology and taxonomy"
    return 0 if ok else 1


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("pdf", nargs="?", type=Path, help="PDF to decode (raw mode)")
    ap.add_argument("--text", type=Path, help="already-extracted text file (heuristic mode)")
    ap.add_argument("-o", "--output", type=Path, help="write decoded markdown here (default: stdout)")
    ap.add_argument("--selftest", action="store_true", help="run built-in checks and exit")
    args = ap.parse_args()
    if args.selftest:
        return _selftest()
    if bool(args.pdf) == bool(args.text):
        ap.error("give either a PDF or --text FILE")
    stats: collections.Counter = collections.Counter()
    decoded = decode_pdf(args.pdf, stats) if args.pdf else decode_text(args.text.read_text(encoding="utf-8"))
    score, odd = quality(decoded)
    print(f"lexicon hit rate: {score:.1%}  (expect >70% for a good decode)", file=sys.stderr)
    if odd:
        print("unmapped glyphs:", ", ".join(f"U+{ord(c):04X}×{n}" for c, n in odd.most_common(10)), file=sys.stderr)
    if stats:
        print("stats:", ", ".join(f"{k}={v}" for k, v in sorted(stats.items())), file=sys.stderr)
    if args.output:
        args.output.write_text(decoded, encoding="utf-8")
    else:
        sys.stdout.write(decoded)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
