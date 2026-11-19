// Map colours. Band 0 ("molt baix") to band 4 ("molt alt"): one blue ramp, light to dark,
// steps 300/400/500/600/700 of the dataviz skill's reference blue ramp.
//
// The basemap is the same light grey ICGC style in both colour schemes, so the cells sit on
// the same surface in light and dark mode: the dark palette is the light one, validated against
// that basemap (dataviz validator --ordinal, surface #f8f4f0: monotone lightness, adjacent
// delta L >= 0.06, one hue; lightest step 2.29:1, the rest >= 3.33:1). The band name is always
// shown next to the colour (legend, cell panel), so the lightest step is never colour-only.
export type Ramp = [string, string, string, string, string];

const RAMP: Ramp = ["#6da7ec", "#3987e5", "#256abf", "#184f95", "#0d366b"];

export const PALETTE: { light: Ramp; dark: Ramp; outside: string } = {
  light: RAMP,
  dark: RAMP,
  // Neutral grey for cells outside the area of applicability, drawn at 50% opacity.
  outside: "#8a8a8a",
};

// Cell edges (1 px), so every cell's boundary clears 3:1 against the basemap even where its
// fill does not (WCAG 1.4.11). Band edges are the fill's ramp step two steps darker, capped at
// step 700: 500 #256abf 4.93:1, 600 #184f95 7.41:1, 700 #0d366b 10.92:1 vs #f8f4f0. The
// outside edge #6f6f6f is 4.59:1 vs #f8f4f0 and 3.66:1 vs the basemap's darkest grey #dcdcdc.
const EDGE_RAMP: Ramp = ["#256abf", "#184f95", "#0d366b", "#0d366b", "#0d366b"];

export const EDGE: { light: Ramp; dark: Ramp; outside: string } = {
  light: EDGE_RAMP,
  dark: EDGE_RAMP,
  outside: "#6f6f6f",
};

/** Background colour of the ICGC grey basemap (its style's background layer). */
export const BASEMAP_SURFACE = "#f8f4f0";

export type Scheme = "light" | "dark";

export function hexToRgb(hex: string): [number, number, number] {
  const n = Number.parseInt(hex.slice(1), 16);
  return [(n >> 16) & 255, (n >> 8) & 255, n & 255];
}
