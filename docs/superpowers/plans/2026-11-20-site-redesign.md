# Site redesign Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Give the whole public site (map, `/troballes`, `/sobre`, error pages, `/docs`) one distinct visual world, the "làmina de camp", and fix the legibility and honesty problems the adversarial review found.

**Architecture:** Design tokens and self-hosted fonts in `web/src/app/globals.css` and one shared font folder (`docs/assets/fonts/`) used by both Next (`next/font/local`) and MkDocs (`extra_css`). Shared primitives (`BrandMark`, `Button`, `Icon`) under `web/src/ui/`. Map surfaces restyled on those tokens; MkDocs Material themed through `mkdocs.yml`, `docs/stylesheets/extra.css`, `docs/javascripts/evidence.js` and a `custom_dir` header override.

**Tech Stack:** Next.js 16 static export, Tailwind 4 (`@theme`), MapLibre GL 5 + deck.gl 9, vitest + Testing Library, Playwright 1.65.1 (cached Chromium only), MkDocs Material 9 (`docs/requirements.txt`). No new npm or Python dependencies.

**Spec:** [docs/superpowers/specs/2026-11-20-site-redesign-design.md](../specs/2026-11-20-site-redesign-design.md). Inputs: `web/PRODUCT.md`, the direction contract at `web/.impeccable/surfaces/src-app-page-tsx.md`, and the adversarial review (copied to `docs/superpowers/plans/2026-11-20-site-redesign-review.md` in Task 1, referenced below as AR with its item IDs).

## Global Constraints

- **World (spec §5, the owner's choice: botanical folio):** plate cream ground, sepia hairline rules, graphite ink (no `#111`/`#0a0a0a` defaults); dark scheme = the folio at night (walnut-sepia ground, cream ink). Rovelló saffron→rust carries only the forecast; **leaf green** carries only what can be pressed (buttons, links, focus rings, selected-cell ring, active nav mark). **EB Garamond** for display, headings, Read-page body, italic Latin names and letter-spaced small-caps short labels; **Atkinson Hyperlegible Next** for the map's operational UI and numbers. Alegreya is dropped. No eyebrows above headings, no section numbers, no cards as page structure, no gradient text, no glass, no `border-left`/`border-right` > 1px accents, no default soft grey shadow on everything, no Unicode/emoji icons.
- **Signature:** the season on fixed-scale arched plates — the five-band key as arched plates on one baseline, the week scrubber as a dotted stage line with a filled dot for the selected week, every plate at one fixed scale. The brand mark (header, favicon, docs logo) is the rovelló's zoned cap as an engraved hairline etching.
- **Imagery:** only public-domain or openly licensed historical plates of *Lactarius deliciosus*, with source, author, date and licence recorded beside the file and credited on the page; never generated "historical" art.
- **shadcn/ui (owner, 2026-11-20):** components come from shadcn (CLI from `web/`, `components.json` new-york + lucide) before any hand-built control: Button, Sheet (mobile menu, phone bottom sheet, cell panel on phones), Slider (week scrubber), Select (season), ToggleGroup (radius), Badge (status/evidence labels), Separator, Skeleton, Tooltip. Colours through shadcn semantic tokens (`--background`, `--primary` = leaf green, `--border` = sepia, …) plus the project tokens (`--band-0…4`); folio variants live inside `components/ui/*.tsx`; no raw colours or manual `dark:` overrides in components. The folio's own vocabulary (`FolioFrame`, `ArchPlate`) stays in `web/src/ui/`. Follow the shadcn skill rules and the subur-frontend "shadcn primer". The CLI's dependency installs are approved; report packages and size.
- **Amendment (2026-11-20):** Task 1 was first built for the field-guide plate (white, verdet, Alegreya, filled-disc zoned cap). Where a task below says *verdet*, read *leaf green*; *Alegreya*, read *EB Garamond*; *plate white / pine ink*, read *cream / graphite*; *the zoned cap as map key*, read *arched band plates on one baseline*. Task 1 gets a rework round to the folio before Task 2.
- **Forecast scale:** five bands, one fixed scale for every week; monotone lightness; every band fill ≥ 3:1 against `#f8f4f0` (the ICGC basemap surface); adjacent OKLCH ΔL ≥ 0.06; outside-AOA cells greyed and in the legend; records only as counts per cell, never points.
- **Copy:** `web/src/strings/ca.ts` is approved; no factual rewording. New strings only as labels for new elements, in `ca.ts`, listed in the task report for the owner. English docs content unchanged except where a task says so (log docs edits in `docs/research/changelog.md`).
- **Privacy:** no runtime third-party requests except basemap tiles: fonts self-hosted, no Google Fonts (Next or MkDocs).
- **Contrast:** text ≥ 4.5:1 (large ≥ 3:1) in both schemes; focus visible.
- **Fonts:** OFL files committed under `docs/assets/fonts/` with their `OFL.txt`; woff2, `latin` + `latin-ext` subsets only; each file ≤ 500 KB (pre-commit limit).
- **Tooling:** npm scripts via `npm --prefix web …`; Python only via uv; no `npm install`, no `playwright install`. Tests stay green: `npm --prefix web test`, `typecheck`, `lint`, `build:site` (fixture), `e2e` (fixture build). Commits: Conventional Commits, scope `web` or `docs`, attribution line.

## Review Focus

1. **A phone at 320–390 px, outdoors.** Header in one row (or a real menu), the whole of Catalonia in the first view, the week controls in thumb reach, no text under 14 px for map-reading labels. Task 1 (nav test) and Task 2 (fitBounds test), plus the finish verification at 320/390/768/1023/1024/1280/1440/1920 and 667×375.
2. **Dark mode.** Every surface designed for dark, and the map's band colours unchanged on the light basemap. Task 1 tokens test; finish screenshots in both schemes.
3. **A reader taking a colour for a probability.** The key shows each band's fixed range in % and a share note; the cell chart uses one fixed scale with the 95% ribbon. Tasks 2 and 3 tests.
4. **An inference that looks like a finding.** `/troballes` gives conjectures a visibly different form from tested results. Task 4 test.
5. **A font or style request to a third party.** The built `web/out` contains no `fonts.googleapis.com` / `fonts.gstatic.com`. Task 5 adds the guard to `web/scripts/build-docs.sh` over all of `web/out`.

---

### Task 1: Foundations — tokens, fonts, mark, primitives, header

**Implementer model:** opus

**Files:**
- Create: `docs/assets/fonts/` (woff2 + `OFL.txt` per family), `web/src/app/fonts.ts`, `web/src/ui/BrandMark.tsx`, `web/src/ui/Button.tsx`, `web/src/ui/Icon.tsx`, `web/src/app/icon.svg`, `web/tests/unit/palette.test.ts`, `web/tests/unit/sitenav.test.tsx`, `docs/superpowers/plans/2026-11-20-site-redesign-review.md` (copy of AR)
- Modify: `web/src/app/globals.css`, `web/src/app/layout.tsx`, `web/src/map/palette.ts`, `web/src/ui/SiteNav.tsx`, `web/src/strings/ca.ts`

**Interfaces:**
- Produces: CSS custom properties and Tailwind `@theme` tokens: `--color-ground`, `--color-ink`, `--color-ink-muted`, `--color-rule`, `--color-verdet` (action), `--color-verdet-ink` (text on verdet), `--color-band-0…4`, `--font-ui`, `--font-display`, `--header-h`; utilities `bg-ground`, `text-ink`, `font-display`, etc. `PALETTE` (same shape as today: `{ light: Ramp; dark: Ramp; outside: string }`), `OUTSIDE_EDGE`, `BASEMAP_SURFACE` unchanged names. `BrandMark({ size?: number; title?: string })`. `Button({ variant: "action" | "quiet"; size?: "md" | "sm"; …button props })`. `Icon({ name: "chevron-left" | "chevron-right" | "close" | "menu" | "locate"; size?: number })` — authored SVG, one stroke weight, `aria-hidden`.

- [ ] **Step 1: Copy AR** to `docs/superpowers/plans/2026-11-20-site-redesign-review.md` from `/private/tmp/claude-501/-Users-mariovilar-github-projects-rovellons/eac4d007-44c8-42cd-92de-ca538ff5babd/scratchpad/adversarial-review.md` (it holds no paper text or personal data).
- [ ] **Step 2: Write failing tests.**
    - `palette.test.ts`: for each band in `PALETTE.light`, WCAG contrast vs `BASEMAP_SURFACE` ≥ 3.0; OKLCH lightness strictly decreasing from band 0 to 4 with every adjacent gap ≥ 0.06; hue of every band within the orange range 30°–75° (OKLCH h); `PALETTE.dark` equals `PALETTE.light`.
    - `sitenav.test.tsx`: a link with accessible name "Rovellons, inici" pointing to `/`; the current route's link has `aria-current="page"`; the docs link has `hreflang="en"`; the menu button (rendered for narrow layouts) has `aria-expanded` false → true on click, `aria-controls` pointing at the panel, and Escape closes it and returns focus to the button.
- [ ] **Step 3: Run them, expect failure.**
- [ ] **Step 4: Fonts.** Download Atkinson Hyperlegible Next (variable or 400/700 + italic 400) and Alegreya (400, 700, italic 400) woff2, latin + latin-ext, from the Google Fonts CSS API (send a generic browser User-Agent, no project data), with each family's OFL text, into `docs/assets/fonts/`. Load them in Next with `next/font/local` from that folder (`web/src/app/fonts.ts`, `display: "swap"`), exposing `--font-ui` and `--font-display`.
- [ ] **Step 5: Tokens and base.** Replace the create-next-app tokens in `globals.css` with the world's tokens for light and dark (`prefers-color-scheme`), a fixed rem type scale (ratio ≈ 1.2; body 1rem/1.55 Atkinson; headings Alegreya), `font-variant-numeric: tabular-nums` utility, themed `::selection`, focus-visible ring (2 px verdet, offset 2 px), caret, scrollbars, `<meta name="theme-color">` per scheme in `layout.tsx`.
- [ ] **Step 6: Ramp.** New saffron→rust `RAMP` in `palette.ts` (5 hexes chosen by you; rewrite the comment block with the computed contrasts and ΔL as `[INF: computed]`), new `outside` grey and `OUTSIDE_EDGE` quieter than today but the edge still ≥ 3:1 on `#f8f4f0` (AR P2-11).
- [ ] **Step 7: BrandMark + icon.** The zoned cap: five concentric circles, band 0 outermost to band 4 centre, hairline separation; `icon.svg` the same drawing (Next app icon). Primitives `Button` and `Icon` as in Interfaces (AR P3-1, P3-3).
- [ ] **Step 8: Header.** `SiteNav`: one row at `--header-h` (56 px), BrandMark + "Rovellons" linking home (`aria-label="Rovellons, inici"`), links Mapa / Troballes / Sobre / Documentació with ≥ 44 px targets, active link marked with a verdet underline bar drawn by you (not the default underline), docs link `hreflang="en"` plus a small "(en anglès)" marker (new string `ca.nav.docsLang`). Measure the row's width at 320 px; below the measured breakpoint use a menu button with a panel under the header (subur-frontend `references/navbar.md` rules: Escape, focus in/out, route change closes, no scroll behind, works without JS via `<details>` or a fallback row). Layout: the document scrolls on content pages; the map page keeps its fixed column (AR P3-6).
- [ ] **Step 9: Run tests, typecheck, lint, `build` (fixture) and `e2e`** → green. Fix any existing unit test the new palette or nav breaks by updating its expectation to the new design, not by weakening it.
- [ ] **Step 10: Commit** `feat(web): add the field-guide tokens, fonts, mark and header`.

### Task 2: Map I — view, layers, key, page layout

**Implementer model:** opus

**Files:** Modify `web/src/map/view.ts`, `web/src/map/MapView.tsx`, `web/src/map/layers.ts`, `web/src/ui/Legend.tsx`, `web/src/ui/StatusBar.tsx`, `web/src/app/page.tsx`, `web/src/strings/ca.ts`; tests `web/tests/unit/view.test.ts`, `web/tests/unit/layers.test.ts`, new `web/tests/unit/legend.test.tsx`.

**Interfaces:**
- Consumes: Task 1 tokens, `PALETTE`, `BrandMark`, `Button`, `Icon`.
- Produces: `CATALONIA_BOUNDS: [[w, s], [e, n]]` and `initialView(width, height, padding)` in `view.ts`; `Legend({ thresholdsE4: number[] })`; `MapView` prop `ranked?: number[]` (cell indices in rank order, drawn as numbers 1…n).

- [ ] **Step 1: Failing tests.**
    - `view.test.ts`: the initial view for 390×844 and 1280×800 contains all four corners of `CATALONIA_BOUNDS` (AR P1-1; replaces the fixed zoom 7.4).
    - `layers.test.ts`: band cells use `PALETTE.light[band]`; the selected cell gets a verdet ring wider than other edges; outside-AOA cells use the new outside colours; a `TextLayer` draws ranks 1…n on `ranked` cells.
    - `legend.test.tsx`: given a manifest's `band_thresholds_e4`, the key shows the five band names with their fixed ranges in % (via the existing `formatE4`), the outside-AOA entry, a "no forest shown" entry (new string), and a share note (new short string pointing to /sobre; reuse "No és la probabilitat de trobar-ne." from `ca.about.what` by extracting it to its own key without changing its words).
- [ ] **Step 2: Run, expect failure.**
- [ ] **Step 3: Implement.**
    - `fitBounds` to Catalonia with padding for the overlays (AR P1-1).
    - Layers: saffron ramp, a hairline band edge if needed for 3:1, quiet outside cells (AR P2-11), the verdet ring on the selected cell, ranks on "a prop meu" cells (AR opp. 6).
    - The key is the zoned cap drawn large with its five rings labelled and ranged (AR P1-4, opp. 1).
    - Page layout per the direction contract's FIRST VIEWPORT: the week date ("Setmana del …") is the map page's heading, set in Alegreya; the data-through line becomes secondary (AR P2-10). Desktop: one plate panel floating bottom-left holding the key, the week controls and the week's label. Phones (< 768 px): the same content in a bottom sheet with the slider within thumb reach; the cell panel keeps its sheet behaviour. Map-reading labels ≥ 14 px on phones (AR P2-13). The week label is plain text, not a chip, with a distinct treatment for in-sample training weeks (AR P2-9). Loading state: a skeleton of the panel over the basemap (AR P3-2). Replace Tailwind blue and `#111` literals (AR P2-5, P2-6).
- [ ] **Step 4: Tests, typecheck, lint, build, e2e** → green (update e2e selectors only where the structure moved; keep every assertion's intent).
- [ ] **Step 5: Commit** `feat(web): redraw the map in the field-guide world`.

### Task 3: Map II — week scrubber, cell panel, "a prop meu"

**Implementer model:** opus

**Files:** Modify `web/src/ui/WeekSlider.tsx`, `web/src/ui/SeasonChart.tsx`, `web/src/ui/CellPanel.tsx`, `web/src/ui/Nearby.tsx`, `web/src/app/page.tsx` (props only), `web/src/strings/ca.ts`; tests `web/tests/unit/weekslider.test.tsx`, `cellpanel.test.tsx`, `nearby.test.tsx`, new `seasonchart.test.tsx`.

**Interfaces:**
- Consumes: Task 1 primitives; Task 2's page layout and `Legend` thresholds; `loadSeason`, `findsByCell`, `formatE4`.
- Produces: `WeekSlider` unchanged props, but its range covers only the selected season (AR P1-2); `SeasonProfile({ season, thresholdsE4, selected })` — an SVG strip under the slider, one column per week stacked by the share of that week's cells inside the area of applicability in each band (every cell in `cells.json` is a shown forest cell; `thresholdsE4` is the manifest's 4 band boundaries), selected week marked (AR opp. 2); `SeasonChart({ values, lo, hi, thresholdsE4, findsWeeks, selected })` on one fixed y-scale for every cell: top = `niceMax(2 × max(thresholdsE4))`, values above clipped with a marker (AR P1-5, opp. 3).

- [ ] **Step 1: Failing tests.** `weekslider`: the range's min/max are the first/last week of the selected season; changing the season keeps the same position in the season, clamped. `seasonchart`: two cells with different maxima render the same y-axis top; the ribbon path exists when `lo/hi` are given; band zones drawn behind the line. `cellpanel`/`nearby`: buttons are `Button`, close uses `Icon name="close"` with the existing accessible label.
- [ ] **Step 2: Run, expect failure.**
- [ ] **Step 3: Implement** the season-scoped slider with prev/next using `Icon` chevrons (keep the text "setmana"), the season profile strip, the fixed-scale chart with ribbon and records ticks (past weeks only, the map's rule), and restyled cell panel and "a prop meu" (one verdet action, hairline plate frames, no default shadows: one offset soft shadow token at most).
- [ ] **Step 4: Tests, typecheck, lint, build, e2e** → green.
- [ ] **Step 5: Commit** `feat(web): scope the week scrubber to the season and redraw the cell panel`.

### Task 4: Read surfaces — /troballes, /sobre, error pages

**Implementer model:** sonnet

**Files:** Modify `web/src/ui/FindingsView.tsx`, `web/src/ui/FindingCard.tsx`, `web/src/app/sobre/page.tsx`, `web/src/app/sobre/GbifDois.tsx`, `web/src/app/not-found.tsx`, `web/src/app/error.tsx`, `web/src/app/global-error.tsx`, `web/src/strings/ca.ts`; tests `web/tests/unit/findings.test.tsx`, `sobre.test.tsx`, `errorpages.test.tsx`.

- [ ] **Step 1: Failing tests.** Findings: hypothesis items lead with their status (from the register) as the first element after the title; conjecture items carry a visible `[INF]`/"Conjectura" marker and a different container element or class from findings; a register summary at the top lists each hypothesis item's ID and status, linking to `#<item id>` (AR P1-6, opp. 5). Sobre: prose measure ≤ 65ch; one merged credits list still containing every GBIF DOI URL (AR P2-3, P3-4).
- [ ] **Step 2: Run, expect failure.**
- [ ] **Step 3: Implement** species-account layout: rules between items instead of cards; "Què vol dir per a tu" as a hanging line in the practical-note style, not a nested box; the three groups as chapters with distinct forms; heading scale from Task 1 (AR P2-2, P2-4). Error/404 pages in the same type and rhythm with `Button`.
- [ ] **Step 4: Tests, typecheck, lint, build, e2e** → green.
- [ ] **Step 5: Commit** `feat(web): set findings and about as field-guide accounts`.

### Task 5: Docs theme

**Implementer model:** sonnet

**Files:** Modify `mkdocs.yml`, `web/scripts/build-docs.sh`, `docs/index.md` (H1 only), `docs/research/changelog.md`; create `docs/stylesheets/extra.css`, `docs/javascripts/evidence.js`, `docs/overrides/partials/header.html` (or the smallest Material block override that adds the site links), `docs/assets/mark.svg`.

- [ ] **Step 1: Theme.** `theme.font: false`; `@font-face` in `extra.css` from `../assets/fonts/` (Task 1 files); palette custom for `default` and `slate` mapped to the Task 1 tokens (header pine ink or ground with hairline rule, links and accents verdet, headings Alegreya); `logo` and `favicon` = `assets/mark.svg` (the Task 1 BrandMark drawing); `custom_dir: docs/overrides` with header links back to the site: "Map" → `/`, "Findings" → `/troballes`, "About" → `/sobre` (English labels, the docs are English); remove the empty `repo_url` (AR P1-7, P1-8, P2-14, P3-7).
- [ ] **Step 2: Evidence chips.** `evidence.js` adds a class to inline `code` elements whose text matches `^\[(PR-FT|PR-SUPP|PR-ABS|THESIS|INST|GUIDE|ANEC|DATA|INF)\]$`; `extra.css` styles them as small chips in the site's stamp style (AR opp. 8). Works with Material's instant navigation if enabled (it is not today; keep it off).
- [ ] **Step 3: H1.** Retitle `docs/index.md`'s H1 without the spaced em dash (e.g. "Rovellons documentation"); log it in the changelog. Do not touch the status admonition (owner decision 1 of the docs review, deferred to deploy).
- [ ] **Step 4: Guard.** In `web/scripts/build-docs.sh`, after the existing checks, fail if any file under `web/out` contains `fonts.googleapis.com` or `fonts.gstatic.com`.
- [ ] **Step 5: Verify** `npm --prefix web run build:site` → exit 0 (strict MkDocs, guards, findings check). Screenshot `/docs/` and `/docs/modeling/m2/` at 1280 and 390 in both schemes and look at them.
- [ ] **Step 6: Commit** `feat(docs): theme the docs site in the field-guide world`.

### Finish (orchestrator)

Not a subagent task. After Task 5: build against the real bundle; screenshots of every page at 1440 and 390 in both schemes; overflow check 320–1920 (+ 667×375); `impeccable detect --json` on the changed files; a fresh opus finish reviewer (critique + audit criteria, direction contract, screenshots); one fix wave for P0/P1; at most one more round; then `DESIGN.md` from the built world (impeccable `document` reference); whole-branch code review; serve for the owner.
