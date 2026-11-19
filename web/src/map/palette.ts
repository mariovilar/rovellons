// Map colours. Band 0 ("molt baix") to band 4 ("molt alt"): one blue ramp, light to dark,
// on the dataviz skill's reference blue ramp from step 400 to step 700. Steps 400, 550 and 700
// are documented hexes; the second and fourth are OKLab interpolations halfway between steps
// 450/500 and 600/650, so the five sit at equal OKLCH lightness gaps (0.071).
//
// Every band fill clears 3:1 against the basemap's base colour #f8f4f0 (WCAG 1.4.11): 3.33,
// 4.46, 6.06, 8.15 and 10.92:1 [INF: WCAG contrast ratio of these hexes, computed in plan 2
// Task 3]. Dataviz validator --ordinal --surface #f8f4f0: monotone
// lightness, adjacent delta L >= 0.06, one hue. The basemap is the same light grey ICGC style
// in both colour schemes, so the cells sit on the same surface in light and dark mode and the
// dark palette is the light one.
export type Ramp = [string, string, string, string, string];

const RAMP: Ramp = ["#3987e5", "#2771ca", "#1c5cab", "#14498b", "#0d366b"];

export const PALETTE: { light: Ramp; dark: Ramp; outside: string } = {
  light: RAMP,
  dark: RAMP,
  // Neutral grey for cells outside the area of applicability, drawn at 50% opacity.
  outside: "#8a8a8a",
};

// 1 px edge of outside-AOA cells, at every zoom: their 50% grey fill alone is under 3:1, the
// edge is 4.59:1 against #f8f4f0 [INF: same computation]. Band cells have no edge (their fill
// clears 3:1).
export const OUTSIDE_EDGE = "#6f6f6f";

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
