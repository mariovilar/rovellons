// Map colours. Band 0 ("molt baix") to band 4 ("molt alt"): one saffron-to-rust ramp, the
// colour of the cap of Lactarius deliciosus (the site's "rovelló" world), light to dark. The
// five hexes were set in OKLCH at L 0.64, 0.57, 0.50, 0.43 and 0.36 with hue turning from saffron
// (h 68) to rust (h 32), chroma 0.10-0.135, then rounded to sRGB.
//
// Computed on the rounded hexes [INF: computed, plan 2026-11-20 site redesign Task 1, WCAG 2
// relative luminance and OKLab/OKLCH; re-checked by tests/unit/palette.test.ts]:
//
// | band | hex     | OKLCH L | delta L | h     | contrast vs #f8f4f0 |
// |------|---------|---------|---------|-------|---------------------|
// | 0    | #bf7b1f | 0.640   |         | 68.2  | 3.16:1              |
// | 1    | #b15f09 | 0.570   | 0.070   | 57.2  | 4.25:1              |
// | 2    | #9e450f | 0.500   | 0.070   | 45.9  | 5.79:1              |
// | 3    | #853115 | 0.430   | 0.070   | 37.9  | 7.84:1              |
// | 4    | #692216 | 0.360   | 0.070   | 32.0  | 10.42:1             |
//
// Every band fill clears 3:1 against the basemap's base colour #f8f4f0 (WCAG 1.4.11), and the
// dataviz validator (--ordinal --surface #f8f4f0) passes: monotone lightness, adjacent delta L
// >= 0.06, light end 3.16:1, one hue family (spread 36 degrees). The basemap is the same light
// grey ICGC style in both colour schemes, so the cells sit on the same surface in light and
// dark mode and the dark palette is the light one.
export type Ramp = [string, string, string, string, string];

const RAMP: Ramp = ["#bf7b1f", "#b15f09", "#9e450f", "#853115", "#692216"];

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
