#!/usr/bin/env -S -u VIRTUAL_ENV uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Export the hypothesis register's statuses to JSON for the web build.

Reads the markdown table in docs/modeling/hypotheses.md (one row per hypothesis,
ID in column 1, status in column 5) and writes:

    {"source": "...", "hypotheses": [{"id", "status", "status_text", "anchor"}]}

status is the leading token of the status cell (open, in-progress, supported,
not-supported, inconclusive, retired); status_text keeps the whole cell, markdown
links included. A row without a known leading status token, or a register with
no hypothesis rows, exits 1.

Usage:
    ./scripts/web/export_hypotheses.py --out web/src/generated/hypotheses.json
    ./scripts/web/export_hypotheses.py --register PATH --out PATH   # fixtures/tests
"""

import argparse
import json
import re
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_REGISTER = REPO_ROOT / "docs" / "modeling" / "hypotheses.md"
SOURCE = "docs/modeling/hypotheses.md"
ANCHOR = "docs/modeling/hypotheses/#hypothesis-register"

ROW_RE = re.compile(r"^\|\s*(H\d+)\s*\|")
STATUS_RE = re.compile(r"^(open|in-progress|supported|not-supported|inconclusive|retired)\b")
UNESCAPED_PIPE_RE = re.compile(r"(?<!\\)\|")
STATUS_COLUMN = 4  # 0-based: ID, statement, origin, why, STATUS, test plan


def fail(message):
    print(message, file=sys.stderr)
    sys.exit(1)


def split_row(line):
    """Split a markdown table row on unescaped pipes; a `\\|` stays a literal pipe."""
    body = line.strip()
    body = body[1:] if body.startswith("|") else body
    body = body[:-1] if body.endswith("|") else body
    return [cell.strip().replace("\\|", "|") for cell in UNESCAPED_PIPE_RE.split(body)]


def parse_register(text):
    hypotheses = []
    for line in text.splitlines():
        if not ROW_RE.match(line):
            continue
        cells = split_row(line)
        hyp_id = cells[0]
        if len(cells) <= STATUS_COLUMN:
            fail(f"error: {hyp_id}: row has no status column")
        status_text = cells[STATUS_COLUMN]
        match = STATUS_RE.match(status_text)
        if not match:
            fail(f"error: {hyp_id}: status does not start with a known token: {status_text!r}")
        hypotheses.append(
            {"id": hyp_id, "status": match.group(1), "status_text": status_text, "anchor": ANCHOR}
        )
    if not hypotheses:
        fail("error: no hypothesis rows found in the register")
    return hypotheses


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--register", type=Path, default=DEFAULT_REGISTER, help="register markdown file")
    parser.add_argument("--out", type=Path, required=True, help="output JSON path")
    args = parser.parse_args(argv)

    hypotheses = parse_register(args.register.read_text(encoding="utf-8"))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    payload = {"source": SOURCE, "hypotheses": hypotheses}
    args.out.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
