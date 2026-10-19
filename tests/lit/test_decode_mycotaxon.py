"""decode_mycotaxon.py: glyph table, raw/text decoding and page assembly (synthetic input only)."""
from __future__ import annotations

import collections

import decode_mycotaxon as dm


def encode(text: str) -> str:
    """Inverse of the glyph table, to write test input in plain text."""
    inverse = {ch: chr(cid) for cid, ch in dm.GLYPHS.items()}
    return "".join(inverse[c] for c in text)


def test_selftest_passes():
    assert dm._selftest() == 0


def test_glyph_table_covers_all_cids_and_is_injective_for_text():
    assert set(dm.GLYPHS) == set(range(0x01, 0x68))
    printable = [c for c in dm.GLYPHS.values() if c != dm.UNKNOWN]
    assert len(printable) == len(set(printable))


def test_control_codes_f_to_k_and_d():
    # CIDs 0x08-0x0D are F-K and CID 0x20 is 'd'; MuPDF reports all of them as U+0020.
    assert dm.decode_raw("".join(chr(c) for c in range(0x08, 0x0E))) == "FGHIJK"
    assert dm.decode_raw(" ") == "d"


def test_roundtrip_of_punctuation_and_accents():
    text = 'Pérez & Verbeken (2005): 38.5–70 x 5.5 "um"; “a” — ‘b’ [50%] <1/2> ~ ¢©«°» ´ @ | _ \\ = + * ? !'
    assert dm.decode_raw(encode(text)) == text


def test_unknown_codes_become_replacement_char():
    assert dm.decode_raw("\x00\x3dĀ") == dm.UNKNOWN * 3


def _ch(c, x, y=10.0):
    return {"c": c, "origin": (x, y)}


def test_page_lines_prefers_glyph_ids_and_joins_same_baseline():
    rawdict = {"blocks": [{"lines": [
        {"spans": [{"chars": [_ch(" ", 0), _ch(" ", 5)]}]},       # 'G' 'd' both reported as U+0020
        {"spans": [{"chars": [_ch(">", 20), _ch("!", 24)]}]},     # ' e' on the same baseline, further right
        {"spans": [{"chars": [_ch("*", 0, 30.0)]}]},              # next line: 'n', no glyph id -> fallback
    ]}, {"type": 1}]}                                             # image block without lines
    gids = {(0.0, 10.0): 0x09, (5.0, 10.0): 0x20, (20.0, 10.0): 0x3E, (24.0, 10.0): 0x21}
    stats = collections.Counter()
    assert dm.page_lines(rawdict, gids, stats) == ["Gd e", "n"]
    assert stats["unmatched"] == 1


def test_page_lines_orders_pieces_by_x():
    rawdict = {"blocks": [{"lines": [
        {"spans": [{"chars": [_ch(">", 40), _ch("\u001d", 44)]}]},
        {"spans": [{"chars": [_ch("\u0003", 0)]}]},
    ]}]}
    gids = {(40.0, 10.0): 0x3E, (44.0, 10.0): 0x1D, (0.0, 10.0): 0x03}
    assert dm.page_lines(rawdict, gids, collections.Counter()) == ["A a"]


def test_text_mode_resolves_word_gaps():
    assert dm.decode_text(encode("Morphology") + " >" + encode("an") + " >" + encode("taxonomy")) \
        == "Morphology and taxonomy"


def test_quality_counts_known_words_and_odd_glyphs():
    score, odd = dm.quality("the species and � zzqx")
    assert 0.5 < score < 1.0
    assert odd[dm.UNKNOWN] == 1
