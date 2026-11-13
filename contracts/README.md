# contracts/

The single source of truth for the data exchanged between `pipeline/` and the website: pydantic models in `pipeline/src/rovellons/contract.py`, exported as JSON Schema (and, in the website plan, generated TypeScript types), so a format change breaks the web build instead of failing silently. Design: [`docs/architecture.md`](../docs/architecture.md).

## `bundle/`

The schemas describe the **decompressed** content of the files of the data bundle (`data/forecast/bundle/`, written by `rovellons bundle`, checked by `bundle.validate`).

| File | Schema | Content |
|---|---|---|
| `manifest.json` | `manifest.schema.json` | run, model hash, first and latest week, seasons, band thresholds, push terms, data dates, GBIF DOIs, AOA threshold, `live_sha256`, attribution |
| `cells.json` | `cells.schema.json` | forest cells (H3 strings, sorted), forest share (%), rovellon and fungal observer-day totals |
| `seasons/{season}.json.gz` | `season.schema.json` | weeks, `p_e4` (weeks × cells), cells outside the AOA per week, observer-day rows |
| `seasons/{season}.detail.json.gz` | `season_detail.schema.json` | `lo_e4`, `hi_e4`, `push` (0–80), `p28_mm` (weeks × cells) |

- Cell order is that of `cells.json` everywhere; only cells with forest share >= 0.10 are in the bundle.
- e4 encoding: `p_e4 = round(p·1e4)`, `lo_e4 = floor(p_lo·1e4)`, `hi_e4 = ceil(p_hi·1e4)`, clipped to 0–10000, so `lo_e4 <= p_e4 <= hi_e4`.
- Band of a cell-week = the number of `band_thresholds_e4` that are <= its `p_e4` (0–4). Thresholds come from `pipeline/frozen/m2/bands.json` (`rovellons freeze bands`, run once).
- Season and detail files are compact JSON compressed with gzip (level 9, `mtime=0`; same content, same bytes). Browsers read them with `DecompressionStream("gzip")`.
- Budgets: 50,000,000 bytes for the whole bundle and 1,000,000 bytes per season or detail file, on disk.

Regenerate the schemas after changing a model: `env -u VIRTUAL_ENV uv run --project pipeline rovellons contract export`. A test fails when the committed files differ from the models.
