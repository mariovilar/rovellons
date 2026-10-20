"""Shared helpers for scripts/lit/*. Standard library only (Python >= 3.11).

The literature notes in ``docs/literature/notes/*.md`` are the single source of
truth for bibliographic metadata. Their YAML front matter uses a deliberately
small, flat subset of YAML so it can be parsed without third-party packages:

    key: value              # bare scalar
    key: "quoted value"     # double-quoted scalar (\" and \\ escapes)
    key: [a, "b c", d]      # flat list of scalars
    key: true | false       # booleans
    key: 2016               # integers

Nested mappings, multi-line values and anchors are not supported (and are
rejected by ``check.py``).
"""
from __future__ import annotations

import hashlib
import os
import re
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path

# ROVELLONS_ROOT points the tools at another tree (used by tests/lit with synthetic repos).
REPO = Path(os.environ.get("ROVELLONS_ROOT") or Path(__file__).resolve().parents[2]).resolve()
NOTES_DIR = REPO / "docs" / "literature" / "notes"
LIT_DIR = REPO / "literature"
MANIFEST = LIT_DIR / "manifest.toml"
BIBFILE = LIT_DIR / "references.bib"
INDEX = REPO / "docs" / "literature" / "index.md"
LOCKFILE = LIT_DIR / "sha256.lock"
PDF_DIR = LIT_DIR / "pdf"
SUPP_DIR = LIT_DIR / "supplements"
TEXT_DIR = LIT_DIR / "text"
EXTERNAL_DIR = REPO / "data" / "external"

KINDS = ("article", "thesis", "monograph", "supplement", "dataset")
READ = ("full-text", "abstract", "supplement", "metadata")
EVIDENCE = ("PR-FT", "PR-SUPP", "PR-ABS", "THESIS", "INST", "GUIDE", "ANEC", "DATA")
SCOPES = ("LAC", "≈LAC", "AGR", "mixed")
TOPICS = ("taxonomy", "soil", "climate", "phenology", "stand", "thinning",
          "mycelium", "fire", "validation", "data")
REQUIRED = ("key", "title", "authors", "year", "venue", "doi", "type", "in_corpus",
            "read", "evidence", "scope", "region", "topics", "access")

_FM_RE = re.compile(r"\A---\n(.*?)\n---\n", re.S)
_LINE_RE = re.compile(r"^([a-z_]+):\s*(.*)$")


class FrontMatterError(ValueError):
    pass


def _scalar(raw: str):
    raw = raw.strip()
    if raw.startswith('"'):
        if not raw.endswith('"') or len(raw) < 2:
            raise FrontMatterError(f"unterminated string: {raw}")
        return raw[1:-1].replace('\\"', '"').replace("\\\\", "\\")
    if raw in ("true", "false"):
        return raw == "true"
    if re.fullmatch(r"-?\d+", raw):
        return int(raw)
    return raw


def _split_list(body: str) -> list[str]:
    items, buf, quoted = [], [], False
    for ch in body:
        if ch == '"':
            quoted = not quoted
        if ch == "," and not quoted:
            items.append("".join(buf))
            buf = []
        else:
            buf.append(ch)
    if "".join(buf).strip():
        items.append("".join(buf))
    return [i for i in (x.strip() for x in items) if i]


def parse_front_matter(text: str) -> tuple[dict, str]:
    m = _FM_RE.match(text)
    if not m:
        raise FrontMatterError("missing '---' front matter block")
    meta: dict = {}
    for n, line in enumerate(m.group(1).splitlines(), 1):
        if not line.strip():
            continue
        lm = _LINE_RE.match(line)
        if not lm:
            raise FrontMatterError(f"line {n}: not 'key: value': {line!r}")
        k, v = lm.groups()
        v = v.strip()
        if v.startswith("[") and v.endswith("]"):
            meta[k] = [_scalar(x) for x in _split_list(v[1:-1])]
        else:
            meta[k] = _scalar(v)
    return meta, text[m.end():]


@dataclass
class Note:
    path: Path
    meta: dict
    body: str
    takeaway: str = field(default="")

    @property
    def key(self) -> str:
        return str(self.meta.get("key", self.path.stem))

    @property
    def kind(self) -> str:
        return str(self.meta.get("type", "article"))

    @property
    def in_corpus(self) -> bool:
        return bool(self.meta.get("in_corpus", False))


def load_notes(notes_dir: Path = NOTES_DIR) -> list[Note]:
    notes = []
    for p in sorted(notes_dir.glob("*.md")):
        meta, body = parse_front_matter(p.read_text(encoding="utf-8"))
        tk = re.search(r"\*\*One-line takeaway\.\*\*\s*(.+)", body)
        notes.append(Note(p, meta, body, tk.group(1).strip() if tk else ""))
    return notes


def norm(text: str) -> str:
    """Casefold and strip accents so 'Ágreda' and 'Agreda' compare equal."""
    decomposed = unicodedata.normalize("NFKD", text)
    no_marks = "".join(c for c in decomposed if not unicodedata.combining(c))
    return " ".join(no_marks.casefold().split())


# Bump when extract.py / decode_mycotaxon.py change their output; older texts are then stale.
EXTRACTOR_VERSION = 5
_TEXT_HEADER = re.compile(r"^(source_sha256|extractor): (\S+)$", re.M)


def text_header(path: Path) -> dict[str, str]:
    """``source_sha256`` and ``extractor`` from the header of an extracted text (missing keys absent)."""
    with path.open(encoding="utf-8") as fh:
        head = fh.read(2000)
    return dict(_TEXT_HEADER.findall(head.split("\n---\n", 1)[0]))


def origin_key(origin) -> tuple[float, float]:
    """Hashable key for a glyph origin, to match PyMuPDF rawdict chars with texttrace chars."""
    return (round(origin[0], 2), round(origin[1], 2))


_PAGE_NUM = re.compile(r"^\s*(\d{1,4})\s*$")


def printed_page(lines: list[str]) -> str | None:
    """Return a bare page number found among the first/last 3 non-empty lines."""
    nonempty = [ln for ln in lines if ln.strip()]
    for ln in nonempty[:3] + nonempty[-3:]:
        m = _PAGE_NUM.match(ln)
        if m:
            return m.group(1)
    return None


def page_marker(pdf_page: int, printed: str | None) -> str:
    return f"<!-- pdf-page {pdf_page}" + (f" | printed-page {printed}" if printed else "") + " -->"


def page_markers(printed: list[str | None]) -> list[str]:
    """Markers for pdf pages 1..n. A detected printed page is kept only if at least one other page
    has the same pdf->printed offset, which drops stray numbers (table cells, footnotes) at a page edge
    but keeps runs separated by missing pages."""
    offsets = [int(p) - i for i, p in enumerate(printed, 1) if p is not None]
    keep = {o for o in offsets if offsets.count(o) >= 2}
    return [page_marker(i, p if p is not None and int(p) - i in keep else None) for i, p in enumerate(printed, 1)]


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


LOCK_LINE = re.compile(r"([0-9a-f]{64})  (\S.*)")


def read_lock() -> dict[str, str]:
    """Map repo-relative path -> sha256 from literature/sha256.lock (malformed lines are skipped;
    check.py reports them)."""
    if not LOCKFILE.exists():
        return {}
    lock = {}
    for line in LOCKFILE.read_text(encoding="utf-8").splitlines():
        m = LOCK_LINE.fullmatch(line.rstrip())
        if m:
            lock[m.group(2)] = m.group(1)
    return lock


def lock_text(lock: dict[str, str]) -> str:
    """Canonical lock file content: sorted by path, one line per file, ``sha256sum -c`` format."""
    return "".join(f"{digest}  {rel}\n" for rel, digest in sorted(lock.items()))


def write_lock(lock: dict[str, str]) -> None:
    LOCKFILE.write_text(lock_text(lock), encoding="utf-8")


def local_file(key: str, kind: str) -> Path | None:
    """Canonical local path of a source, if present (datasets: their folder)."""
    if kind == "dataset":
        d = EXTERNAL_DIR / key
        return d if d.is_dir() and any(d.iterdir()) else None
    base = SUPP_DIR if kind == "supplement" else PDF_DIR
    hits = sorted(base.glob(f"{key}.*"))
    return hits[0] if hits else None
