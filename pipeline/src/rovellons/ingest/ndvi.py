"""MODIS Terra MOD13Q1 v061 NDVI over the study cells, through NASA AppEEARS (ADR-0018).

- Layers: 16-day NDVI and pixel reliability (codes checked with AppEEARS' quality service on
  2026-11-08: 0 good, 1 marginal, 2 snow/ice, 3 cloudy; fill −1). NDVI fill is −3000 in the
  original int16 (scale 0.0001, valid −2000…10000); AppEEARS delivers it as float32.
- Area: the union of the H3 res-7 study cells (``h3r7_cell_point.parquet``), buffered by
  ``BUFFER_DEG`` and simplified by ``SIMPLIFY_DEG``. It covers every cell with ≥ 0.004° to spare,
  more than half a 250 m pixel, so no pixel centred in a cell is left out [INF]. AppEEARS fills
  pixels outside the polygon, which compress to almost nothing.
- One area task per calendar year, NetCDF4 in geographic coordinates. Task ids are kept in
  ``data/raw/ndvi/tasks.json``, so a rerun resumes: a submitted year is never submitted again
  and a downloaded year is never downloaded again. Files go to ``data/raw/ndvi/<year>/``, each
  checked against the bundle's SHA-256.
- Credentials: the owner's NASA Earthdata login in ``~/.netrc`` (``machine
  urs.earthdata.nasa.gov``). They are read in-process and never printed, logged or saved.
"""

import hashlib
import json
import netrc
import time
from datetime import date
from pathlib import Path

import h3
import polars as pl
import requests
import shapely
from shapely.geometry import Polygon, mapping
from shapely.geometry.base import BaseGeometry

from rovellons import paths

API = "https://appeears.earthdatacloud.nasa.gov/api"
EARTHDATA = "urs.earthdata.nasa.gov"
PRODUCT = "MOD13Q1.061"
NDVI = "_250m_16_days_NDVI"
RELIABILITY = "_250m_16_days_pixel_reliability"
FIRST_YEAR = 2000  # MOD13Q1 starts 2000-02-18
BUFFER_DEG, SIMPLIFY_DEG = 0.006, 0.002
POLL_SECONDS = 300


def study_polygon(cells) -> BaseGeometry:
    """Union of the cells' hexagons, buffered and simplified (lon/lat)."""
    hexes = [
        Polygon([(lon, lat) for lat, lon in h3.cell_to_boundary(h3.int_to_str(int(c)))])
        for c in cells
    ]
    return shapely.union_all(hexes).buffer(BUFFER_DEG).simplify(SIMPLIFY_DEG)


def geo(polygon: BaseGeometry) -> dict:
    """GeoJSON FeatureCollection with one feature per polygon part."""
    parts = getattr(polygon, "geoms", [polygon])
    return {
        "type": "FeatureCollection",
        "features": [{"type": "Feature", "properties": {}, "geometry": mapping(p)} for p in parts],
    }


def task_body(year: int, end: date, polygon: BaseGeometry) -> dict:
    """AppEEARS area task for ``year`` (1 January to 31 December, or to ``end``)."""
    last = min(date(year, 12, 31), end)
    return {
        "task_type": "area",
        "task_name": f"rovellons-mod13q1-{year}",
        "params": {
            "dates": [{"startDate": f"01-01-{year}", "endDate": last.strftime("%m-%d-%Y")}],
            "layers": [{"product": PRODUCT, "layer": layer} for layer in (NDVI, RELIABILITY)],
            "geo": geo(polygon),
            "output": {"format": {"type": "netcdf4"}, "projection": "geographic"},
        },
    }


def _credentials() -> tuple[str, str]:
    try:
        auth = netrc.netrc().authenticators(EARTHDATA)
    except (FileNotFoundError, netrc.NetrcParseError) as err:
        raise RuntimeError(f"~/.netrc is missing or unreadable ({type(err).__name__})") from None
    if not auth or not auth[0] or not auth[2]:
        raise RuntimeError(f"~/.netrc has no login and password for {EARTHDATA}")
    return auth[0], auth[2]


def login(session: requests.Session) -> None:
    """Get a bearer token (≈48 h) and set it on ``session``."""
    r = session.post(f"{API}/login", auth=_credentials(), headers={"Content-Length": "0"})
    if r.status_code != 200:
        raise RuntimeError(f"AppEEARS login failed: HTTP {r.status_code}")
    session.headers["Authorization"] = f"Bearer {r.json()['token']}"


def _tasks_file() -> Path:
    return paths.raw("ndvi") / "tasks.json"


def _load_tasks() -> dict:
    f = _tasks_file()
    return json.loads(f.read_text()) if f.exists() else {}


def _save_tasks(tasks: dict) -> None:
    _tasks_file().write_text(json.dumps(tasks, indent=2, sort_keys=True))


def submit(end: date, session: requests.Session | None = None) -> dict:
    """Submit one task per year from ``FIRST_YEAR`` to ``end.year`` not yet submitted."""
    session = session or requests.Session()
    cells = pl.read_parquet(paths.processed() / "h3r7_cell_point.parquet")["cell"].to_numpy()
    polygon = study_polygon(cells)
    tasks = _load_tasks()
    todo = [y for y in range(FIRST_YEAR, end.year + 1) if str(y) not in tasks]
    if todo and "Authorization" not in session.headers:
        login(session)
    for year in todo:
        body = task_body(year, end, polygon)
        r = session.post(f"{API}/task", json=body)
        if r.status_code not in (200, 202):
            raise RuntimeError(f"task {year} refused: HTTP {r.status_code} {r.text[:300]}")
        tasks[str(year)] = {
            "task_id": r.json()["task_id"],
            "end": body["params"]["dates"][0]["endDate"],
            "downloaded": False,
        }
        _save_tasks(tasks)
    return tasks


def _download(session: requests.Session, task_id: str, f: dict, dest: Path) -> Path:
    out = dest / Path(f["file_name"]).name
    if out.exists() and hashlib.sha256(out.read_bytes()).hexdigest() == f["sha256"]:
        return out
    tmp = out.with_suffix(out.suffix + ".part")
    sha = hashlib.sha256()
    with session.get(f"{API}/bundle/{task_id}/{f['file_id']}", stream=True, timeout=600) as r:
        r.raise_for_status()
        with tmp.open("wb") as fh:
            for chunk in r.iter_content(1 << 20):
                sha.update(chunk)
                fh.write(chunk)
    if sha.hexdigest() != f["sha256"]:
        tmp.unlink()
        raise RuntimeError(f"SHA-256 mismatch for {f['file_name']}")
    tmp.rename(out)
    return out


def fetch(session: requests.Session | None = None, poll: int = POLL_SECONDS) -> list[Path]:
    """Wait for the submitted tasks and download each finished bundle once."""
    session = session or requests.Session()
    if "Authorization" not in session.headers:
        login(session)
    tasks, saved = _load_tasks(), []
    while pending := [y for y, t in sorted(tasks.items()) if not t["downloaded"]]:
        for year in pending:
            task_id = tasks[year]["task_id"]
            r = session.get(f"{API}/task/{task_id}")
            if r.status_code == 403:  # token expired
                login(session)
                r = session.get(f"{API}/task/{task_id}")
            r.raise_for_status()
            status = r.json()["status"]
            if status == "error":
                raise RuntimeError(f"AppEEARS task for {year} ended in error ({task_id})")
            if status != "done":
                continue
            bundle = session.get(f"{API}/bundle/{task_id}")
            bundle.raise_for_status()
            dest = paths.raw("ndvi") / year
            dest.mkdir(exist_ok=True)
            saved += [_download(session, task_id, f, dest) for f in bundle.json()["files"]]
            tasks[year]["downloaded"] = True
            _save_tasks(tasks)
            print(f"{year}: downloaded", flush=True)
        if any(not t["downloaded"] for t in tasks.values()):
            time.sleep(poll)
    return saved
