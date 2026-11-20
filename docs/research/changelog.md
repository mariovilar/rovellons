# Research changelog

The research synthesis was built in versions as more full texts became available. Each version lists **what earlier versions got wrong**, including our own errors. Dates are 2026.

## 20 November — public docs site

- **Fixed: links to unpublished working documents.** The site published under `/docs` leaves out `docs/superpowers/` (design specs and plans are working documents, `exclude_docs` in `mkdocs.yml`). The 15 links to it in `architecture.md`, `research/changelog.md`, `adr/0022-cloud-hosting.md` and `adr/0023-live-operation.md` would have been dead on the site (MkDocs reported them at INFO level); each is now plain text naming the file, "not published". No finding, number or status changed `[INF]`.

## 17 November — owner's decisions after the engine

- **Decided: five open points of [ADR-0023](../adr/0023-live-operation.md).** The owner left them to the controller of the engine session and accepted the result (2026-11-17); they are this project's choices `[INF]`: the memory of `update --full` is bounded before any cloud run (point 8); the frozen path gets its own cell → point map (point 2); `rebuild` gains `--live-from` (point 10); the continuity stop stays without an automatic rule (point 5); the map greys cells outside the area of applicability as the design says, with the threshold unchanged (point 9). The three code changes are the new Task 1b of plan 4 (`docs/superpowers/plans/2026-11-13-4-cloud.md`, not published).
- **Accepted by the owner:** the deploy rule of [ADR-0022](../adr/0022-cloud-hosting.md) (deploy on `published`), and the two wording corrections of commit `9237f70`, which no reviewer had seen.
- **Added: disk use of the forecast store.** 393 MB, of which the hindcast is 365 MB `[DATA]` (`du`, 2026-11-17), now in ADR-0023's Consequences (it was in open point 8). Disk, not memory, is the constraint on the owner's machine (owner, 2026-11-17).
- **Built: `forecast.rows` reads only the days its weeks need** (ADR-0023 decision 14; plan 4 Task 1b, commit `af5cee7`). ERA5-Land from 14 days before the first week, XEMA rain from the earlier of 28 days before it and 1 August of the first cutoff's season, both to the last cutoff. One call for a whole season: 0.64–0.89 GB instead of 3.81–4.53 GB; `update --full`: 4.43 GB instead of 7.44 GB, CPU 266 s + 38 s instead of 1,261 s + 417 s; daily `update`: 4.44 GB `[DATA]` (data clone, 2026-11-17). `p` is bit-identical in all 31 seasons of the hindcast (largest difference 0.0), the float columns too in the three seasons compared on them (1996, 2010, 2026), `frozen.check_reference` 0.0, the 15 live files unchanged, the bundle hash unchanged, so both runs were `no-change` `[DATA]`.
- **Built: the frozen path's own cell → point map** (ADR-0023 decision 8; commit `f44504b`). `forecast.rows` and `extend_xema` no longer read `h3r7_cell_point.parquet`; the computed map equals it on all 6,455 frozen cells and the cell centres equal its coordinates bit for bit `[DATA]` (data clone, 2026-11-17).
- **Built: `rebuild --live-from`** (ADR-0023 decision 12; commits `8d3602f`, `7c61460`). The published live archive is checked against its bundle manifest's `live_sha256` and copied in as the first step; a guard's refusal, including the freeze guard's `TrainingMismatch`, now ends with `RebuildFailed` and exit code 1 instead of a traceback. Synthetic tests only; no real run yet (ADR-0023 open point 11, new, which also records that after a promote or a re-freeze the bundle names the new pickle for live weeks an earlier pickle predicted, with or without `--live-from` `[INF]`). Exit code 1 is also what any uncaught error gives.
- **Correction: "the results would not be bit-identical".** ADR-0023 open point 8 said that slicing the rain and weather windows would change the results in the last bits and force one `published` run. `p` came out bit-identical in all 31 seasons, and the float columns too in the seasons compared on them (1996, 2010, 2026) `[DATA]`; the other columns of the other seasons were not compared, and that they are equal too is `[INF]`: the 14-day temperature means do not depend on where the series starts, and the windowed rain sums are exact because every value of `rain_xema.nc` of 2026-11-16 is a multiple of 2^-29 mm with totals within 45 bits `[DATA]`. Last-bit differences remain possible for days appended later, far below the 1e-9 gate `[INF]`. Rewritten in place in decision 14.

## 16 November — first local live run

- **Correction: frozen XEMA days "never changed".** [ADR-0023](../adr/0023-live-operation.md) decision 2 said days up to 2026-07-31 are never changed by `extend_xema`, and the `station_rain` docstring said the frozen product "stays as built". The first extension, from the frozen build's end, recomputed 2026-07-02 … 07-31 once with complete smoothing windows; the ADR's next bullet already showed 2026-07-31 differing by up to 2.07 mm, while 1996-08-01 … 2026-07-01 stayed equal (engine Task 2 report) `[DATA]`. What is kept: the days before that first revise window. Both texts rewritten in place (final review M1).
- **Correction: cause of the `update --full` memory.** ADR-0023 open point 8 named a likely cause that had not been checked. It now gives the final review's diagnosis from reading the code (`forecast.rows` reads the whole rain file and the whole daily weather history on every call), still `[INF]` and not measured.
- **Superseded: "`--accept-differences` does not bound the cell set"** (ADR-0023 open point 2). Since the final review, acceptance also needs the same cells with `clim_tmax` within 1e-9 (`rebuild._unacceptable`), and a rebuild sidecar needs a finite `clim_tmax_max_abs` (code, 2026-11-16). The open point was replaced; decision 12 states the rule.
- **Changed by the final review (code, 2026-11-16), so earlier ADR-0023 text was rewritten in place:** `update` blocks on a missing or changed live file listed in the previous bundle, and on a missing frozen file or an unreadable `aoa.npz`; a refreeze needs the table pinned to the manifest's GBIF keys and training counts; `store_provenance.json` and the bundle manifest name the pickle actually loaded (the manifest gains `model.frozen_sha256` and `model.accepted_differences`); the run log gains `checks`; every field of the bundle schemas has a description. New open points: a frozen buffer cell can vanish from the cell → point map (2) and a rebuild cannot keep the live archive (10).

- **Correction: cells per call in `update`.** [ADR-0022](../adr/0022-cloud-hosting.md) and [ADR-0023](../adr/0023-live-operation.md) said `update` and `extend_xema` keep 1,500 cells per interpolation call, with about 2.8 GB estimated and not measured. The first local runs measured 6.17 and 6.65 GB at 1,500 cells; the whole frozen-station path now uses 500 (`rain_arms.FROZEN_CELL_CHUNK`), and the daily `update` peaks at 4.78 GB `[DATA]` (2026-11-16). Both ADRs rewritten in place.
- **Added: first local runs.** Run table, band thresholds (144, 293, 513, 870, `bands.json` now committed), bundle size and the local checks of design §5.9 are in ADR-0023's Consequences. Two open points added: `update --full` peaks at 7.44 GB, and 43–53% of forest cells lie outside the area of applicability in the last two weeks of November 2026 `[DATA]`.

## 14 November — engine documentation

- **Correction: the architecture page was stale.** Its status said only the first slice of `pipeline/` existed (as of 2026-10-24), and its model line listed a "two-part model (occurrence × conditional yield)". The pipeline now fits and runs M2, a binomial GAM of the weekly share of rovellon records among fungal records ([ADR-0015](../adr/0015-presence-only-validation.md), [ADR-0016](../adr/0016-first-model.md), [ADR-0021](../adr/0021-m2-station-rain.md)); the two-part yield model needs plot data the project does not use ([model card](../model-card.md)). [Architecture](../architecture.md) rewritten in place to the design (`docs/superpowers/specs/2026-11-13-cloud-forecast-design.md`, not published) (approved by the owner on 2026-11-13, plans (`docs/superpowers/plans/README.md`, not published)) as built, each part marked built or planned; the PMTiles exports and the backtest and methodology pages of the 2026-10-19 target gave way to the design's data bundle and pages. The pipeline README's "later, trains and validates models" was rewritten too.
- **Added: [ADR-0022](../adr/0022-cloud-hosting.md) and [ADR-0023](../adr/0023-live-operation.md), Proposed.** They record the hosting and the live operation of M2, with the owner's decisions, the design's and the builder's choices, and open points for the owner. The ADR index no longer lists "hosting of static exports" as pending. [Sources](../data/sources.md) gained the CDS hourly tail, the 28 × 36 local Earth Data Hub grid, the incremental XEMA fetch, the mirror's holes and the sub-daily dataset.

## 13 November — cloud forecast service, engine build

- **Correction: forest-cell count, 3,362 → 3,387.** The design (`docs/superpowers/specs/2026-11-13-cloud-forecast-design.md`, not published) and plans 1 and 2 gave 3,362 cells with at least 10% of CORINE 312/313 forest. That count divides each cell's forest pixels by the mean area of a resolution-7 hexagon over the globe (5.161 km²). With each cell's own area (4.89–5.05 km² in the study grid), which is what "10% of their area" means and what the plan's formula says, 3,387 of the 6,455 cells pass (`h3r7_basal_area.parquet`, `rovellons freeze m2`) `[DATA]`. The owner chose the cell's own area (2026-11-13). Corrected in place.
- **Correction: complete XEMA day in plan 1.** The plan asked for a rain value from 80% of the 236 frozen stations. No day of 1996–2026 reaches that share: many of the stations are closed, and 181 of the 236 report in October 2026 (`data/raw/xema`, read 2026-11-13) `[DATA]`. The owner chose 80% of the active stations, those with a rain value in the 365 days before (2026-11-13). The rule applies to days after the M2 build's end, 2026-07-31. Rewritten in place in the engine plan (`docs/superpowers/plans/2026-11-13-1-engine.md`, not published), Task 2.
- **Correction: bundle format in plans 1 and 2.** The plans stored each season as plain JSON. Measured on the frozen model, one season of 52 weeks × 3,387 cells takes 2.67 MB, so 30 seasons take about 80 MB, over the design's 50 MB budget; gzipped they take 0.65 MB and about 19 MB (season 2021, `forecast.predict`, 2026-11-13) `[DATA]`. The season and detail files are now stored gzip-compressed and decompressed in the browser (the design's §8 leaves the format to the builder). Rewritten in place in the engine plan (Task 8), the map plan and §5.2 of the design.
- **Added: holes of the daily XEMA mirror.** The daily mirror (`7bvh-jvq2`) holds 1 station on 2026-10-25, none on 10-26 and 10-27, and 5 on 10-28; 186 report from 10-29 on (API counts, 2026-11-13) `[DATA]`. The network's sub-daily dataset (`nzvn-apee`, variable 35) is complete on those days, and its day totals match the daily values on 2026-10-03, 10-04 and 10-19 within 0.1 mm at 187 stations `[DATA]`. The owner chose to fill such holes from it (2026-11-13): Task 13 of the engine plan, and §5.3 and §5.9 of the design (`docs/superpowers/specs/2026-11-13-cloud-forecast-design.md`, not published).

## 8 November — H6 sources

- **Correction: ADR-0018, previous year of season 2001.** It said season 2001 is "the first with a complete previous calendar year". Season 2001 runs August 2001 – July 2002; its previous calendar year, 2000, starts in MOD13Q1 on 18 February. Corrected in place in [ADR-0018](../adr/0018-h6-previous-year-ndvi.md) decision 5.
- **ADR-0018 access details rewritten in place** (still Proposed):
    - The AppEEARS request covers the study cells plus a margin, not the ERA5-Land box.
    - The CORINE mask is tested on the CLC vector, because the raster downloads need an EU Login.

## 6 November — H10 sources

- **Correction: ROCIO_IBEB and automatic stations.** [ADR-0017](../adr/0017-h10-station-rain.md) and the note [@peral2017aemet](../literature/notes/peral2017aemet.md) said the grid excludes automatic stations. That is version 1, as described in the 2017 technical note (p. 6). The v2 files we use were built from "all available observations" of AEMET's database (README of the v2 archives) `[INST]`. Both texts now say so.
- **Correction: ROCIO_IBEB's day is 07–07 UTC, not 07–07 local time.** The first ingestion read the 06 UTC time stamp as 07 h local time. The data say otherwise: like AEMET's pluviometric day, ROCIO correlates best with 17/24 of ERA5 day D plus 7/24 of day D+1, at all 405 points (`rovellons evaluate day-alignment`) `[DATA]`. Code, saved files and docs corrected.
- **Correction: H5 pre-registration, caution on the estimand.** It said a shift common to all fungi would leave Δ ≈ 0. A common shift moves the share's hump as well. Corrected in place in the [hypothesis tests](../modeling/hypothesis-tests.md#h5-the-season-peaks-later-at-low-coastal-sites) after the run; the decision rule is unchanged.
- **Correction: H10 arm files.** [ADR-0017](../adr/0017-h10-station-rain.md) planned `data/processed/rain_<arm>.parquet`; the arms are written as `rain_arm_<arm>.nc` (date × cell netCDF). The ADR now says so.
- **Correction: Thornton et al. 1997, Eq. 4 misprint.** The printed equation omits Pᵢ. The `meteoland` book writes it with Pᵢ ([@decaceres2023meteolandbook](../literature/notes/decaceres2023meteolandbook.md)). The note [@thornton1997jhydrol](../literature/notes/thornton1997jhydrol.md) records it.

## v4.4 — 21 October

- **Added Nuytinck's PhD thesis** ([@nuytinck2005phd](../literature/notes/nuytinck2005phd.md), Ghent 2005, hdl:1854/LU-523175). Chapter 6 is the Mycotaxon monograph before print: a word-level comparison with the published pp. 125–135 and 153–168 found the same habitat, soil, host, phenology and collection text, with only editorial differences. It supplies the accounts missing from our BHL scan (pp. 136–152), cited as `[THESIS]`.
- ***L. quieticolor* no longer rests on the key alone.** Thesis account (p. 83): with *Pinus*, August–October, on acid, often sandy, sometimes wet soils; no Iberian collection examined (pp. 83–84). Added to [taxonomy-hosts.md](taxonomy-hosts.md), [soils.md](soils.md), [conflicts.md](conflicts.md) and the H9 evidence. `[INF]` Supports the Soria mixing explanation (Büntgen 2015 counts 162 *L. quieticolor* there) but does not show the species occurs in Catalonia; the calcareous preference reads as a tendency (p. 11).
- **Mycotaxon decoder retired.** The thesis extracts as plain text, so `decode_mycotaxon.py` and its tests were removed; [@nuytinck2005mycotaxon](../literature/notes/nuytinck2005mycotaxon.md) is now `in_corpus: false`, its claims keep the published pages verified on 2026-10-19, and the clean key is in the thesis (pp. 64–65).
- **Correction: *L. vinosus* collection site.** [taxonomy-hosts.md](taxonomy-hosts.md) gave "a Girona-province site at 3 m (N41°52′, E002°40′)"; the paper (p. 162) and thesis (p. 97) print "Ermita Sart Ponç (Tordera)", N41°42′56.6″ E002°40′25.6″, 3 m. The note's gloss "the coast" was not in the source and was removed.
- **Karavani 2016 title resolved:** the MEDfOR thesis record links the very PDF the note describes, under the title "The role of soil moisture in predicting edible wild mushroom productivity" (now the note's title); the PDF's own title page carries another title, recorded in the note's caveats.
- **Species count clarified:** [taxonomy-hosts.md](taxonomy-hosts.md) said "nine European species" from the 2007 abstract. The monograph accepts ten (incl. *L. cyanopus*, p. 125); the 2007 study supports nine and leaves *L. cyanopus* doubtful for lack of collections (thesis Ch. 4, pp. 31, 46). Both now stated.
- **Omission fixed:** the monograph's Catalan collections also include *L. sanguifluus* from Sant Hilari Sacalm (5.11.2001, p. 156).

## v4.3 — 20 October

- **Local extracted texts mis-rendered more symbol glyphs** (`literature/text/`, extractor < 4). Old Elsevier/Springer Greek and relation fonts give Latin or ASCII names to their glyphs, so they came out as wrong letters instead of being flagged: en dashes as "e" (ranges read like "4e5"; [@alday2017funeco](../literature/notes/alday2017funeco.md), [@buntgen2015funeco](../literature/notes/buntgen2015funeco.md), [@castano2017soilbiol](../literature/notes/castano2017soilbiol.md), [@taye2016funeco](../literature/notes/taye2016funeco.md)); "P < 0.05" as "P \ 0.05" and ">100" as "[100" ([@gassibe2014jforres](../literature/notes/gassibe2014jforres.md)); "*** = p" as "*** [ p", "0.25° × 0.25°" as "0.25° 3 0.25°", ∼ as "w" and € as "V" (Büntgen 2015); Greek parameters as Latin letters: β as "b" in de-Miguel 2014 (where β0 and the random effect b0 differ), α/β as "a"/"b" in Taye 2016 Table 3, and β, α, ε, π, σ as b, a, 3, p, s in [@bonet2010cjfr](../literature/notes/bonet2010cjfr.md). Fixed in extractor 4; every mapping checked on rendered glyphs. Values cited in `docs/` were not affected; parameter names were (next item).
- **Correction: parameter names.** [@demiguel2014foreco](../literature/notes/demiguel2014foreco.md) (Table 3) and [@bonet2010cjfr](../literature/notes/bonet2010cjfr.md) (Table 2) write fixed-effect coefficients as β; our docs called them b0–b6 (the extraction artefact above), which in de-Miguel is the notation of the random effects. Renamed to β in the two notes, [site-stand.md](site-stand.md), [conflicts.md](conflicts.md) and the study pages; values unchanged. The de-Miguel yield optimum is now written as −2β5/β6 (it was labelled −2b1/b2, the occurrence formula).
- **Minus signs in local texts** can also be en dashes (bonet2010cjfr prints "–28.362"); the search rule in AGENTS.md now covers `[-−–]`.
- **Note metadata completed from authoritative records** (Crossref, DataCite, OpenAlex, thesis title pages, the journal PDF): full author lists for Alday 2017 (Sci Rep), Díaz-Balteiro 2013, Martínez-Rodrigo 2022, Olano 2020, Sánchez-González 2019 and Rocabruna 1994; exact titles for DeMay 2025, Karavani 2016, Martínez-Rodrigo 2024, Sánchez-González 2019, Rocabruna 1994 and Taye 2014. Karavani 2016 has two titles (linked document vs MEDfOR thesis list); noted, not resolved.
- **Correction: Rocabruna et al. 1994 is a floristic catalogue**, not a herbarium paper. Its three *Deliciosi* host records were re-checked in the journal PDF and stand (printed pp. 62–63); wording fixed in the note and in [taxonomy-hosts.md](taxonomy-hosts.md), page added in [phenology.md](phenology.md).
- **Tables in local texts** are now rebuilt as Markdown tables when they pass quality gates (51 of 106 candidates); the rest stay plain text. Cells are built from the fixed glyphs, so signs survive.

## v4.2 — 19 October

- **Mycotaxon decoding corrected.** The note for [@nuytinck2005mycotaxon](../literature/notes/nuytinck2005mycotaxon.md) and `decode_mycotaxon.py` described the substitution as "digits/punctuation shifted +0x1B". **Partly wrong:** CIDs 0x3C, 0x3F–0x41 are é ! " % (the shift gave ! $ % &), and 0x01–0x02 and 0x5B–0x67 (& @, dashes, quotes) were not mapped. The old decoder also turned F–K into "d" (MuPDF collapses those control codes to spaces) and added a stray "d" at every word gap. The decoder now reads glyph ids and a table checked against the rendered glyphs. All passages quoted in the note were re-checked against the exact decode and stand; printed page numbers were added.
- **New caveat:** our local BHL PDF lacks printed pp. 136–152, which hold the *L. quieticolor* account. The note's statements on that species rest on the key only.
- **Local extracted texts lost minus signs.** In 14 older Elsevier/Springer PDFs, math symbols sit in fonts without Unicode mappings, and the old extractor turned them into spaces (e.g. [@demiguel2014foreco](../literature/notes/demiguel2014foreco.md) Table 3 b2 read "0.846" instead of −0.846; "kg ha 1" for kg ha⁻¹). `extract.py` now maps them by glyph name. Every decimal that gained a minus sign in the new texts (15 sources) was searched in `docs/` and the cited values re-checked against the corrected texts: **no sign errors found** (the v2 fix of de-Miguel 2014 already used the PDF). The old extractor also interleaved two-column pages line by line; texts now follow the column order.

## v4.1 — 19 October

- **Thesis page references verified.** v4 marked them "to confirm"; the extracted thesis keeps page numbers, and the weekly-scale future-work statement ([@morera2024phd](../literature/notes/morera2024phd.md), p. 217) and the monthly aggregation (p. 82) are confirmed.
- **Validation-design lessons added** from thesis Ch. I and Ch. III (see [../modeling/validation.md](../modeling/validation.md)).
- **Correction:** v4 said there was no quantification of *Lactarius* phenology by altitude in Catalonia. Fig. 2 of [@morera2024ecoinf](../literature/notes/morera2024ecoinf.md) provides it (read from a screenshot); added to [phenology.md](phenology.md).

## v4 — 19 October

Adds [@nuytinck2005mycotaxon](../literature/notes/nuytinck2005mycotaxon.md), [@morera2024phd](../literature/notes/morera2024phd.md) and Morera 2024 supplement Figs. S1–S2.

1. **Retraction: "*L. deliciosus* is silicicolous."** v1–v3 stated, from MITECO and a Funga Nordica summary, that *L. deliciosus* prefers acid/siliceous soils, and proposed an orange-latex/acid vs red-latex/calcareous subguild split. **Wrong.** The monograph (key and species account) places *L. deliciosus* on **neutral to calcareous soils**; the only acid-soil species is ***L. quieticolor***. *L. sanguifluus* and *L. semisanguifluus* are calcicolous; *L. vinosus* too, "presumably less strictly". Label and split withdrawn.
2. **Acid-vs-calcareous conflict largely resolved.** `[INF]` Iberian acid-sand studies ([@taye2016funeco](../literature/notes/taye2016funeco.md), [@buntgen2015funeco](../literature/notes/buntgen2015funeco.md), [@martinezpena2012foreco](../literature/notes/martinezpena2012foreco.md)) may include *L. quieticolor* under "*L. deliciosus*". Still open: no production study sampled calcareous soils.
3. **New species in the Catalan complex: *L. cyanopus*** (*P. halepensis* garrigue, calcareous; Vall-llobrega record, 2002).
4. **Figs. S1–S2 of Morera 2024 read** from screenshots supplied by Mario: spread importance (10–16% per month); September rain step at ≈60–80 mm in all regions; Fig. S2 axis "week⁻¹" inconsistent with an annual model.
5. **Morera thesis:** 10 × 10 m plots, weekly July–December, 337–1,992 m; plot counts vary by chapter (98, 131, 130, 100). **The subalpine mean of 0.40 kg/ha/yr rests on only 18 plots.** Weekly data exist and were aggregated to months.

## v3 — 19 October

Adds Morera 2024 and Karavani 2018 supplements, the opened CORA file, [@bonet2010cjfr](../literature/notes/bonet2010cjfr.md), [@castano2017soilbiol](../literature/notes/castano2017soilbiol.md), [@collado2020soilbiol](../literature/notes/collado2020soilbiol.md), [@primicia2016agrformet](../literature/notes/primicia2016agrformet.md) and the Collado 2021 corrigendum.

1. **Karavani 2018 coefficients — our v2 error.** v2 said the soil-moisture β = 6.85 "comes from the thesis" and removed it. **False.** It (6.847) and the others cited in v1 (0.466, 1.144, 0.369, −0.624) are **published in supplement Table S3**. Restored as `[PR-SUPP]`. Still correct: precipitation models predict better than soil-moisture models (RMSD 51.3 vs 69.7).
2. **Subalpine downgraded.** v2 placed the *L. deliciosus* maximum in "subalpine and montane". Supplement Table S1: observed subalpine mean **0.40 kg/ha/yr**, the lowest. Observed order: montane 9.72 > meso 6.23 > supra 3.56 > subalpine 0.40. Only montane is now asserted.
3. **CORA verified:** a table of **836 taxa with mean weight per carpophore**; no plots, dates or coordinates. The v2 inference from file size was right.
4. **Benchmark:** Morera 2024 Table S3, RMSE 30.03 kg/ha/yr for *L. deliciosus* (environmental CV).
5. **Morera 2024 projections:** precipitation trends non-significant in all four GCM–RCM pairs (Table S4); RCP 8.5 losses come from warming.
6. **Poblet is mostly *L. vinosus*** (~15 kg/ha/yr; Castaño 2017), on siliceous soil pH 6.1–6.6 — reinforces the subguild correction and plausibly explains Bonet 2012 vs Liu 2016 `[INF]`.
7. **Bonet 2010 has no *Lactarius* model.** v2 said it "could resolve the aspect conflict". It cannot (aspect n.s. for marketed, p = 0.099).
8. **Mycelium–yield:** Collado 2020 confirms a negative guild-level correlation (−0.18 to −0.39, November yield only); not a direct contradiction of Liu 2016.
9. **Primicia 2016 read:** no separate *Lactarius* analysis, but *L. deliciosus* is top-10 by biomass in all five pine types sampled.
10. **Collado 2021 corrigendum** only corrects authorship (Collado, Bonet, Alday, Martínez de Aragón, de-Miguel).

## v2 — 18 October

v1 relied heavily on abstracts, theses and bibliographic records. v2 adds full texts of 21 peer-reviewed papers.

1. **de-Miguel 2014 signs.** v1 said all basal-area coefficients were positive and a sign was "probably lost". It was indeed a PDF-extraction artifact: Table 3 gives b2 = **−0.846**, b6 = **−0.913**. Resolved.
2. **"Marketed" is not a *Lactarius* proxy outside Poblet.** de-Miguel's marketed group has 19 species (Table 2); relabeled AGR. *Lactarius* share at Poblet is **80%**, not 79%.
3. **Thesis numbers presented as published.** Taye's "OR 1.275 per 10 mm" and "~100 mm onset" come from the thesis; the paper uses ln(P_Aug–Oct). (v2 also claimed Karavani's β = 6.85 was thesis-only — itself wrong, corrected in v3.)
4. **Soil moisture.** v1 called Sep–Oct soil moisture "the strongest predictor". In the published Karavani 2018, **precipitation models predict better** (RMSD 51.3 vs 69.7).
5. **Basal-area optimum.** v1 attributed "~20 m²/ha" to *Lactarius*; that is total/marketed. For *Lactarius*, Bonet 2008 gives **≈9.6 m²/ha**; Martínez-Peña 2012 finds a linear negative effect (its 40–45 m²/ha optimum is *Boletus edulis*).
6. **Altitude.** v1 said Bonet 2008 found a positive altitude effect on *Lactarius*. Wrong: altitude is **not in** the *Lactarius* model.
7. **Stand age and aspect.** Bonet 2004 finds **no significant preference**.
8. **Bonet 2012 details:** 30 plots (17 unthinned, 13 thinned), 0–77% removed; "26–77%" and "14 pairs" were wrong.
9. **Thinning is transient** (1–2 years; Collado 2021, Liu 2016).
10. **Morera 2024 read in full:** monthly P and Tmax Aug–Nov only; fit metrics in the supplement; RCP 4.5 no significant change; RCP 8.5 −12% montane, −18% supra-Mediterranean. v1's "upslope shift" reworded as **contraction at the low, dry margin**. Second author is LeBlanc.
11. ***P. uncinata*.** v1 said no source documents *Deliciosi* with *P. uncinata*. False: Ponce 2023 (Meranges).
12. **Spring.** v1 read Ágreda 2015's "bimodal" response as spring fruiting. It is a March-temperature sensitivity; sampling covered weeks 35–50.
13. **Phenological delay.** Büntgen 2015's one-week delay is **not significant** after Holm–Bonferroni.
14. **Latex subguilds** reformulated (Poblet siliceous pH 6.7; thinning response driven by *L. vinosus* and *L. deliciosus*).
15. **Acid vs calcareous** reframed as a domain-of-validity issue (Taye's pH range 5.1–7.0, sands only).
16. **Ágreda 2014:** 7.0 kg/ha/yr and 18.9 in 11–20-year stands confirmed; the "10-year" post-cut decline is not supported by the paper's post-hoc tests.
17. **Gassibe 2014:** no *Lactarius* series; "recovery in year 3" is confounded with each year's climate.
18. **Morera 2022, Alday 2017 FE, Alfranca 2015** confirmed with full text, with scope clarified.
19. **Data:** public km-precision coordinates for 23 Solsonès plots found (Martínez de Aragón 2007, Table 1).

## v1.1 — 18 October (data correction)

- v1 said the CTFC group had **no deposit on CORA**. Wrong: [@morera2024cora](../literature/notes/morera2024cora.md) (doi:10.34810/data1293, CC BY 4.0) exists. Before opening it we inferred from file size that it was a per-species table, not the plot × week series — later confirmed (v3).

## v1 — 18 October

First synthesis from five parallel literature searches. Many claims rested on abstracts, theses and press; most were superseded as listed above.
