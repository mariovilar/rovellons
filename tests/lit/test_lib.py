"""Pure helpers in scripts/lit/_lib.py."""
from __future__ import annotations

import pytest

import _lib


def test_front_matter_scalars_lists_and_body():
    meta, body = _lib.parse_front_matter(
        '---\nkey: abc2020\ntitle: "A \\"quoted\\" title"\nyear: 2020\nin_corpus: false\n'
        'topics: [soil, "a, b", climate]\nempty_list: []\n---\nBody\n')
    assert meta == {"key": "abc2020", "title": 'A "quoted" title', "year": 2020, "in_corpus": False,
                    "topics": ["soil", "a, b", "climate"], "empty_list": []}
    assert body == "Body\n"


@pytest.mark.parametrize("text", ["no front matter\n", "---\nkey abc\n---\n", '---\ntitle: "open\n---\n'])
def test_front_matter_rejects_malformed(text):
    with pytest.raises(_lib.FrontMatterError):
        _lib.parse_front_matter(text)


def test_norm_ignores_case_and_accents():
    assert _lib.norm("  Ágreda   MARTÍNEZ ") == "agreda martinez"


@pytest.mark.parametrize("lines, want", [
    (["127", "Title", "body", "body"], "127"),
    (["Title", "body", "more", "end", "", "  33  "], "33"),
    (["Title", "body", "body", "12", "body", "body", "body"], None),  # number in the middle
    (["Table 3", "0.846"], None),
])
def test_printed_page(lines, want):
    assert _lib.printed_page(lines) == want


def test_page_markers_drop_offsets_seen_once_and_keep_runs():
    # pages 1-3 offset 100, page 4 a stray table number, pages 5-6 offset 110 (missing pages before 5)
    printed = ["101", "102", "103", "7", "115", "116", None]
    markers = _lib.page_markers(printed)
    assert markers[0] == "<!-- pdf-page 1 | printed-page 101 -->"
    assert markers[3] == "<!-- pdf-page 4 -->"
    assert markers[4] == "<!-- pdf-page 5 | printed-page 115 -->"
    assert markers[6] == "<!-- pdf-page 7 -->"


def test_lock_roundtrip_is_canonical(tmp_path, monkeypatch):
    lock = tmp_path / "sha256.lock"
    monkeypatch.setattr(_lib, "LOCKFILE", lock)
    a, b = "a" * 64, "b" * 64
    lock.write_text(f"{b}  literature/pdf/z.pdf\nnot a lock line\n{a}  data/external/k/readme.txt\n"
                    f"{b}  literature/pdf/z.pdf\n", encoding="utf-8")
    assert _lib.read_lock() == {"literature/pdf/z.pdf": b, "data/external/k/readme.txt": a}
    _lib.write_lock(_lib.read_lock())
    assert lock.read_text(encoding="utf-8") == f"{a}  data/external/k/readme.txt\n{b}  literature/pdf/z.pdf\n"


def test_text_header(tmp_path):
    p = tmp_path / "t.md"
    p.write_text("---\nkey: k\nsource_sha256: " + "c" * 64 + "\nextractor: 7\n---\n\nextractor: 99\n",
                 encoding="utf-8")
    assert _lib.text_header(p) == {"source_sha256": "c" * 64, "extractor": "7"}


def test_sha256(tmp_path):
    p = tmp_path / "f.bin"
    p.write_bytes(b"abc")
    assert _lib.sha256(p) == "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"
