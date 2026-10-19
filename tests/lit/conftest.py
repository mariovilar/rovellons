"""Fixtures for tests of scripts/lit/*.

Everything here is synthetic: notes, PDFs and DOCX files are generated inside
pytest's tmp_path. Never copy real sources or extracted texts into tests
(they are third-party copyrighted works, see docs/adr/0002).

CLI tests run the real scripts as subprocesses with ROVELLONS_ROOT pointing at
a throwaway repo tree, so they can never touch this repository.
"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[2] / "scripts" / "lit"
sys.path.insert(0, str(SCRIPTS))

NOTE = """---
key: {key}
title: "{title}"
authors: "Doe J., Roe R. A."
year: {year}
venue: "Journal of Tests 1:1–2"
doi: "{doi}"
type: {kind}
in_corpus: {in_corpus}
read: full-text
evidence: PR-FT
scope: LAC
region: "Nowhere"
topics: [climate]
access: "open"
{extra}---
# {title}

**One-line takeaway.** Synthetic note for tests.
"""


class FakeRepo:
    """A minimal repo tree with the layout the literature tools expect."""

    def __init__(self, root: Path) -> None:
        self.root = root
        for d in ("docs/literature/notes", "literature/pdf", "literature/supplements", "literature/text",
                  "data/external"):
            (root / d).mkdir(parents=True, exist_ok=True)
        (root / "AGENTS.md").write_text("# Agents\n", encoding="utf-8")
        (root / "README.md").write_text("# Readme\n", encoding="utf-8")

    @property
    def lock(self) -> Path:
        return self.root / "literature" / "sha256.lock"

    def note(self, key: str, *, kind: str = "article", in_corpus: bool = True, match: list[str] | None = None,
             doi: str | None = None, year: int = 2020, title: str | None = None, extra: str = "") -> Path:
        if match:
            extra += "match: [" + ", ".join(f'"{m}"' for m in match) + "]\n"
        path = self.root / "docs" / "literature" / "notes" / f"{key}.md"
        path.write_text(NOTE.format(key=key, title=title or f"Title of {key}", year=year, kind=kind,
                                    doi=doi or f"10.0000/{key}", in_corpus=str(in_corpus).lower(), extra=extra),
                        encoding="utf-8")
        return path

    def run(self, script: str, *args, env: dict | None = None) -> subprocess.CompletedProcess:
        full_env = {**os.environ, "ROVELLONS_ROOT": str(self.root), **(env or {})}
        return subprocess.run([sys.executable, str(SCRIPTS / script), *map(str, args)], cwd=self.root,
                              env=full_env, capture_output=True, text=True, timeout=120)

    def build(self) -> None:
        res = self.run("build_catalog.py")
        assert res.returncode == 0, res.stderr


@pytest.fixture
def repo(tmp_path: Path) -> FakeRepo:
    return FakeRepo(tmp_path / "repo")


def make_pdf(path: Path, pages: list[dict]) -> Path:
    """Write a synthetic PDF. Each page: {"left": [lines], "right": [lines], "number": "12" | None}.

    The left column is written completely before the right one, so the content
    stream (native) order is column by column while baselines are shared.
    """
    pymupdf = pytest.importorskip("pymupdf")
    doc = pymupdf.open()
    for spec in pages:
        page = doc.new_page(width=595, height=842)
        for x, key in ((50, "left"), (320, "right")):
            for i, line in enumerate(spec.get(key, [])):
                page.insert_text((x, 100 + 14 * i), line, fontsize=10)
        if spec.get("number"):
            page.insert_text((290, 800), spec["number"], fontsize=10)
    path.parent.mkdir(parents=True, exist_ok=True)
    doc.save(path)
    return path
