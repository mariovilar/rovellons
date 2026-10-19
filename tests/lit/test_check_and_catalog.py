"""check.py and build_catalog.py on a synthetic repo."""
from __future__ import annotations

import shutil
import subprocess
import tomllib

import pytest

import _lib
import build_catalog


def _ready(repo):
    repo.note("doe2020test", match=["doe"])
    repo.note("roe2021test", in_corpus=False, year=2021, doi="10.0000/roe")
    repo.build()


def test_clean_repo_passes(repo):
    _ready(repo)
    res = repo.run("check.py", "--strict")
    assert res.returncode == 0, res.stdout
    assert "0 errors · 0 warnings" in res.stdout


def test_catalog_outputs_and_staleness(repo):
    _ready(repo)
    manifest = tomllib.loads((repo.root / "literature/manifest.toml").read_text(encoding="utf-8"))
    entry = next(e for e in manifest["entry"] if e["key"] == "doe2020test")
    assert entry["match"] == ["doe"] and entry["in_corpus"] is True
    assert "@article{doe2020test," in (repo.root / "literature/references.bib").read_text(encoding="utf-8")
    assert "**1 sources held locally, 1 cited but not held.**" in \
        (repo.root / "docs/literature/index.md").read_text(encoding="utf-8")
    assert repo.run("build_catalog.py", "--check").returncode == 0
    repo.note("doe2020test", match=["doe"], title="Changed title")
    assert repo.run("build_catalog.py", "--check").returncode == 1
    res = repo.run("check.py")
    assert res.returncode == 1 and "manifest.toml is stale" in res.stdout


@pytest.mark.parametrize("authors, want", [
    ("Doe J., Roe R. A.", "{Doe}, J. and {Roe}, R. A."),
    ("Martínez de Aragón J., Bonet J.A.", "{Martínez de Aragón}, J. and {Bonet}, J.A."),
    ("Alday J.G. et al. (full author list not extracted)", "{Alday}, J.G. and others"),
])
def test_bib_authors(authors, want):
    assert build_catalog._bib_authors(authors) == want


def test_note_schema_errors(repo):
    _ready(repo)
    note = repo.root / "docs/literature/notes/doe2020test.md"
    note.write_text(note.read_text(encoding="utf-8").replace("scope: LAC", "scope: lactarius")
                    .replace("topics: [climate]", "topics: [climate, astrology]"), encoding="utf-8")
    repo.build()
    out = repo.run("check.py").stdout
    assert "scope='lactarius'" in out and "unknown topics ['astrology']" in out


def test_unknown_citation_is_an_error(repo):
    _ready(repo)
    (repo.root / "docs/page.md").write_text("Known [@doe2020test], unknown [@nope2020], `[@ignored]`.\n",
                                            encoding="utf-8")
    out = repo.run("check.py").stdout
    assert "cites unknown key [@nope2020]" in out and "ignored" not in out


def test_lock_hygiene(repo):
    _ready(repo)
    pdf = repo.root / "literature/pdf/doe2020test.pdf"
    pdf.write_bytes(b"%PDF synthetic")
    line = f"{_lib.sha256(pdf)}  literature/pdf/doe2020test.pdf"
    other = f"{'0' * 64}  literature/pdf/zzz.pdf"

    repo.lock.write_text(f"{line}\n{other}\n", encoding="utf-8")
    assert "WARN" not in repo.run("check.py").stdout.replace("WARN  literature/text", "")
    repo.lock.write_text(f"{other}\n{line}\n", encoding="utf-8")
    assert "not in canonical order" in repo.run("check.py").stdout
    repo.lock.write_text(f"{line}\n{line}\n", encoding="utf-8")
    assert "duplicated entries" in repo.run("check.py").stdout
    repo.lock.write_text(f"{line}\nnonsense\n", encoding="utf-8")
    res = repo.run("check.py")
    assert res.returncode == 1 and "line 2: not '<sha256>  <path>'" in res.stdout
    repo.lock.write_text(f"{'1' * 64}  literature/pdf/doe2020test.pdf\n", encoding="utf-8")
    assert "sha256 differs" in repo.run("check.py").stdout


def test_unrecorded_local_file_and_stale_text(repo):
    _ready(repo)
    pdf = repo.root / "literature/pdf/doe2020test.pdf"
    pdf.write_bytes(b"%PDF synthetic")
    out = repo.run("check.py").stdout
    assert "not recorded in literature/sha256.lock" in out and "doe2020test.md: missing" in out
    text = repo.root / "literature/text/doe2020test.md"
    text.write_text(f"---\nsource_sha256: {_lib.sha256(pdf)}\nextractor: 0\n---\n", encoding="utf-8")
    assert "made by extractor 0" in repo.run("check.py").stdout
    text.write_text(f"---\nsource_sha256: {'2' * 64}\nextractor: {_lib.EXTRACTOR_VERSION}\n---\n", encoding="utf-8")
    assert "another version of doe2020test.pdf" in repo.run("check.py").stdout


def test_strict_turns_warnings_into_failure(repo):
    _ready(repo)
    note = repo.root / "docs/literature/notes/roe2021test.md"
    note.write_text(note.read_text(encoding="utf-8").replace("**One-line takeaway.**", "Takeaway:"),
                    encoding="utf-8")
    repo.build()
    assert repo.run("check.py").returncode == 0
    assert repo.run("check.py", "--strict").returncode == 1


@pytest.mark.skipif(shutil.which("git") is None, reason="git not installed")
def test_tracked_forbidden_files_are_errors(repo):
    _ready(repo)
    (repo.root / "literature/text/doe2020test.md").write_text("third-party text\n", encoding="utf-8")
    git = ["git", "-C", str(repo.root)]
    subprocess.run(git + ["init", "-q"], check=True)
    subprocess.run(git + ["add", "-f", "literature/text/doe2020test.md", "AGENTS.md"], check=True)
    out = repo.run("check.py").stdout
    assert "git tracks a forbidden file: literature/text/doe2020test.md" in out
    assert "AGENTS.md" not in out.split("ERROR", 1)[-1]
