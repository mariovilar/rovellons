#!/usr/bin/env -S -u VIRTUAL_ENV uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["duckdb==2.0.0"]
# ///
"""Run one SQL query with DuckDB over the cloud state in the private R2 bucket (read-only).

The bucket is in the EU jurisdiction, so its S3 endpoint is `<account>.eu.r2.cloudflarestorage.com`
(`R2_JURISDICTION=eu`; empty gives `<account>.r2.cloudflarestorage.com`; see
`scripts/cloud/state.sh`). DuckDB's `TYPE r2` secret always builds the non-EU endpoint, and a
bucket-scoped key gets AccessDenied there, so the secret is `TYPE s3` with an explicit `ENDPOINT`,
`REGION 'auto'` and path-style URLs, and the data is read through `s3://` paths [INF]. The secret
is temporary (in memory, never persisted) and no key is ever printed: DuckDB errors are scrubbed
before they are shown.

Environment: R2_ACCOUNT_ID, R2_BUCKET, R2_RO_ACCESS_KEY_ID, R2_RO_SECRET_ACCESS_KEY, and
optionally R2_JURISDICTION ('' or 'eu'). A missing one exits 2 naming the variable.

Views (see docs/data/cloud-store.md); the band of a cell-week is the number of `band_thresholds`
that are <= round(p * 10000):
    hindcast         state/forecast/hindcast/*.parquet (one file per season), hive partitioning on
    live             state/forecast/live/*.parquet (one file per week; has `computed_at`, `label`,
                     `temp_filled_days`, `temp_fill_source` from 2026-12-01)
    weekly           state/processed/h3r7_week.parquet (the H3 x ISO-week table)
    forest_cells     the bundle's cells.json as rows: `cell` (UBIGINT), `h3`, `forest_share_pct`,
                     `finds_total`, `effort_total`; only the forest cells (share >= 10%)
    band_thresholds  the four thresholds of the bundle's manifest.json (`threshold_e4`)

Usage:
    ./scripts/stats/query.py "SELECT count(*) FROM hindcast" [--csv]
"""

import argparse
import os
import sys
from typing import NoReturn

REQUIRED = ("R2_ACCOUNT_ID", "R2_BUCKET", "R2_RO_ACCESS_KEY_ID", "R2_RO_SECRET_ACCESS_KEY")
SECRET_VARS = ("R2_RO_ACCESS_KEY_ID", "R2_RO_SECRET_ACCESS_KEY")
HOSTS = {"": "{account}.r2.cloudflarestorage.com", "eu": "{account}.eu.r2.cloudflarestorage.com"}


def fail(message: str, code: int = 2) -> NoReturn:
    print(f"query: {message}", file=sys.stderr)
    raise SystemExit(code)


def scrub(text: str, secrets: list[str]) -> str:
    """Replace every secret string in `text`, also in its SQL-quoted form (quotes doubled)."""
    for secret in secrets:
        if secret:
            text = text.replace(secret.replace("'", "''"), "***").replace(secret, "***")
    return text


def read_env() -> dict[str, str]:
    for name in REQUIRED:
        if not os.environ.get(name):
            fail(f"missing environment variable {name}")
    env = {name: os.environ[name] for name in REQUIRED}
    jurisdiction = os.environ.get("R2_JURISDICTION", "")
    if jurisdiction not in HOSTS:
        fail("R2_JURISDICTION must be empty or 'eu'")
    env["R2_JURISDICTION"] = jurisdiction
    return env


def sql_str(value: str) -> str:
    return "'" + value.replace("'", "''") + "'"


def connect(env: dict[str, str]):
    import duckdb

    con = duckdb.connect(":memory:")
    host = HOSTS[env["R2_JURISDICTION"]].format(account=env["R2_ACCOUNT_ID"])
    bucket = env["R2_BUCKET"]
    con.execute(
        f"""CREATE TEMPORARY SECRET r2ro (
            TYPE s3, PROVIDER config,
            KEY_ID {sql_str(env["R2_RO_ACCESS_KEY_ID"])},
            SECRET {sql_str(env["R2_RO_SECRET_ACCESS_KEY"])},
            ENDPOINT {sql_str(host)}, REGION 'auto', URL_STYLE 'path', USE_SSL true,
            SCOPE {sql_str(f"s3://{bucket}")})"""
    )
    base = f"s3://{bucket}/state"
    views = {
        "hindcast": (
            f"SELECT * FROM read_parquet({sql_str(base + '/forecast/hindcast/*.parquet')}, "
            "hive_partitioning = true)"
        ),
        # union_by_name: files from 2026-12-01 add temp_filled_days and temp_fill_source
        # (ADR-0024); earlier files read them as NULL.
        "live": f"SELECT * FROM read_parquet({sql_str(base + '/forecast/live/*.parquet')}, "
        "union_by_name = true)",
        "weekly": f"SELECT * FROM read_parquet({sql_str(base + '/processed/h3r7_week.parquet')})",
        "forest_cells": (
            "SELECT CAST('0x' || h3 AS UBIGINT) AS cell, h3, forest_share_pct, finds_total, "
            "effort_total FROM (SELECT unnest(h3) AS h3, unnest(forest_share_pct) AS "
            "forest_share_pct, unnest(finds_total) AS finds_total, unnest(effort_total) AS "
            f"effort_total FROM read_json({sql_str(base + '/forecast/bundle/cells.json')}))"
        ),
        "band_thresholds": (
            "SELECT unnest(band_thresholds_e4) AS threshold_e4 FROM "
            f"read_json({sql_str(base + '/forecast/bundle/manifest.json')})"
        ),
    }
    for name, select in views.items():
        con.execute(f"CREATE VIEW {name} AS {select}")
    return con


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("sql", help="the SQL to run")
    parser.add_argument("--csv", action="store_true", help="print CSV instead of a table")
    args = parser.parse_args(argv)
    env = read_env()
    secrets = [env[name] for name in SECRET_VARS]
    try:
        con = connect(env)
        relation = con.sql(args.sql)
        if relation is None:
            return 0
        if args.csv:
            import csv

            writer = csv.writer(sys.stdout)
            writer.writerow(relation.columns)
            writer.writerows(relation.fetchall())
        else:
            relation.show(max_width=250, max_rows=200)
    except Exception as exc:  # noqa: BLE001 - scrub whatever DuckDB raises
        fail(scrub(f"{type(exc).__name__}: {exc}", secrets), code=1)
    return 0


if __name__ == "__main__":
    sys.exit(main())
