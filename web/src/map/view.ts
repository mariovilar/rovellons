// The map's initial view and how far the user may move away from it (pure, no MapLibre).

/**
 * An approximate box around Catalonia, [[west, south], [east, north]] in degrees: lon 0.16 to
 * 3.33 E, lat 40.52 to 42.86 N. The box is the builder's choice (plan 2, Task 3), not read from
 * a boundary file [INF]. The first view fits it (AR P1-1), so every screen opens on the whole
 * of Catalonia instead of a fixed zoom.
 */
export const CATALONIA_BOUNDS: [[number, number], [number, number]] = [
  [0.16, 40.52],
  [3.33, 42.86],
];

// CATALONIA_BOUNDS plus a 0.5 degree margin: the map centre may not leave it.
export const CENTER_BOUNDS = { west: -0.34, south: 40.02, east: 3.83, north: 43.36 };

// MapLibre's maxBounds keeps the whole viewport inside the box, so a map wider or taller than
// the box at some zoom is forced to zoom in. Instead only the map centre is kept inside the
// box, which holds at any screen size, and zoom is kept in [MIN_ZOOM, MAX_ZOOM]. At zoom 4.5 a
// 288 px wide map (a 320 px phone less its gutters) spans 288 * 360 / (512 * 2^4.5) = 8.9
// degrees of longitude and a 120 px tall one about 2.9 degrees of latitude here, more than the
// 3.17 x 2.34 of CATALONIA_BOUNDS [INF: computed], so the first view fits even on a short phone
// whose map is squeezed between the "a prop meu" buttons and the week sheet. The constraint
// replaces MapLibre's default one, which is also what applies minZoom/maxZoom, so both limits
// are applied here.
export const MIN_ZOOM = 4.5;
// MapLibre's default maxZoom.
export const MAX_ZOOM = 22;

export interface View {
  lng: number;
  lat: number;
  zoom: number;
}

/** Pixels kept clear on each side of the map for the panels over it. */
export interface Padding {
  top: number;
  right: number;
  bottom: number;
  left: number;
}

const clamp = (v: number, lo: number, hi: number) => Math.min(hi, Math.max(lo, v));

/** The view MapLibre may show for a requested centre and zoom. */
export function constrainView({ lng, lat, zoom }: View): View {
  return {
    lng: clamp(lng, CENTER_BOUNDS.west, CENTER_BOUNDS.east),
    lat: clamp(lat, CENTER_BOUNDS.south, CENTER_BOUNDS.north),
    zoom: clamp(zoom, MIN_ZOOM, MAX_ZOOM),
  };
}

// Web Mercator in world units (0..1 across the world), MapLibre's 512 px tiles.
const TILE = 512;
const mercX = (lng: number) => (lng + 180) / 360;
const mercY = (lat: number) =>
  0.5 - Math.log(Math.tan(Math.PI / 4 + (lat * Math.PI) / 360)) / (2 * Math.PI);
const lngOf = (x: number) => x * 360 - 180;
const latOf = (y: number) => (360 / Math.PI) * Math.atan(Math.exp((0.5 - y) * 2 * Math.PI)) - 90;

const asPadding = (p: Padding | number): Padding =>
  typeof p === "number" ? { top: p, right: p, bottom: p, left: p } : p;

/**
 * The largest view (centre and zoom) of a width x height map that shows all of
 * CATALONIA_BOUNDS inside the area left by `padding`, centred in it: MapLibre's fitBounds,
 * computed here so the tests and the e2e can check it without WebGL.
 */
export function initialView(width: number, height: number, padding: Padding | number): View {
  const p = asPadding(padding);
  const [[west, south], [east, north]] = CATALONIA_BOUNDS;
  const x0 = mercX(west);
  const x1 = mercX(east);
  const y0 = mercY(north);
  const y1 = mercY(south);
  const availW = Math.max(1, width - p.left - p.right);
  const availH = Math.max(1, height - p.top - p.bottom);
  const zoom = clamp(Math.log2(Math.min(availW / (x1 - x0), availH / (y1 - y0)) / TILE), MIN_ZOOM, MAX_ZOOM);
  const scale = TILE * 2 ** zoom;
  // The box's centre goes to the centre of the padded area, which is off the map's centre by
  // half the difference of opposite paddings.
  const cx = (x0 + x1) / 2 - (p.left - p.right) / 2 / scale;
  const cy = (y0 + y1) / 2 - (p.top - p.bottom) / 2 / scale;
  return { lng: lngOf(cx), lat: latOf(cy), zoom };
}

// Tailwind md (48rem): below it the week panel is a sheet under the map, from it a plate
// floating over the map's bottom-left corner (src/app/page.tsx).
export const MD_PX = 768;
export const MD_QUERY = "(min-width: 48rem)";
// The page's floating layout (globals.css `float`): only then does the week panel cover the map.
export const FLOAT_QUERY = "(min-width: 48rem) and (min-height: 34.01rem)";
// Space between the map's edge and Catalonia.
const GAP = 16;
// The "a prop meu" buttons over the map's top-left corner: two 44 px buttons, the privacy line
// and their frame, about 90 px tall and 260 px wide in Chromium [INF: measured, Task 2].
export const NEARBY_TOP_PX = 96;
export const NEARBY_LEFT_PX = 280;
// The floating panel's margin from the map's edges (page.tsx: md:m-4).
const PANEL_MARGIN = 16;
// Docked: the basemap attribution wraps to two 11 px lines along the map's bottom edge.
const ATTRIBUTION_PX = 36;

const best = (width: number, height: number, a: Padding, b: Padding) =>
  initialView(width, height, a).zoom >= initialView(width, height, b).zoom ? a : b;

/**
 * Padding that keeps Catalonia clear of the panels over the map.
 * - `panel` null (phones: the week sheet is docked below the map): the "a prop meu" buttons are
 *   padded above, or beside on a wide, low map (a landscape phone), whichever leaves the larger
 *   map; the attribution below.
 * - `panel` given (from md, floating over the map): the panel takes a left column or a band
 *   along the bottom, whichever leaves the larger map.
 */
export function mapPadding(
  width: number,
  height: number,
  panel: { width: number; height: number } | null,
): Padding {
  if (!panel) {
    return best(
      width,
      height,
      { top: NEARBY_TOP_PX, right: GAP, bottom: ATTRIBUTION_PX, left: GAP },
      { top: GAP, right: GAP, bottom: ATTRIBUTION_PX, left: NEARBY_LEFT_PX },
    );
  }
  const left: Padding = { top: GAP, right: GAP, bottom: GAP, left: panel.width + 2 * PANEL_MARGIN };
  const bottom: Padding = {
    top: NEARBY_TOP_PX,
    right: GAP,
    bottom: panel.height + 2 * PANEL_MARGIN,
    left: GAP,
  };
  return best(width, height, left, bottom);
}
