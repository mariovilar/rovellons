---
name: Rovellons
description: A botanical folio for a weekly mushroom forecast, with cream plates, sepia hairlines, graphite ink and one saffron-to-rust ramp that belongs to the forecast alone.
colors:
  plate-cream: "#f6f1e6"
  card-cream: "#fbf8f1"
  graphite-ink: "#2b2a27"
  muted-sepia: "#645c53"
  sepia-rule: "#8d7e69"
  sepia-hairline: "#d9cdb5"
  parchment-tint: "#ece4d3"
  sage-tint: "#dfe8d9"
  sage-line: "#7fa37a"
  selection-green: "#c8dfc3"
  leaf-green: "#2e5e3d"
  signal-red: "#9b2c2c"
  band-0: "#e1c5a4"
  band-0-edge: "#a47641"
  band-1: "#a5642b"
  band-2: "#994712"
  band-3: "#842f0e"
  band-4: "#691f10"
  basemap: "#f8f4f0"
  outside-area: "#abb2b7"
  outside-edge: "#81898e"
  night-ground: "#201811"
  night-card: "#2a2119"
  night-ink: "#ece4d2"
  night-muted: "#bdb3a3"
  night-rule: "#807262"
  night-hairline: "#493d32"
  night-tint: "#33291f"
  night-sage: "#2f3a2a"
  night-leaf: "#7cbd89"
  night-signal: "#e08a7d"
typography:
  display:
    fontFamily: "EB Garamond, Times New Roman, ui-serif, Georgia, serif"
    fontSize: "2.074rem"
    fontWeight: 500
    lineHeight: 1.15
    letterSpacing: "0em"
  headline:
    fontFamily: "EB Garamond, Times New Roman, ui-serif, Georgia, serif"
    fontSize: "1.728rem"
    fontWeight: 500
    lineHeight: 1.2
    letterSpacing: "0em"
  title:
    fontFamily: "EB Garamond, Times New Roman, ui-serif, Georgia, serif"
    fontSize: "1.44rem"
    fontWeight: 500
    lineHeight: 1.3
    letterSpacing: "0em"
  read-body:
    fontFamily: "EB Garamond, Times New Roman, ui-serif, Georgia, serif"
    fontSize: "1.125rem"
    fontWeight: 400
    lineHeight: 1.6
    letterSpacing: "0em"
  latin-name:
    fontFamily: "EB Garamond, Times New Roman, ui-serif, Georgia, serif"
    fontSize: "1em"
    fontWeight: 400
    lineHeight: 1.4
    fontFeature: "font-style: italic"
  ui:
    fontFamily: "Atkinson Hyperlegible Next, Arial, ui-sans-serif, system-ui, sans-serif"
    fontSize: "1rem"
    fontWeight: 400
    lineHeight: 1.55
    letterSpacing: "0em"
  ui-small:
    fontFamily: "Atkinson Hyperlegible Next, Arial, ui-sans-serif, system-ui, sans-serif"
    fontSize: "0.8125rem"
    fontWeight: 400
    lineHeight: 1.375
    fontFeature: "tabular-nums lining-nums"
  small-caps-label:
    fontFamily: "EB Garamond, Times New Roman, ui-serif, Georgia, serif"
    fontSize: "0.78em"
    fontWeight: 500
    lineHeight: 1.2
    letterSpacing: "0.12em"
rounded:
  xs: "1px"
  sm: "2px"
  md: "3px"
  lg: "4px"
  xl: "6px"
  arch: "9999px 9999px 0 0"
spacing:
  hairline-gap: "3px"
  xs: "8px"
  sm: "12px"
  md: "16px"
  lg: "32px"
  header: "3.5rem"
  touch: "44px"
components:
  button-primary:
    backgroundColor: "{colors.leaf-green}"
    textColor: "{colors.card-cream}"
    rounded: "{rounded.md}"
    height: "44px"
    padding: "0 20px"
  button-primary-hover:
    backgroundColor: "{colors.leaf-green}"
    textColor: "{colors.card-cream}"
  button-outline:
    backgroundColor: "{colors.card-cream}"
    textColor: "{colors.graphite-ink}"
    rounded: "{rounded.md}"
    height: "44px"
    padding: "0 20px"
  button-outline-hover:
    backgroundColor: "{colors.card-cream}"
    textColor: "{colors.leaf-green}"
  button-ghost:
    backgroundColor: "{colors.plate-cream}"
    textColor: "{colors.graphite-ink}"
    rounded: "{rounded.md}"
    height: "44px"
  badge-status:
    backgroundColor: "{colors.card-cream}"
    textColor: "{colors.graphite-ink}"
    rounded: "{rounded.xs}"
    typography: "{typography.small-caps-label}"
    padding: "4px 10px"
  badge-conjecture:
    backgroundColor: "{colors.card-cream}"
    textColor: "{colors.muted-sepia}"
    rounded: "{rounded.xs}"
    typography: "{typography.small-caps-label}"
    padding: "4px 10px"
  folio-frame:
    backgroundColor: "{colors.card-cream}"
    textColor: "{colors.graphite-ink}"
    rounded: "0px"
    padding: "3px"
  arch-plate:
    backgroundColor: "{colors.basemap}"
    textColor: "{colors.graphite-ink}"
    rounded: "{rounded.arch}"
    padding: "45% 12% 12%"
  week-thumb:
    backgroundColor: "{colors.leaf-green}"
    size: "16px"
    rounded: "9999px"
---

# Design System: Rovellons

## Overview

**Creative North Star: "The Botanical Folio"**

The site reads as a page from a naturalist's folio: plate-cream paper, sepia hairlines, graphite ink, a letterpress serif for everything that is read and a hyperlegible sans for everything that is operated. The forecast is the specimen. The only saturated colour that is not a control is the organism's own saffron-to-rust ramp (the cap of *Lactarius deliciosus*), and it appears only where a number says how likely a find is. Leaf green, the host pine, is the one colour of anything that can be pressed. Everything else is paper, line and ink.

Density is calm and printed: frames made of two hairlines with a 3 px gap, arched plates that share one scale and one baseline, a four-point star knot on corners and between rules, an etched mushroom mark. Depth comes from line, never from blur: panels are engraved with inset hairlines. The map page is the product and the folio dresses around it; Read pages (findings, about, docs) are the same folio with the serif at reading size. Light and dark are one system: the dark folio is walnut-sepia with cream ink, not a grey inversion, and the docs site shares both schemes.

**Key Characteristics:**
- Cream, sepia and graphite carry the page; saffron-to-rust is reserved for the five forecast bands, leaf green for pressables.
- Two voices: EB Garamond (display, headings, Read body, italic Latin names, letter-spaced capitals) and Atkinson Hyperlegible Next (map UI, numbers, controls).
- Hairline doctrine: 1 px lines, double lines (3 px gap) for frames, near-square corners (2 to 4 px) except the arch.
- Fixed-scale arched plates for the key, the season profile and the chart.
- Three map layouts (sheet, float, side) keep the plates and week controls on one screen from a 320 px phone to a desktop.
- Touch-first: 44 px controls, reduced motion respected, forced-colours safe.

## Colors

Cream, sepia and graphite, with one organism ramp and one pressable green; light and night schemes as pairs.

### Primary
- **Leaf Green** (#2e5e3d; night #7cbd89, `night-leaf`): the single colour of what can be pressed: filled buttons, links, focus ring, the selected cell's ring and plate outline, the active nav mark, the week thumb. 6.70:1 on plate cream, 7.91:1 on walnut. Never decorative.

### Secondary
- **Rovelló Saffron to Rust, five bands** (band 0 #e1c5a4 with outline #a47641; band 1 #a5642b; band 2 #994712; band 3 #842f0e; band 4 #691f10): the forecast and nothing else. One ramp in hue family h 33 to 72, monotone in lightness. Bands 1 to 4 clear 3:1 on the basemap (#f8f4f0: 4.30, 5.88, 8.02, 10.64). Band 0 is a pale fill (1.51:1) so a quiet week recedes; its region is outlined once in #a47641 (3.66:1) to meet 1.4.11. On the map the cells are drawn at 55% so relief and names show through (owner, 2026-11-28); blended, bands 1 to 3 fall below 3:1 and the band is also given in text. The etched mark's zone lines reuse the ramp, with lighter tints at night (`--mark-zone-*`).
- **Night Amber, five bands** (#544437, #8f5c2f, #b9742e, #e18f37, #ffba59; band-0 outline #b8935f): the forecast on the dark basemap. One amber hue (h 60 to 72) rising in lightness, because on a dark surface "more" must be brighter. Drawn at 65% on the dark basemap (#4d4439): 1.02, 1.41, 1.85, 2.44, 3.37:1, adjacent bands 1.31 to 1.39:1; band 0 sinks into the surface and its region is outlined in #b8935f (3.35:1).

### Tertiary
- **Sage Tint** (#dfe8d9; night #2f3a2a) and **Sage Line** (#7fa37a): a quiet hover and selected wash, never text, never an accent. **Selection Green** (#c8dfc3; night #2f472f) is text selection only.
- **Signal Red** (#9b2c2c; night #e08a7d): destructive and invalid states only.

### Neutral
- **Plate Cream** (#f6f1e6; night walnut #201811): the page ground.
- **Card Cream** (#fbf8f1; night #2a2119): cards, popovers, panels, plate windows, the halo under map rings.
- **Graphite Ink** (#2b2a27; night cream ink #ece4d2): text, 12.74:1 on the ground.
- **Muted Sepia** (#645c53; night #bdb3a3): secondary text, 5.83:1.
- **Sepia Rule** (#8d7e69; night #807262): input borders, strong rules, plate outlines, 3.50:1 (the meaningful-boundary floor).
- **Sepia Hairline** (#d9cdb5; night #493d32): decorative dividers and inner frame lines, deliberately below 3:1.
- **Parchment Tint** (#ece4d3; night #33291f): secondary and muted fills.
- **Basemap** (#f8f4f0; night #4d4439) and **Outside Area** (#abb2b7 at 35%, edge #81898e; night a cool veil #14171a at 55%, edge #9aa1a6): the map's own surface and the cells outside the model's area of applicability; no hue of the forecast. At night the outside region is dimmed, not greyed: a light wash glared on the dark map.

### Named Rules
**The Organism Colour Rule.** Saffron-to-rust marks the forecast bands and the etched mark's zones. It is never a button, a link, a badge, a decoration or a heading colour.
**The Pressable Green Rule.** Leaf green appears only on things that respond to a press, focus or selection. If it is not interactive, it is not green.
**The Forest Inside the Cell Rule.** From zoom 9 a band cell is a 15% tint of its band and only its conifer forest (ICGC 221 + 225, 50 m) takes the band colour at the scheme's band opacity, from the bundle's cell-index images coloured per week on the GPU (`src/map/forestLayer.ts`; ADR-0026). The key says the forecast is one value for the whole cell. Outside-area cells keep their own fill.
**The Basemap Follows the Scheme Rule.** Light mode draws the ICGC grey context map; dark mode the ICGC dark context map, its greys tinted warm towards the walnut panels, with a warm near-black sea, boundaries at 30% and its own hillshade softened (`src/map/basemap.ts`; owner's choice, 2026-11-28). Each scheme has its own ramp, opacities and edges (`MAP_COLOURS` in `src/map/palette.ts`); swatches off the map show the colour as blended on that scheme's basemap. Rings and numbers keep the light-scheme ink, leaf and cream in both schemes, carried by their cream halo.
**The Hex Is the Contract Rule.** Every text and boundary pairing above is recorded with its WCAG 2 ratio in `globals.css` and checked by tests; a new colour comes with its ratio.

## Typography

**Display Font:** EB Garamond (Times New Roman metric fallback, then ui-serif, Georgia)
**Body Font:** EB Garamond for Read pages; Atkinson Hyperlegible Next for map UI (Arial metric fallback)
**Label Font:** EB Garamond in letter-spaced capitals

**Character:** a bookish serif that names and explains, paired with a sans designed for distinguishing characters that reports and operates. The serif is the folio's voice; the sans is the instrument panel. Both are self-hosted woff2 (latin and latin-ext) with no font CDN.

### Hierarchy
- **Display** (500, 2.074rem, 1.15): h1 of Read pages and the brand scale; the wordmark in the header is 1.625rem at 500.
- **Headline** (500, 1.728rem, 1.2): h2.
- **Title** (500, 1.44rem, 1.3): h3 and entry titles.
- **Read body** (400, 1.125rem rising to 1.2rem on large screens, 1.6): findings and about text, measure capped at 65ch.
- **UI** (400, 1rem, 1.55; controls 0.9375rem at 500): map controls, week stepper, panel text; numbers use tabular and lining figures.
- **UI small** (400, 0.8125rem, about 1.4): the status line and map notes; text needed to read the map does not go below `sm` on phones.
- **Label** (500, 0.78em of its context, +0.12em, uppercase): stage and key labels, status stamps, plate names. Synthetic small capitals.
- **Latin name** (italic serif, same size): every binomial.

Scale: 1.2 ratio steps up from a 1rem body (1.2, 1.44, 1.728, 2.074, 2.488rem). Headings balance their wrap; Read paragraphs wrap pretty.

### Named Rules
**The Two Voices Rule.** If a person reads it, it is serif; if a person operates or measures with it, it is Atkinson.
**The Latin Is Italic Rule.** Binomials set in the serif's italic, via the `latin` utility, everywhere.
**The Labelled, Not Announced Rule.** Letter-spaced capitals name a stage, a key entry or a stamp attached to its content; they never sit as a tag above a heading.

## Layout

A single column of paper under a 3.5 rem header (`--header-h`), with the inline nav from 45rem and a menu sheet below it. Read pages sit in a FolioFrame, 40rem wide for text and 62rem for wide chapters, on a 16 px phone gutter; docs content runs to 72rem. Spacing is a plain 4 px grain (8, 12, 16, 32) with a 3 px hairline gap as the signature measurement.

The map page has three mutually exclusive layouts, chosen by viewport:
- **Float** (from 48rem wide and taller than 45rem): the week panel floats over the map's bottom-left.
- **Side** (at least 33rem wide, up to 45rem tall: landscape phones, laptop windows): the panel docks as a left column.
- **Sheet** (phones upright): the panel docks as a bottom sheet under the map; while "a prop meu" lists results the results join the sheet and it scrolls as one.

Two further variants compact the key and strip on short (up to 30rem) and low (up to 40rem, or phones up to 50rem tall) screens so the plates and week controls always fit together. Controls are 44 px (36 px for mouse-driven floating panels and short screens); narrow phones under 23.4rem drop button words, keeping accessible names.

## Elevation & Depth

Flat and engraved. There are no blurred shadows. Depth is made of lines: a double hairline frame, an inset line pair inside panels and sheets, tonal steps between ground (#f6f1e6) and card (#fbf8f1), and the sheet's slide and fade (stopped under reduced motion). The only box-shadows are inset hairlines and the week thumb's 1 px ring.

### Shadow Vocabulary
- **Engraved panel edge** (`box-shadow: inset 0 3px 0 var(--card), inset 0 4px 0 var(--border)`; side and left variants rotate the offsets): the inner hairline of a bottom sheet or docked panel, 3 px inside the strong outer border.
- **Floating panel** (`border 1px var(--rule-strong)` plus `inset 0 0 0 3px var(--card), inset 0 0 0 4px var(--border)`): the week panel over the map.
- **Thumb ring** (`0 0 0 1px var(--primary)` over a 3 px card border): the week scrubber's handle.

### Named Rules
**The No-Blur Rule.** Surfaces are separated by hairlines and tonal steps, never by soft or offset drop shadows.

## Shapes

Near-square: hairline radii of 1, 2, 3 (`--radius`), 4 and 6 px; controls use 3 px. The one curve is the arch: an arched-top plate (full radius on the top corners only) made of an outer sepia-rule outline, a 3 px gap and an inner sepia-hairline window. Plates share one scale and baseline, so a row of five reads as a fixed scale. The selected plate's outer line turns leaf green at 1.5 px. Frames are rectangles of two hairlines with a four-point star knot (open centre, even-odd fill) on each corner; short ornamental rules put the star between two strong hairlines. Dashed sepia is the folio's single mark for "not tested" (conjecture stamps, dashed separators, in-sample weeks); a double 3 px border is the verdict stamp. The etched mushroom mark (a lobed funnel cap, rolled-under margin, zone lines in the band hues, strokes only, 32-unit box) is shared by the header, favicon and docs logo.

## Components

shadcn/ui components with folio variants, defined once in `src/components/ui`; the custom vocabulary lives in `src/ui`.

### Buttons
- **Shape:** 3 px corners, 44 px high (36 sm, 48 lg), icons 20 px, every variant keeps a border (transparent at minimum) for forced-colours mode.
- **Primary:** filled leaf green, cream text, with an engraved inset hairline (cream at 70%, 4 px inside) so the fill reads as a printed plate.
- **Outline:** card-cream fill, sepia-rule border, a faint inner hairline; ink text turning leaf green with a green border on hover.
- **Ghost, secondary, link, destructive:** sage-tint hover, parchment fill, underline-on-hover link, signal-red fill.
- **Map sizes:** `step` (week buttons) and `overlay`/`icon-overlay` (over the map) adapt to float, side, short and narrow screens.
- **Focus:** a 2 px leaf ring offset 2 px, over a transparent outline that forced-colours mode paints.

### Badges and stamps
- **status:** a 3 px double ink border with serif capitals at 0.875rem, +0.12em, the lead mark of an entry.
- **conjecture:** the same stamp with a dashed sepia border and muted ink.
- **label:** unframed capitals in muted sepia, for evidence kinds, so it never reads as a verdict.

### Cards / Containers
- **FolioFrame:** outer strong hairline, 3 px gap, inner hairline, star knots on the corners, on card cream; wraps every Read page.
- **Floating and docked panels:** card cream, sepia-rule border, engraved inset edge; no radius.
- **Separators:** hairline (default), strong sepia rule for a chapter head, dashed for untested.

### Inputs and the week scrubber
- **Native select and controls:** sepia-rule border (3.5:1) on card cream, 44 px.
- **Week slider:** a dotted sepia track (radial dots every 6 px), a 16 px leaf-green thumb ringed in card cream; in-sample weeks draw the dashed "not tested" mark.

### Navigation
- Header on the page ground: etched mark and the serif wordmark at 1.625rem, inline links from 45rem, a menu sheet with a close button below it, the theme toggle always present. The active page is marked in leaf green (`aria-current`). The docs link is a plain link with `hreflang="en"` and a language marker in Atkinson.

### The Map Key and Season Plates (signature)
Five arched plates on one baseline, one per band, each a window of the basemap colour holding a hexagon in its band colour, the band name in small capitals and its fixed range in italic; then the two kinds of cell that carry no band and the share note. The season profile and the chart are drawn in the same arched plate; the chart's axis fits the cell, topped at the first rung at or above its highest value and upper bound (the band edges 2.9, 5.1 and 8.7%, then 15, 25 and 30%; owner, 2026-11-28). Cell hexagons are drawn once per band, rings in leaf green over a cream halo (11:1 on band 4).

## Do's and Don'ts

### Do:
- **Do** colour only the forecast with the five bands, and keep band 0 as a pale fill with its outlined region.
- **Do** give every pressable thing leaf green (#2e5e3d, night #7cbd89) and a 2 px offset ring on focus.
- **Do** frame Read content in a FolioFrame and map scales in ArchPlates sharing one baseline.
- **Do** set Latin names in the serif italic and short labels in letter-spaced capitals attached to their content.
- **Do** build with the shadcn components and their folio variants; extend a variant before inventing a one-off.
- **Do** design the light and night folios together and mirror any change to `docs/stylesheets/extra.css`.
- **Do** record a WCAG 2 contrast ratio with any new text or boundary colour: 4.5:1 text, 3:1 meaningful boundaries.

### Don't:
- **Don't** use saffron, rust or green as decoration, and never put leaf green on non-interactive text.
- **Don't** use blurred or offset drop shadows, gradients, glass or rounded cards beyond 6 px.
- **Don't** swap the serif for the sans in Read text, or set a binomial upright.
- **Don't** use a pale band 0 fill without its region outline, or rely on hue alone to tell bands apart.
- **Don't** show records as points or imply a precision the model lacks.
- **Don't** load fonts from a CDN or add a third typeface.
- **Don't** rely on the OS dark scheme alone: the theme attribute on `<html>` decides, with the media-query block as the no-JavaScript fallback.

### Accepted trade-offs
- Atkinson Hyperlegible Next draws a slashed zero in map numbers; accepted for legibility.
- Small capitals are synthetic (reduced uppercase with open tracking) because the served EB Garamond cut has no `smcp` feature; the DOM keeps its case.
- The dark token block is duplicated in a `prefers-color-scheme` rule for no-JavaScript visits; a test keeps the copies identical.
