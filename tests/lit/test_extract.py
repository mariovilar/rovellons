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


@pytest.mark.parametrize("font, name, want", [
    ("AdvPS3FDD77", "bracketleft", "="),   # buntgen2015 "*** = p < 0.01" (not '<')
    ("AdvPS7DED", "three", "×"),           # buntgen2015 "0.25° × 0.25°" (not '°')
    ("AdvTT9dad6fe4.I", "b", "β"),         # bonet2010 "β0 + β1" (Latin-named Greek font)
    ("AdvTT9dad6fe4.I", "three", "ε"),
    ("AdvP400E46", "p", "√"),             # bonet2010 radical hook
])
def test_symbol_glyphs_checked_on_renders(font, name, want):
    out, _ = _lines([_line((font, [("x", 0, 5)]))], {(0.0, 10.0): name})
    assert out == [want]


def test_wide_hat_composes_with_the_following_letter():
    # bonet2010: the hat of "û_i" is a separate glyph named 'b' placed before the 'u'
    out, _ = _lines([_line(("AdvP400E46", [("b", 0, 5)]), ("Times", [("u", 0.6, 5), ("i", 6, 3)]))],
                    {(0.0, 10.0): "b"})
    assert out == ["ûi"]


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


# --- tables -----------------------------------------------------------------------------------------------------

TABLE_ROWS = [["Term", "Estimate", "SE"], ["b0", "-0.858", "0.120"], ["b1", "1.988", "0.031"], ["b2", "-8.313", "2.500"]]


def make_table_pdf(path, *, caption="Table 3", rules=(0, 1, -1), header_data=False):
    """One page: an optional caption, a 3-column table with horizontal rules only (Elsevier style) at the given row
    boundaries (0 = top, 1 = under the header, -1 = bottom), and a paragraph below. Synthetic, as all fixtures."""
    pymupdf = pytest.importorskip("pymupdf")
    doc = pymupdf.open()
    page = doc.new_page(width=595, height=842)
    xs, top, pitch = (60, 250, 400), 130, 14
    if caption:
        page.insert_text((60, 100), caption, fontsize=9)
        page.insert_text((60, 112), "Coefficients of the yield model.", fontsize=9)
    rows = TABLE_ROWS if not header_data else [["0.1 0.2", "3.4", "5.6"]] + TABLE_ROWS[1:]
    ys = [top + 4 + pitch * i for i in range(len(rows) + 1)]  # boundaries between printed rows
    for i in rules:
        y = ys[i] - 4
        page.draw_line((50, y), (545, y), width=0.5)
    for i, row in enumerate(rows):
        for x, cell in zip(xs, row):
            page.insert_text((x, ys[i] + pitch - 6), cell, fontsize=9)
    page.insert_text((60, ys[-1] + 40), "Body text after the table.", fontsize=10)
    doc.save(path)
    return path


def test_ruled_table_becomes_markdown_without_duplicates(tmp_path):
    stats = collections.Counter()
    md = ex.pdf_to_md(make_table_pdf(tmp_path / "t.pdf"), stats)
    assert stats["tables"] == 1
    assert "| Term | Estimate | SE |\n|---|---|---|\n| b0 | -0.858 | 0.120 |" in md
    assert "| b2 | -8.313 | 2.500 |" in md
    assert md.count("-0.858") == 1 and md.count("Estimate") == 1  # the table's text left the plain flow
    # caption before the table, body text after it
    assert md.index("Table 3") < md.index("| Term") < md.index("Body text after the table.")


@pytest.mark.parametrize("kwargs, reason", [
    ({"caption": None}, "table_rejected:no caption above"),
    ({"rules": (0, -1)}, "table_rejected:no full-width rules"),  # no rule under the header
    ({"header_data": True}, "table_rejected:data above the header rule"),
])
def test_doubtful_tables_stay_plain_text(tmp_path, kwargs, reason):
    stats = collections.Counter()
    md = ex.pdf_to_md(make_table_pdf(tmp_path / "t.pdf", **kwargs), stats)
    if stats["table_candidates"]:  # find_tables may not even propose it; either way nothing becomes a table
        assert stats[reason] == 1
    assert stats["tables"] == 0 and "|" not in md
    assert md.count("-0.858") == 1 and "-8.313" in md and "Body text after the table." in md


def test_ruleless_table_is_never_a_table(tmp_path):
    stats = collections.Counter()
    md = ex.pdf_to_md(make_table_pdf(tmp_path / "t.pdf", rules=()), stats)
    assert stats["tables"] == 0 and "|" not in md and "-0.858" in md


def test_header_rule_broken_under_column_groups_still_counts():
    rules = [(100.0, 50.0, 545.0), (115.0, 50.0, 300.0), (115.2, 308.0, 545.0), (200.0, 50.0, 545.0)]
    x0, y0, x1, y1, ys = ex._region((52, 101, 543, 199), rules)
    assert (x0, x1, y0, y1) == (50.0, 545.0, 100.0, 200.0) and len(ys) == 3


def _g(c, x, y=10.0, w=4.0):
    return ex.Glyph(c, (x, y - 8, x + w, y + 2), (x, y))


def test_table_cells_from_fixed_glyphs_and_gates():
    # units = rawdict lines; the decimal point sits in a unit of its own, as in old Elsevier PDFs
    rules = [-10.0, 8.0, 50.0]  # top, under the header, bottom
    head = [[_g("A", 0, 3), _g("B", 40, 3)]]
    body = [[_g("x", 0, 20), _g("−", 40, 20), _g("1", 44, 20), _g("5", 52, 20)], [_g(".", 48, 20)],
            [_g("y", 0, 34), _g("2", 40, 34)]]
    why = collections.Counter()
    rows = ex._build_table(head + body, rules, why)
    assert rows == [["A", "B"], ["x", "−1.5"], ["y", "2"]] and not why
    # a header that spans everything fills < half the columns: rejected
    why = collections.Counter()
    assert ex._build_table([[_g("A", 0, 3)]] + body, rules, why) is None
    assert why["header fills < half the columns"] == 1


def test_ligature_tail_keeps_word_order_in_cells():
    # MuPDF expands 'fi' into f (full width) + i (zero width at the end of the ligature)
    glyphs = [_g("f", 0, w=5), ex.Glyph("i", (5.0, 2, 5.0, 12), (5.0, 10)), _g("e", 5), _g("l", 9), _g("d", 13)]
    stats = collections.Counter()
    # route through the same normalisation find_page_tables applies to table units
    u = []
    for g in glyphs:
        if u and g.bbox[2] - g.bbox[0] <= 0.05:
            x = u[-1].bbox[0] + 0.001
            g = g._replace(bbox=(x, g.bbox[1], x, g.bbox[3]))
        u.append(g)
    assert ex._cell_text(u, 10.0) == "field" and not stats
