# H3 × ISO-week table

Definition of `data/processed/h3r7_week.parquet`, built by `rovellons build table` in `pipeline/`. Rules not fixed by an ADR were chosen by the owner on 2026-10-24; they are listed here so that code and docs can be checked against one place.

!!! note "Status"
    First built from real data on 2026-10-29 `[DATA]`: 6,455 cells × 1,555 weeks (1997-W01 to the week of 2026-10-12) = 10,037,525 rows, 47 MB (583 MB before the rows were sorted, same rows); weather to 2026-10-11 on 622 ERA5-Land land points (cell–point distance ≤ 13.5 km), no nulls in `p_7d` or `tmax_7d`. GBIF downloads doi:10.15468/dl.sv2w8y (*Deliciosi*) and doi:10.15468/dl.dgudhp (Fungi). Presences: 600 records, 371 observer-days, 352 cell-weeks in 221 cells, 309 of them (88%) in weeks starting September–November; 291 of the 352 cell-weeks fall in 2010 or later. Background: 40,144 records, 12,841 observer-days, 10,818 cell-weeks.

## Grain and size

| Item | Rule | Source |
|---|---|---|
| Spatial unit | H3 resolution 7 | [ADR-0012](../adr/0012-h3-resolution.md) (proposed) |
| Cells | Centroid inside the ICGC Catalonia polygon (1:50,000, v2r2 2026-01-20): **6,453 cells**; plus cells of kept presences in the 1 km buffer | ICGC boundary `[DATA]`; owner |
| Time unit | ISO week (Monday–Sunday), from **1997-W01** (Mon 1996-12-30) to the last week that has ended, has weather to its cutoff, and ended before both GBIF downloads were created | [ADR-0007](../adr/0007-target-and-resolution.md); owner |
| Rows | ≈6,450 cells × ≈1,550 weeks ≈ **10 M** `[INF]` | — |
| Row order | Sorted by grid point, week, cell: the weather columns of the cells sharing a point sit together and compress ≈12× better than join order, losslessly `[DATA]` | owner, 2026-10-29 |
| Engine | Polars (lazy) and Parquet; weather features computed per ERA5-Land grid point, then joined through the cell → point map | owner; [ADR-0013](../adr/0013-weather-base-source.md) |

## Response columns

Presences (*Deliciosi*) and background (target group) pass the **same** filters and the same observer rule, so their ratio is not biased by the counting method.

| Column | Meaning |
|---|---|
| `pres` | At least one kept *Deliciosi* record in the cell-week |
| `n_pres_records` | Kept *Deliciosi* records |
| `n_pres_obsdays` | Distinct (observer, day) pairs among them |
| `n_bg_records`, `n_bg_obsdays` | Same for all Fungi **except lichenized classes** (Arthoniomycetes, Candelariomycetes, Coniocybomycetes, Lecanoromycetes, Lichinomycetes) |
| `n_bg_incl_lichens_records`, `n_bg_incl_lichens_obsdays` | Same for all Fungi; sensitivity only |

### Record filters (in order)

| Step | Rule |
|---|---|
| Server side (GBIF predicate) | Taxon keys; inside a simplified polygon (Catalonia + 2 km, simplified at 500 m, so it contains the local clip area); has coordinates; no geospatial issue; status PRESENT |
| Basis of record | `MATERIAL_SAMPLE` dropped: DNA sequences (EUKARYOME, Tara Oceans, INSDC, iBOL…) measure lab or marine sampling, not field effort. In the downloads of 2026-10-28 this removed 1,977 kept background records and no *Deliciosi* record `[DATA]` (owner, 2026-10-28) |
| Location | Inside Catalonia + **1 km** buffer (ETRS89 / UTM 31N), so grid-centroid records that fall in the sea are kept |
| Date | **Day-level** `eventDate`: one calendar day (a time part is ignored; an interval counts only if both ends are the same day) |
| Period | 1997-01-01 to the last day of the last table week |
| Uncertainty | ≤ 1,414 m (≈ one res-7 edge), or missing |
| Missing uncertainty | Coordinates on a **10 km** UTM 31N square centre (ETRS89 or ED50, ±25 m): dropped. On a **1 km** centre: kept, flagged |
| Duplicate `occurrenceID` | Records repeating a non-empty `occurrenceID` dropped (first kept) |
| Cross-dataset copies | Same taxon key, coordinates, day and `recordedBy` published by **different** datasets: only one dataset's records kept (the one holding the lowest `gbifID`) |

Taxa: the pine-associated species of sect. *Deliciosi* under [ADR-0007](../adr/0007-target-and-resolution.md): *L. deliciosus*, *L. sanguifluus*, *L. semisanguifluus*, *L. vinosus*, *L. quieticolor*, *L. cyanopus* (GBIF backbone keys in `pipeline/src/rovellons/taxa.py`, matched 2026-10-24 `[DATA]`). Synonyms are included by the taxon-key predicate.

Several records of one dataset with the same taxon, spot, day and observer are **kept**: they are distinct observations (different identifiers and times), typically one person recording several fruit bodies. Observer-days, not records, control that inflation. In a search-API preview of 2026-10-24 the earlier rule (collapse all of them) removed 185 of 600 *Deliciosi* records `[DATA]`.

### Observer-days

- Observer = `recordedBy`, Unicode-normalised, accents removed, lower case, whitespace collapsed. A multi-name string ("A | B") is **one** observer.
- Missing `recordedBy` = one anonymous observer per dataset (`unknown@<datasetKey>`).

### Coarse presences (10 km grid)

Records without coordinate uncertainty whose coordinates sit on a 10 km UTM square centre (all *Deliciosi* records of FungaCAT in the preview: 534 of 534, exact ETRS89 centres `[DATA]`) are **out of this table, presences and background alike**. They will go to a separate table of coarse presences (ISO week × bioclimatic region) for H5. The region layer is not chosen yet.

## Weather feature columns

All windows end on the **cutoff**, the Sunday before the response week; day 1 is the cutoff. Nothing from the response week itself enters its features. Daily values are ERA5-Land, UTC days ([ADR-0013](../adr/0013-weather-base-source.md)); rows of incomplete windows are null.

| Column | Definition | Predictor ([predictors](../modeling/predictors.md)) |
|---|---|---|
| `p_7d` … `p_35d` | Rain sum over days 1–7, 1–14, 1–21, 1–28, 1–35 (mm) | Rolling sums |
| `p_d8_14`, `p_d15_21`, `p_d22_28`, `p_d29_35` | Rain sum over the lagged blocks | 2–6 week lags (H1) |
| `wet_7d`, `wet_14d`, `wet_28d`, `wet_35d` | Days with rain ≥ 1 mm | Rainy days (H2) |
| `p_28d_maxshare` | Wettest day / 28-day total; **null** when the total is < 1 mm (same as the wet-day threshold; owner's decision, `[INF]`) | Concentration (H2) |
| `p_28d_dry` | 28-day total < 1 mm | — |
| `p_season` | Rain since 1 August of the **season year** (August–July), so December and January keep accumulating | Accumulated Aug–Nov |
| `p_sep`, `p_oct`, `p_nov` | Rain in that month of the season year up to the cutoff; 0 before the month starts, constant once it has closed | September threshold (H14), October hump (H3), November |
| `tmax_7d`, `tmax_14d`, `tmax_28d`, `tmin_7d`, `tmin_14d`, `tmin_28d` | Mean daily Tmax / Tmin (°C) | Temperature (H4) |
| `tmax_augsep`, `tmax_octnov` | Mean daily Tmax over August–September / October–November of the season year up to the cutoff; **null** before the period starts | Aug–Sep Tmax; Oct–Nov × region (H4) |

Weather is ingested from **1996-08-01**: the 35-day windows and the season accumulators of 1997-W01 need it.

## Known limitations `[INF]`

- **H1 at weekly grain.** With the week as unit, the effective lag between a rain day and a record blurs by 0–6 days. A clean test of the 15–20-day lag should work at record level with daily dates, not on this table.
- **`tmax_augsep` in July** refers to the previous season's August–September (closed ten months earlier), a consequence of the August–July season year.
- **Buffer cells are selected on the response**: a cell outside the centroid set enters only because it holds a presence. It affects a few coastal and border cells; drop them in a sensitivity run.
- **Background includes the presences** (all Fungi), as usual for a target-group background.
- Lichenized lineages inside other classes (e.g. Verrucariales) remain in `n_bg_*`; the diagnostics report what lichen datasets leave behind.
