#!/usr/bin/env -S -u VIRTUAL_ENV uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Decide whether the `update` workflow deploys the site: print `true` or `false`.

A deploy is needed when the run's `bundle_hash` differs from the one in `deployed.json` (the
last successful production deploy), when there is no `deployed.json` yet, or with `--force`.
Comparing with `deployed.json` rather than with the run's `changed` flag means that a deploy
that failed after the state was synced up is retried by the next run, even when that run
reports `no-change` (ADR-0022, decision 5; plan 4, Review Focus 1) [INF].

The run log must be a successful one (`status` published or no-change, non-empty
`bundle_hash`); anything else exits 1 with a message on stderr and prints nothing, `--force`
included, so a blocked or failed run can never deploy.

Usage:
    ./scripts/cloud/deploy_needed.py --run-log data/forecast/runs/<run_id>.json \\
        --deployed data/deployed.json [--force]
"""

import argparse
import json
import sys
from pathlib import Path
from typing import NoReturn

DEPLOYABLE = ("published", "no-change")


def fail(message: str) -> NoReturn:
    print(f"deploy_needed: {message}", file=sys.stderr)
    raise SystemExit(1)


def read_json(path: Path) -> dict:
    try:
        data = json.loads(path.read_text())
    except (OSError, json.JSONDecodeError) as exc:
        fail(f"cannot read {path}: {exc}")
    if not isinstance(data, dict):
        fail(f"{path} does not hold a JSON object")
    return data


def deploy_needed(run_log: dict, deployed: dict | None, force: bool) -> bool:
    """True when the run's bundle must be deployed (see the module docstring)."""
    status = run_log.get("status")
    if status not in DEPLOYABLE:
        fail(f"run {run_log.get('run_id')} has status {status!r}, not published or no-change")
    bundle_hash = run_log.get("bundle_hash")
    if not bundle_hash:
        fail(f"run {run_log.get('run_id')} has no bundle_hash")
    if force or deployed is None:
        return True
    return deployed.get("bundle_hash") != bundle_hash


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--run-log", type=Path, required=True, help="the run's log JSON")
    parser.add_argument(
        "--deployed", type=Path, required=True, help="deployed.json (may not exist yet)"
    )
    parser.add_argument("--force", action="store_true", help="deploy whatever the hashes")
    args = parser.parse_args(argv)
    run_log = read_json(args.run_log)
    deployed = read_json(args.deployed) if args.deployed.exists() else None
    print("true" if deploy_needed(run_log, deployed, args.force) else "false")
    return 0


if __name__ == "__main__":
    sys.exit(main())
