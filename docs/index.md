# Rovellons documentation

A weekly, evidence-traced model of where and when *Lactarius* sect. *Deliciosi* ("rovellons", "pinetells") fruit in Catalan pine forests.

!!! info "Project status (2026-11-27)"
    Live. The model is presence-only: GBIF records and public weather, with no CTFC plot data. Two frozen models were scored once on the held-out seasons 2023–2025: [M1](modeling/m1.md) (ERA5-Land rain) and [M2](modeling/m2.md) (XEMA station rain). Both beat the mandatory baselines ([final evaluation](modeling/final-evaluation.md)). M2 forecasts are live at <https://rovellons.vercel.app> since the first production deploy on 2026-11-27 `[DATA]`; a daily cloud update adds each week once its weather data are complete (see the [model card](model-card.md) and [ADR-0022](adr/0022-cloud-hosting.md)).

## What makes this project different

- **Evidence first.** Every claim is traced to a source with an [evidence label](research/evidence-levels.md); errors are retracted in a public [changelog](research/changelog.md).
- **Hypothesis-driven.** The model tests open questions — rain lags at daily resolution, a September rain threshold, region-specific phenology — listed in the [hypothesis register](modeling/hypotheses.md).
- **Honest validation.** Blocked cross-validation, held-out seasons, calibration and baselines, with explicit comparability rules against the only published Catalan benchmark ([validation](modeling/validation.md)).

## Start here

| If you want to… | Read |
|---|---|
| Understand what the science says | [Research overview](research/index.md) |
| See what the model will use | [Candidate predictors](modeling/predictors.md) |
| Know what is being tested | [Hypotheses](modeling/hypotheses.md) |
| Check data, licences and access | [Data sources](data/sources.md), [Access requests](data/access-requests.md) |
| Understand the system | [Architecture](architecture.md), [ADRs](adr/index.md) |
| Know the model's limits | [Model card](model-card.md) |

## Key findings so far

- **Late-summer rain dominates**: August–October precipitation is the most consistent driver ([@morera2024ecoinf](literature/notes/morera2024ecoinf.md), [@bonet2012foreco](literature/notes/bonet2012foreco.md), [@karavani2018agrformet](literature/notes/karavani2018agrformet.md)) `[PR-FT]`; September rain shows a step at ≈60–80 mm in all regions (visual reading of Morera et al. 2024, Fig. S2) `[PR-SUPP]`.
- **Phenology depends on region**: the peak moves ≈6–7 weeks from montane (mid-September) to meso-Mediterranean (late October–early November) forests ([@morera2024ecoinf](literature/notes/morera2024ecoinf.md), Fig. 2, visual reading) `[PR-FT]`.
- **Open stands**: the basal-area optimum for *Lactarius* (~10 m²/ha) is lower than for marketed mushrooms overall (~20 m²/ha) ([@bonet2008annforsci](literature/notes/bonet2008annforsci.md) `[PR-FT]`; optima derived from its equations `[INF]`); thinning helps for one or two years only ([@bonet2012foreco](literature/notes/bonet2012foreco.md), [@collado2021ecolind](literature/notes/collado2021ecolind.md)) `[PR-FT]`.
- **Soils are a blind spot**: taxonomically, the complex is neutral-to-calcicolous ([@nuytinck2005mycotaxon](literature/notes/nuytinck2005mycotaxon.md)) `[PR-FT]`, but no production study has sampled calcareous soils ([soils](research/soils.md)) `[INF]`.
- **Weather alone explains little** (\(R^2\) ≈ 0.1–0.3 in Soria; [@olano2020agrformet](literature/notes/olano2020agrformet.md), [@martinezrodrigo2022remotesens](literature/notes/martinezrodrigo2022remotesens.md)) `[PR-FT]`; the Catalan benchmark error is RMSE 30.03 kg/ha/yr for *L. deliciosus* ([@morera2024ecoinf](literature/notes/morera2024ecoinf.md), Table S3) `[PR-SUPP]`.

Literature notes for each source are in [Literature](literature/index.md).

## Contact

Questions, corrections or data: <mario@vilar.dev>.
