// The map's initial view and how far the user may move away from it (pure, no MapLibre).

export const CENTER = { lng: 1.6, lat: 41.8 };
export const ZOOM = 7.4;

// An approximate box around Catalonia (lon 0.16 to 3.33 E, lat 40.52 to 42.86 N) plus a 0.5
// degree margin. The box is the builder's choice (plan 2, Task 3), not read from a boundary
// file [INF].
export const CENTER_BOUNDS = { west: -0.34, south: 40.02, east: 3.83, north: 43.36 };

// MapLibre's maxBounds keeps the whole viewport inside the box, so a map wider or taller than
// the box at some zoom is forced to zoom in (a 4.17 degree box is about 1,000 px wide at zoom
// 7.4). Instead only the map centre is kept inside the box, which holds at any screen size, and
// zoom is kept in [MIN_ZOOM, MAX_ZOOM]. At zoom 6 a 320 px wide map spans 320 * 360 / (512 * 2^6)
// = 3.5 degrees of longitude, more than the 3.17 degrees of that box, so small screens
// can zoom out to see all of it. The constraint replaces MapLibre's default one, which is
// also what applies minZoom/maxZoom, so both limits are applied here.
export const MIN_ZOOM = 6;
// MapLibre's default maxZoom.
export const MAX_ZOOM = 22;

export interface View {
  lng: number;
  lat: number;
  zoom: number;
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
