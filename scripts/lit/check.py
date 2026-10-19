#!/usr/bin/env -S -u VIRTUAL_ENV uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Integrity checks for the literature layer. Exit 1 if any ERROR is found.

Checks
  notes     front matter schema (required fields, allowed values, key == filename)
  metadata  duplicate DOIs; incomplete author lists / titles (warnings)
  cites     every [@citekey] in docs/, AGENTS.md and README.md has a note
  catalog   manifest.toml, references.bib and docs/literature/index.md are up to date
  local     local copies present for in-corpus sources (info) and matching sha256.lock
  lock      sha256.lock well-formed and canonical (sorted, no duplicates; i.e. not hand-edited)
  texts     every local source has an extracted text, current for its hash and the extractor version
  git       no PDFs, extracted texts, supplements or data files are tracked

Usage:
    ./scripts/lit/check.py            # all checks
    ./scripts/lit/check.py --strict   # warnings count as errors (for CI)

Standard library only (Python >= 3.11).
"""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
from collections import Counter

import build_catalog
from _lib import (EVIDENCE, EXTRACTOR_VERSION, KINDS, LOCK_LINE, LOCKFILE, READ, REPO, REQUIRED, SCOPES,
                  TEXT_DIR, TOPICS, FrontMatterError, load_notes, local_file, lock_text, read_lock, sha256,
                  text_header)

CITE = re.compile(r"\[@([a-z0-9][a-z0-9-]*)\]")
FORBIDDEN = re.compile(r"(\.pdf$|^literature/(pdf|text|supplements)/(?!\.gitkeep$)|^data/(?!.*README\.md$))")


class Report:
    def __init__(self) -> None:
        self.errors: list[str] = []
        self.warnings: list[str] = []
        self.info: list[str] = []

    def err(self, msg: str) -> None:
        self.errors.append(msg)

    def warn(self, msg: str) -> None:
        self.warnings.append(msg)


def check_notes(rep: Report):
    try:
        notes = load_notes()
    except FrontMatterError as exc:
        rep.err(f"notes: cannot parse front matter: {exc}")
        return []
    for n in notes:
        m, where = n.meta, f"notes/{n.path.name}"
        for f in REQUIRED:
            if f not in m:
                rep.err(f"{where}: missing field '{f}'")
        if n.key != n.path.stem:
            rep.err(f"{where}: key '{n.key}' differs from filename")
        for field, allowed in (("type", KINDS), ("read", READ), ("evidence", EVIDENCE), ("scope", SCOPES)):
            if field in m and m[field] not in allowed:
                rep.err(f"{where}: {field}={m[field]!r} not in {allowed}")
        bad_topics = set(m.get("topics") or []) - set(TOPICS)
        if bad_topics:
            rep.err(f"{where}: unknown topics {sorted(bad_topics)}")
        if not isinstance(m.get("year"), int):
            rep.err(f"{where}: year must be an integer")
        if n.in_corpus and n.kind != "dataset" and not m.get("match") and local_file(n.key, n.kind) is None:
            rep.warn(f"{where}: in corpus but no 'match' patterns and no local file")
        if not n.takeaway:
            rep.warn(f"{where}: no '**One-line takeaway.**' line")
    return notes


def check_metadata(rep: Report, notes) -> None:
    dois = Counter(str(n.meta.get("doi")).lower() for n in notes
                   if n.meta.get("doi") and n.kind != "supplement")  # supplements share the parent DOI
    for doi, count in dois.items():
        if count > 1:
            rep.err(f"duplicate DOI {doi} in {count} notes")
    for n in notes:
        a, t = str(n.meta.get("authors", "")), str(n.meta.get("title", ""))
        if "et al" in a or len(a.split()) < 2:
            rep.warn(f"notes/{n.path.name}: incomplete author list ({a})")
        if "not extracted" in t.lower() or t.lower().startswith(("thesis on", "msc thesis")):
            rep.warn(f"notes/{n.path.name}: title is descriptive, not the exact title")
        if n.kind == "article" and not n.meta.get("doi"):
            rep.warn(f"notes/{n.path.name}: article without DOI")


def check_cites(rep: Report, notes) -> None:
    keys = {n.key for n in notes}
    files = list((REPO / "docs").rglob("*.md")) + [REPO / "AGENTS.md", REPO / "README.md"]
    used: Counter = Counter()
    for f in files:
        text = re.sub(r"`[^`\n]*`", "", f.read_text(encoding="utf-8"))  # ignore examples in inline code
        for k in CITE.findall(text):
            used[k] += 1
            if k not in keys:
                rep.err(f"{f.relative_to(REPO)}: cites unknown key [@{k}]")
    uncited = sorted(keys - set(used))
    if uncited:
        rep.info.append(f"{len(uncited)} notes never cited with [@key] in docs: {', '.join(uncited)}")


def check_catalog(rep: Report) -> None:
    for path, content in build_catalog.targets().items():
        current = path.read_text(encoding="utf-8") if path.exists() else None
        if current != content:
            rep.err(f"{path.relative_to(REPO)} is stale: run scripts/lit/build_catalog.py")


def check_local(rep: Report, notes) -> None:
    lock = read_lock()
    present = 0
    corpus = [n for n in notes if n.in_corpus]
    for n in corpus:
        f = local_file(n.key, n.kind)
        if f is None:
            continue
        present += 1
        files = [p for p in f.iterdir() if p.is_file()] if f.is_dir() else [f]
        for p in files:
            rel = p.relative_to(REPO).as_posix()
            if rel in lock and lock[rel] != sha256(p):
                rep.err(f"{rel}: sha256 differs from literature/sha256.lock")
            elif rel not in lock:
                rep.warn(f"{rel}: not recorded in literature/sha256.lock (re-run import.py)")
    rep.info.append(f"local copies: {present}/{len(corpus)} in-corpus sources present")


def check_lock(rep: Report) -> None:
    if not LOCKFILE.exists():
        return
    where = LOCKFILE.relative_to(REPO).as_posix()
    text = LOCKFILE.read_text(encoding="utf-8")
    rels, malformed = [], False
    for n, line in enumerate(text.splitlines(), 1):
        m = LOCK_LINE.fullmatch(line)
        if m:
            rels.append(m.group(2))
        else:
            malformed = True
            rep.err(f"{where} line {n}: not '<sha256>  <path>': {line!r}")
    dups = sorted(r for r, c in Counter(rels).items() if c > 1)
    if dups:
        rep.warn(f"{where}: duplicated entries {dups} (hand-edited? re-run import.py)")
    lock = read_lock()
    if not malformed and not dups and text != lock_text(lock):
        rep.warn(f"{where}: not in canonical order (hand-edited? re-run import.py)")
    absent = [r for r in lock if not (REPO / r).exists()]
    if absent:
        rep.info.append(f"{where}: {len(absent)} entries without a local file")


def check_texts(rep: Report, notes) -> None:
    for n in notes:
        if not n.in_corpus or n.kind == "dataset":
            continue
        src = local_file(n.key, n.kind)
        if src is None:
            continue
        text = TEXT_DIR / f"{n.key}.md"
        rel = text.relative_to(REPO).as_posix()
        if not text.exists():
            rep.warn(f"{rel}: missing (run scripts/lit/extract.py)")
            continue
        head = text_header(text)
        if head.get("source_sha256") != sha256(src):
            rep.warn(f"{rel}: extracted from another version of {src.name} (run scripts/lit/extract.py)")
        elif head.get("extractor") != str(EXTRACTOR_VERSION):
            rep.warn(f"{rel}: made by extractor {head.get('extractor', '1')}, current is {EXTRACTOR_VERSION} "
                     "(run scripts/lit/extract.py)")


def check_git(rep: Report) -> None:
    if not (REPO / ".git").exists():
        rep.info.append("git: not a repository yet, skipped")
        return
    out = subprocess.run(["git", "ls-files"], cwd=REPO, capture_output=True, text=True, check=False).stdout
    for path in out.splitlines():
        if FORBIDDEN.search(path):
            rep.err(f"git tracks a forbidden file: {path}")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--strict", action="store_true", help="treat warnings as errors")
    args = ap.parse_args()

    rep = Report()
    notes = check_notes(rep)
    if notes:
        check_metadata(rep, notes)
        check_cites(rep, notes)
        check_catalog(rep)
        check_local(rep, notes)
        check_texts(rep, notes)
    check_lock(rep)
    check_git(rep)

    for msg in rep.info:
        print(f"info  {msg}")
    for msg in rep.warnings:
        print(f"WARN  {msg}")
    for msg in rep.errors:
        print(f"ERROR {msg}")
    print(f"\n{len(notes)} notes · {len(rep.errors)} errors · {len(rep.warnings)} warnings")
    failed = rep.errors or (args.strict and rep.warnings)
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
