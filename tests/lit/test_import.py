"""import.py on a synthetic repo: pattern matching, --as, lock handling."""
from __future__ import annotations

import _lib


def _src(tmp_path, name, content=b"%PDF-1.4 synthetic"):
    p = tmp_path / "downloads" / name
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(content)
    return p


def _lock_lines(repo):
    return repo.lock.read_text(encoding="utf-8").splitlines()


def test_match_copies_renames_and_hashes(repo, tmp_path):
    repo.note("smith2020test", match=["Smith_2020"])
    repo.build()
    src = _src(tmp_path, "Smith_2020_final.PDF")
    _src(tmp_path, "unrelated.pdf")
    res = repo.run("import.py", src.parent)
    assert res.returncode == 0, res.stderr
    dest = repo.root / "literature/pdf/smith2020test.pdf"
    assert dest.read_bytes() == src.read_bytes() and src.exists()
    assert _lock_lines(repo) == [f"{_lib.sha256(src)}  literature/pdf/smith2020test.pdf"]
    assert "matched 1/1" in res.stdout and "unrelated.pdf" in res.stdout
    assert "already present" in repo.run("import.py", src.parent).stdout


def test_dry_run_changes_nothing(repo, tmp_path):
    repo.note("smith2020test", match=["Smith_2020"])
    repo.build()
    src = _src(tmp_path, "Smith_2020.pdf")
    assert repo.run("import.py", src, "--dry-run").returncode == 0
    assert not (repo.root / "literature/pdf/smith2020test.pdf").exists() and not repo.lock.exists()


def test_ambiguous_match_fails(repo, tmp_path):
    repo.note("aa2020test", match=["2020"])
    repo.note("bb2020test", match=["paper"], doi="10.0000/other")
    repo.build()
    assert repo.run("import.py", _src(tmp_path, "paper2020.pdf")).returncode == 2


def test_strict_reports_missing(repo, tmp_path):
    repo.note("smith2020test", match=["Smith_2020"])
    repo.build()
    res = repo.run("import.py", _src(tmp_path, "other.pdf"), "--strict")
    assert res.returncode == 1 and "missing: smith2020test" in res.stdout


def test_as_imports_named_files_into_a_dataset(repo, tmp_path):
    repo.note("ds2024test", kind="dataset", match=["Fungal_Biomass"])
    repo.build()
    readme = _src(tmp_path, "readme.txt", b"readme")
    manifest = _src(tmp_path, "MANIFEST.TXT", b"manifest")
    res = repo.run("import.py", "--as", "ds2024test", readme, manifest)
    assert res.returncode == 0, res.stderr
    folder = repo.root / "data/external/ds2024test"
    assert (folder / "readme.txt").read_bytes() == b"readme"
    assert _lock_lines(repo) == [f"{_lib.sha256(manifest)}  data/external/ds2024test/MANIFEST.TXT",
                                 f"{_lib.sha256(readme)}  data/external/ds2024test/readme.txt"]
    # files already in place are only hashed; a hand-edited lock is rewritten canonically
    repo.lock.write_text("\n".join(reversed(_lock_lines(repo) * 2)) + "\n", encoding="utf-8")
    res = repo.run("import.py", "--as", "ds2024test", folder / "readme.txt", folder / "MANIFEST.TXT")
    assert res.stdout.count("(in place)") == 2
    assert len(_lock_lines(repo)) == 2 and _lock_lines(repo) == sorted(_lock_lines(repo), key=lambda l: l[66:])


def test_as_refuses_bad_requests(repo, tmp_path):
    repo.note("art2020test")
    repo.note("out2020test", in_corpus=False, doi="10.0000/out")
    repo.note("ds2024test", kind="dataset", doi="10.0000/ds")
    repo.build()
    a, b = _src(tmp_path, "a.pdf"), _src(tmp_path, "b.pdf")
    assert repo.run("import.py", "--as", "art2020test", a, b).returncode == 2       # two files, one article
    assert repo.run("import.py", "--as", "nope2020", a).returncode == 2             # unknown key
    assert repo.run("import.py", "--as", "out2020test", a).returncode == 2          # not in corpus
    c = _src(tmp_path / "sub", "a.pdf")
    assert repo.run("import.py", "--as", "ds2024test", a, c).returncode == 2        # name clash
    res = repo.run("import.py", "--as", "art2020test", a)
    assert res.returncode == 0 and (repo.root / "literature/pdf/art2020test.pdf").exists()


def test_different_hash_needs_force(repo, tmp_path):
    repo.note("smith2020test", match=["Smith_2020"])
    repo.build()
    repo.run("import.py", _src(tmp_path, "Smith_2020.pdf", b"v1"))
    newer = _src(tmp_path / "new", "Smith_2020.pdf", b"v2")
    assert "--force" in repo.run("import.py", newer).stderr
    repo.run("import.py", newer, "--force")
    assert (repo.root / "literature/pdf/smith2020test.pdf").read_bytes() == b"v2"
