"""The data bundle's contract (ADR-0021, spec §8): pydantic models exported as JSON Schema.

The models describe the *decompressed* content of each file of ``data/forecast/bundle/``; the
season and detail files are gzip-compressed JSON on disk (see ``bundle``). The website reads the
schemas in ``contracts/bundle/``. Array shapes (weeks x cells) are checked by
``bundle.validate``, because JSON Schema cannot express them. Every field carries a description,
so the schemas alone are enough to decode the bundle (final review M2).
"""

import json
from datetime import date, datetime
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

SCHEMA_VERSION = 1
Matrix = list[list[int]]

CELL_ORDER = "Columns follow the cell order of cells.json (index i is cells.json h3[i])."
WEEK_ORDER = "Rows follow the order of this season's weeks (season file)."


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ModelInfo(_Model):
    """The frozen M2 that produced the forecasts."""

    name: Literal["M2"] = Field(description="Model name.")
    adr: Literal["ADR-0021"] = Field(description="Decision record that chose the model.")
    pickle_sha256: str = Field(
        description="SHA-256 (hex) of the model pickle that produced the forecasts: the frozen one "
        "or, after a rebuild, the rebuilt one."
    )
    frozen_sha256: str = Field(
        description="SHA-256 (hex) of the frozen pickle named in the committed manifest; differs "
        "from pickle_sha256 only after a rebuild."
    )
    accepted_differences: bool = Field(
        description="True when a rebuilt model was accepted although its reference predictions "
        "differ from the frozen ones (by at most 0.001); false for the frozen pickle."
    )


class DataThrough(_Model):
    """The newest day of each input on the day the bundle was written."""

    xema: date = Field(description="Last day of the XEMA station rain file (rain_xema.nc).")
    era5land: date = Field(description="Last day of ERA5-Land temperature (incl. the CDS tail).")
    temperature_fill: date | None = Field(
        default=None,
        description="Last day of temperature filled from Open-Meteo (IFS HRES 9 km) after "
        "ERA5-Land's last day (ADR-0024); null when no day was filled.",
    )
    gbif_created: date = Field(
        description="Creation date of the older of the two GBIF downloads behind the counts."
    )


class ForestTile(_Model):
    """One image of the forest layer."""

    path: str = Field(description="Path of the PNG inside the bundle, e.g. forest/forest_00.png.")
    bounds: list[float] = Field(
        min_length=4,
        max_length=4,
        description="West, south, east, north edges of the image in degrees (WGS84). The image "
        "is a regular grid in Web Mercator between them.",
    )
    width: int = Field(description="Image width in pixels.")
    height: int = Field(description="Image height in pixels.")


class ForestLayer(_Model):
    """The conifer forest inside the forest cells, for colouring per week (ADR-0026)."""

    resolution_m: int = Field(description="Ground size of a pixel in metres (Web Mercator).")
    tiles: list[ForestTile] = Field(description="The images that cover the forest cells.")
    cells_sha256: str = Field(
        description="SHA-256 (hex) of cells.json's h3 list joined by newlines: the cell order "
        "the pixel values refer to."
    )


class Manifest(_Model):
    """manifest.json: what the bundle contains and how to read it."""

    schema_version: Literal[1] = Field(description="Version of this contract.")
    generated_at: datetime = Field(description="When the bundle was written (UTC).")
    run_id: str | None = Field(
        description="Id of the update run that wrote the bundle (UTC time YYYYMMDDTHHMMSSZ); null "
        "when written by a standalone `rovellons bundle`."
    )
    model: ModelInfo = Field(description="The model behind the forecasts.")
    first_week: date = Field(description="Monday of the first week in the bundle.")
    latest_week: date = Field(description="Monday of the latest week in the bundle.")
    seasons: list[int] = Field(
        description="Consecutive season years. Season S runs from August of year S to July of "
        "year S+1; each has seasons/{S}.json.gz and seasons/{S}.detail.json.gz."
    )
    band_thresholds_e4: list[int] = Field(
        min_length=4,
        max_length=4,
        description="Four non-decreasing thresholds on the e4 scale. The band of a cell-week is "
        "the number of thresholds that are <= its p_e4 (0-4).",
    )
    push_terms: list[str] = Field(
        description="The model terms coded in push, in digit order (digit k of push is term k)."
    )
    push_logit: float = Field(
        description="Logit margin of a push: a term pushes up (down) when its contribution "
        "exceeds the cell's usual value for that ISO week (training seasons) by more than this "
        "(less than minus this)."
    )
    data_through: DataThrough = Field(description="Newest day of each input.")
    gbif_dois: list[str] = Field(
        description="DOIs of the GBIF downloads used (training and counts); cite them."
    )
    aoa_threshold: float = Field(
        description="Dissimilarity-index threshold of the area of applicability; a cell-week "
        "above it is listed in outside_aoa."
    )
    live_sha256: dict[str, str] = Field(
        description="For each live week (key: its Monday, YYYY-MM-DD), the SHA-256 (hex) of its "
        "write-once live file; entries are never removed or changed."
    )
    attribution: list[str] = Field(description="Data sources and licences to show on the site.")
    forest_layer: ForestLayer | None = Field(
        default=None,
        description="The forest layer, or null when the bundle has none. Each PNG pixel holds "
        "v = R * 256 + G: 0 is no conifer forest; v > 0 is conifer forest (ICGC land-cover "
        "classes 221 and 225) inside the cell of cells.json index v - 1. The cell's forecast is "
        "one value for the whole cell; the layer only shows where its forest is.",
    )


class Cells(_Model):
    """cells.json: the forest cells, in the order every matrix of the bundle uses."""

    schema_version: Literal[1] = Field(description="Version of this contract.")
    h3: list[str] = Field(
        description="H3 resolution-7 cell ids (strings), sorted and unique; the position in this "
        "list is the cell index used by every matrix and index of the bundle. Only cells with a "
        "forest share >= 0.10 are included."
    )
    forest_share_pct: list[int] = Field(
        description="Forest share of each cell, percent rounded to an integer (0-100)."
    )
    finds_total: list[int] = Field(
        description="Rovellon (Lactarius sect. Deliciosi) observer-days per cell, summed over all "
        "seasons (newest GBIF download)."
    )
    effort_total: list[int] = Field(
        description="Fungal observer-days (all non-lichenized Fungi) per cell, summed over all "
        "seasons: the recording effort behind finds_total."
    )


class Week(_Model):
    """One week (a row of every matrix of the season)."""

    week_start: date = Field(description="Monday of the week.")
    label: Literal["training", "test", "live", "retro"] = Field(
        description="training: season <= 2022 (model fitted on it); test: 2023-2025 (held out); "
        "live: season >= 2026, computed on or before its Sunday; retro: season >= 2026, computed "
        "later."
    )
    computed_at: datetime | None = Field(
        description="When the live file of the week was written (UTC); null for training and "
        "test weeks."
    )
    evaluated_window: bool = Field(
        description="True when the week starts in September-December, the months the model was "
        "evaluated on."
    )


class Season(_Model):
    """seasons/{season}.json.gz (gzip-compressed JSON): the weekly probabilities of one season."""

    schema_version: Literal[1] = Field(description="Version of this contract.")
    season: int = Field(description="Season year S: August of S to July of S+1.")
    weeks: list[Week] = Field(description="The season's weeks, contiguous 7-day steps, in order.")
    p_e4: Matrix = Field(
        description="Weeks x cells. M2's p: the expected share of the cell-week's fungal "
        "observer-days that record a rovellon, as round(p * 10000), 0-10000. "
        + WEEK_ORDER
        + " "
        + CELL_ORDER
    )
    outside_aoa: Matrix = Field(
        description="One list per week: the sorted cell indexes (into cells.json) of the cells "
        "outside the area of applicability that week; an empty list when none."
    )
    finds: Matrix = Field(
        description="Rows [week_idx, cell_idx, n_pres, n_bg], one per cell-week with n_bg > 0, "
        "sorted by week_idx then cell_idx; week_idx indexes weeks, cell_idx indexes cells.json, "
        "n_pres = rovellon observer-days, n_bg = fungal observer-days (n_pres <= n_bg)."
    )


class SeasonDetail(_Model):
    """seasons/{season}.detail.json.gz (gzip-compressed JSON): interval, pushes and rain."""

    schema_version: Literal[1] = Field(description="Version of this contract.")
    season: int = Field(description="Season year S, as in the season file.")
    lo_e4: Matrix = Field(
        description="Weeks x cells. Lower end of the 95% confidence interval of p, as "
        "floor(p_lo * 10000); lo_e4 <= p_e4. " + WEEK_ORDER + " " + CELL_ORDER
    )
    hi_e4: Matrix = Field(
        description="Weeks x cells. Upper end of the 95% confidence interval of p, as "
        "ceil(p_hi * 10000); p_e4 <= hi_e4. " + WEEK_ORDER + " " + CELL_ORDER
    )
    push: Matrix = Field(
        description="Weeks x cells, 0-80. Base-3 code of the pushes: digit k (least significant "
        "first, k in push_terms order) is s_k + 1, where s_k = -1 (term pushes down), 0 (usual) "
        "or +1 (pushes up); 40 means no push. " + WEEK_ORDER + " " + CELL_ORDER
    )
    p28_mm: Matrix = Field(
        description="Weeks x cells. Station (XEMA) rain over the 28 days ending on the Sunday "
        "before the week, rounded to whole mm. " + WEEK_ORDER + " " + CELL_ORDER
    )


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
