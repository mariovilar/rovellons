#!/usr/bin/env python3
"""Import local literature files into the repo layout, renamed by citekey.

Reads ``literature/manifest.toml`` and, for every entry with ``in_corpus = true``,
looks in the given source folders for a file whose name contains one of the
entry's ``match`` substrings (case- and accent-insensitive). Matches are copied
(or moved) to:

    kind = article | thesis | monograph  ->  literature/pdf/<key><ext>
    kind = supplement                    ->  literature/supplements/<key><ext>
    kind = dataset                       ->  data/external/<key>/<original name>

and their SHA-256 is recorded in ``literature/sha256.lock`` (``sha256sum -c``
compatible). Nothing here touches git: the destinations are gitignored on
purpose (docs/adr/0002-literature-local-only.md).

Usage:
    python scripts/lit/import.py ~/Downloads/mushrooms ~/Downloads/extra --dry-run
    python scripts/lit/import.py ~/Downloads/mushrooms
    python scripts/lit/import.py ~/Downloads/mushrooms --move --strict

Requires Python >= 3.11 (stdlib ``tomllib``); no third-party dependencies.
The manifest is generated from the notes by ``build_catalog.py``.
"""
from __future__ import annotations

import argparse
import shutil
import sys
import tomllib
from dataclasses import dataclass
from pathlib import Path

from _lib import EXTERNAL_DIR, MANIFEST, PDF_DIR, REPO, SUPP_DIR, norm, read_lock, sha256, write_lock

DEST_BY_KIND = {
    "article": PDF_DIR,
    "thesis": PDF_DIR,
    "monograph": PDF_DIR,
    "supplement": SUPP_DIR,
    "dataset": EXTERNAL_DIR,
}


@dataclass(frozen=True)
class Entry:
    key: str
    kind: str
    match: tuple[str, ...]


def load_entries() -> list[Entry]:
    with MANIFEST.open("rb") as fh:
        data = tomllib.load(fh)
    entries = []
    for raw in data.get("entry", []):
        if not raw.get("in_corpus", False):
            continue
        if raw["kind"] not in DEST_BY_KIND:
            sys.exit(f"manifest: unknown kind {raw['kind']!r} for {raw['key']}")
        patterns = tuple(norm(p) for p in raw.get("match", []))
        if patterns:  # entries without patterns (e.g. fetched by fetch_oa.py) are already in place
            entries.append(Entry(raw["key"], raw["kind"], patterns))
    return entries


def destination(entry: Entry, src: Path) -> Path:
    base = DEST_BY_KIND[entry.kind]
    if entry.kind == "dataset":
        return base / entry.key / src.name
    return base / f"{entry.key}{src.suffix.lower()}"


def find_candidates(sources: list[Path]) -> list[Path]:
    files: list[Path] = []
    for root in sources:
        if root.is_file():
            files.append(root)
        elif root.is_dir():
            files.extend(p for p in root.rglob("*") if p.is_file() and not p.name.startswith("."))
        else:
            print(f"warning: source not found: {root}", file=sys.stderr)
    return files


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("sources", nargs="+", type=Path, help="folders (searched recursively) or files")
    ap.add_argument("--dry-run", action="store_true", help="show what would happen, change nothing")
    ap.add_argument("--move", action="store_true", help="move instead of copy")
    ap.add_argument("--force", action="store_true", help="overwrite a destination whose hash differs")
    ap.add_argument("--strict", action="store_true", help="exit 1 if any in-corpus entry is missing")
    args = ap.parse_args()

    entries = load_entries()
    candidates = find_candidates([p.expanduser() for p in args.sources])
    lock = read_lock()

    matched: dict[str, Path] = {}
    unmatched: list[Path] = []
    for src in candidates:
        name = norm(src.name)
        hits = [e for e in entries if any(p in name for p in e.match)]
        if len(hits) > 1:
            keys = ", ".join(e.key for e in hits)
            print(f"ambiguous: {src.name} matches {keys}; tighten 'match' in the manifest", file=sys.stderr)
            return 2
        if not hits:
            unmatched.append(src)
            continue
        entry = hits[0]
        if entry.key in matched and entry.kind != "dataset":
            print(f"duplicate for {entry.key}: {matched[entry.key].name} and {src.name}; keeping the first")
            continue
        matched.setdefault(entry.key, src)

        dest = destination(entry, src)
        rel = dest.relative_to(REPO).as_posix()
        digest = sha256(src)
        if dest.exists():
            if sha256(dest) == digest:
                print(f"= {rel} (already present)")
                lock[rel] = digest
                continue
            if not args.force:
                print(f"! {rel} exists with a different hash; use --force to overwrite", file=sys.stderr)
                continue
        verb = "move" if args.move else "copy"
        print(f"{'(dry) ' if args.dry_run else ''}{verb} {src} -> {rel}")
        if not args.dry_run:
            dest.parent.mkdir(parents=True, exist_ok=True)
            (shutil.move if args.move else shutil.copy2)(src, dest)
            lock[rel] = digest

    missing = sorted(e.key for e in entries if e.key not in matched)
    if not args.dry_run:
        write_lock(lock)

    print(f"\nmatched {len(matched)}/{len(entries)} in-corpus entries")
    if missing:
        print("missing:", ", ".join(missing))
    if unmatched:
        print(f"unmatched files ({len(unmatched)}):")
        for p in unmatched:
            print(f"  {p}")
    return 1 if (args.strict and missing) else 0


if __name__ == "__main__":
    raise SystemExit(main())
