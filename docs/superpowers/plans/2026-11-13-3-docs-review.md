# Review of `docs/` before publication (plan 3, Task 5)

Read-through required by design §5.9 before the MkDocs site built from `docs/` is published under `/docs` on the public website. Done on 2026-11-20, branch `feat/findings`. This report is a working document (`docs/superpowers/` is excluded from the site). It contains no text copied from the papers.

## Scope and method

**Scope.** Everything MkDocs builds from `docs/` except `docs/superpowers/` (`exclude_docs`): 113 Markdown files (ADRs, `research/`, `modeling/`, `data/`, `study/`, `literature/index.md` and the 52 notes, architecture, model card, home page) and one non-Markdown file, `docs/requirements.txt`.

**What was read in full:** home page, model card, `research/index.md`, `site-stand.md`, `climate-drivers.md`, `phenology.md`, `soils.md`, `conflicts.md`, `modeling/hypotheses.md`, `modeling/lessons.md`, the head of `modeling/m1.md`, `data/sources.md` (ground-truth part), `data/access-requests.md`, ADR-0006, `evidence-levels.md`, and every hit of the scans below in context. The rest (ADRs, modeling result pages, study pages) was covered by the scans and spot reading.

**Scans** (throwaway PEP 723 scripts in the session scratchpad, run with `env -u VIRTUAL_ENV uv run --script`; not committed):

| Category | Method |
|---|---|
| 1. Plot coordinates, data under agreement | grep for decimal-degree and DMS coordinates, UTM/ETRS89 mentions, plot IDs/names, `data/restricted`; each hit read in context. `data/restricted/` was not opened |
| 2. Credentials, e-mails, local paths, personal details | grep for `/Users/`, `/home/`, `~/`, `/tmp`, worktree and data-clone paths, e-mail addresses, the owner's name, token/key/password patterns (`ghp_`, `sk-`, `AKIA`, Bearer), IP addresses, `localhost`, infrastructure hostnames (`vercel.app`, `r2.dev`, …) |
| 3. Quotes in notes | `quotes.py`: every passage in straight or curly quotation marks, and every blockquote, in all published files, with its word count; flags > 15 words. `quote_pages.py`: for each note with a local full text, locates each quote in that text and maps it to its page (`<!-- pdf-page … printed-page … -->` markers); flags pages holding more than one quote |
| 4. Text copied from `literature/text/` | `ngram_overlap.py`: lower-cased alphanumeric tokens; every 8-word sequence of the 34 local full texts (read-only, main checkout) indexed; for each published file, runs of consecutive shared 8-grams merged into maximal shared spans; every span of **≥ 10 words** (threshold below the brief's 12, to be safe) listed with doc line and source line, then inspected by hand. 102 spans |
| 5. Findings without an evidence label | `labels.py`: prose lines and bullets containing a number with no label, citekey or "(visual reading)" on the line and no label in the section heading; tables skipped (judged by hand). Run over the home page, model card, architecture, `research/`, `modeling/` (except the 1,288-line `hypothesis-tests.md`, whose result sections carry `[DATA]` in their headings) and `data/`. 223 lines flagged, then triaged by hand: protocol descriptions, software facts and lines under a labelled source paragraph were accepted |

**Rebuild:** `npm --prefix web run build:site`.

## Issues found and fixed

| File | Line | Issue | Fix |
|---|---|---|---|
| **1. Coordinates and data under agreement** | | **None found.** Coordinates present are published herbarium collection sites (Nuytinck thesis and monograph: `research/taxonomy-hosts.md` 22, `research/changelog.md` 61, notes `nuytinck2005phd` 53, `nuytinck2005mycotaxon` 37), the study box of ERA5-Land (`data/sources.md` 89) and the published km-precision UTM of Martínez de Aragón 2007 Table 1 (mentioned, not reproduced). CTFC–UdL figures are the papers' published ones (plot counts, Table S1 means). No restricted rows or plot locations | — |
| `docs/model-card.md` | 11 | Owner named by first name | "the project owner" |
| `docs/research/changelog.md` | 94 | Owner named by first name (v4 entry) | "the owner" |
| `docs/literature/notes/morera2024phd.md` | 47 | Two e-mail addresses of the corresponding author (one personal) | Removed; "contact addresses in the thesis" |
| **2. Credentials and local paths (rest)** | | **None found.** No absolute local paths, tokens or keys. `~/.netrc` / `~/.cdsapirc` (ADR-0013, ADR-0018, `data/sources.md`) are generic credential-file names, and ADR-0022 lists secret *names*, not values | — |
| `docs/adr/0006-restricted-data.md` | 8 | Quote of 21 words (thesis data statement) | 9-word quote + paraphrase; label `[THESIS]` added |
| `docs/data/access-requests.md` | 12 | Same 21-word quote | 9-word quote + paraphrase; `[THESIS]` |
| `docs/data/sources.md` | 14 | Same statement quoted at 28 words | 9-word quote + paraphrase |
| `docs/data/sources.md` | 13 | Phrase in quotation marks that is not verbatim in the thesis (p. 82); no label | Paraphrase; citekey and `[THESIS]` added |
| `docs/literature/notes/morera2024phd.md` | 31 | Quote of 17 words (p. 82) | Paraphrase |
| `docs/literature/notes/bonet2010cjfr.md` | 24 | Second quote from p. 348 (other at line 44) | Paraphrase, page added |
| `docs/literature/notes/morera2024ecoinf.md` | 55 | Second quote from p. 8 (other at line 52) | Paraphrase |
| `docs/literature/notes/nuytinck2005phd.md` | 30 | Four quoted soil descriptors from pp. 83–84 | Paraphrase |
| `docs/literature/notes/nuytinck2005phd.md` | 42 | Second quote of the p. 83 habitat phrase (first at line 29) | Paraphrase |
| `docs/literature/notes/peral2017aemet.md` | 43 | Second quote from the v2 README (other at line 42) | Paraphrase |
| `docs/literature/notes/morera2019cuadsecf.md` | 27 | Two quotes (lines 27, 30); pages not checkable, no local text | Line 27 paraphrased |
| **3. Quotes (rest)** | | Remaining multi-quote pages hold terms or names, not prose, and were kept: taxon names and the group label "marketed" (`buntgen2015funeco`, `demiguel2014foreco`, `karavani2018agrformet`), variable names (`ponce2023foreco` 41), vernacular names (`nuytinck2005mycotaxon` 47), and place names quoted to record the printed spelling (`nuytinck2005mycotaxon` 38, three on p. 134; `nuytinck2005phd` 39 and 53). Other quotes over 15 words are author lists, our own run-log message (ADR-0023 154) and our own text | — |
| **4. Copied text** | | **None found** beyond the quotes above. Of the 102 shared spans ≥ 10 words: titles, author lists, journal/volume/DOI strings in note headers and reference lists; the thesis data statement (fixed above); quotes ≤ 15 words; a species–host list (`nuytinck2005phd` 33, 13 words of names); an algorithm step (`thornton1997jhydrol` 30); a published equation (`martinezdearagon2007foreco` 38, `research/site-stand.md` 84); collection coordinates; a row of digits (`modeling/hypothesis-tests.md` 1179) | — |
| `docs/index.md` | 27–31 | "Key findings" bullets without citekeys or labels | Citekeys and labels from the synthesis pages (`[PR-FT]`, `[PR-SUPP]`, `[INF]` for derived optima) |
| `docs/model-card.md` | 23, 53, 57, 59–62 | Limitations and benchmark without labels; CV ≈ 142% without source | Labels added; CV attributed to Olano et al. 2020 (`climate-drivers.md` §5) |
| `docs/research/index.md` | 7, 9 | Executive summary: several claims without label or source | Citekeys and labels from the pages it summarises |
| `docs/research/site-stand.md` | 88 | Bullet without label | Table 3 and `[PR-FT, LAC]` |
| `docs/modeling/hypotheses.md` | 24 | History log quotes test results without labels | One sentence under the heading: results are `[DATA]` from the linked tests |
| **5. Labels (rest)** | | Accepted after triage: protocol and implementation text (`final-evaluation.md`, `m1.md`, `m2.md`, `baselines.md`, `weekly-table.md`), bullets under a labelled source paragraph (`climate-drivers.md`, `site-stand.md`), the `conflicts.md` "Still open" table (sources named per row, `[INF]` marked), architecture descriptions | — |
| `docs/research/index.md` | 3 | Link to the folder `literature/notes/`, which has no page on the site (MkDocs INFO) | Links to the literature index |
| `mkdocs.yml` | 9 | `docs/requirements.txt` published at `/docs/requirements.txt` (deferred from Task 4) | `/requirements.txt` added to `exclude_docs` (no changelog entry: not docs content) |

All docs fixes are logged in `docs/research/changelog.md`, section "20 November — public docs site". No heading was renamed, so no anchor used by `web/content/findings.ca.json` changed. No finding, sign or hypothesis status changed, and no ADR status changed; the model card gained one sourced figure (78% of forest private, DAAM 2013, from site and stand §5).

## Owner decisions

| # | Item | Recommendation |
|---|---|---|
| 1 | The home page's status box (2026-11-11) says "No web app yet, and no predictions are published", and the model card's status says neither model is released. Both become false the day the site goes live with the map | Update both texts as part of the deploy (plan 4), with the release date |
| 2 | `docs/data/access-requests.md` still shows the CTFC–UdL request as "Draft — not yet sent (as of 2026-10-19)", names the researchers it would go to and mentions an informal approach to one of them first. Since 2026-10-24 the project is presence-only. ADR-0006 also says a request "is being prepared" | Either record its real state (not sent; set aside when the project went presence-only), or leave the page out of the public site (`exclude_docs`). The names are the papers' public authors, so nothing confidential is exposed either way |
| 3 | The model card's "Authors" no longer names the owner (fixed under category 2) | Restore a name only if the owner wants public credit; a project or handle name works too |

## Rebuild

`npm --prefix web run build:site` after all fixes → exit 0. The Next build passes, MkDocs `--strict` builds `web/out/docs` with no warning and no INFO about links (the one INFO line of the first rebuild was removed by the link fix above), and `ok: findings.ca.json passes all checks`. In the built output: no `requirements.txt`, no `superpowers/`, no e-mail address, owner's name or absolute local path. `web/out/docs` is 8.3 MB (`web/out` 12 MB), the same build output as before, gitignored. `./scripts/lit/check.py`: 52 notes, 0 errors, 3 warnings that were there before (no local files for two in-corpus sources; one article without DOI).
