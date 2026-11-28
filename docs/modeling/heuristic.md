# Heuristic score

The untrained baseline required by [ADR-0008](../adr/0008-validation-protocol.md): a score built from published rules, with fixed points and **no fitting to our records**.

!!! note "Status"
    The owner approved the rules below unchanged on 2026-11-05: equal points, no rule from the app that inspired the project. Implemented as the `heuristic` baseline in `pipeline/src/rovellons/baselines.py` and evaluated with the other baselines. Cut-offs marked `[INF]` are our choices where the literature gives no number.

## Rules

The score of a cell-week is the sum of the points. Every input is a column of the [weekly table](../data/weekly-table.md), so it uses only weather up to the cutoff, the Sunday before the response week.

| # | Rule | Points | Source |
|---|---|---|---|
| 1 | Season gate: the week starts between 15 August and 15 December. Outside it the score is 0 and the other rules are ignored | gate | Ectomycorrhizal fruiting from August to October, highest in September, in *P. uncinata* (Fig. 2A; scope AGR) [@ponce2023foreco](../literature/notes/ponce2023foreco.md) `[PR-FT]`; regional calendar to November–December [@morera2024ecoinf](../literature/notes/morera2024ecoinf.md) `[PR-FT]` (visual reading, Fig. 2). Exact dates `[INF]` |
| 2 | September threshold: \(\texttt{p\_sep} \ge 70\) mm | +1 | Step at ≈60–80 mm in all four regions [@morera2024ecoinf](../literature/notes/morera2024ecoinf.md) `[PR-SUPP]` (visual reading, Fig. S2); 70 mm is the midpoint `[INF]` |
| 3 | Recent rain with a 15–20-day lag: \(\texttt{p\_d15\_21} \ge 20\) mm | +1 | Lag 15–20 days, CTFC press statement `[INST]` (H1). The 20 mm cut-off is `[INF]` |
| 4 | Spread rain: \(\texttt{wet\_28d} \ge 4\) | +1 | Rain-day counts often predict better than totals (§4.2; marketed group, ≈80% *Lactarius*) [@karavani2018agrformet](../literature/notes/karavani2018agrformet.md) `[PR-FT]`; 4 days (about one a week) is `[INF]` |
| 5 | October hump: from October on, `p_oct` between 75 and 175 mm | +1 | Optimum ≈125 mm `[INF]` from the coefficients in Table S3 of [@karavani2018agrformet](../literature/notes/karavani2018agrformet.md) `[PR-SUPP]`; the ±50 mm band is `[INF]` |
| 6 | Hot late summer: `tmax_augsep` above the cell's own mean `tmax_augsep` over the training seasons | −1 | August–September Tmax negative [@morera2024ecoinf](../literature/notes/morera2024ecoinf.md), [@karavani2018agrformet](../literature/notes/karavani2018agrformet.md) `[PR-FT]` |

- **Score range:** −1 to 4 inside the season gate, 0 outside it.
- **Rule 6 uses the cell's own climatology.** That comes from weather alone, not from records, so the score stays untrained `[INF]`.

## Evaluation

- **Rank metrics:** AUC and Boyce are computed on the raw score, which needs no fitting.
- **Deviance:** it needs probabilities, so the score is mapped to a share by a monotone (isotonic) fit on each training fold. This is the only fitted step, and the result is reported with that caveat.

## Results (training seasons, cross-validated) `[DATA]`

Weeks starting September–December. Full tables are in [baselines](baselines.md).

| | Spatial CV: deviance / obs-day | Spatial CV: AUC | Environmental CV: deviance / obs-day | Environmental CV: AUC |
|---|---|---|---|---|
| Heuristic | 0.3918 | 0.55 ± 0.06 | 0.3962 | **0.58 ± 0.09** |
| Best other baseline | 0.3912 (climatology) | 0.55 (rain rule) | 0.3935 (climatology) | 0.57 (rain rule) |
| M1 GAM | **0.3658** | **0.62 ± 0.10** | **0.3725** | 0.565 ± 0.12 |

Share of fungal observer-days by score, all training cell-weeks with effort:

| Score | −1 | 0 | 1 | 2 | 3 | 4 |
|---|---|---|---|---|---|---|
| Cell-weeks | 93 | 4,379 | 1,446 | 1,502 | 634 | 89 |
| Presence cell-weeks | 3 | 56 | 80 | 101 | 44 | 3 |
| Share | 0.030 | 0.011 | 0.048 | 0.062 | 0.060 | 0.024 |

### Reading `[INF]`

- **The untrained score is as good as the best fitted baselines.** It ranks like the rain rule under spatial CV, and best of all baselines under environmental CV (AUC 0.58).
- **M1 calibrates far better** (lower deviance in both schemes) and ranks better under spatial CV. In unseen climates, its AUC (0.565) is slightly *below* the heuristic's. A model fitted on our records does not yet rank new climates better than literature rules.
- **The share is not monotone in the score.** It rises from 0 to 2, levels off at 3, and drops at 4. Score 4 holds only 89 cell-weeks with 3 presences, so the drop is weakly supported. Adding rules is not the same as adding evidence.
- **Score −1 (hot late summer, nothing else)** has a higher share than score 0, which pools out-of-season weeks with in-season weeks scoring nothing.
