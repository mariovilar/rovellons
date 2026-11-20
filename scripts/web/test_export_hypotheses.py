"""Tests for export_hypotheses.py (run with: env -u VIRTUAL_ENV uv run --no-project --with pytest pytest scripts/web)."""

import importlib.util
import json
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parent / "export_hypotheses.py"
spec = importlib.util.spec_from_file_location("export_hypotheses", SCRIPT)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)

HEADER = """# Hypothesis register

| ID | Statement | Origin and current evidence | Why it is new | Status | Test plan |
|---|---|---|---|---|---|
"""


def write_register(tmp_path, rows):
    path = tmp_path / "hypotheses.md"
    path.write_text(HEADER + "\n".join(rows) + "\n", encoding="utf-8")
    return path


def run_export(tmp_path, register):
    out = tmp_path / "out" / "hypotheses.json"
    module.main(["--register", str(register), "--out", str(out)])
    return json.loads(out.read_text(encoding="utf-8"))


def test_export_reads_all_rows(tmp_path):
    out = tmp_path / "hypotheses.json"
    module.main(["--out", str(out)])
    data = json.loads(out.read_text(encoding="utf-8"))
    assert [h["id"] for h in data["hypotheses"]] == [f"H{n}" for n in range(1, 15)]
    assert all(h["status"] for h in data["hypotheses"])


def test_export_mixed_status(tmp_path):
    cell = (
        "supported for H3a (hump form of 28-day rain, optimum ≈133 mm); "
        "inconclusive for H3b ([tests](hypothesis-tests.md#h3a-data))"
    )
    register = write_register(
        tmp_path, [f"| H3 | Functional form | `[PR-FT]` | Direct comparison | {cell} | Fit forms |"]
    )
    data = run_export(tmp_path, register)
    assert data["hypotheses"][0]["id"] == "H3"
    assert data["hypotheses"][0]["status"] == "supported"
    assert data["hypotheses"][0]["status_text"] == cell


def test_export_rejects_unknown_status(tmp_path):
    register = write_register(tmp_path, ["| H7 | Basal area | src | why | maybe | test |"])
    with pytest.raises(SystemExit) as exc:
        module.main(["--register", str(register), "--out", str(tmp_path / "x.json")])
    assert exc.value.code == 1


def test_export_keeps_escaped_pipe_in_cell(tmp_path):
    register = write_register(
        tmp_path, ["| H5 | Peak \\| shift | src | why | supported (x) | test |"]
    )
    data = run_export(tmp_path, register)
    assert data["hypotheses"][0]["status_text"] == "supported (x)"
    assert data["hypotheses"][0]["status"] == "supported"
