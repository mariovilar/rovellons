"""ICGC land-cover map of Catalonia (*Mapa de cobertes del sòl*, v1r0), edition 2024 (ADR-0025).

One GeoTIFF from the ICGC datacloud, no login: 1 m pixels in ETRS89 / UTM 31N (EPSG:25831),
LZW-compressed 256 px tiles, 0 = no data; it covers Catalonia only. CC BY 4.0, Institut
Cartogràfic i Geològic de Catalunya. 1,786,008,665 bytes, SHA-256 ``6eb0eeb8…16598``
(2026-11-29) [DATA].

It is a palette image: pixel values are 1–41, not the legend codes. Classes are found by their
colour in the file's colour map, using the RGB the specification gives each class (Annex A)
[INST]; ``landcover.class_values`` does it and stops if a colour is missing.

As for ``mvba``, the server publishes no checksum: the download is streamed to ``.part``, its
length checked against ``Content-Length``, and renamed; an existing file of the published
length is kept. ``landcover.build`` deletes it once its products are written (ADR-0025
decision 2).
"""

from pathlib import Path

import requests

from rovellons import paths

EDITION = "2024"
URL = f"https://datacloud.icgc.cat/datacloud/cobertes-sol/tif_unzip/cobertes-sol-v1r0-{EDITION}.tif"
CRS = "EPSG:25831"
NODATA = 0
OUT = f"cobertes-sol-v1r0-{EDITION}.tif"
# Legend code -> RGB in the specification's Annex A (cobertes-sol-v1r0-esp-01ca-20160919.pdf).
CLASS_RGB = {
    221: (51, 204, 51),  # dense coniferous forest
    225: (25, 230, 30),  # open coniferous forest
    231: (40, 40, 40),  # burnt areas (fires of <= 4 years)
}
FOREST_CLASSES = (221, 225)


def fetch(session: requests.Session | None = None) -> Path:
    session = session or requests.Session()
    out_dir = paths.raw("icgc")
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
