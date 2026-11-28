// The basemap of each colour scheme (owner's choice C, 2026-11-28): the ICGC grey style in light
// mode; in dark mode the ICGC dark style, tinted warm so the map and the walnut panels read as one
// surface, with its own dark hillshade switched on. Pure functions: MapView fetches the style and
// passes it through ``darkBasemap``.
import type { LayerSpecification, StyleSpecification } from "maplibre-gl";
import type { Scheme } from "./palette";

export const ICGC_STYLE: Record<Scheme, string> = {
  light: "https://geoserveis.icgc.cat/contextmaps/icgc_mapa_base_gris.json",
  dark: "https://geoserveis.icgc.cat/contextmaps/icgc_mapa_base_fosc.json",
};

export const FALLBACK_STYLE: Record<Scheme, string> = {
  light: "https://tiles.openfreemap.org/styles/positron",
  dark: "https://tiles.openfreemap.org/styles/dark",
};

// A neutral grey v becomes (1.10 v, 0.97 v, 0.82 v): the same lightness order, pulled towards
// the panels' walnut (the dark background #201811). Coloured values are left alone.
const TINT: [number, number, number] = [1.1, 0.97, 0.82];
function tinted(v: number, alpha: string | undefined): string {
  const [r, g, b] = TINT.map((k) => Math.min(255, Math.round(v * k)));
  return `rgba(${r}, ${g}, ${b}, ${alpha ?? "1"})`;
}

// The ICGC dark style draws the sea pure black; a warm near-black keeps it the darkest surface
// without punching a hole in the page.
const SEA = "rgba(24, 18, 13, 1)";
const SEA_LAYERS = new Set(["water", "water-ocean", "water-other"]);
// Its country and region boundaries are 2-8 px light lines, the loudest thing on the dark map;
// they stay, at 30% (at half strength the French border still outshone the forecast).
const BOUNDARY_LAYERS = new Set([
  "boundary-land-level-2",
  "boundary-land-disputed",
  "boundary-land-level-other",
]);
const BOUNDARY_OPACITY = 0.3;
// The style's own dark hillshades, hidden by default: relief at every zoom (MapZen) and the
// ICGC 5 m terrain from zoom 7, both on as in the grey style. Their own paint (highlight 240 on
// a 70 background) turned the Pyrenees into glare, so they get the grey style's restraint
// mirrored: the grey style lights at +2 and shades at -48 around its 248 background; here
// highlight 98 and shadow 44 around 70, tinted warm like the rest, accent at the surface.
const HILLSHADE_LAYERS = new Set(["terrainMapZen_fosca", "terrainICGC_fosca"]);
const HILLSHADE_PAINT = {
  "hillshade-highlight-color": tinted(98, undefined),
  "hillshade-shadow-color": tinted(44, undefined),
  "hillshade-accent-color": tinted(70, undefined),
};

const GREY_RGB = /rgba?\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*(?:,\s*([\d.]+)\s*)?\)/g;
const GREY_HEX = /#([0-9a-fA-F]{3}|[0-9a-fA-F]{6})\b/g;

/** Every neutral grey colour in ``value`` (rgb, rgba or hex, nested anywhere), tinted warm. */
export function tintGreys<T>(value: T): T {
  const json = JSON.stringify(value)
    .replace(GREY_RGB, (m, r, g, b, a) => (r === g && g === b ? tinted(Number(r), a) : m))
    .replace(GREY_HEX, (m, hex: string) => {
      const full = hex.length === 3 ? [...hex].map((c) => c + c).join("") : hex;
      const [r, g, b] = [0, 2, 4].map((i) => Number.parseInt(full.slice(i, i + 2), 16));
      return r === g && g === b ? tinted(r, undefined) : m;
    });
  return JSON.parse(json) as T;
}

function adjust(layer: LayerSpecification): LayerSpecification {
  if (HILLSHADE_LAYERS.has(layer.id)) {
    return {
      ...layer,
      layout: { ...layer.layout, visibility: "visible" },
      paint: { ...(layer as { paint?: object }).paint, ...HILLSHADE_PAINT },
    } as LayerSpecification;
  }
  if (layer.type === "fill" && SEA_LAYERS.has(layer.id)) {
    return { ...layer, paint: { ...layer.paint, "fill-color": SEA } };
  }
  if (layer.type === "line" && BOUNDARY_LAYERS.has(layer.id)) {
    return { ...layer, paint: { ...layer.paint, "line-opacity": BOUNDARY_OPACITY } };
  }
  return layer;
}

/** The ICGC dark style as the dark scheme draws it: greys tinted warm, a warm sea, quieter
 * boundaries and the style's dark hillshade on. */
export function darkBasemap(style: StyleSpecification): StyleSpecification {
  const warm = tintGreys(style);
  return { ...warm, layers: warm.layers.map(adjust) };
}

/** The style ``scheme`` draws: the ICGC style as fetched, through ``darkBasemap`` in dark mode. */
export function forScheme(style: StyleSpecification, scheme: Scheme): StyleSpecification {
  return scheme === "dark" ? darkBasemap(style) : style;
}
