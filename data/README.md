# data/

Nothing under `data/` is committed except README files (enforced by `.gitignore` and pre-commit).

| Folder | Content | Notes |
|---|---|---|
| `raw/` | Untouched downloads from public sources (GBIF, Meteocat, ERA5-Land, MFE, ICGC, SoilGrids…) | Each source documented in `docs/data/sources.md` with licence and access date |
| `external/` | Third-party datasets imported as-is (e.g. `external/morera2024cora/`, CC BY 4.0) | Filled by `scripts/lit/import.py` for dataset entries |
| `interim/` | Cleaned, re-projected, joined intermediates | Reproducible from `raw/` by the pipeline |
| `processed/` | Model-ready tables (H3 cell × week) | Reproducible |
| `restricted/` | Data shared under agreement (e.g. CTFC–UdL permanent plots) | **Never** leaves this machine. Terms recorded in `docs/data/access-requests.md`; handling in `docs/adr/0006-restricted-data.md` |

Folders are created on demand by the pipeline; only this README is versioned.
