# Site redesign: design

- **Status:** decided by the orchestrator on the owner's delegation, 2026-11-20 ("et deixo 100% al càrrec de tota aquesta refurbish … triar la direcció"). The owner reviews the result, not this document, before merge.
- **Scope:** the look of the whole public site: the map (`/`), `/troballes`, `/sobre`, the error pages, and the MkDocs site under `/docs`. No change to data, model, copy meaning, routes or behaviour.
- **Method:** the owner's "passada crítica" flow (`subur-frontend/references/passada-critica.md`), with `impeccable` for direction and audit and `frontend-design` for calibration. Product truth: [`web/PRODUCT.md`](../../../web/PRODUCT.md).

## 1. Intent

The site works but looks like defaults: system font, a plain text header, stock buttons, an all-blue map whose top two bands are hard to tell apart, and a stock indigo MkDocs theme that does not belong to the rest. The owner wants it to "look much better". The redesign must make the forecast easier to read at a glance and make the three surfaces feel like one site, without making the forecast look more certain than it is.

## 2. Goals, non-goals, anti-goals

| | |
|---|---|
| **Goals** | One recognisable visual world across map, findings, about and docs. A map whose five bands read instantly on a phone outdoors. A header that works at 320 px. Self-hosted type. Dark mode that is designed, not inverted. |
| **Non-goals** | New features, new data, new routes, reworded factual copy, a landing page, imagery we do not own. |
| **Anti-goals** | Anything that implies precision the model does not have (no glowing "hot spots", no gradients between bands, no point markers). Third-party requests at runtime beyond basemap tiles (no font CDN). A look a reader could guess from the category alone (generic weather-app blue, or rustic cream-and-serif mushroom cosiness). |

## 3. Constraints (unchanged from the forecast spec)

- Five bands on one fixed scale for every week; cells outside the area of applicability greyed with a note; records never as points; basemap attribution kept (forecast spec §5.4).
- Catalan copy in `web/src/strings/ca.ts`; English docs published as is. New copy only where a new visual element needs a label, and in `ca.ts`.
- WCAG AA text contrast; every band fill ≥ 3:1 against the basemap surface `#f8f4f0` (WCAG 1.4.11), monotone lightness so the scale reads without hue.
- Static export; unit tests, e2e, `build:site` stay green.

## 4. Approaches considered

| | Approach | Trade-off |
|---|---|---|
| A | Polish the current look (better spacing, a font, keep the blue map) | Cheap; stays generic; does not fix the band legibility or make the docs belong |
| **B (chosen)** | A new visual world from the subject: the **field-guide plate** of *Lactarius deliciosus* | Distinct and true to the subject; costs a full pass over every surface and the docs theme |
| C | The forecast as an official bulletin (fire-danger "Pla Alfa" map grammar) | Familiar to foragers; reads as alarm (red = danger), the wrong semantics for "good week" |

B came out of `impeccable concept-seed` (seed `84c56d51`, operate mode, assigned index 4 of a grounded list ordered by resonance: hiking map → fire-danger bulletin → peasant almanac → **field-guide plate** → tree rings → market price tags → herbarium label). The owner delegated the choice, so the decision page was not served.

## 5. The world: "làmina de camp"

A mycological field-guide plate, translated into a working map interface. The plate's material is the mushroom itself.

- **Palette, from the specimen:**
    - *Rovelló* saffron-to-rust carries the forecast: the five bands become one saffron ramp, pale apricot → deep rust (the cap of *L. deliciosus* is literally rust-orange; "rovelló" means "little rust"). Monotone lightness, each step ≥ 3:1 on the basemap.
    - *Verdet* (verdigris), the green stain where the flesh bruises, is the single action colour: buttons, links, focus rings, the selected cell's ring. Nothing else is verdigris.
    - Ground: clean plate white with pine-ink text in light mode; deep pine-needle green-black in dark mode (a forager reading at dusk). No cream.
    - Outside-applicability cells: a quiet cool grey without the heavy outline, so the forecast leads.
- **Type:** Atkinson Hyperlegible Next for interface, body and numbers (designed for legibility; tabular figures for dates and shares). Alegreya for headings and the Latin binomial, its italic used only for scientific names, as field guides do. Both self-hosted (OFL), one copy shared by the Next site and the docs.
- **Signature: the zoned cap.** The cap of *L. deliciosus* has concentric zones. The site's mark is that cap drawn as five concentric rings in the five band colours, and the map legend is the same object, labelled from "molt baix" (outer ring) to "molt alt" (centre). The scale and the brand are one drawing.
- **Composition:** plate grammar. Hairline frames, a key ("clau") box, labels set small in the interface face, no eyebrows, no numbered sections, no card grid as page structure. On the map: the selected cell burns brightest (verdigris ring) and everything else recedes. On phones the week controls sit in a bottom sheet within thumb reach; the action colour appears only where something can be pressed.

Raises from the challengers the roll dealt (each declined as a whole world):

- *Transit diagram:* the chosen object burns brightest; focus without losing context.
- *Warm consumer app:* one saturated action colour reserved strictly for what can be pressed; thumb-reachable controls on phones.
- *Botanical folio:* every plate at the same scale and ground; the season chart and the band ramp never change scale.
- *Star atlas:* the object under the eye is ringed in the annotation colour.

## 6. Per surface

| Surface | Mode | What changes |
|---|---|---|
| Header (all Next pages) | — | One row: the zoned-cap mark + "Rovellons" + nav. Measured breakpoint; below it a real menu (subur-frontend rules). `aria-current`. |
| Map `/` | Operate | Saffron ramp; quieter outside-AOA cells; selected cell ring; legend as the zoned-cap key; restyled week controls, buttons, status, cell panel and "A prop meu"; bottom sheet on phones. |
| `/troballes` | Read | Species-account layout: each item a plate account, status and evidence as stamps, the "Què vol dir per a tu" note set as the guide's practical note; the three groups as chapters. |
| `/sobre`, 404, error | Read | Same typography and rhythm. |
| `/docs` (MkDocs Material) | Read | Custom palette (pine ink, verdigris links, saffron accents), the same self-hosted fonts, the zoned-cap logo, quieter header; Material's own components kept. |

## 7. Left to the builder

Exact hexes (within the rules above, validated for contrast and monotone lightness), type scale, spacing, the mark's drawing, the menu breakpoint (measured), the bottom-sheet mechanics, how the docs theme overrides are split between `mkdocs.yml` and `extra.css`.

## 8. Finish

Bounded audit: `impeccable detect`, `critique` and `audit` on the built site, fix P0 and P1, at most one more round. Verification: no horizontal overflow from 320 to 1920 px on every page, the header at 320/768/1023/1024 px and landscape, unit + e2e + `build:site` green. `DESIGN.md` written from the built world at the end.
