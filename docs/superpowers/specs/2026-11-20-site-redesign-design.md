# Site redesign: design

- **Status:** the owner delegated the redesign on 2026-11-20 ("et deixo 100% al càrrec de tota aquesta refurbish … triar la direcció"), then asked to see the directions through impeccable and chose the **botanical folio** on its decision page the same day. The owner reviews the result before merge.
- **Scope:** the look of the whole public site: the map (`/`), `/troballes`, `/sobre`, the error pages, and the MkDocs site under `/docs`. No change to data, model, copy meaning, routes or behaviour.
- **Method:** the owner's "passada crítica" flow (`subur-frontend/references/passada-critica.md`), with `impeccable` for direction and audit and `frontend-design` for calibration. Product truth: [`web/PRODUCT.md`](../../../web/PRODUCT.md).

## 1. Intent

The site works but looks like defaults: system font, a plain text header, stock buttons, an all-blue map whose top two bands are hard to tell apart, and a stock indigo MkDocs theme that does not belong to the rest. The owner wants it to "look much better". The redesign must make the forecast easier to read at a glance and make the three surfaces feel like one site, without making the forecast look more certain than it is.

## 2. Goals, non-goals, anti-goals

| | |
|---|---|
| **Goals** | One recognisable visual world across map, findings, about and docs. A map whose five bands read instantly on a phone outdoors. A header that works at 320 px. Self-hosted type. Dark mode that is designed, not inverted. |
| **Non-goals** | New features, new data, new routes, reworded factual copy, a landing page, imagery we do not own. |
| **Anti-goals** | Anything that implies precision the model does not have (no glowing "hot spots", no gradients between bands, no point markers). Third-party requests at runtime beyond basemap tiles (no font CDN). A look a reader could guess from the category alone (generic weather-app blue). The folio's cream and serif are the owner's explicit choice: execute them at full craft (engraving, rules, plates), never as soft "cosy mushroom" decoration. |

## 3. Constraints (unchanged from the forecast spec)

- Five bands on one fixed scale for every week; cells outside the area of applicability greyed with a note; records never as points; basemap attribution kept (forecast spec §5.4).
- Catalan copy in `web/src/strings/ca.ts`; English docs published as is. New copy only where a new visual element needs a label, and in `ca.ts`.
- WCAG AA text contrast; every band fill ≥ 3:1 against the basemap surface `#f8f4f0` (WCAG 1.4.11), monotone lightness so the scale reads without hue.
- Static export; unit tests, e2e, `build:site` stay green.

## 4. Approaches considered

| | Approach | Trade-off |
|---|---|---|
| A | Polish the current look (better spacing, a font, keep the blue map) | Cheap; stays generic; does not fix the band legibility or make the docs belong |
| B | The **field-guide plate** of *Lactarius deliciosus* (white plate, verdigris action, zoned-cap mark) | The roll's assignment; built as Task 1's first pass, then replaced by the owner's choice |
| **C (chosen by the owner)** | The **botanical folio**: one plant followed through its season on plates of one fixed scale | The owner's pick on impeccable's decision page (2026-11-20); a cream, engraved, editorial world that the orchestrator had declined as "the cream-and-serif default" — the owner's choice wins |
| D | Hiking map (Editorial Alpina / ICGC 1:25,000) | The orchestrator's pick card; not chosen |

Decision round: `impeccable concept-seed` (seed `84c56d51`, operate mode) assigned B; the owner saw the decision page with B, the pick card D, the competitive "warm consumer app", four declined challengers and the category standard, and chose the declined **botanical folio** ("adopt anyway").

## 5. The world: "foli botànic"

A botanical folio that follows one organism through its season, translated into a working forecast. The organism is the rovelló; the season is September to December.

- **Palette (folio grammar, rovellons facts):**
    - Plate cream ground (`≈ #F6F1E6`), sepia hairline rules (`≈ #D9CDB5`), graphite ink for text and labels (`≈ #2b2a27`; no tinted pure-black default).
    - The organism's own colours are the only saturation: rovelló saffron→rust carries the forecast bands (monotone lightness, each band ≥ 3:1 on the basemap `#f8f4f0`), and pine **leaf green** (`≈ #2E5E3D`, the host tree) is the single action colour: primary buttons, links, focus rings, the selected cell's ring, the active nav mark. Sage (`≈ #7FA37A`) only as a quiet secondary tint.
    - Dark scheme: the same folio at night — deep walnut-sepia ground, cream ink, sepia rules darkened; leaf green lightened for contrast. The map's basemap and bands do not change.
    - Outside-applicability cells: a quiet cool grey, no heavy outline.
- **Type:** an engraved old-style serif for display, headings, Read-page body, italic Latin names and letter-spaced small-caps labels (stage labels, key labels): **EB Garamond** (OFL). Atkinson Hyperlegible Next (already in `docs/assets/fonts/`) stays for the map's operational UI: controls, numbers, small labels on phones. Alegreya is dropped. Small caps are allowed for short labels (the folio's stage labels) but never as an eyebrow above a heading.
- **Signature: the season as fixed-scale plates.** The folio's arched plates on one baseline become the season of the forecast: arched plate frames, a dotted stage line with the selected week as a filled dot, every plate at one fixed scale (the five-band key, the season profile, the cell's season chart). The brand mark is the rovelló's zoned cap drawn as an engraved hairline etching (concentric zones), not filled discs.
- **Material:** fiber-paper ground (flat colour; no raster texture unless sourced with provenance), engraved double-hairline frames with small corner ornaments drawn as SVG, arched plate frames, a primary button filled leaf green with an inset hairline frame, secondary buttons as outlined frames.
- **Imagery:** where a Read page needs a plate, use a **public-domain historical botanical plate** of *Lactarius deliciosus* (e.g. Sowerby or Bulliard, via Wikimedia Commons), with its source, author, date and licence recorded beside the file and in the page's credits. Never an invented or AI-generated "historical" plate.
- **Composition:** folio grammar — a framed page, columns divided by sepia rules, italic species names, small-caps labels, arched plates. On the map (Operate) the folio frames the controls, never the map itself: the map stays full-bleed and the forecast leads. On phones the week controls sit in a bottom sheet within thumb reach.

Raises kept from the first round: the chosen object burns brightest (selected cell ringed in leaf green); one action colour only on pressables; one fixed scale everywhere.

## 6. Per surface

| Surface | Mode | What changes |
|---|---|---|
| Header (all Next pages) | — | One row: the etched zoned-cap mark + "Rovellons" in the display serif + nav. Measured breakpoint; below it a real menu (subur-frontend rules). `aria-current`. |
| Map `/` | Operate | Saffron ramp; quieter outside-AOA cells; selected cell ring; the key as five arched band plates on one baseline with small-caps labels and fixed % ranges; the week scrubber as a dotted stage line; restyled panel, buttons, status, cell panel and "A prop meu"; bottom sheet on phones. |
| `/troballes` | Read | A folio: a framed page, a historical plate of the rovelló, the register summary, the three groups as chapters; each item an entry divided by sepia rules, status and evidence as small-caps labels, the "Què vol dir per a tu" note as the folio's observation line. |
| `/sobre`, 404, error | Read | Same folio frame, type and rhythm. |
| `/docs` (MkDocs Material) | Read | Cream ground, sepia rules, EB Garamond, leaf-green links, the etched mark as logo, a quieter header with links back to the site; Material's own components kept. |

## 7. Left to the builder

Exact hexes (within the rules above, validated for contrast and monotone lightness), type scale, spacing, the mark's drawing, the menu breakpoint (measured), the bottom-sheet mechanics, how the docs theme overrides are split between `mkdocs.yml` and `extra.css`.

## 8. Finish

Bounded audit: `impeccable detect`, `critique` and `audit` on the built site, fix P0 and P1, at most one more round. Verification: no horizontal overflow from 320 to 1920 px on every page, the header at 320/768/1023/1024 px and landscape, unit + e2e + `build:site` green. `DESIGN.md` written from the built world at the end.
