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
// MAP_COLOURS.light.bandOpacity so the basemap's relief and names show through (owner, 2026-11-28); blended
// on #f8f4f0 at 0.55, bands 0-4 reach 1.25, 2.08, 2.43, 2.82 and 3.21:1, adjacent bands
// 1.14-1.67:1 [INF: computed, same method]. So the fills of bands 1-3 no longer clear 3:1 (WCAG
// 1.4.11); the band is also given in text in the cell panel and the key. Band 0's region keeps its
// BAND0_EDGE outline (3.66:1), as the outside-AOA region keeps its own (layers.ts).
// Lightness stays monotone with adjacent delta L >= 0.06, in one hue family (h 33 to 72).
//
// Dark mode has its own basemap, the ICGC dark style tinted warm (basemap.ts; owner's choice C,
// 2026-11-28), whose surface is BASEMAP_SURFACE_DARK. On a dark surface "more" must be brighter,
// so the dark ramp runs the other way: one amber hue (OKLCH h 60 to 72) rising in lightness,
// L 0.40, 0.52, 0.62, 0.72 and 0.84, chroma 0.03 to 0.14. Blended at the dark opacity (0.65) on
// #4d4439, bands 0-4 reach 1.02, 1.41, 1.85, 2.44 and 3.37:1, adjacent bands 1.31-1.39:1
// [INF: computed, same method]. Band 0 sinks into the surface, so its region is outlined as in
// light mode.
export type Ramp = [string, string, string, string, string];

const RAMP: Ramp = ["#e1c5a4", "#a5642b", "#994712", "#842f0e", "#691f10"];
const RAMP_DARK: Ramp = ["#544437", "#8f5c2f", "#b9742e", "#e18f37", "#ffba59"];

// 1 px outline around the merged band-0 region: a mid saffron (OKLCH L 0.60, C 0.091, h 68.5),
// 3.66:1 against #f8f4f0 [INF: computed, same method].
export const BAND0_EDGE = "#a47641";

export const PALETTE: { light: Ramp; dark: Ramp; outside: string } = {
  light: RAMP,
  dark: RAMP_DARK,
  // Cool slate grey (OKLCH h 239, C 0.011) for cells outside the area of applicability in light
  // mode (MAP_COLOURS): no hue of the forecast, so it reads as "no forecast here".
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

/**
 * Background colour of the dark basemap: the ICGC dark style's background rgb(70, 70, 70)
 * [DATA: read from icgc_mapa_base_fosc.json, 2026-11-28] after the warm tint of basemap.ts
 * (tests/unit/basemap.test.ts checks they match).
 */
export const BASEMAP_SURFACE_DARK = "#4d4439";

export type Scheme = "light" | "dark";

/** Everything a scheme draws on its own basemap. */
export interface MapColours {
  ramp: Ramp;
  /** Fill opacity of band cells. */
  bandOpacity: number;
  /** 1 px outline around the merged band-0 region. */
  band0Edge: string;
  /** Fill of cells outside the area of applicability, and its opacity. */
  outside: string;
  outsideOpacity: number;
  /** 1 px outline around the merged outside region. */
  outsideEdge: string;
  /** The basemap's background colour. */
  surface: string;
}

// Cells are translucent so the basemap's relief and names show through (owner, 2026-11-28:
// "quite transparent"); outside cells stay quieter than any band.
// Dark [INF: computed, WCAG 2, on #4d4439]: band-0 edge #b8935f 3.35:1 (OKLCH h 75, the forecast
// family); outside cells are a cool near-black veil (#14171a at 0.55 gives #2e2b28, 1.48:1),
// which dims the region instead of the light grey wash that glared on the dark map; their edge
// #9aa1a6 is 3.64:1.
export const MAP_COLOURS: Record<Scheme, MapColours> = {
  light: {
    ramp: RAMP,
    bandOpacity: 0.55,
    band0Edge: BAND0_EDGE,
    outside: "#abb2b7",
    outsideOpacity: 0.35,
    outsideEdge: OUTSIDE_EDGE,
    surface: BASEMAP_SURFACE,
  },
  dark: {
    ramp: RAMP_DARK,
    bandOpacity: 0.65,
    band0Edge: "#b8935f",
    outside: "#14171a",
    outsideOpacity: 0.55,
    outsideEdge: "#9aa1a6",
    surface: BASEMAP_SURFACE_DARK,
  },
};

export function hexToRgb(hex: string): [number, number, number] {
  const n = Number.parseInt(hex.slice(1), 16);
  return [(n >> 16) & 255, (n >> 8) & 255, n & 255];
}

/** ``hex`` drawn at ``opacity`` on ``surface`` (default: the light basemap's), as an opaque hex:
 * what a cell looks like on the map, for swatches that sit on another background. */
export function onBasemap(hex: string, opacity: number, surface: string = BASEMAP_SURFACE): string {
  const s = hexToRgb(surface);
  return `#${hexToRgb(hex)
    .map((c, i) => Math.round(opacity * c + (1 - opacity) * s[i]).toString(16).padStart(2, "0"))
    .join("")}`;
}

/** Fill opacity of a band cell's hexagon while the forest layer draws its forest (ADR-0026,
 * owner 2026-11-30): a faint tint, so the cell, its edge and its non-forest part stay readable. */
export const FOREST_TINT_OPACITY = 0.15;

/** A band cell as ``scheme``'s map draws it, as an opaque hex. */
export function bandSwatch(scheme: Scheme, band: number): string {
  const m = MAP_COLOURS[scheme];
  return onBasemap(m.ramp[band], m.bandOpacity, m.surface);
}

/** An outside cell as ``scheme``'s map draws it, as an opaque hex. */
export function outsideSwatch(scheme: Scheme): string {
  const m = MAP_COLOURS[scheme];
  return onBasemap(m.outside, m.outsideOpacity, m.surface);
}
