# 06 · Time series — lags and the weekly calendar

**Question.** At weekly resolution, how long after rain does fruiting respond, how does the lag depend on temperature and region, and how should a weekly forecast be validated in time? Informs **H1** (15–20-day lag claimed by experts `[INST]`), **H2**, **H5** and **H12**.

## Concepts to review

- [ ] Stationarity, trend/seasonality decomposition (STL), ACF/PACF
- [ ] Autocorrelated residuals and what they do to standard errors
- [ ] Distributed lag models (DLM) and distributed lag non-linear models (DLNM; Gasparrini et al. 2010): cross-basis of exposure × lag. Build the cross-basis yourself in Python, using spline bases from `formulaic`/`patsy`, and fit it with a GLM. Then check it against R's `dlnm` in `reference/` ([ADR-0010](../adr/0010-r-verification.md)).
- [ ] Count / zero-inflated time series (when the response is weekly kg or presence)
- [ ] Forecast evaluation: rolling-origin (time-series) CV, forecast horizon, skill scores against climatology and persistence baselines
- [ ] Weather inputs as series: ERA5-Land vs station data, gaps, interpolation (meteoland in Morera's work)

## Data

- Simulation with a planted 2–4-week lag (module 00), driven by real ERA5-Land series.
- Public weekly proxies: Mercabarna arrivals if obtained ([@alfranca2015forests](../literature/notes/alfranca2015forests.md) used 2002–2007 weekly data), iNaturalist observation dates (biased by effort).
- Later: CTFC–UdL weekly plot data — the series this module is really for.

## Exercises

1. DLNM on simulated data: does the estimated lag-response curve recover the planted lag? With what uncertainty?
2. Let the lag depend on temperature (cold weeks slower) and test whether the model detects it.
3. Weekly forecast with baselines: (i) climatological weekly mean per region, (ii) simple rain rule, (iii) your model; rolling-origin CV by season.
4. Summer soil stress (**H12**): lagged effect of weeks with soil \(T > 20\) °C and \(\text{VWC} < 0.10\) on the following autumn.

## Deliverable

Lag-response curves with CIs (first the method check on simulation, then real data), and the forecast-skill table against baselines that the web app will eventually display.
