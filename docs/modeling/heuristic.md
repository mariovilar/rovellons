# Heuristic score (draft for the owner's review)

The untrained baseline required by [ADR-0008](../adr/0008-validation-protocol.md): a score built from published rules, with fixed points and **no fitting to our records**.

!!! warning "Draft"
    Not implemented and not evaluated until the owner approves the rules below. Cut-offs marked `[INF]` are our choices where the literature gives no number.

## Rules

The score of a cell-week is the sum of the points. Every input is a column of the [weekly table](../data/weekly-table.md), so it uses only weather up to the cutoff, the Sunday before the response week.

| # | Rule | Points | Source |
|---|---|---|---|
| 1 | Season gate: the week starts between 15 August and 15 December. Outside it the score is 0 and the other rules are ignored | gate | Ectomycorrhizal fruiting from August to October, highest in September, in *P. uncinata* (Fig. 2A; scope AGR) [@ponce2023foreco](../literature/notes/ponce2023foreco.md) `[PR-FT]`; regional calendar to November–December [@morera2024ecoinf](../literature/notes/morera2024ecoinf.md) `[PR-FT]` (visual reading, Fig. 2). Exact dates `[INF]` |
| 2 | September threshold: `p_sep` ≥ 70 mm | +1 | Step at ≈60–80 mm in all four regions [@morera2024ecoinf](../literature/notes/morera2024ecoinf.md) `[PR-SUPP]` (visual reading, Fig. S2); 70 mm is the midpoint `[INF]` |
| 3 | Recent rain with a 15–20-day lag: `p_d15_21` ≥ 20 mm | +1 | Lag 15–20 days, CTFC press statement `[INST]` (H1). The 20 mm cut-off is `[INF]` |
| 4 | Spread rain: `wet_28d` ≥ 4 | +1 | Rain-day counts often predict better than totals (§4.2; marketed group, ≈80% *Lactarius*) [@karavani2018agrformet](../literature/notes/karavani2018agrformet.md) `[PR-FT]`; 4 days (about one a week) is `[INF]` |
| 5 | October hump: from October on, `p_oct` between 75 and 175 mm | +1 | Optimum ≈125 mm `[INF]` from the coefficients in Table S3 of [@karavani2018agrformet](../literature/notes/karavani2018agrformet.md) `[PR-SUPP]`; the ±50 mm band is `[INF]` |
| 6 | Hot late summer: `tmax_augsep` above the cell's own mean `tmax_augsep` over the training seasons | −1 | August–September Tmax negative [@morera2024ecoinf](../literature/notes/morera2024ecoinf.md), [@karavani2018agrformet](../literature/notes/karavani2018agrformet.md) `[PR-FT]` |

- **Score range:** −1 to 4 inside the season gate, 0 outside it.
- **Rule 6 uses the cell's own climatology.** That comes from weather alone, not from records, so the score stays untrained `[INF]`.

## Evaluation

- **Rank metrics:** AUC and Boyce are computed on the raw score, which needs no fitting.
- **Deviance:** it needs probabilities, so the score is mapped to a share by a monotone (isotonic) fit on each training fold. This is the only fitted step, and the result is reported with that caveat.

## Open questions for the owner

1. Are the cut-offs acceptable (70 mm, 20 mm, 4 days, 75–175 mm, the 15 Aug–15 Dec gate)?
2. Should the score include a rule from the app that inspired the project?
3. Equal points per rule, or weights?
