"""ICGC–CREAF forest biophysical variables v1.1, basal area 2016–2017 (ADR-0019).

One GeoTIFF from the ICGC datacloud, no login: a 20 m grid in ETRS89 / UTM 31N (EPSG:25831),
32-bit, value 0 where there is no data. Basal area of live trees with diameter ≥ 7.5 cm, in
m²/ha (technical specification v1.1, 2023-05-02, §2.5, §3.1.1) `[INST]`. CC BY 4.0, Institut
Cartogràfic i Geològic de Catalunya and CREAF.

The server publishes no checksum. The download is streamed to ``.part``, its length checked
against ``Content-Length``, and renamed; an existing file of the published length is kept.
"""

from pathlib import Path

import requests

from rovellons import paths

URL = (
    "https://datacloud.icgc.cat/datacloud/variables-biofisiques-arbrat/tif_unzip/"
    "variables-biofisiques-arbrat-v1r1-ab-2016-2017.tif"
)
CRS = "EPSG:25831"
NODATA = 0.0
OUT = "variables-biofisiques-arbrat-v1r1-ab-2016-2017.tif"


def fetch(session: requests.Session | None = None) -> Path:
    session = session or requests.Session()
    out_dir = paths.raw("mvba")
    out_dir.mkdir(parents=True, exist_ok=True)
    target = out_dir / OUT
    head = session.head(URL, timeout=60, allow_redirects=True)
    head.raise_for_status()
    size = int(head.headers["Content-Length"])
    if target.exists() and target.stat().st_size == size:
        return target
    part = target.with_suffix(".tif.part")
    with session.get(URL, stream=True, timeout=300) as r:
        r.raise_for_status()
        with part.open("wb") as f:
            for chunk in r.iter_content(chunk_size=1 << 20):
                f.write(chunk)
    if part.stat().st_size != size:
        got = part.stat().st_size
        part.unlink()
        raise RuntimeError(f"{OUT}: {got} bytes, expected {size}")
    part.rename(target)
    return target
