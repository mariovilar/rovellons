// The dark basemap: the ICGC dark style, tinted warm (src/map/basemap.ts; owner's choice C,
// 2026-11-28).
import type { StyleSpecification } from "maplibre-gl";
import { describe, expect, it } from "vitest";
import { darkBasemap, forScheme, tintGreys } from "@/map/basemap";
import { BASEMAP_SURFACE_DARK, hexToRgb } from "@/map/palette";

// The layers of icgc_mapa_base_fosc.json that the transform touches, as published on 2026-11-28
// (trimmed to the relevant properties).
const STYLE = {
  version: 8,
  sources: {},
  layers: [
    { id: "background", type: "background", paint: { "background-color": "rgba(70, 70, 70, 1)" } },
    { id: "terrainICGC_fosca", type: "hillshade", source: "terrainICGC", layout: { visibility: "none" } },
    { id: "terrainMapZen_fosca", type: "hillshade", source: "terrainMapZen", layout: { visibility: "none" } },
    { id: "terrainICGC", type: "hillshade", source: "terrainICGC", layout: { visibility: "none" } },
    { id: "water", type: "fill", source: "openmaptiles", "source-layer": "water", paint: { "fill-color": "rgba(0, 0, 0, 1)" } },
    {
      id: "landuse-residential",
      type: "fill",
      source: "openmaptiles",
      "source-layer": "landuse",
      paint: { "fill-color": { base: 1, stops: [[12, "hsla(30, 19%, 90%, 0.4)"], [16, "rgba(80,80,80,0.2)"]] } },
    },
    { id: "boundary-land-level-2", type: "line", source: "openmaptiles", "source-layer": "boundary", paint: { "line-color": "rgba(210, 210, 210, 1)" } },
    { id: "place-city", type: "symbol", source: "openmaptiles", "source-layer": "place", paint: { "text-color": "#666", "text-halo-color": "#ff0000" } },
  ],
} as unknown as StyleSpecification;

const layer = (s: StyleSpecification, id: string) => s.layers.find((l) => l.id === id) as unknown as {
  paint?: Record<string, unknown>;
  layout?: Record<string, unknown>;
};

describe("darkBasemap", () => {
  const dark = darkBasemap(STYLE);

  it("tints the background to BASEMAP_SURFACE_DARK", () => {
    const [r, g, b] = hexToRgb(BASEMAP_SURFACE_DARK);
    expect(layer(dark, "background").paint?.["background-color"]).toBe(`rgba(${r}, ${g}, ${b}, 1)`);
  });

  it("tints neutral greys warm, nested or hex, and leaves coloured values alone", () => {
    const stops = (layer(dark, "landuse-residential").paint?.["fill-color"] as { stops: [number, string][] }).stops;
    expect(stops[0][1]).toBe("hsla(30, 19%, 90%, 0.4)");
    expect(stops[1][1]).toBe("rgba(88, 78, 66, 0.2)");
    expect(layer(dark, "place-city").paint?.["text-color"]).toBe("rgba(112, 99, 84, 1)");
    expect(layer(dark, "place-city").paint?.["text-halo-color"]).toBe("#ff0000");
    expect(tintGreys("rgb(255,255,255)")).toBe("rgba(255, 247, 209, 1)");
  });

  it("gives the sea a warm near-black instead of pure black", () => {
    expect(layer(dark, "water").paint?.["fill-color"]).toBe("rgba(24, 18, 13, 1)");
  });

  it("quiets the country boundary to 30%", () => {
    expect(layer(dark, "boundary-land-level-2").paint?.["line-opacity"]).toBe(0.3);
  });

  it("switches on only the style's dark hillshades", () => {
    expect(layer(dark, "terrainICGC_fosca").layout?.visibility).toBe("visible");
    expect(layer(dark, "terrainMapZen_fosca").layout?.visibility).toBe("visible");
    expect(layer(dark, "terrainICGC").layout?.visibility).toBe("none");
  });

  it("does not change the style it is given", () => {
    expect(layer(STYLE, "water").paint?.["fill-color"]).toBe("rgba(0, 0, 0, 1)");
  });
});

describe("forScheme", () => {
  it("passes the light style through and transforms the dark one", () => {
    expect(forScheme(STYLE, "light")).toBe(STYLE);
    expect(forScheme(STYLE, "dark")).toEqual(darkBasemap(STYLE));
  });
});
