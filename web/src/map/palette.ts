// Map colours. Band 0 ("molt baix") to band 4 ("molt alt"): one saffron-to-rust ramp, the
// colour of the cap of Lactarius deliciosus ("rovelló" means "little rust"), light to dark. The
// hexes were set in OKLCH at L 0.635, 0.565, 0.495, 0.425 and 0.355, hue turning from saffron
// (h 69) to rust (h 33), with chroma rising from band 0 (0.085) to band 2 (0.125) so the low
// bands read quiet, then rounded to sRGB.
//
// Computed on the rounded hexes [INF: computed, plan 2026-11-20 site redesign Task 1 rework,
// WCAG 2 relative luminance and OKLab/OKLCH; re-checked by tests/unit/palette.test.ts]:
//
// | band | hex     | OKLCH L | delta L | C     | h    | contrast vs #f8f4f0 |
// |------|---------|---------|---------|-------|------|---------------------|
// | 0    | #ac8150 | 0.634   |         | 0.084 | 68.9 | 3.19:1              |
// | 1    | #a5642b | 0.565   | 0.069   | 0.110 | 58.7 | 4.30:1              |
// | 2    | #994712 | 0.495   | 0.070   | 0.126 | 47.9 | 5.88:1              |
// | 3    | #842f0e | 0.425   | 0.071   | 0.124 | 39.2 | 8.02:1              |
// | 4    | #691f10 | 0.355   | 0.070   | 0.109 | 33.3 | 10.64:1             |
//
// Every band fill clears 3:1 against the basemap's base colour #f8f4f0 (WCAG 1.4.11), and the
// dataviz validator (--ordinal --surface #f8f4f0) passes: monotone lightness, adjacent delta L
// >= 0.06, light end 3.19:1, one hue family (spread 36 degrees). The basemap is the same light
// grey ICGC style in both colour schemes, so the cells sit on the same surface in light and
// dark mode and the dark palette is the light one.
export type Ramp = [string, string, string, string, string];

const RAMP: Ramp = ["#ac8150", "#a5642b", "#994712", "#842f0e", "#691f10"];

export const PALETTE: { light: Ramp; dark: Ramp; outside: string } = {
  light: RAMP,
  dark: RAMP,
  // Cool slate grey (OKLCH h 239, C 0.011) for cells outside the area of applicability, drawn
  // at 50% opacity: no hue of the forecast, so it reads as "no forecast here".
  outside: "#abb2b7",
};

// 1 px edge of outside-AOA cells: quieter than the former #6f6f6f (4.59:1), still 3.25:1 against
// #f8f4f0 [INF: computed, same method]. Band cells have no edge (their fill clears 3:1).
export const OUTSIDE_EDGE = "#81898e";

/**
 * Background colour of the ICGC grey basemap: its style's background layer [DATA: read from
 * icgc_mapa_base_gris.json in plan 2, Task 3].
 */
export const BASEMAP_SURFACE = "#f8f4f0";

export type Scheme = "light" | "dark";

export function hexToRgb(hex: string): [number, number, number] {
  const n = Number.parseInt(hex.slice(1), 16);
  return [(n >> 16) & 255, (n >> 8) & 255, n & 255];
}
