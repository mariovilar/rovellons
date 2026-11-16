"""The data bundle's contract (ADR-0021, spec §8): pydantic models exported as JSON Schema.

The models describe the *decompressed* content of each file of ``data/forecast/bundle/``; the
season and detail files are gzip-compressed JSON on disk (see ``bundle``). The website reads the
schemas in ``contracts/bundle/``. Array shapes (weeks x cells) are checked by
``bundle.validate``, because JSON Schema cannot express them.
"""

import json
from datetime import date, datetime
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

SCHEMA_VERSION = 1
Matrix = list[list[int]]


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ModelInfo(_Model):
    name: Literal["M2"]
    adr: Literal["ADR-0021"]
    pickle_sha256: str
    frozen_sha256: str
    accepted_differences: bool


class DataThrough(_Model):
    xema: date
    era5land: date
    gbif_created: date


class Manifest(_Model):
    schema_version: Literal[1]
    generated_at: datetime
    run_id: str | None
    model: ModelInfo
    first_week: date
    latest_week: date
    seasons: list[int]
    band_thresholds_e4: list[int] = Field(min_length=4, max_length=4)
    push_terms: list[str]
    push_logit: float
    data_through: DataThrough
    gbif_dois: list[str]
    aoa_threshold: float
    live_sha256: dict[str, str]
    attribution: list[str]


class Cells(_Model):
    schema_version: Literal[1]
    h3: list[str]
    forest_share_pct: list[int]
    finds_total: list[int]
    effort_total: list[int]


class Week(_Model):
    week_start: date
    label: Literal["training", "test", "live", "retro"]
    computed_at: datetime | None
    evaluated_window: bool


class Season(_Model):
    schema_version: Literal[1]
    season: int
    weeks: list[Week]
    p_e4: Matrix
    outside_aoa: Matrix
    finds: Matrix


class SeasonDetail(_Model):
    schema_version: Literal[1]
    season: int
    lo_e4: Matrix
    hi_e4: Matrix
    push: Matrix
    p28_mm: Matrix


SCHEMAS = {
    "manifest": Manifest,
    "cells": Cells,
    "season": Season,
    "season_detail": SeasonDetail,
}


def export_schemas(out_dir: Path) -> list[Path]:
    """Write ``<name>.schema.json`` for each model; deterministic (sorted keys, 2-space indent)."""
    out_dir.mkdir(parents=True, exist_ok=True)
    written = []
    for name, model in SCHEMAS.items():
        path = out_dir / f"{name}.schema.json"
        text = json.dumps(model.model_json_schema(), indent=2, sort_keys=True) + "\n"
        path.write_text(text)
        written.append(path)
    return written
