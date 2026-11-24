"""Tests for deploy_needed.py.

Run with: env -u VIRTUAL_ENV uv run --no-project --with pytest pytest scripts/cloud
"""

import importlib.util
import json
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parent / "deploy_needed.py"
spec = importlib.util.spec_from_file_location("deploy_needed", SCRIPT)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


def write_run_log(
    tmp_path: Path, status: str = "no-change", bundle_hash: str | None = "aaa"
) -> Path:
    path = tmp_path / "20261124T070000Z.json"
    path.write_text(json.dumps({"run_id": path.stem, "status": status, "bundle_hash": bundle_hash}))
    return path


def write_deployed(tmp_path: Path, bundle_hash: str) -> Path:
    path = tmp_path / "deployed.json"
    deployed = {
        "bundle_hash": bundle_hash,
        "vercel_url": "https://example.vercel.app",
        "deployed_at": "2026-11-23T07:20:00Z",
        "run_id": "20261123T070000Z",
    }
    path.write_text(json.dumps(deployed))
    return path


def decide(capsys, *args: str) -> str:
    assert module.main(list(args)) == 0
    return capsys.readouterr().out


def test_needed_when_hash_differs(tmp_path, capsys):
    run_log = write_run_log(tmp_path, bundle_hash="new")
    deployed = write_deployed(tmp_path, "old")
    out = decide(capsys, "--run-log", str(run_log), "--deployed", str(deployed))
    assert out == "true\n"


def test_not_needed_when_equal(tmp_path, capsys):
    run_log = write_run_log(tmp_path, bundle_hash="same")
    deployed = write_deployed(tmp_path, "same")
    out = decide(capsys, "--run-log", str(run_log), "--deployed", str(deployed))
    assert out == "false\n"


def test_needed_when_forced(tmp_path, capsys):
    run_log = write_run_log(tmp_path, bundle_hash="same")
    deployed = write_deployed(tmp_path, "same")
    out = decide(capsys, "--run-log", str(run_log), "--deployed", str(deployed), "--force")
    assert out == "true\n"


def test_needed_when_no_deployed_file(tmp_path, capsys):
    run_log = write_run_log(tmp_path, status="published", bundle_hash="first")
    out = decide(capsys, "--run-log", str(run_log), "--deployed", str(tmp_path / "deployed.json"))
    assert out == "true\n"


def test_refuses_blocked_log(tmp_path, capsys):
    run_log = write_run_log(tmp_path, status="blocked", bundle_hash=None)
    deployed = write_deployed(tmp_path, "old")
    with pytest.raises(SystemExit) as exc:
        module.main(["--run-log", str(run_log), "--deployed", str(deployed), "--force"])
    assert exc.value.code not in (0, None)
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "blocked" in captured.err


def refusal(capsys, *args: str) -> str:
    """stderr of a refused run, which must exit non-zero and print nothing on stdout."""
    with pytest.raises(SystemExit) as exc:
        module.main(list(args))
    assert exc.value.code not in (0, None)
    captured = capsys.readouterr()
    assert captured.out == ""
    return captured.err


@pytest.mark.parametrize("bundle_hash", ["", None])
def test_refuses_published_log_without_hash(tmp_path, capsys, bundle_hash):
    run_log = write_run_log(tmp_path, status="published", bundle_hash=bundle_hash)
    deployed = tmp_path / "deployed.json"
    err = refusal(capsys, "--run-log", str(run_log), "--deployed", str(deployed), "--force")
    assert "no bundle_hash" in err


@pytest.mark.parametrize(
    ("content", "message"), [("{not json", "cannot read"), ("[]", "not hold a JSON object")]
)
def test_refuses_bad_deployed_file(tmp_path, capsys, content, message):
    run_log = write_run_log(tmp_path)
    deployed = tmp_path / "deployed.json"
    deployed.write_text(content)
    err = refusal(capsys, "--run-log", str(run_log), "--deployed", str(deployed))
    assert message in err
