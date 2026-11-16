# contracts/

The single source of truth for the data exchanged between `pipeline/` and the website: pydantic models in `pipeline/src/rovellons/contract.py`, exported as JSON Schema (and, in the website plan, generated TypeScript types), so a format change breaks the web build instead of failing silently. Design: [`docs/architecture.md`](../docs/architecture.md).

## `bundle/`

The schemas describe the **decompressed** content of the files of the data bundle (`data/forecast/bundle/`, written by `rovellons bundle`, checked by `bundle.validate`).

| File | Schema | Content |
|---|---|---|
| `manifest.json` | `manifest.schema.json` | run, model (hash of the pickle used, frozen hash, accepted differences), first and latest week, seasons, band thresholds, push terms, data dates, GBIF DOIs, AOA threshold, `live_sha256`, attribution |
| `cells.json` | `cells.schema.json` | forest cells (H3 strings, sorted), forest share (%), rovellon and fungal observer-day totals |
| `seasons/{season}.json.gz` | `season.schema.json` | weeks, `p_e4` (weeks × cells), cells outside the AOA per week, observer-day rows |
| `seasons/{season}.detail.json.gz` | `season_detail.schema.json` | `lo_e4`, `hi_e4`, `push` (0–80), `p28_mm` (weeks × cells) |

Every field of every schema has a `description`; the schemas alone are enough to decode the bundle. The rules, in short:

- Cell order is that of `cells.json` everywhere; only cells with forest share >= 0.10 are in the bundle. A cell index is a position in `cells.json` `h3`.
- Matrices are weeks × cells: row `i` is the season file's `weeks[i]`, column `j` is cell `j`.
- `p` is M2's expected share of a cell-week's fungal observer-days that record a rovellon (the binomial share of ADR-0015), with its 95% confidence interval `p_lo`–`p_hi`.
- e4 encoding: `p_e4 = round(p·1e4)`, `lo_e4 = floor(p_lo·1e4)`, `hi_e4 = ceil(p_hi·1e4)`, clipped to 0–10000, so `lo_e4 <= p_e4 <= hi_e4`.
- Band of a cell-week = the number of `band_thresholds_e4` that are <= its `p_e4` (0–4). Thresholds come from `pipeline/frozen/m2/bands.json` (`rovellons freeze bands`, run once).
- `outside_aoa[i]`: the sorted cell indexes outside the area of applicability in week `i` (empty when none).
- `finds`: rows `[week_idx, cell_idx, n_pres, n_bg]`, one per cell-week with fungal effort (`n_bg > 0`), sorted by week then cell; `n_pres` = rovellon observer-days, `n_bg` = fungal observer-days. Cell-weeks without a row had no effort.
- `push`: base 3, least significant digit first; digit `k` (term `push_terms[k]`) is `s + 1` with `s` = −1 (the term pulls the week below the cell's usual value for that ISO week), 0 or +1 (above), by more than `push_logit` on the logit scale. `40` = no push; for example `41` = only `push_terms[0]` pushes up.
- `p28_mm`: XEMA station rain over the 28 days ending on the Sunday before the week, rounded to whole mm.
- `live_sha256`: one entry per live week (its Monday); entries are only ever added, never removed or changed (the live archive is write-once; `rovellons update` blocks otherwise).
- `model.pickle_sha256` is the pickle that produced the forecasts; it differs from `model.frozen_sha256` only after a `rovellons rebuild`, and `model.accepted_differences` says whether that rebuild was accepted with reference differences.
- Season and detail files are compact JSON compressed with gzip (level 9, `mtime=0`; same content, same bytes). Browsers read them with `DecompressionStream("gzip")`.
- Budgets: 50,000,000 bytes for the whole bundle and 1,000,000 bytes per season or detail file, on disk.

Regenerate the schemas after changing a model: `env -u VIRTUAL_ENV uv run --project pipeline rovellons contract export`. A test fails when the committed files differ from the models.
