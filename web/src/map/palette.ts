// Map colours. Band 0 ("molt baix") to band 4 ("molt alt"): one saffron-to-rust ramp, the
// colour of the cap of Lactarius deliciosus ("rovelló" means "little rust"), light to dark. The
// hexes of bands 1-4 were set in OKLCH at L 0.565, 0.495, 0.425 and 0.355, hue turning from
// saffron towards rust (h 59 to 33), then rounded to sRGB. Band 0 is a pale, quiet saffron
// (L 0.84, C 0.055, h 72): the most common band in a quiet week, so it recedes towards the
// basemap instead of laying a heavy brown field over Catalonia (Task 2 review; controller's
// ruling on the 3:1 constraint, 2026-11-20).
//
// Computed on the rounded hexes [INF: computed, plan 2026-11-20 site redesign Task 1 rework and
// Task 2 fix round, WCAG 2 relative luminance and OKLab/OKLCH; re-checked by
// tests/unit/palette.test.ts]:
//
// | band | hex     | OKLCH L | delta L | C     | h    | contrast vs #f8f4f0 |
// |------|---------|---------|---------|-------|------|---------------------|
// | 0    | #e1c5a4 | 0.839   |         | 0.054 | 71.6 | 1.51:1 (edge 3.66)  |
// | 1    | #a5642b | 0.565   | 0.274   | 0.110 | 58.7 | 4.30:1              |
// | 2    | #994712 | 0.495   | 0.070   | 0.126 | 47.9 | 5.88:1              |
// | 3    | #842f0e | 0.425   | 0.071   | 0.124 | 39.2 | 8.02:1              |
// | 4    | #691f10 | 0.355   | 0.070   | 0.109 | 33.3 | 10.64:1             |
//
// The contrasts above are of the opaque hexes. On the map the cells are drawn at
// BAND_FILL_OPACITY so the basemap's relief and names show through (owner, 2026-11-28); blended
// on #f8f4f0 at 0.55, bands 0-4 reach 1.25, 2.08, 2.43, 2.82 and 3.21:1, adjacent bands
// 1.14-1.67:1 [INF: computed, same method]. So the fills of bands 1-3 no longer clear 3:1 (WCAG
// 1.4.11); the band is also given in text in the cell panel and the key. Band 0's region keeps its
// BAND0_EDGE outline (3.66:1), as the outside-AOA region keeps its own (layers.ts).
// Lightness stays monotone with adjacent delta L >= 0.06, in one hue family (h 33 to 72). The
// basemap is the same light grey ICGC style in both colour schemes, so the cells sit on the
// same surface in light and dark mode and the dark palette is the light one.
export type Ramp = [string, string, string, string, string];

const RAMP: Ramp = ["#e1c5a4", "#a5642b", "#994712", "#842f0e", "#691f10"];

// 1 px outline around the merged band-0 region: a mid saffron (OKLCH L 0.60, C 0.091, h 68.5),
// 3.66:1 against #f8f4f0 [INF: computed, same method].
export const BAND0_EDGE = "#a47641";

export const PALETTE: { light: Ramp; dark: Ramp; outside: string } = {
  light: RAMP,
  dark: RAMP,
  // Cool slate grey (OKLCH h 239, C 0.011) for cells outside the area of applicability, drawn
  // at OUTSIDE_FILL_OPACITY: no hue of the forecast, so it reads as "no forecast here".
  outside: "#abb2b7",
};

// 1 px outline around the merged outside-AOA region (one line, not an edge on every cell: AR
// P2-11): 3.25:1 against #f8f4f0 [INF: computed, same method]. Band cells have no edge (their
// fill clears 3:1).
export const OUTSIDE_EDGE = "#81898e";

// The folio's ink, leaf green and cream on the map, which stays light in both schemes, so these
// are the light values of globals.css (--foreground, --primary, --card; tests/unit/layers.test.ts
// checks they match). deck.gl takes colours as numbers, not CSS variables.
// Graphite ink for numbers on the map (finds labels, ranks): 13.1:1 on #f8f4f0.
export const MAP_INK = "#2b2a27";
// Leaf green, the colour of what can be pressed: the selected cell's ring. 6.9:1 on #f8f4f0,
// only 1.5:1 on the darkest band, so it is drawn over a cream halo (11.0:1 on band 4)
// [INF: computed, WCAG 2].
export const MAP_LEAF = "#2e5e3d";
// Plate cream: the halo under rings and the outline of numbers.
export const MAP_HALO = "#fbf8f1";

/**
 * Background colour of the ICGC grey basemap: its style's background layer [DATA: read from
 * icgc_mapa_base_gris.json in plan 2, Task 3].
 */
export const BASEMAP_SURFACE = "#f8f4f0";

// Fill opacity of the cells on the map (owner, 2026-11-28: "quite transparent"). Outside-AOA
// cells stay fainter than any band.
export const BAND_FILL_OPACITY = 0.55;
export const OUTSIDE_FILL_OPACITY = 0.35;

export type Scheme = "light" | "dark";

export function hexToRgb(hex: string): [number, number, number] {
  const n = Number.parseInt(hex.slice(1), 16);
  return [(n >> 16) & 255, (n >> 8) & 255, n & 255];
}

/** ``hex`` drawn at ``opacity`` on the basemap's surface, as an opaque hex: what a cell looks like
 * on the map, for swatches that sit on another background (the panels, the key). */
export function onBasemap(hex: string, opacity: number): string {
  const s = hexToRgb(BASEMAP_SURFACE);
  return `#${hexToRgb(hex)
    .map((c, i) => Math.round(opacity * c + (1 - opacity) * s[i]).toString(16).padStart(2, "0"))
    .join("")}`;
}
