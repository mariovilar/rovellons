#!/usr/bin/env -S -u VIRTUAL_ENV uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Download open-access copies of sources cited but not yet held locally.

Candidates are notes with ``in_corpus: false`` and kind ``article`` or
``thesis``. For each one:

1. if the note has a ``url`` pointing to a PDF, try it directly;
2. otherwise ask Unpaywall (https://unpaywall.org/products/api) for the DOI's
   best open-access location (requires an e-mail address, per their terms).

Only legally open copies are fetched. Files go to literature/pdf/<key>.pdf
(gitignored) and their hash to literature/sha256.lock. With --update-notes the
note's front matter is switched to ``in_corpus: true`` and ``access`` records
the licence reported by Unpaywall; then run build_catalog.py.

Usage:
    ./scripts/lit/fetch_oa.py --email you@example.org --dry-run
    ./scripts/lit/fetch_oa.py --email you@example.org --update-notes
    UNPAYWALL_EMAIL=you@example.org ./scripts/lit/fetch_oa.py --keys olano2020agrformet

Standard library only (Python >= 3.11).
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from _lib import PDF_DIR, REPO, load_notes, read_lock, sha256, write_lock

UNPAYWALL = "https://api.unpaywall.org/v2/"
USER_AGENT = "rovellons-literature-fetcher/0.1 (+https://github.com/; research use)"


def _get(url: str, timeout: float) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


def unpaywall_pdf(doi: str, email: str, api_base: str, timeout: float) -> tuple[str | None, str]:
    """Return (pdf_url or None, licence string) for a DOI."""
    url = api_base + urllib.parse.quote(doi) + "?" + urllib.parse.urlencode({"email": email})
    data = json.loads(_get(url, timeout))
    if not data.get("is_oa"):
        return None, "closed"
    locations = [data.get("best_oa_location") or {}] + (data.get("oa_locations") or [])
    for loc in locations:
        if loc and loc.get("url_for_pdf"):
            return loc["url_for_pdf"], loc.get("license") or "unknown licence"
    return None, "open (no direct PDF link)"


def set_front_matter(path: Path, updates: dict[str, str]) -> None:
    text = path.read_text(encoding="utf-8")
    head, sep, rest = text.partition("\n---\n")
    for key, value in updates.items():
        line = f"{key}: {value}"
        if re.search(rf"^{key}:", head, re.M):
            head = re.sub(rf"^{key}:.*$", line, head, flags=re.M)
        else:
            head += "\n" + line
    path.write_text(head + sep + rest, encoding="utf-8")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--email", default=os.environ.get("UNPAYWALL_EMAIL"), help="contact e-mail for Unpaywall")
    ap.add_argument("--keys", nargs="*", help="only these citekeys")
    ap.add_argument("--dry-run", action="store_true", help="resolve links but do not download")
    ap.add_argument("--update-notes", action="store_true", help="mark fetched sources in_corpus: true")
    ap.add_argument("--timeout", type=float, default=30.0)
    ap.add_argument("--api-base", default=UNPAYWALL, help=argparse.SUPPRESS)  # for offline tests
    args = ap.parse_args()

    notes = [n for n in load_notes() if not n.in_corpus and n.kind in ("article", "thesis")]
    if args.keys:
        notes = [n for n in notes if n.key in set(args.keys)]
    if not notes:
        print("nothing to fetch")
        return 0

    lock = read_lock()
    fetched, failed = [], []
    for n in notes:
        dest = PDF_DIR / f"{n.key}.pdf"
        if dest.exists():
            print(f"=  {n.key}: already present")
            continue
        url, licence = None, "unknown"
        direct = str(n.meta.get("url") or "")
        try:
            if direct and (direct.lower().endswith(".pdf") or "viewcontent" in direct or "bitstream" in direct):
                url, licence = direct, str(n.meta.get("access") or "repository copy")
            elif n.meta.get("doi"):
                if not args.email:
                    print("an e-mail is required for Unpaywall (--email or UNPAYWALL_EMAIL)", file=sys.stderr)
                    return 2
                url, licence = unpaywall_pdf(str(n.meta["doi"]), args.email, args.api_base, args.timeout)
            if not url:
                print(f"-  {n.key}: no open PDF found ({licence})")
                failed.append(n.key)
                continue
            if args.dry_run:
                print(f"?  {n.key}: {url} [{licence}]")
                continue
            payload = _get(url, args.timeout)
            if not payload.startswith(b"%PDF"):
                print(f"!  {n.key}: {url} did not return a PDF (landing page or paywall)")
                failed.append(n.key)
                continue
            PDF_DIR.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(payload)
            lock[dest.relative_to(REPO).as_posix()] = sha256(dest)
            fetched.append(n.key)
            print(f"+  {n.key}: saved ({len(payload) // 1024} KiB) [{licence}]")
            if args.update_notes:
                set_front_matter(n.path, {"in_corpus": "true", "access": f'"open ({licence})"'})
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
            print(f"!  {n.key}: {exc}")
            failed.append(n.key)

    if fetched and not args.dry_run:
        write_lock(lock)
        if args.update_notes:
            print("\nnotes updated: run scripts/lit/build_catalog.py, then scripts/lit/extract.py")
    print(f"\nfetched {len(fetched)}, not available {len(failed)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
