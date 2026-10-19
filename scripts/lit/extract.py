#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pymupdf>=1.24", "python-docx>=1.1"]
# ///
"""Extract local literature to LLM-friendly Markdown in literature/text/<key>.md.

For every note with ``in_corpus: true`` whose file is present locally:

* PDF  -> one section per page, each preceded by
          ``<!-- pdf-page N | printed-page M -->`` (printed page only when a
          bare page number is detected at the top or bottom of the page), so
          claims can cite the page number printed in the source.
* DOCX -> paragraphs (headings as '#') and tables as Markdown tables.
* Sources with ``text_fix: mycotaxon-glyph-substitution`` are decoded with
  decode_mycotaxon.py (raw glyph mode).

Outputs are LOCAL ONLY (gitignored). Each file starts with a header recording
the source SHA-256; unchanged sources are skipped unless --force.

Usage:
    uv run scripts/lit/extract.py                 # all present sources
    uv run scripts/lit/extract.py --keys morera2024phd bonet2012foreco --force
    uv run scripts/lit/extract.py --list          # what would be extracted / is missing
"""
from __future__ import annotations

import argparse
import datetime as dt
import re
import sys
from pathlib import Path

from _lib import REPO, TEXT_DIR, load_notes, local_file, sha256

PAGE_NUM = re.compile(r"^\s*(\d{1,4})\s*$")
HEADER_SHA = re.compile(r"^source_sha256: ([0-9a-f]{64})$", re.M)


def printed_page(lines: list[str]) -> str | None:
    """Return a bare page number found among the first/last 3 non-empty lines."""
    nonempty = [ln for ln in lines if ln.strip()]
    for ln in nonempty[:3] + nonempty[-3:]:
        m = PAGE_NUM.match(ln)
        if m:
            return m.group(1)
    return None


def pdf_to_md(path: Path) -> str:
    import pymupdf  # PyMuPDF

    parts = []
    with pymupdf.open(path) as doc:
        for pno, page in enumerate(doc, 1):
            text = page.get_text("text", sort=True)
            pp = printed_page(text.splitlines())
            marker = f"<!-- pdf-page {pno}" + (f" | printed-page {pp}" if pp else "") + " -->"
            parts.append(marker + "\n" + re.sub(r"\n{3,}", "\n\n", text.strip()))
    return "\n\n".join(parts)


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


def extract(note, src: Path) -> str:
    if note.meta.get("text_fix") == "mycotaxon-glyph-substitution":
        from decode_mycotaxon import decode_pdf
        body = decode_pdf(src)
    elif src.suffix.lower() == ".pdf":
        body = pdf_to_md(src)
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
        f"extracted: {dt.date.today().isoformat()}",
        f"note: {note.path.relative_to(REPO).as_posix()}",
        "local_only: true  # third-party text: never commit (docs/adr/0002)",
        "---",
    ])
    return header + "\n\n" + body + "\n"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--keys", nargs="*", help="only these citekeys")
    ap.add_argument("--force", action="store_true", help="re-extract even if the source is unchanged")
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
            print(f"present  {note.key} <- {src.name}{'  [text exists]' if dest.exists() else ''}")
            continue
        if dest.exists() and not args.force:
            m = HEADER_SHA.search(dest.read_text(encoding="utf-8")[:2000])
            if m and m.group(1) == sha256(src):
                skipped += 1
                continue
        try:
            dest.write_text(extract(note, src), encoding="utf-8")
            done += 1
            print(f"wrote    {dest.relative_to(REPO).as_posix()}")
        except Exception as exc:  # keep going; report at the end
            failed += 1
            print(f"FAILED   {note.key}: {exc}", file=sys.stderr)
    if not args.list:
        print(f"\nextracted {done}, unchanged {skipped}, missing {missing}, failed {failed}")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
