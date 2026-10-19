#!/usr/bin/env -S -u VIRTUAL_ENV uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Import local literature files into the repo layout, renamed by citekey.

Reads ``literature/manifest.toml`` and, for every entry with ``in_corpus = true``,
looks in the given source folders for a file whose name contains one of the
entry's ``match`` substrings (case- and accent-insensitive). Matches are copied
(or moved) to:

    kind = article | thesis | monograph  ->  literature/pdf/<key><ext>
    kind = supplement                    ->  literature/supplements/<key><ext>
    kind = dataset                       ->  data/external/<key>/<original name>

and their SHA-256 is recorded in ``literature/sha256.lock`` (``sha256sum -c``
compatible, sorted, one line per file). Nothing here touches git: the
destinations are gitignored on purpose (docs/adr/0002-literature-local-only.md).

With ``--as KEY`` the given files (or folders, searched recursively) are
imported into that source regardless of their names, e.g. the files of a
dataset that do not match its patterns. Files already at their destination are
just hashed.

Usage:
    ./scripts/lit/import.py ~/Downloads/mushrooms ~/Downloads/extra --dry-run
    ./scripts/lit/import.py ~/Downloads/mushrooms
    ./scripts/lit/import.py ~/Downloads/mushrooms --move --strict
    ./scripts/lit/import.py --as morera2024cora ~/Downloads/readme.txt ~/Downloads/MANIFEST.TXT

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
    in_corpus: bool


def load_entries() -> list[Entry]:
    """All manifest entries; entries without patterns (e.g. fetched by fetch_oa.py) never match."""
    with MANIFEST.open("rb") as fh:
        data = tomllib.load(fh)
    entries = []
    for raw in data.get("entry", []):
        if raw["kind"] not in DEST_BY_KIND:
            sys.exit(f"manifest: unknown kind {raw['kind']!r} for {raw['key']}")
        patterns = tuple(norm(p) for p in raw.get("match", []))
        entries.append(Entry(raw["key"], raw["kind"], patterns, bool(raw.get("in_corpus", False))))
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


def place(entry: Entry, src: Path, lock: dict[str, str], args: argparse.Namespace) -> None:
    """Copy/move ``src`` to the entry's destination and record its hash in ``lock``."""
    dest = destination(entry, src)
    rel = dest.relative_to(REPO).as_posix()
    digest = sha256(src)
    if dest.exists():
        if sha256(dest) == digest:
            print(f"= {rel} ({'in place' if dest.resolve() == src.resolve() else 'already present'})")
            lock[rel] = digest
            return
        if not args.force:
            print(f"! {rel} exists with a different hash; use --force to overwrite", file=sys.stderr)
            return
    verb = "move" if args.move else "copy"
    print(f"{'(dry) ' if args.dry_run else ''}{verb} {src} -> {rel}")
    if not args.dry_run:
        dest.parent.mkdir(parents=True, exist_ok=True)
        (shutil.move if args.move else shutil.copy2)(src, dest)
        lock[rel] = digest


def import_as(key: str, files: list[Path], entries: list[Entry], args: argparse.Namespace) -> int:
    entry = next((e for e in entries if e.key == key), None)
    if entry is None:
        print(f"--as: unknown citekey {key!r} (add a note and run build_catalog.py)", file=sys.stderr)
        return 2
    if not entry.in_corpus:
        print(f"--as: {key} has in_corpus: false; set it to true in the note first", file=sys.stderr)
        return 2
    if not files:
        print("--as: no files found", file=sys.stderr)
        return 2
    if entry.kind != "dataset" and len(files) > 1:
        print(f"--as: {key} is a {entry.kind}; give exactly one file, got {len(files)}", file=sys.stderr)
        return 2
    names = [f.name for f in files]
    clashes = sorted({n for n in names if names.count(n) > 1})
    if clashes:
        print(f"--as: several files would land on the same name: {', '.join(clashes)}", file=sys.stderr)
        return 2
    lock = read_lock()
    for src in files:
        place(entry, src, lock, args)
    if not args.dry_run:
        write_lock(lock)
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("sources", nargs="+", type=Path, help="folders (searched recursively) or files")
    ap.add_argument("--as", dest="as_key", metavar="KEY",
                    help="import the given files into source KEY, ignoring the 'match' patterns")
    ap.add_argument("--dry-run", action="store_true", help="show what would happen, change nothing")
    ap.add_argument("--move", action="store_true", help="move instead of copy")
    ap.add_argument("--force", action="store_true", help="overwrite a destination whose hash differs")
    ap.add_argument("--strict", action="store_true", help="exit 1 if any in-corpus entry is missing")
    args = ap.parse_args()

    all_entries = load_entries()
    candidates = find_candidates([p.expanduser() for p in args.sources])
    if args.as_key:
        return import_as(args.as_key, candidates, all_entries, args)

    entries = [e for e in all_entries if e.in_corpus and e.match]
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
        place(entry, src, lock, args)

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
        print("(import files with other names into a source with --as KEY)")
    return 1 if (args.strict and missing) else 0


if __name__ == "__main__":
    raise SystemExit(main())
