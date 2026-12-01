"""The data bundle the public website reads: writer, validator and content hash.

Layout of ``forecast_store.root() / "bundle"`` (models in ``contract``, copies of the schemas in
``contracts/bundle/``)::

    manifest.json  cells.json
    seasons/{season}.json.gz  seasons/{season}.detail.json.gz

Season and detail files are compact JSON compressed with gzip level 9 and ``mtime=0``, so equal
content gives equal bytes. Only forest cells are in the bundle, in ``cells.json`` order (H3 string
order). ``write`` builds in a temporary sibling directory, validates it, checks that every
``live_sha256`` entry of the previous bundle is kept with the same hash, and swaps it in at the
end, so a failed or invalid write leaves the previous bundle. ``validate`` re-reads everything
from disk. The manifest's ``model.pickle_sha256`` is the pickle that produced the store (a rebuilt
pickle differs from the committed ``frozen_sha256``).

e4 encoding: ``p_e4 = round(p*1e4)``, ``lo_e4 = floor(p_lo*1e4)``, ``hi_e4 = ceil(p_hi*1e4)``,
clipped to [0, 10000]; this keeps ``lo_e4 <= p_e4 <= hi_e4`` and a small probability is never
dropped [INF].
"""

import gzip
import hashlib
import json
import shutil
import uuid
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import numpy as np
import polars as pl
from pydantic import BaseModel, ValidationError

from rovellons import aoa, contract, forecast, forest_layer, frozen, paths, rain_arms
from rovellons import forecast_store as fs
from rovellons.ingest import era5land, gbif

BUNDLE_MAX_BYTES = 50_000_000
SEASON_MAX_GZIP_BYTES = 1_000_000
FOREST_TILE_MAX_BYTES = 500_000
E4 = 10_000
PUSH_MAX = 80
GZIP_LEVEL = 9
ATTRIBUTION = [
    "Fungal occurrences: GBIF download records, mixed licences including CC BY-NC 4.0; "
    "the download DOIs are in gbif_dois",
    "Weather: ERA5-Land reanalysis (ECMWF, Copernicus Climate Change Service), CC-BY-4.0",
    "Temperature of the newest days: Open-Meteo (https://open-meteo.com/), ECMWF IFS HRES 9 km, "
    "CC BY 4.0",
    "Rain: Servei Meteorologic de Catalunya (Meteocat), XEMA daily station data, Generalitat "
    "de Catalunya open data, Llicencia oberta d'us d'informacio - Catalunya",
    "Study area: ICGC administrative divisions, CC BY 4.0, Institut Cartografic i Geologic de "
    "Catalunya",
    "Forest basal area: ICGC-CREAF forest biophysical variables v1.1, CC BY 4.0, ICGC and CREAF",
    "Forest mask: ICGC land-cover map of Catalonia 2024, CC BY 4.0, Institut Cartografic i "
    "Geologic de Catalunya; outside Catalonia, generated using European Union's Copernicus Land "
    "Monitoring Service information (CORINE Land Cover 2018)",
]


class BandsMissing(FileNotFoundError):
    """``bands.json`` does not exist; ``write`` never computes bands."""


class ProvenanceMissing(FileNotFoundError):
    """A standalone ``write`` needs ``store_provenance.json`` to name the pickle of the store."""


class BundleInvalid(ValueError):
    """The bundle ``write`` built does not pass ``validate``; ``errors`` lists the problems."""

    def __init__(self, errors: list[str]):
        super().__init__("; ".join(errors))
        self.errors = errors


# --- encoding ---------------------------------------------------------------------------------


def _scaled(x: np.ndarray) -> np.ndarray:
    scaled = np.asarray(x, dtype=float) * E4
    if np.isnan(scaled).any():
        raise ValueError("a probability is NaN")
    return scaled


def encode_p(p: np.ndarray) -> np.ndarray:
    return np.clip(np.rint(_scaled(p)), 0, E4).astype(np.int64)


def encode(
    p: np.ndarray, p_lo: np.ndarray, p_hi: np.ndarray
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """``(p_e4, lo_e4, hi_e4)`` as integer arrays."""
    lo = np.clip(np.floor(_scaled(p_lo)), 0, E4).astype(np.int64)
    hi = np.clip(np.ceil(_scaled(p_hi)), 0, E4).astype(np.int64)
    return encode_p(p), lo, hi


# --- inputs -----------------------------------------------------------------------------------


def bundle_dir() -> Path:
    return fs.root() / "bundle"


def _table_gbif() -> dict:
    path = paths.processed() / "h3r7_week.manifest.json"
    return json.loads(path.read_text())["gbif"]


def data_through() -> dict:
    """The newest day of each input, from the data root: XEMA rain, ERA5-Land weather and the
    earlier creation date of the two GBIF downloads."""
    import pandas as pd
    import xarray as xr

    with xr.open_dataset(paths.processed() / rain_arms.XEMA_FILE, engine="h5netcdf") as ds:
        xema = pd.Timestamp(ds["date"].values[-1]).date()
    table = _table_gbif()
    created = [
        datetime.fromisoformat(gbif.latest(q, table[q]["key"])[1]["created"]).date()
        for q in ("deliciosi", "fungi")
    ]
    return {"xema": xema, "era5land": era5land.weather_end(), "gbif_created": min(created)}


_data_through = data_through  # ``write`` has a parameter of the same name


def _seasons() -> list[int]:
    directory = fs.root() / "hindcast"
    found = sorted(
        int(f.stem.removeprefix("season="))
        for f in directory.glob("season=*.parquet")
        if not f.name.startswith(".")
    )
    if not found:
        raise FileNotFoundError(f"no hindcast files in {directory}")
    if found != list(range(found[0], found[-1] + 1)):
        raise ValueError(f"hindcast seasons are not consecutive: {found}")
    return found


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def manifest_live_sha256(out_dir: Path | None = None) -> dict[str, str] | None:
    """The ``live_sha256`` of the bundle in ``out_dir`` (default ``bundle_dir()``); ``None`` when
    there is no bundle manifest yet."""
    path = (bundle_dir() if out_dir is None else out_dir) / "manifest.json"
    if not path.is_file():
        return None
    return dict(json.loads(path.read_text())["live_sha256"])


def _model_info(model: frozen.FrozenM2 | None) -> contract.ModelInfo:
    """``pickle_sha256`` is the pickle that produced the store: the loaded model's when ``update``
    passes it, else the digest in ``store_provenance.json`` (a standalone ``write``)."""
    if model is not None:
        digest, accepted = model.pickle_sha256, model.accepted_differences
    else:
        path = fs.provenance_path()
        if not path.is_file():
            raise ProvenanceMissing(
                f"{path.name} is missing: the store has no recorded model; run `rovellons update`"
            )
        digest = json.loads(path.read_text())["pickle_sha256"]
        accepted = frozen.accepted_differences(digest)
    return contract.ModelInfo(
        name="M2",
        adr="ADR-0021",
        pickle_sha256=digest,
        frozen_sha256=frozen.manifest()["pickle_sha256"],
        accepted_differences=accepted,
    )


def _dois() -> list[str]:
    dois = {q["doi"] for q in frozen.manifest()["gbif"].values() if q.get("doi")}
    dois |= {q["doi"] for q in _table_gbif().values() if q.get("doi")}
    return sorted(dois)


# --- writing ----------------------------------------------------------------------------------


def _json(model: BaseModel, indent: int | None = None) -> bytes:
    text = model.model_dump_json(indent=indent)
    return (text + "\n" if indent else text).encode()


def _gz(model: BaseModel) -> bytes:
    return gzip.compress(_json(model), GZIP_LEVEL, mtime=0)


def _matrix(df: pl.DataFrame, col: str, shape: tuple[int, int]) -> np.ndarray:
    return df[col].to_numpy().reshape(shape)


def _season_models(season: int, cells: np.ndarray) -> tuple[contract.Season, contract.SeasonDetail]:
    df = fs.read_season(season).filter(pl.col("cell").is_in(cells)).sort("week_start", "cell")
    n_cells = len(cells)
    if df.height == 0 or df.height % n_cells:
        raise ValueError(f"season {season}: {df.height} rows is not a whole number of weeks")
    shape = (df.height // n_cells, n_cells)
    if not np.array_equal(df["cell"].to_numpy().reshape(shape), np.tile(cells, (shape[0], 1))):
        raise ValueError(f"season {season}: a week lacks forest cells")
    p_e4, lo_e4, hi_e4 = encode(
        _matrix(df, "p", shape), _matrix(df, "p_lo", shape), _matrix(df, "p_hi", shape)
    )
    inside = _matrix(df, "aoa_inside", shape)
    n_bg = _matrix(df, "n_bg_obsdays", shape)
    n_pres = _matrix(df, "n_pres_obsdays", shape)
    rows = np.nonzero(n_bg > 0)
    finds = np.column_stack([rows[0], rows[1], n_pres[rows], n_bg[rows]])
    first = df.gather_every(n_cells)
    weeks = [
        contract.Week(
            week_start=r["week_start"],
            label=r["label"],
            computed_at=r["computed_at"],
            evaluated_window=fs.evaluated_window(r["week_start"]),
        )
        for r in first.iter_rows(named=True)
    ]
    season_model = contract.Season(
        schema_version=contract.SCHEMA_VERSION,
        season=season,
        weeks=weeks,
        p_e4=p_e4.tolist(),
        outside_aoa=[np.flatnonzero(~row).tolist() for row in inside],
        finds=finds.tolist(),
    )
    detail = contract.SeasonDetail(
        schema_version=contract.SCHEMA_VERSION,
        season=season,
        lo_e4=lo_e4.tolist(),
        hi_e4=hi_e4.tolist(),
        push=_matrix(df, "push", shape).astype(np.int64).tolist(),
        p28_mm=np.rint(_matrix(df, "p_28d", shape)).astype(np.int64).tolist(),
    )
    return season_model, detail


def _cells_model() -> tuple[contract.Cells, np.ndarray]:
    forest = frozen.forest_cells()
    names = forest["h3"].to_list()
    if names != sorted(names):
        raise RuntimeError("forest cells in frozen order differ from H3 string order")
    cells = forest["cell"].to_numpy()
    shares = [round(100 * s) for s in forest["forest_share"].to_list()]
    n = len(cells)
    finds, effort = np.zeros(n, dtype=np.int64), np.zeros(n, dtype=np.int64)
    for season in _seasons():
        hind = pl.read_parquet(fs.hindcast_path(season), columns=["cell", *fs.COUNTS])
        total = hind.filter(pl.col("cell").is_in(cells)).group_by("cell").sum()
        total = (
            forest.select("cell")
            .join(total, on="cell", how="left", maintain_order="left")
            .fill_null(0)
        )
        finds += total["n_pres_obsdays"].to_numpy().astype(np.int64)
        effort += total["n_bg_obsdays"].to_numpy().astype(np.int64)
    model = contract.Cells(
        schema_version=contract.SCHEMA_VERSION,
        h3=names,
        forest_share_pct=shares,
        finds_total=finds.tolist(),
        effort_total=effort.tolist(),
    )
    return model, cells


class ForestLayerStale(RuntimeError):
    """The committed forest layer was built for other forest cells."""


def _forest_layer(target: Path, names: list[str]) -> contract.ForestLayer | None:
    """Copy the committed forest layer into the bundle (ADR-0026); None when there is none."""
    meta = forest_layer.load()
    if meta is None:
        return None
    if meta["cells_sha256"] != forest_layer.cells_sha256(names):
        raise ForestLayerStale(
            "the forest layer was built for other forest cells: run `rovellons freeze forest-layer`"
        )
    (target / forest_layer.DIR).mkdir()
    tiles = []
    for tile in meta["tiles"]:
        shutil.copyfile(forest_layer.tile_path(tile["path"]), target / tile["path"])
        tiles.append(
            contract.ForestTile(
                path=tile["path"], bounds=tile["bounds"], width=tile["width"], height=tile["height"]
            )
        )
    return contract.ForestLayer(
        resolution_m=meta["resolution_m"], tiles=tiles, cells_sha256=meta["cells_sha256"]
    )


def _build(target: Path, run_id: str | None, through: dict, model: contract.ModelInfo) -> None:
    if not (frozen.frozen_dir() / "bands.json").is_file():
        raise BandsMissing("bands.json is missing: run `rovellons freeze bands` once")
    seasons = _seasons()
    cells_model, cells = _cells_model()
    target.mkdir(parents=True, exist_ok=True)
    layer = _forest_layer(target, cells_model.h3)
    (target / "seasons").mkdir(parents=True)
    weeks: list[date] = []
    for season in seasons:
        season_model, detail = _season_models(season, cells)
        weeks += [w.week_start for w in season_model.weeks]
        (target / "seasons" / f"{season}.json.gz").write_bytes(_gz(season_model))
        (target / "seasons" / f"{season}.detail.json.gz").write_bytes(_gz(detail))
    manifest = contract.Manifest(
        schema_version=contract.SCHEMA_VERSION,
        generated_at=datetime.now(UTC),
        run_id=run_id,
        model=model,
        first_week=weeks[0],
        latest_week=weeks[-1],
        seasons=seasons,
        band_thresholds_e4=frozen.bands(),
        push_terms=list(forecast.PUSH_TERMS),
        push_logit=forecast.PUSH_LOGIT,
        data_through=contract.DataThrough(**through),
        gbif_dois=_dois(),
        aoa_threshold=aoa.load().threshold,
        live_sha256={w.isoformat(): _sha256(fs.live_path(w)) for w in fs.live_weeks()},
        attribution=ATTRIBUTION,
        forest_layer=layer,
    )
    (target / "cells.json").write_bytes(_json(cells_model, indent=2))
    (target / "manifest.json").write_bytes(_json(manifest, indent=2))


def _kept_live(new_dir: Path, out_dir: Path) -> list[str]:
    """Problems when the new bundle drops or changes a ``live_sha256`` entry of the previous one
    (it may add weeks): live files are written once, so a hash never changes [INF]."""
    old = manifest_live_sha256(out_dir)
    if old is None:
        return []
    new = manifest_live_sha256(new_dir) or {}
    return [
        f"live_sha256 of week {key} is missing or changed since the previous bundle"
        for key, digest in sorted(old.items())
        if new.get(key) != digest
    ]


def write(
    out_dir: Path | None = None,
    run_id: str | None = None,
    data_through: dict | None = None,
    model: frozen.FrozenM2 | None = None,
) -> Path:
    """Write the bundle to ``out_dir`` (default ``bundle_dir()``) and return it.

    ``data_through`` defaults to ``data_through()``. ``model`` is the loaded model the store was
    predicted with (``update`` passes it); without it the pickle is the one named in
    ``store_provenance.json`` (``ProvenanceMissing`` when that file does not exist). The bundle
    is built in a temporary sibling directory, checked with ``validate`` and against the previous
    bundle's ``live_sha256`` (every entry kept with the same hash), and swapped in at the end; on
    any error, or ``BundleInvalid`` when a check fails, the previous bundle is left as it was.
    """
    out_dir = bundle_dir() if out_dir is None else out_dir
    through = _data_through() if data_through is None else data_through
    info = _model_info(model)
    out_dir.parent.mkdir(parents=True, exist_ok=True)
    tag = uuid.uuid4().hex
    tmp = out_dir.parent / f".{out_dir.name}.tmp-{tag}"
    old = out_dir.parent / f".{out_dir.name}.old-{tag}"
    try:
        _build(tmp, run_id, through, info)
        errors = validate(tmp) + _kept_live(tmp, out_dir)
        if errors:
            raise BundleInvalid(errors)
        _swap(tmp, out_dir, old)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    shutil.rmtree(old, ignore_errors=True)  # only after a successful swap
    return out_dir


def _swap(tmp: Path, out_dir: Path, old: Path) -> None:
    """Move ``tmp`` to ``out_dir``; if that fails, put the previous bundle back from ``old``.
    ``old`` is never deleted here, so a failed restore still leaves the previous bundle on disk."""
    had_old = out_dir.exists()
    if had_old:
        out_dir.rename(old)
    try:
        tmp.rename(out_dir)
    except BaseException:
        if had_old:
            old.rename(out_dir)
        raise


# --- reading and validating -------------------------------------------------------------------


def _read_gz(path: Path) -> object:
    return json.loads(gzip.decompress(path.read_bytes()))


def _as_array(m: list[list[int]], shape: tuple[int, int]) -> np.ndarray | None:
    """The matrix as an array if it has ``shape``, else ``None`` (the caller records it)."""
    if len(m) != shape[0] or any(len(r) != shape[1] for r in m):
        return None
    return np.array(m, dtype=np.int64).reshape(shape)


def _check_season(
    path: Path, detail_path: Path, season: int, n_cells: int, errors: list[str]
) -> list[date] | None:
    """Check one season's two files; returns its week starts when the main file parsed."""
    try:
        s = contract.Season.model_validate(_read_gz(path))
    except (OSError, ValueError, ValidationError) as exc:
        errors.append(f"{path.name}: cannot be read or parsed: {str(exc)[:200]}")
        s = None
    try:
        d = contract.SeasonDetail.model_validate(_read_gz(detail_path))
    except (OSError, ValueError, ValidationError) as exc:
        errors.append(f"{detail_path.name}: cannot be read or parsed: {str(exc)[:200]}")
        d = None
    n_weeks = len(s.weeks) if s else None
    p = None
    if s:
        if s.season != season:
            errors.append(f"{path.name}: season field is {s.season}")
        if not s.weeks:
            errors.append(f"{path.name}: has no weeks")
        for w in s.weeks:
            if w.week_start.year - (w.week_start.month < 8) != season:
                errors.append(f"{path.name}: week {w.week_start} is not in season {season}")
        shape = (len(s.weeks), n_cells)
        p = _as_array(s.p_e4, shape)
        if p is None:
            errors.append(f"{path.name}: p_e4 shape is not {shape}")
        elif p.min(initial=0) < 0 or p.max(initial=0) > E4:
            errors.append(f"{path.name}: p_e4 outside 0..{E4}")
        if len(s.outside_aoa) != shape[0]:
            errors.append(f"{path.name}: outside_aoa shape is not {shape[0]} weeks")
        for i, row in enumerate(s.outside_aoa):
            if row != sorted(set(row)) or (row and (row[0] < 0 or row[-1] >= n_cells)):
                errors.append(f"{path.name}: outside_aoa of week {i} is not sorted valid indexes")
        finds = [tuple(r) for r in s.finds]
        if any(len(r) != 4 for r in finds):
            errors.append(f"{path.name}: a finds row does not have 4 values")
        else:
            bad = [
                r
                for r in finds
                if not (0 <= r[0] < shape[0] and 0 <= r[1] < n_cells and r[2] >= 0 and r[3] > 0)
            ]
            if bad or finds != sorted(finds, key=lambda r: r[:2]):
                errors.append(f"{path.name}: finds rows invalid or not sorted by week, cell")
    if d:
        if d.season != season:
            errors.append(f"{detail_path.name}: season field is {d.season}")
        shape = (n_weeks, n_cells) if n_weeks is not None else (len(d.push), n_cells)
        arrays = {}
        for name in ("lo_e4", "hi_e4", "push", "p28_mm"):
            arr = _as_array(getattr(d, name), shape)
            if arr is None:
                errors.append(f"{detail_path.name}: {name} shape is not {shape}")
            arrays[name] = arr
        lo, hi, push = arrays["lo_e4"], arrays["hi_e4"], arrays["push"]
        if push is not None and (push.min(initial=0) < 0 or push.max(initial=0) > PUSH_MAX):
            errors.append(f"{detail_path.name}: push outside 0..{PUSH_MAX}")
        if lo is not None and hi is not None:
            if lo.min(initial=0) < 0 or hi.max(initial=0) > E4 or (lo > hi).any():
                errors.append(f"{detail_path.name}: lo_e4/hi_e4 outside 0 <= lo <= hi <= {E4}")
            elif s and p is not None and ((lo > p).any() or (p > hi).any()):
                errors.append(f"{path.name}: lo_e4 <= p_e4 <= hi_e4 fails")
    return [w.week_start for w in s.weeks] if s else None


def validate(bundle_dir: Path) -> list[str]:
    """Check the bundle on disk and return the problems found (empty when valid)."""
    errors: list[str] = []
    try:
        m = contract.Manifest.model_validate_json((bundle_dir / "manifest.json").read_text())
        c = contract.Cells.model_validate_json((bundle_dir / "cells.json").read_text())
    except (OSError, ValueError) as exc:  # ValidationError is a ValueError
        return [f"manifest.json or cells.json cannot be read or parsed: {str(exc)[:300]}"]
    n_cells = len(c.h3)
    if not (len(c.forest_share_pct) == len(c.finds_total) == len(c.effort_total) == n_cells):
        errors.append("cells.json: arrays differ in length")
    if c.h3 != sorted(set(c.h3)):
        errors.append("cells.json: h3 is not sorted and unique")
    if any(not 0 <= s <= 100 for s in c.forest_share_pct):
        errors.append("cells.json: forest_share_pct outside 0..100")
    t = m.band_thresholds_e4
    if any(a > b for a, b in zip(t, t[1:], strict=False)) or t[0] < 0 or t[-1] > E4:
        errors.append(f"manifest.json: band_thresholds_e4 {t} is not non-decreasing in 0..{E4}")
    if not m.seasons or m.seasons != list(range(m.seasons[0], m.seasons[-1] + 1)):
        errors.append(f"manifest.json: seasons {m.seasons} are not consecutive")

    directory = bundle_dir / "seasons"
    expected = {f"{s}{ext}" for s in m.seasons for ext in (".json.gz", ".detail.json.gz")}
    present = {f.name for f in directory.iterdir()} if directory.is_dir() else set()
    errors += [f"seasons/{name}: missing" for name in sorted(expected - present)]
    errors += [f"seasons/{name}: not in the manifest" for name in sorted(present - expected)]

    weeks: list[date] = []
    for season in m.seasons:
        main, detail = directory / f"{season}.json.gz", directory / f"{season}.detail.json.gz"
        if main.name in present and detail.name in present:
            got = _check_season(main, detail, season, n_cells, errors)
            weeks += got or []
    if weeks and (
        weeks[0] != m.first_week
        or weeks[-1] != m.latest_week
        or any(b - a != timedelta(days=7) for a, b in zip(weeks, weeks[1:], strict=False))
    ):
        errors.append("weeks are not contiguous 7-day steps from first_week to latest_week")

    week_set = {w.isoformat() for w in weeks}
    for key, digest in sorted(m.live_sha256.items()):
        try:
            path = fs.live_path(date.fromisoformat(key))
            ok = path.is_file() and _sha256(path) == digest
        except ValueError:
            ok = False
        if not ok:
            errors.append(f"live_sha256 of week {key} does not match the live file")
        if weeks and key not in week_set:
            errors.append(f"live_sha256 names week {key}, which is not in the bundle")

    for week in fs.live_weeks():
        if week <= m.latest_week and week.isoformat() not in m.live_sha256:
            errors.append(f"live_sha256 lacks the live week {week}")

    if m.forest_layer is not None:
        layer = m.forest_layer
        if layer.cells_sha256 != forest_layer.cells_sha256(c.h3):
            errors.append("forest_layer: cells_sha256 does not match cells.json")
        for tile in layer.tiles:
            path = bundle_dir / tile.path
            if not path.is_file():
                errors.append(f"forest_layer: {tile.path} missing")
            elif path.stat().st_size > FOREST_TILE_MAX_BYTES:
                errors.append(
                    f"{tile.path} is {path.stat().st_size} bytes, over {FOREST_TILE_MAX_BYTES}"
                )
            elif path.read_bytes()[16:24] != tile.width.to_bytes(4, "big") + tile.height.to_bytes(
                4, "big"
            ):
                errors.append(f"forest_layer: {tile.path} is not {tile.width} x {tile.height}")

    files = [f for f in bundle_dir.rglob("*") if f.is_file()]
    total = sum(f.stat().st_size for f in files)
    if total > BUNDLE_MAX_BYTES:
        errors.append(f"bundle is {total} bytes, over {BUNDLE_MAX_BYTES}")
    for f in sorted(files):
        if f.parent == directory and f.stat().st_size > SEASON_MAX_GZIP_BYTES:
            errors.append(
                f"seasons/{f.name} is {f.stat().st_size} bytes, over {SEASON_MAX_GZIP_BYTES}"
            )
    return errors


def content_hash(bundle_dir: Path) -> str:
    """SHA-256 over every file (relative path and content), season files decompressed.

    The manifest's ``generated_at``, ``run_id`` and ``data_through`` are blanked: the dates of the
    inputs are metadata, not forecast content, so a day on which only an input file grew gives the
    same hash (design §5.5: no new week and no new finds is no change) [INF]. Any change of a
    forecast value, label, find, mask, live file hash or other manifest field changes the hash.
    """
    digest = hashlib.sha256()
    for f in sorted(p for p in bundle_dir.rglob("*") if p.is_file()):
        rel = f.relative_to(bundle_dir).as_posix()
        if rel == "manifest.json":
            blank = {"generated_at": "", "run_id": "", "data_through": ""}
            obj = json.loads(f.read_text()) | blank
            data = json.dumps(obj, sort_keys=True, separators=(",", ":")).encode()
        elif rel.endswith(".gz"):
            data = gzip.decompress(f.read_bytes())
        else:
            data = f.read_bytes()
        digest.update(rel.encode() + b"\0" + hashlib.sha256(data).digest())
    return digest.hexdigest()
