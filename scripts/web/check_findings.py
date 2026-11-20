#!/usr/bin/env -S -u VIRTUAL_ENV uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Check the curated findings content against the register, the evidence labels and the built docs.

Rules (each failure names the item id):
1. The content parses as JSON, every item has the text fields, ids are unique, and
   `group` is one of hypothesis, finding, conjecture.
2. `evidence` is one of the labels in docs/research/evidence-levels.md (the backticked
   `[...]` labels of its tables); a conjecture is `[INF]`.
3. A hypothesis item has `hypothesis` and `status_at_writing`; a finding or conjecture may
   carry both (or neither). Wherever present, the status equals the register export's;
   otherwise "stale status: <id> <old> → <new>".
4. `source` resolves in the built MkDocs site (directory URLs): `modeling/m2/#anchor` is
   `<site>/modeling/m2/index.html` (the trailing slash is required), a path ending in
   `.html` is that file, an empty path is the site root. An anchor must be an element id in
   that HTML.
5. No text field holds a quotation («…», “…”, ‘…’ or "…") longer than 15 words.

Exit 0 when every rule holds, 1 otherwise (all failures are printed to stderr).

Usage:
    ./scripts/web/check_findings.py --site web/out/docs --hypotheses web/src/generated/hypotheses.json
    ./scripts/web/check_findings.py --content PATH --site PATH --hypotheses PATH --levels PATH  # tests
"""

import argparse
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path, PurePosixPath

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CONTENT = REPO_ROOT / "web" / "content" / "findings.ca.json"
DEFAULT_LEVELS = REPO_ROOT / "docs" / "research" / "evidence-levels.md"

GROUPS = ("hypothesis", "finding", "conjecture")
TEXT_FIELDS = ("title", "body", "for_you")
REQUIRED_FIELDS = ("id", "group", *TEXT_FIELDS, "evidence", "source")
HYPOTHESIS_FIELDS = ("hypothesis", "status_at_writing")
MAX_QUOTE_WORDS = 15

LABEL_ROW_RE = re.compile(r"^\|\s*`(\[[A-Z][A-Z-]*\])`\s*\|")
QUOTE_RES = (
    re.compile(r"«([^»]*)»"),
    re.compile(r"“([^”]*)”"),
    re.compile(r"‘([^’]*)’"),
    re.compile(r'"([^"]*)"'),
)


class IdCollector(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids = set()

    def handle_starttag(self, tag, attrs):
        for name, value in attrs:
            if name == "id" and value:
                self.ids.add(value)


def parse_levels(text):
    """The evidence labels: the backticked `[...]` first cells of the markdown tables."""
    return {m.group(1) for line in text.splitlines() if (m := LABEL_ROW_RE.match(line))}


def html_ids(path):
    collector = IdCollector()
    collector.feed(path.read_text(encoding="utf-8"))
    return collector.ids


def check_source(site, source):
    """Return an error string, or None when the source resolves."""
    path, _, anchor = source.partition("#")
    if "://" in path or path.startswith("/"):
        return f"source {source!r} must be a relative path inside the docs site, with no leading slash"
    parts = PurePosixPath(path).parts if path else ()
    if ".." in parts:
        return f"source {source!r} must not leave the docs site"
    if path.endswith(".html"):
        target = site.joinpath(*parts)
    elif not path or path.endswith("/"):
        target = site.joinpath(*parts, "index.html")
    else:
        # A directory URL without its slash only works where the host redirects; require it.
        return f"source {source!r}: a page path must end with '/' (directory URL) or '.html'"
    if not target.is_file():
        return f"source {source!r}: {target} not found in the built site"
    if anchor and anchor not in html_ids(target):
        return f"source {source!r}: no element with id {anchor!r} in {target}"
    return None


def long_quotes(text):
    """Word counts of the quotations in text that exceed the limit."""
    counts = []
    for quote_re in QUOTE_RES:
        for match in quote_re.finditer(text):
            words = len(match.group(1).split())
            if words > MAX_QUOTE_WORDS:
                counts.append(words)
    return counts


def check_item(item, index, labels, statuses, site, seen_ids):
    errors = []
    if not isinstance(item, dict):
        return [f"item {index}: not an object"]
    item_id = item.get("id") if isinstance(item.get("id"), str) and item.get("id") else f"item {index}"

    def err(message):
        errors.append(f"{item_id}: {message}")

    for field in REQUIRED_FIELDS:
        value = item.get(field)
        # source may be "" (the site root); every other field must be a non-empty string.
        if not isinstance(value, str) or (not value.strip() and field != "source"):
            err(f"missing or empty field {field!r}")
    if item_id in seen_ids:
        err("duplicate id")
    seen_ids.add(item_id)

    group = item.get("group")
    if group not in GROUPS:
        err(f"group {group!r} is not one of {', '.join(GROUPS)}")

    evidence = item.get("evidence")
    if isinstance(evidence, str) and evidence and evidence not in labels:
        err(f"evidence {evidence!r} is not a label of evidence-levels.md")
    if group == "conjecture" and evidence != "[INF]":
        err(f"a conjecture must be [INF], not {evidence!r}")

    # Hypothesis items must name their register entry; findings and conjectures that rest on a
    # register verdict may (both fields or neither), so the page cannot contradict the register.
    # Limitation: the export keeps only a row's leading status, so for a mixed cell (H3:
    # "supported for H3a …; inconclusive for H3b …") a change in the second part goes unseen.
    present = [f for f in HYPOTHESIS_FIELDS if f in item]
    if group == "hypothesis" or present:
        missing = [f for f in HYPOTHESIS_FIELDS if not isinstance(item.get(f), str) or not item.get(f)]
        for field in missing:
            if group == "hypothesis":
                err(f"hypothesis item needs field {field!r}")
            else:
                err(f"field {field!r} is required with {present[0]!r} (give both or neither)")
        if not missing:
            hyp, old = item["hypothesis"], item["status_at_writing"]
            new = statuses.get(hyp)
            if new is None:
                err(f"hypothesis {hyp} is not in the register export")
            elif new != old:
                err(f"stale status: {hyp} {old} → {new} (rewrite the item for the new status)")

    source = item.get("source")
    if isinstance(source, str):
        problem = check_source(site, source)
        if problem:
            err(problem)

    for field in TEXT_FIELDS:
        value = item.get(field)
        if isinstance(value, str):
            for words in long_quotes(value):
                err(f"{field}: quotation of {words} words (max {MAX_QUOTE_WORDS})")
    return errors


def check(content_text, labels, statuses, site):
    try:
        content = json.loads(content_text)
    except json.JSONDecodeError as exc:
        return [f"content is not valid JSON: {exc}"]
    items = content.get("items") if isinstance(content, dict) else None
    if not isinstance(items, list) or not items:
        return ["content must be an object with a non-empty 'items' list"]
    errors, seen_ids = [], set()
    for index, item in enumerate(items):
        errors.extend(check_item(item, index, labels, statuses, site, seen_ids))
    return errors


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--content", type=Path, default=DEFAULT_CONTENT, help="findings JSON")
    parser.add_argument("--site", type=Path, required=True, help="built MkDocs site directory")
    parser.add_argument("--hypotheses", type=Path, required=True, help="export of export_hypotheses.py")
    parser.add_argument("--levels", type=Path, default=DEFAULT_LEVELS, help="evidence-levels markdown")
    args = parser.parse_args(argv)

    if not args.site.is_dir():
        print(f"error: site directory {args.site} not found (build the docs first)", file=sys.stderr)
        return 1
    try:
        labels = parse_levels(args.levels.read_text(encoding="utf-8"))
        export = json.loads(args.hypotheses.read_text(encoding="utf-8"))
        statuses = {h["id"]: h["status"] for h in export["hypotheses"]}
        content_text = args.content.read_text(encoding="utf-8")
    except (OSError, json.JSONDecodeError, KeyError, TypeError) as exc:
        print(f"error: cannot read the inputs: {exc}", file=sys.stderr)
        return 1
    if not labels:
        print(f"error: no evidence labels found in {args.levels}", file=sys.stderr)
        return 1

    errors = check(content_text, labels, statuses, args.site)
    for message in errors:
        print(f"error: {message}", file=sys.stderr)
    if errors:
        print(f"{len(errors)} problem(s) in {args.content}", file=sys.stderr)
        return 1
    print(f"ok: {args.content.name} passes all checks")
    return 0


if __name__ == "__main__":
    sys.exit(main())
