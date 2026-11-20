"""Tests for check_findings.py (run with: env -u VIRTUAL_ENV uv run --no-project --with pytest pytest scripts/web)."""

import copy
import importlib.util
import json
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent / "check_findings.py"
spec = importlib.util.spec_from_file_location("check_findings", SCRIPT)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)

LEVELS = """# Evidence levels

## Evidence labels

| Label | Meaning |
|---|---|
| `[PR-FT]` | Peer-reviewed, full text |
| `[DATA]` | Direct query of a database |
| `[INF]` | Our own inference |

## Scope tags

| Tag | Meaning |
|---|---|
| `LAC` | Lactarius |
"""

M2_HTML = """<!doctype html><html><body>
<h1 id="m2-m1-with-station-rain-leaner">M2</h1>
<h2 id="xema-rain-data">XEMA rain</h2>
</body></html>
"""

TESTS_HTML = """<!doctype html><html><body>
<h3 id="h5-data">H5</h3>
</body></html>
"""

VALID_ITEMS = [
    {
        "id": "h5-later-peak-coast",
        "group": "hypothesis",
        "hypothesis": "H5",
        "status_at_writing": "supported",
        "title": "El pic arriba més tard a la costa",
        "body": "A les zones baixes i costaneres el pic arriba unes 5,5 setmanes més tard.",
        "for_you": "Vés a la costa més tard que a la muntanya.",
        "evidence": "[DATA]",
        "source": "modeling/hypothesis-tests/#h5-data",
    },
    {
        "id": "station-rain",
        "group": "finding",
        "title": "La pluja de les estacions",
        "body": "La pluja mesurada a les estacions «ajuda una mica» el model.",
        "for_you": "Mira la pluja de l'estació més propera.",
        "evidence": "[DATA]",
        "source": "modeling/m2/#xema-rain-data",
    },
    {
        "id": "dry-sunny-after-rain",
        "group": "conjecture",
        "title": "Sol després de la pluja",
        "body": "Potser el temps sec i clar després de la pluja afavoreix els rovellons.",
        "for_you": "Potser val la pena sortir els dies clars després d'una bona pluja.",
        "evidence": "[INF]",
        "source": "modeling/m2/",
    },
]


def make_fixture(tmp_path, items=None, statuses=None):
    """Write a small site, a hypotheses export, a levels file and the content; return argv."""
    site = tmp_path / "site"
    (site / "modeling" / "m2").mkdir(parents=True)
    (site / "modeling" / "hypothesis-tests").mkdir(parents=True)
    (site / "modeling" / "m2" / "index.html").write_text(M2_HTML, encoding="utf-8")
    (site / "modeling" / "hypothesis-tests" / "index.html").write_text(TESTS_HTML, encoding="utf-8")
    (site / "index.html").write_text("<html><body><h1 id='home'>Home</h1></body></html>", encoding="utf-8")
    (site / "404.html").write_text("<html><body><h1 id='nf'>404</h1></body></html>", encoding="utf-8")

    statuses = statuses or {"H5": "supported", "H14": "not-supported"}
    hypotheses = tmp_path / "hypotheses.json"
    hypotheses.write_text(
        json.dumps(
            {
                "source": "docs/modeling/hypotheses.md",
                "hypotheses": [{"id": k, "status": v, "status_text": v, "anchor": "x"} for k, v in statuses.items()],
            }
        ),
        encoding="utf-8",
    )
    levels = tmp_path / "evidence-levels.md"
    levels.write_text(LEVELS, encoding="utf-8")

    content = tmp_path / "findings.ca.json"
    if isinstance(items, str):
        content.write_text(items, encoding="utf-8")
    else:
        payload = {"items": copy.deepcopy(VALID_ITEMS) if items is None else items}
        content.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    return [
        "--content", str(content),
        "--site", str(site),
        "--hypotheses", str(hypotheses),
        "--levels", str(levels),
    ]


def items_with(index, **changes):
    items = copy.deepcopy(VALID_ITEMS)
    for key, value in changes.items():
        if value is None:
            items[index].pop(key, None)
        else:
            items[index][key] = value
    return items


def run(argv, capsys):
    code = module.main(argv)
    captured = capsys.readouterr()
    return code, captured.err


def test_check_passes_on_valid_content(tmp_path, capsys):
    code, err = run(make_fixture(tmp_path), capsys)
    assert code == 0, err
    assert err == ""


def test_check_fails_on_stale_status(tmp_path, capsys):
    items = items_with(0, status_at_writing="inconclusive")
    code, err = run(make_fixture(tmp_path, items), capsys)
    assert code == 1
    assert "stale status" in err
    assert "h5-later-peak-coast" in err
    assert "H5 inconclusive → supported" in err


def test_check_fails_on_missing_anchor(tmp_path, capsys):
    items = items_with(1, source="modeling/m2/#renamed-heading")
    code, err = run(make_fixture(tmp_path, items), capsys)
    assert code == 1
    assert "station-rain" in err
    assert "renamed-heading" in err


def test_conjecture_must_be_inf(tmp_path, capsys):
    items = items_with(2, evidence="[DATA]")
    code, err = run(make_fixture(tmp_path, items), capsys)
    assert code == 1
    assert "dry-sunny-after-rain" in err
    assert "[INF]" in err


def test_check_fails_on_bad_group(tmp_path, capsys):
    items = items_with(1, group="result")
    code, err = run(make_fixture(tmp_path, items), capsys)
    assert code == 1
    assert "station-rain" in err
    assert "group" in err


def test_check_fails_on_unknown_label(tmp_path, capsys):
    items = items_with(1, evidence="[PR-ABS]")  # a real label, but absent from the fixture's levels file
    code, err = run(make_fixture(tmp_path, items), capsys)
    assert code == 1
    assert "station-rain" in err
    assert "[PR-ABS]" in err


def test_scope_tags_are_not_labels(tmp_path, capsys):
    items = items_with(1, evidence="LAC")
    code, err = run(make_fixture(tmp_path, items), capsys)
    assert code == 1
    assert "LAC" in err


def test_check_fails_on_missing_file(tmp_path, capsys):
    items = items_with(1, source="modeling/m3/#xema-rain-data")
    code, err = run(make_fixture(tmp_path, items), capsys)
    assert code == 1
    assert "station-rain" in err
    assert "modeling/m3" in err


def test_source_forms_resolve(tmp_path, capsys):
    for i, source in enumerate(("", "#home", "404.html#nf", "modeling/m2/", "modeling/m2/index.html#xema-rain-data")):
        items = items_with(1, source=source)
        code, err = run(make_fixture(tmp_path / str(i), items), capsys)
        assert code == 0, (source, err)


def test_source_rejects_leading_slash_and_escape(tmp_path, capsys):
    for i, source in enumerate(("/modeling/m2/", "../modeling/m2/", "https://example.org/", "modeling/m2#xema-rain-data")):
        items = items_with(1, source=source)
        code, err = run(make_fixture(tmp_path / str(i), items), capsys)
        assert code == 1, source
        assert "station-rain" in err


def test_check_fails_on_long_quote(tmp_path, capsys):
    long_quote = "«" + " ".join(["paraula"] * 16) + "»"
    items = items_with(1, body=f"Diu {long_quote} i prou.")
    code, err = run(make_fixture(tmp_path, items), capsys)
    assert code == 1
    assert "station-rain" in err
    assert "body" in err
    assert "16" in err


def test_quote_of_fifteen_words_passes(tmp_path, capsys):
    quote = "“" + " ".join(["paraula"] * 15) + "”"
    items = items_with(1, for_you=f"Diu {quote}.")
    code, err = run(make_fixture(tmp_path, items), capsys)
    assert code == 0, err


def test_straight_double_quotes_count_as_quotation(tmp_path, capsys):
    quote = '"' + " ".join(["paraula"] * 16) + '"'
    items = items_with(0, title=quote)
    code, err = run(make_fixture(tmp_path, items), capsys)
    assert code == 1
    assert "title" in err


def test_directory_path_needs_trailing_slash(tmp_path, capsys):
    items = items_with(1, source="modeling/m2")
    code, err = run(make_fixture(tmp_path, items), capsys)
    assert code == 1
    assert "station-rain" in err
    assert "'/'" in err


def test_finding_may_carry_current_hypothesis_status(tmp_path, capsys):
    items = items_with(1, hypothesis="H5", status_at_writing="supported")
    code, err = run(make_fixture(tmp_path, items), capsys)
    assert code == 0, err


def test_check_fails_on_stale_status_of_finding(tmp_path, capsys):
    items = items_with(1, hypothesis="H5", status_at_writing="inconclusive")
    code, err = run(make_fixture(tmp_path, items), capsys)
    assert code == 1
    assert "station-rain: stale status: H5 inconclusive → supported" in err


def test_check_fails_on_stale_status_of_conjecture(tmp_path, capsys):
    items = items_with(2, hypothesis="H14", status_at_writing="supported")
    code, err = run(make_fixture(tmp_path, items), capsys)
    assert code == 1
    assert "dry-sunny-after-rain: stale status: H14 supported → not-supported" in err


def test_finding_needs_both_hypothesis_fields(tmp_path, capsys):
    items = items_with(1, hypothesis="H5")
    code, err = run(make_fixture(tmp_path, items), capsys)
    assert code == 1
    assert "station-rain" in err
    assert "status_at_writing" in err


def test_hypothesis_item_needs_its_fields(tmp_path, capsys):
    items = items_with(0, status_at_writing=None)
    code, err = run(make_fixture(tmp_path, items), capsys)
    assert code == 1
    assert "h5-later-peak-coast" in err
    assert "status_at_writing" in err


def test_hypothesis_absent_from_register(tmp_path, capsys):
    items = items_with(0, hypothesis="H99")
    code, err = run(make_fixture(tmp_path, items), capsys)
    assert code == 1
    assert "H99" in err


def test_missing_text_field_and_duplicate_id(tmp_path, capsys):
    items = items_with(1, for_you=None)
    items.append(copy.deepcopy(VALID_ITEMS[2]))
    code, err = run(make_fixture(tmp_path, items), capsys)
    assert code == 1
    assert "for_you" in err
    assert "duplicate id" in err


def test_invalid_json_fails(tmp_path, capsys):
    code, err = run(make_fixture(tmp_path, "{not json"), capsys)
    assert code == 1
    assert "JSON" in err


def test_default_levels_parse_repo_file():
    labels = module.parse_levels(module.DEFAULT_LEVELS.read_text(encoding="utf-8"))
    assert labels == {
        "[PR-FT]", "[PR-SUPP]", "[PR-ABS]", "[THESIS]", "[INST]", "[GUIDE]", "[ANEC]", "[DATA]", "[INF]",
    }
