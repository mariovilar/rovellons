# ADR-0020: Lithology for H9

- **Status**: Accepted (owner, 2026-11-13)
- **Date**: 2026-11-08

## Context

- **H9:** the complex is calcicolous, so occurrence drops on clearly acid soils (\(\text{pH} < 5\)), where only *L. quieticolor* would occur ([hypotheses](../modeling/hypotheses.md); [taxonomy and hosts](../research/taxonomy-hosts.md)).
    - The monograph places every species of the complex under pine on neutral to calcareous soils, except *L. quieticolor* ([@nuytinck2005mycotaxon](../literature/notes/nuytinck2005mycotaxon.md) `[PR-FT]`, qualitative).
    - At Poblet, *L. vinosus* dominates on siliceous soil at pH 6.1–6.6 ([@castano2017soilbiol](../literature/notes/castano2017soilbiol.md) `[PR-FT]`). Siliceous rock is therefore not the same as clearly acid soil.
- **SoilGrids cannot test the \(\text{pH} < 5\) threshold** `[DATA]`, checked 2026-11-08 on the 191,027 MODIS forest pixels of H6 (CORINE 312/313 in study cells).
    - SoilGrids 2.0 `phh2o` mean, 0–5 cm: 1st / 50th / 90th percentiles 5.8 / 6.9 / 7.5. No pixel is below 5.5.
    - The 5–15 cm layer gives the same picture.
    - Either Catalan pine soils are rarely that acid, or the 250 m model smooths them away. SoilGrids explains 30–70% of the variance of its properties (ISRIC FAQ) `[INST]`.
- **Owner's decision (2026-11-08):** test H9 through lithology. The share of rovellons should be lower where the pine forest lies over clearly siliceous rock than where it lies over carbonate rock.
- **Source:** ICGC map of lithological groups of Catalonia 1:250,000, 1st edition (2006) `[INST]`, checked on the downloaded file `[DATA]`.
    - **Format:** one zipped shapefile (22 MB), ETRS89 / UTM 31N, direct download without login. Licence CC BY 4.0, Institut Cartogràfic i Geològic de Catalunya.
    - **Content:** 40 multipolygons, one per lithological group, in 8,898 parts. Fields: `EPI_LITO_1` (code), `DESCRIPCIÓ` (Catalan description), `LITO` (origin: carbonated, detrital, plutonic…) and `QUIMISME` (chemistry, dominant component first: Q silicic, Si silicate, Ca carbonated, Do dolomite, Mx mixed silicic/silicate/carbonated, Pl plurilithic, Su sulphates, Cl chlorides, Mo organic).
    - Finer alternatives exist: the 1:250,000 geological map v3 and the 1:50,000 geological map (2025). There, lithology sits in unit acronyms and legends, not in a chemistry field.

## Decision

1. **Source:** the lithological-groups shapefile, downloaded and unzipped by `rovellons ingest lithology` to `data/raw/lithology/`. Its length is checked against the server's.
2. **Classes from `QUIMISME`**, split on "/":
    - **siliceous:** every component is Q or Si. These are slates, gneisses, plutonic and volcanic rocks, and siliceous sandstones and conglomerates.
    - **carbonate:** the dominant component is Ca or Do. These are limestones, dolomites, limestones with marls, and calcareous conglomerates.
    - **other:** dominant Su or Cl (evaporites), or no code (lake, harbour).
    - **mixed:** everything else, including marls coded Si/Ca and the Mx and Pl groups.
3. **Forest pixels:** the 20 m grid and CORINE 312/313 mask of [ADR-0019](0019-h7-basal-area.md), whatever the pixel's basal area. A pixel takes the class of the group holding its centre.
4. **Per cell:** for each H3 res-7 study cell, the number of forest pixels and the fraction of them in each class. Written to `data/processed/h3r7_lithology.parquet` by `rovellons build lithology`.
5. **Reading shapefiles:** `pyshp` (pure Python). No GDAL dependency.

## Consequences

- **One new source** in [sources](../data/sources.md). The SoilGrids check is recorded there too.
- **H9 tests lithology, not soil pH.** A siliceous effect, if found, would not show that \(\text{pH} < 5\) matters. A null would not rule out an effect of truly acid soils, which the maps do not resolve.
- **Mixed groups dominate:** 63% of the forest pixels, against 20% siliceous and 17% carbonate `[DATA]`. The contrast rests on the cells at either end.
- **Scale:** 1:250,000 polygons and 5 km² cells smooth over local outcrops and soil depth `[INF]`.

## Alternatives considered

- **SoilGrids pH as a continuous covariate:** modelled, and no forest pixel reaches the acid range the hypothesis names.
- **Leaving H9 untested:** declined by the owner.
- **Geological map 1:50,000:** finer, but classing its units means reading each legend entry by hand. That would be a large, error-prone mapping for a first test.
- **`LITO` instead of `QUIMISME`:** detrital groups (D) mix calcareous and siliceous sandstones, so origin alone cannot separate them.
- **Soil map of Catalonia 1:25,000:** its pH or carbonate fields and its coverage were not verified. It is a candidate if a finer test is wanted.
