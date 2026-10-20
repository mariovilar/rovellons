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


def page_lines(rawdict: dict, names: dict, stats: collections.Counter) -> list[str]:
    """Lines of one page from PyMuPDF ``rawdict``; ``names`` maps glyph origin -> glyph name."""
    out: list[str] = []
    for block in rawdict["blocks"]:
        for line in block.get("lines", []):
            text: list[str] = []
            pending: tuple[str, str] | None = None  # (combining mark, text to emit if it cannot attach)
            last_x: float | None = None  # origin x of the last emitted character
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
                    if font.startswith("TeX_CM") and c in _TEX_ACCENTS:
                        pending = (_TEX_ACCENTS[c], c)
                        continue
                    if unicodedata.combining(c):
                        if (text and text[-1].isalpha() and last_x is not None
                                and abs(ch["origin"][0] - last_x) < OVERSTRIKE_TOL):
                            text[-1] = unicodedata.normalize("NFC", text[-1] + c)  # mark after its base
                            stats["accents_composed"] += 1
                        else:
                            pending = (c, c)
                        continue
                    if pending:
                        mark, fallback = pending
                        pending = None
                        if c.isalpha():
                            c = unicodedata.normalize("NFC", c + mark)
                            stats["accents_composed"] += 1
                        else:
                            text.append(fallback)
                    text.append(c)
                    last_x = ch["origin"][0]
            if pending:
                text.append(pending[1])
            out.append("".join(text).rstrip())
    return out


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
            lines = page_lines(raw, names, stats)
            texts.append(re.sub(r"\n{3,}", "\n\n", "\n".join(lines).strip()))
            printed.append(printed_page(lines))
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
    elif src.suffix.lower() == ".docx":
        body = docx_to_md(src)
    else:
        raise ValueError(f"unsupported file type: {src.name}")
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
