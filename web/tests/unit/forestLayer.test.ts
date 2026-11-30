// The forest layer (ADR-0026): the weekly palette and how mapLayers draws it.
import { describe, expect, it } from "vitest";
import { forestPalette, ForestLayer, PALETTE_WIDTH } from "@/map/forestLayer";
import { cellFill, type HexDatum, mapLayers } from "@/map/layers";
import { FOREST_TINT_OPACITY, hexToRgb, MAP_COLOURS } from "@/map/palette";

const datum = (idx: number, band: number, outside = false): HexDatum => ({
  h3: "873944b95ffffff",
  band,
  outside,
  pres: 0,
  bg: 0,
  idx,
});

const slot = (p: { data: Uint8Array }, v: number) => Array.from(p.data.slice(v * 4, v * 4 + 4));

describe("forestPalette", () => {
  it("puts cell idx's band colour at slot idx + 1, at the scheme's band opacity", () => {
    for (const scheme of ["light", "dark"] as const) {
      const m = MAP_COLOURS[scheme];
      const p = forestPalette([datum(0, 1), datum(70, 4)], 100, scheme);
      expect(p.width).toBe(PALETTE_WIDTH);
      expect(p.height).toBe(2); // 101 slots
      expect(slot(p, 1)).toEqual([...hexToRgb(m.ramp[1]), Math.round(m.bandOpacity * 255)]);
      expect(slot(p, 71)).toEqual([...hexToRgb(m.ramp[4]), Math.round(m.bandOpacity * 255)]);
      expect(slot(p, 0)).toEqual([0, 0, 0, 0]); // pixel value 0: no forest
      expect(slot(p, 2)).toEqual([0, 0, 0, 0]); // a cell with no datum this week
    }
  });

  it("leaves outside-AOA cells transparent: their hexagon keeps its own fill", () => {
    const p = forestPalette([datum(3, 2, true)], 10, "light");
    expect(slot(p, 4)).toEqual([0, 0, 0, 0]);
  });

  it("holds every cell of a 3,872-cell bundle within 4,096 slots", () => {
    const p = forestPalette([datum(3871, 0)], 3872, "dark");
    expect(p.width * p.height).toBeGreaterThanOrEqual(3873);
    expect(p.width * p.height).toBeLessThanOrEqual(4096);
  });
});

describe("mapLayers with the forest layer", () => {
  const base = {
    data: [datum(0, 3), datum(1, 2, true)],
    outline: [],
    lowOutline: [],
    labels: [],
    selected: null,
    ranked: [],
    scheme: "light" as const,
    onCellClick: () => {},
  };
  const forest = {
    tiles: [
      { url: "/data/forest/forest_00.png", bounds: [0, 40, 1, 41] as [number, number, number, number] },
      { url: "/data/forest/forest_01.png", bounds: [1, 40, 2, 41] as [number, number, number, number] },
    ],
    palette: forestPalette(base.data, 2, "light"),
  };

  it("tints band cells and keeps outside cells as they are", () => {
    expect(cellFill(datum(0, 3), "light", true)[3]).toBe(Math.round(FOREST_TINT_OPACITY * 255));
    expect(cellFill(datum(1, 2, true), "light", true)).toEqual(cellFill(datum(1, 2, true), "light"));
  });

  it("draws one forest layer per image above the cells, unpickable, sampled nearest", () => {
    const layers = mapLayers({ ...base, forest });
    const ids = layers.map((l) => l.id);
    const forestLayers = layers.filter((l) => l instanceof ForestLayer);
    expect(forestLayers.map((l) => l.id)).toEqual([
      "forest-/data/forest/forest_00.png",
      "forest-/data/forest/forest_01.png",
    ]);
    expect(ids.indexOf("cells")).toBeLessThan(ids.indexOf(forestLayers[0].id));
    for (const l of forestLayers) {
      const props = l.props as unknown as { pickable: boolean; textureParameters: { minFilter: string; magFilter: string } };
      expect(props.pickable).toBe(false);
      expect(props.textureParameters.minFilter).toBe("nearest");
      expect(props.textureParameters.magFilter).toBe("nearest");
    }
  });

  it("draws no forest layer without one", () => {
    expect(mapLayers(base).some((l) => l instanceof ForestLayer)).toBe(false);
  });
});
