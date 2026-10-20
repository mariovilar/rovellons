"""extract.py: glyph fixes, accent composition, reading order, DOCX, and the CLI on a synthetic repo."""
from __future__ import annotations

import collections
import re

import pytest

import extract as ex
from conftest import make_pdf


def _line(*spans):
    """rawdict line from (font, [(char, x, width)]) spans; all on baseline y=10."""
    return {"spans": [{"font": font, "chars": [{"c": c, "origin": (x, 10.0), "bbox": (x, 0.0, x + w, 12.0)}
                                               for c, x, w in chars]} for font, chars in spans]}


def _lines(rawlines, names=None):
    stats = collections.Counter()
    out = ex.page_lines({"blocks": [{"lines": rawlines}]}, names or {}, stats)
    return out, stats


def test_minus_sign_restored_from_glyph_name():
    out, stats = _lines([_line(("AdvP4C4E74", [("\x02", 0, 5)]), ("Times", [("0", 5, 5), (".", 10, 2), ("8", 12, 5)]))],
                        {(0.0, 10.0): "C0"})
    assert out == ["−0.8"]
    assert stats["glyphs_fixed"] == 1


def test_same_code_means_different_glyphs_in_different_papers():
    # the glyph name decides, not the code: \x02 is a minus in one paper and a dot in another
    a, _ = _lines([_line(("AdvP4C4E74", [("\x02", 0, 5)]))], {(0.0, 10.0): "C0"})
    b, _ = _lines([_line(("AdvP4C4E74", [("\x02", 0, 5)]))], {(0.0, 10.0): "C1"})
    assert (a, b) == (["−"], ["·"])


def test_unmapped_control_code_is_visible_never_a_space():
    out, stats = _lines([_line(("AdvP4C4E74", [("\x07", 0, 5), ("1", 5, 5)]))])
    assert out == ["�1"]
    assert stats["unmapped_glyphs"] == 1


def test_printable_wrong_letters_are_fixed():
    out, _ = _lines([_line(("AdvP4C4E74", [("ð", 0, 3), ("þ", 3, 5), ("Þ", 8, 3), ("¼", 11, 5)]))],
                    {(0.0, 10.0): "eth", (3.0, 10.0): "thorn", (8.0, 10.0): "Thorn", (11.0, 10.0): "onequarter"})
    assert out == ["(+)="]


def test_decimal_point_in_math_italic_font():
    out, _ = _lines([_line(("AdvP4C4E51", [("0", 0, 5), (":", 5, 2), ("4", 7, 5)]))], {(5.0, 10.0): "colon"})
    assert out == ["0.4"]


def test_floating_accent_composes_with_following_letter():
    out, stats = _lines([_line(("Text", [("J", 0, 5), ("o", 5, 5), ("s", 10, 5)]),
                               ("AdvP4C4E59", [("\x02", 15, 5)]),
                               ("Text", [("e", 15, 5)]))],
                        {(15.0, 10.0): "C19"})
    assert out == ["José"]
    assert stats["accents_composed"] == 1


def test_cedilla_drawn_over_preceding_letter_composes_backwards():
    # the cedilla glyph comes after its 'c' in the stream, at the same origin (overstrike)
    out, stats = _lines([_line(("Text", [("r", 0, 3), ("c", 3, 3)]),
                               ("AdvSPSASORT", [("\x01", 3.01, 3)]),
                               ("Text", [("a", 6, 3), ("i", 9, 2)]))],
                        {(3.01, 10.0): "C223"})
    assert out == ["rçai"]
    assert stats["accents_composed"] == 1 and stats["unmapped_glyphs"] == 0


def test_floating_accent_away_from_previous_letter_still_waits_for_the_next():
    # an accent 1.3 pt after the previous origin is not an overstrike: it belongs to the following letter
    out, _ = _lines([_line(("Text", [("s", 0, 1.3)]), ("AdvP4C4E59", [("\x02", 1.3, 0)]),
                           ("Text", [("e", 1.3, 3)]))],
                    {(1.3, 10.0): "C19"})
    assert out == ["sé"]


def test_period_in_accent_font_passes_through():
    out, stats = _lines([_line(("AdvP4C4E59", [(".", 0, 2), (" ", 2, 1), (".", 3, 2)]))],
                        {(0.0, 10.0): "period", (3.0, 10.0): "period"})
    assert out == [". ."] and not stats


def test_tex_spacing_accent_composes_only_with_a_letter():
    out, _ = _lines([_line(("TeX_CM_Roman", [("´", 0, 3)]), ("Times", [("a", 0, 5), ("x", 5, 5)])),
                     _line(("TeX_CM_Roman", [("´", 0, 3)]), ("Times", [("1", 3, 5)]))])
    assert out == ["áx", "´1"]


def test_symbol_font_private_use_codes():
    out, _ = _lines([_line(("SymbolMT", [("", 0, 5), ("", 5, 5), ("", 10, 5), ("", 15, 5)]))])
    assert out == ["β=−�"]


def test_radical_overbar_and_ligature_tails_are_dropped():
    # MuPDF expands the 'ffi'-named overbar glyph into f,f,i; the tails have zero width.
    chars = [("q", 0, 5), ("f", 5, 2), ("f", 7, 0), ("i", 7, 0), ("f", 7, 2), ("f", 9, 0), ("i", 9, 0)]
    out, _ = _lines([_line(("AdvP4C4E46", chars), ("Times", [("G", 9, 5)]))],
                    {(0.0, 10.0): "q", (5.0, 10.0): "ffi", (7.0, 10.0): "ffi"})
    assert out == ["√G"]


def test_plain_text_untouched():
    out, stats = _lines([_line(("Times", [("f", 0, 3), ("i", 3, 3), ("\t", 6, 3), ("x", 9, 3)]))])
    assert out == ["fi\tx"] and not stats


def test_two_columns_are_not_interleaved_and_pages_are_numbered(tmp_path):
    left = [f"alpha line {i}" for i in range(6)]
    right = [f"beta line {i}" for i in range(6)]
    pdf = make_pdf(tmp_path / "two.pdf", [{"left": left, "right": right, "number": "12"},
                                          {"left": ["gamma final"], "number": "13"}])
    md = ex.pdf_to_md(pdf, collections.Counter())
    assert "<!-- pdf-page 1 | printed-page 12 -->" in md and "<!-- pdf-page 2 | printed-page 13 -->" in md
    assert not any("alpha" in ln and "beta" in ln for ln in md.splitlines())
    body = md.split("<!-- pdf-page 2")[0]
    assert body.index("alpha line 5") < body.index("beta line 0")


def test_docx_paragraphs_headings_and_tables(tmp_path):
    docx = pytest.importorskip("docx")
    doc = docx.Document()
    doc.add_heading("Table S3", level=2)
    doc.add_paragraph("Coefficients of the occurrence model.")
    table = doc.add_table(rows=2, cols=3)
    for j, v in enumerate(["Term", "Estimate", "SE"]):
        table.cell(0, j).text = v
    for j, v in enumerate(["Intercept | a", "-7.000", "1.000"]):
        table.cell(1, j).text = v
    path = tmp_path / "s.docx"
    doc.save(path)
    md = ex.docx_to_md(path)
    assert md.splitlines()[0] == "## Table S3"
    assert "| Intercept \\| a | -7.000 | 1.000 |" in md


def test_cli_extracts_versions_and_skips(repo):
    pytest.importorskip("pymupdf")
    pytest.importorskip("fontTools")
    repo.note("doe2020test")
    make_pdf(repo.root / "literature/pdf/doe2020test.pdf", [{"left": ["hello"], "number": "5"},
                                                             {"left": ["world"], "number": "6"}])
    res = repo.run("extract.py")
    assert res.returncode == 0, res.stderr
    text = (repo.root / "literature/text/doe2020test.md").read_text(encoding="utf-8")
    assert f"extractor: {ex.EXTRACTOR_VERSION}" in text and "printed-page 6" in text

    assert "unchanged 1" in repo.run("extract.py").stdout
    # an older extractor version makes the text stale
    path = repo.root / "literature/text/doe2020test.md"
    path.write_text(re.sub(r"extractor: \d+", "extractor: 0", text), encoding="utf-8")
    assert "extracted 1" in repo.run("extract.py").stdout


def test_cli_unknown_key(repo):
    repo.note("doe2020test")
    assert repo.run("extract.py", "--keys", "nope").returncode == 2
