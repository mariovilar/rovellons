"""ICGC map of lithological groups of Catalonia 1:250,000, 1st edition (ADR-0020).

One zipped shapefile from the ICGC datacloud, no login, in ETRS89 / UTM 31N: 40 multipolygons,
one per lithological group, with fields ``EPI_LITO_1``, ``DESCRIPCIÓ``, ``LITO`` and
``QUIMISME`` (checked 2026-11-08) `[DATA]`. CC BY 4.0, Institut Cartogràfic i Geològic de
Catalunya. The server publishes no checksum: the length is checked against ``Content-Length``.
"""

import zipfile
from pathlib import Path

import requests

from rovellons import paths

URL = "https://datacloud.icgc.cat/datacloud/descarregues-web/bd/icgc_mgl250mv01_etrs89.zip"
ZIP = "icgc_mgl250mv01_etrs89.zip"
DIR = "mgl250"
SHP = "mgl250mv01p_etrs89"  # basename inside the zip
ENCODING = "latin1"


def fetch(session: requests.Session | None = None) -> Path:
    """Download (unless present at the published length) and unzip; returns the shapefile base."""
    session = session or requests.Session()
    out_dir = paths.raw("lithology")
    target = out_dir / ZIP
    head = session.head(URL, timeout=60, allow_redirects=True)
    head.raise_for_status()
    size = int(head.headers["Content-Length"])
    if not (target.exists() and target.stat().st_size == size):
        part = target.with_suffix(".zip.part")
        with session.get(URL, stream=True, timeout=300) as r:
            r.raise_for_status()
            with part.open("wb") as f:
                for chunk in r.iter_content(chunk_size=1 << 20):
                    f.write(chunk)
        if part.stat().st_size != size:
            got = part.stat().st_size
            part.unlink()
            raise RuntimeError(f"{ZIP}: {got} bytes, expected {size}")
        part.rename(target)
    with zipfile.ZipFile(target) as z:
        for name in z.namelist():
            if Path(name).name != name or name.startswith((".", "/")):
                raise RuntimeError(f"{ZIP}: unexpected member {name!r}")
        z.extractall(out_dir / DIR)
    return out_dir / DIR / SHP
