#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pymupdf>=1.24"]
# ///
"""Decode the glyph-substituted text of Nuytinck & Verbeken (2005), Mycotaxon 92:125–168.

The PDF (BHL part 414542) embeds fonts without a usable ToUnicode map, so text
extraction returns a consistent monoalphabetic substitution:

    a..z       <- U+001D..U+0036   (code point + 0x44)
    A..Z       <- U+0003..U+001C   (code point + 0x3E)
    0..9 . , : ; ( ) - and other ASCII 0x20..0x3F
               <- U+003B..U+005A   (code point - 0x1B)
    space      <- '>'

Two collisions make plain text extraction ambiguous: U+0020 is the glyph for
'd' but extractors also insert ASCII spaces at word gaps, and U+000A is the
glyph for 'H' but is also a line break. Therefore:

* ``raw`` mode (default, recommended) reads the PDF glyph by glyph with PyMuPDF
  (``rawdict``), where no spaces or newlines are inserted, and decodes exactly.
* ``text`` mode decodes an already-extracted text file using heuristics
  (CRLF = line break; a space before '>' is resolved with a word list). Use it
  only when the PDF is unavailable, and verify the output.

Unmapped glyphs (accented letters, dashes, symbols) are left as-is and counted.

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
    o = ord(ch)
    if ch == ">":
        return " "
    if 0x1D <= o <= 0x36:
        return chr(o + 0x44)
    if 0x03 <= o <= 0x1C:
        return chr(o + 0x3E)
    if 0x3B <= o <= 0x5A:
        return chr(o - 0x1B)
    return ch


def decode_raw(glyphs: str) -> str:
    """Exact decoding of a glyph stream that has no inserted spaces/newlines."""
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
    odd = collections.Counter(c for c in decoded if not (c.isprintable() or c in "\n\t"))
    return (known / len(tokens) if tokens else 0.0), odd


def decode_pdf(pdf: Path) -> str:
    import pymupdf  # PyMuPDF

    pages = []
    with pymupdf.open(pdf) as doc:
        for pno, page in enumerate(doc, 1):
            lines = []
            for block in page.get_text("rawdict")["blocks"]:
                for line in block.get("lines", []):
                    glyphs = "".join(ch["c"] for span in line["spans"] for ch in span["chars"])
                    lines.append(decode_raw(glyphs).rstrip())
            pages.append(f"<!-- pdf-page {pno} -->\n" + "\n".join(lines))
    return "\n\n".join(pages)


def _selftest() -> int:
    # Encoded snippets copied from an extraction of the real PDF (see the note for this source).
    cases = {
        "\u000f+.,$+(+#5>\u001d* >0\u001d4+*+)5": "Morphology and taxonomy",
        "/,!\u001f%!/>+\u001f\u001f1..%*#>+*>*!10.\u001d(>0+>\u001f\u001d(\u001f\u001d.!+1/>/+%(":
            "species occurring on neutral to calcareous soil",
        "\u0007),+. \u001dG>\u0018\u001d((H((+\u001e.!#\u001dG>LKK>)": "Emporda, Vall-llobrega, 100 m",
    }
    ok = True
    for enc, want in cases.items():
        got = decode_raw(enc)
        ok &= got == want
        print(f"{'ok ' if got == want else 'BAD'} raw : {got!r}")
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
    decoded = decode_pdf(args.pdf) if args.pdf else decode_text(args.text.read_text(encoding="utf-8"))
    score, odd = quality(decoded)
    print(f"lexicon hit rate: {score:.1%}  (expect >70% for a good decode)", file=sys.stderr)
    if odd:
        print("unmapped glyphs:", ", ".join(f"U+{ord(c):04X}×{n}" for c, n in odd.most_common(10)), file=sys.stderr)
    if args.output:
        args.output.write_text(decoded, encoding="utf-8")
    else:
        sys.stdout.write(decoded)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
