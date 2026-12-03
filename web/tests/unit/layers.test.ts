import type { PickingInfo } from "@deck.gl/core";
import { readFileSync } from "node:fs";
import path from "node:path";
import { gunzipSync } from "node:zlib";
import { describe, expect, it } from "vitest";
import type { Cells, Manifest, Season } from "@/contract/types";
import { bandOf } from "@/data/decode";
import {
  cellFill,
  hexLayerData,
  labelData,
  labelTooltip,
  lowBandOutlineColor,
  lowBandOutline,
  mapLayers,
  outsideOutlineColor,
  outsideOutline,
  type Rgba,
} from "@/map/layers";
import {
  BAND0_EDGE,
  BASEMAP_SURFACE,
  hexToRgb,
  MAP_HALO,
  MAP_INK,
  MAP_LEAF,
  MAP_COLOURS,
  onBasemap,
  OUTSIDE_EDGE,
  PALETTE,
} from "@/map/palette";

const root = path.resolve(__dirname, "../../fixtures/bundle");
const readJson = <T>(file: string) => JSON.parse(readFileSync(path.join(root, file), "utf8")) as T;
const readSeason = (s: number) =>
  JSON.parse(gunzipSync(readFileSync(path.join(root, "seasons", `${s}.json.gz`))).toString("utf8")) as Season;
const manifest = readJson<Manifest>("manifest.json");
const cells = readJson<Cells>("cells.json");
const thresholds = manifest.band_thresholds_e4;

describe("hexLayerData", () => {
  it("test_hex_layer_data_bands_and_outside", () => {
    const season = readSeason(2026);
    const weekIdx = 2;
    const data = hexLayerData(cells, season, weekIdx, thresholds);
    expect(data).toHaveLength(cells.h3.length);
    // The fixture flags cell 0 outside the AOA, and only it.
    expect(data.map((d) => d.outside)).toEqual([true, false, false, false, false, false]);
    data.forEach((d, i) => {
      expect(d.idx).toBe(i);
      expect(d.h3).toBe(cells.h3[i]);
      expect(d.band).toBe(bandOf(season.p_e4[weekIdx][i], thresholds));
    });
    // The bands spread over the scale, so the check above is not trivially all-zero.
    expect(new Set(data.map((d) => d.band)).size).toBeGreaterThan(2);
    // Finds of the week: [2, 5, 1, 6] -> cell 5 has pres 1 of bg 6; the rest none.
    expect(data[5]).toMatchObject({ pres: 1, bg: 6 });
    expect(data.filter((d) => d.bg > 0)).toHaveLength(1);
  });

  it("returns nothing for a week that is not in the season", () => {
    expect(hexLayerData(cells, readSeason(2026), -1, thresholds)).toEqual([]);
  });
});

describe("labelData", () => {
  // Season 2025, week 1 (2026-07-20): finds [1, 2, 2, 9] -> cell 2 shows "2/9".
  const data = hexLayerData(cells, readSeason(2025), 1, thresholds);

  it("labels only cells with observer-days, for a week before the latest", () => {
    const labels = labelData(data, "2026-07-20", manifest.latest_week);
    expect(labels.map((l) => [l.idx, l.text])).toEqual([[2, "2/9"]]);
    const [lng, lat] = labels[0].position;
    expect(lng).toBeGreaterThan(0);
    expect(lat).toBeGreaterThan(40);
  });

  it("shows no numbers for the latest week", () => {
    expect(labelData(data, manifest.latest_week, manifest.latest_week)).toEqual([]);
  });
});

describe("cell colours", () => {
  // WCAG 2 relative luminance and contrast ratio.
  const lum = ([r, g, b]: number[]) => {
    const lin = (c: number) => {
      const s = c / 255;
      return s <= 0.04045 ? s / 12.92 : ((s + 0.055) / 1.055) ** 2.4;
    };
    return 0.2126 * lin(r) + 0.7152 * lin(g) + 0.0722 * lin(b);
  };
  const contrast = (a: number[], b: number[]) => {
    const [hi, lo] = [lum(a), lum(b)].sort((x, y) => y - x);
    return (hi + 0.05) / (lo + 0.05);
  };

  it("fills bands and outside cells in their scheme's colours, both translucent", () => {
    for (const scheme of ["light", "dark"] as const) {
      const m = MAP_COLOURS[scheme];
      expect(m.ramp).toEqual(PALETTE[scheme]);
      m.ramp.forEach((hex, band) => {
        expect(cellFill({ band, outside: false }, scheme)).toEqual([
          ...hexToRgb(hex),
          Math.round(m.bandOpacity * 255),
        ]);
      });
      expect(cellFill({ band: 3, outside: true }, scheme)).toEqual([
        ...hexToRgb(m.outside),
        Math.round(m.outsideOpacity * 255),
      ]);
      expect(m.outsideOpacity).toBeLessThan(1);
      expect(m.bandOpacity).toBeLessThan(1);
    }
  });

  it("keeps the bands in order on each basemap: darker in light mode, brighter in dark mode", () => {
    for (const scheme of ["light", "dark"] as const) {
      const m = MAP_COLOURS[scheme];
      const blended = m.ramp.map((hex) => lum(hexToRgb(onBasemap(hex, m.bandOpacity, m.surface))));
      for (let band = 1; band < 5; band++) {
        if (scheme === "light") expect(blended[band]).toBeLessThan(blended[band - 1]);
        else expect(blended[band]).toBeGreaterThan(blended[band - 1]);
      }
    }
  });

  it("outlines the band-0 and outside regions at least 3:1 on each basemap", () => {
    for (const scheme of ["light", "dark"] as const) {
      const m = MAP_COLOURS[scheme];
      const s = hexToRgb(m.surface);
      expect(lowBandOutlineColor(scheme)).toEqual([...hexToRgb(m.band0Edge), 255]);
      expect(outsideOutlineColor(scheme)).toEqual([...hexToRgb(m.outsideEdge), 255]);
      expect(contrast(lowBandOutlineColor(scheme).slice(0, 3), s)).toBeGreaterThanOrEqual(3);
      expect(contrast(outsideOutlineColor(scheme).slice(0, 3), s)).toBeGreaterThanOrEqual(3);
    }
    expect(MAP_COLOURS.light.band0Edge).toBe(BAND0_EDGE);
    expect(MAP_COLOURS.light.outsideEdge).toBe(OUTSIDE_EDGE);
  });

  it("blends a colour on a basemap", () => {
    expect(onBasemap("#000000", 0)).toBe(BASEMAP_SURFACE);
    expect(onBasemap("#a5642b", 1)).toBe("#a5642b");
    expect(onBasemap("#000000", 0, MAP_COLOURS.dark.surface)).toBe(MAP_COLOURS.dark.surface);
  });

  it("orders the bands light to dark", () => {
    const lums = PALETTE.light.map((hex) => lum(hexToRgb(hex)));
    for (let band = 1; band < 5; band++) expect(lums[band]).toBeLessThan(lums[band - 1]);
  });

  it("draws no edge on any single cell (AR P2-11: no chicken wire)", () => {
    const cellsLayer = mapLayers({ data: [], outline: [], lowOutline: [], labels: [], selected: null, ranked: [], scheme: "light", onCellClick: () => {} })[0];
    expect(cellsLayer.id).toBe("cells");
    expect((cellsLayer.props as unknown as { stroked: boolean }).stroked).toBe(false);
  });

  it("mirrors the folio tokens of globals.css for ink, leaf green and the cream halo", () => {
    const css = readFileSync(path.resolve(__dirname, "../../src/app/globals.css"), "utf8");
    const root = css.slice(css.indexOf(":root {"), css.indexOf("}", css.indexOf(":root {")));
    const token = (name: string) => root.match(new RegExp(`--${name}:\\s*(#[0-9a-f]{6})`))?.[1];
    expect(MAP_INK).toBe(token("foreground"));
    expect(MAP_LEAF).toBe(token("primary"));
    expect(MAP_HALO).toBe(token("card"));
  });
});

describe("outsideOutline", () => {
  it("merges the outside cells into one outline (the fixture has one outside cell)", () => {
    const data = hexLayerData(cells, readSeason(2026), 2, thresholds);
    const polys = outsideOutline(data);
    expect(polys).toHaveLength(1);
    const [ring] = polys[0];
    // A closed hexagon in GeoJSON order: 6 corners and the first repeated.
    expect(ring).toHaveLength(7);
    expect(ring[0]).toEqual(ring[6]);
    const [lng, lat] = ring[0];
    expect(lng).toBeGreaterThan(0);
    expect(lat).toBeGreaterThan(40);
  });

  it("is empty when no cell is outside", () => {
    const data = hexLayerData(cells, readSeason(2026), 2, thresholds).map((d) => ({ ...d, outside: false }));
    expect(outsideOutline(data)).toEqual([]);
  });
});

describe("lowBandOutline", () => {
  it("merges the band-0 cells inside the area of applicability, never outside ones", () => {
    const data = hexLayerData(cells, readSeason(2026), 2, thresholds);
    const low = data.filter((d) => d.band === 0 && !d.outside);
    const polys = lowBandOutline(data);
    if (low.length === 0) expect(polys).toEqual([]);
    else expect(polys.length).toBeGreaterThan(0);
    // Every band-0 cell, outside or not, counts only when inside: flagging all of them outside
    // leaves no band-0 region.
    expect(lowBandOutline(data.map((d) => ({ ...d, outside: true })))).toEqual([]);
    // With every cell in band 0 and inside, the outline covers all six fixture cells.
    const all = lowBandOutline(data.map((d) => ({ ...d, band: 0, outside: false })));
    expect(all.length).toBeGreaterThan(0);
  });
});

describe("mapLayers", () => {
  const data = hexLayerData(cells, readSeason(2026), 2, thresholds);
  const build = (over: Partial<Parameters<typeof mapLayers>[0]> = {}) =>
    mapLayers({
      data,
      outline: outsideOutline(data),
      lowOutline: lowBandOutline(data),
      labels: [],
      selected: null,
      ranked: [],
      scheme: "light",
      onCellClick: () => {},
      ...over,
    });
  // deck.gl keeps a layer's props on .props; accessors are plain functions or constants.
  type Props = Record<string, unknown> & { data: unknown };
  const byId = (layers: ReturnType<typeof mapLayers>, id: string) => {
    const l = layers.find((x) => x.id === id);
    if (!l) throw new Error(`no layer ${id}`);
    return l.props as unknown as Props;
  };
  const width = (p: Props) => p.getLineWidth as number;
  const color = (p: Props, d: unknown) =>
    typeof p.getLineColor === "function" ? (p.getLineColor as (x: unknown) => Rgba)(d) : p.getLineColor;

  it("fills band cells with the light ramp and outside cells with the outside grey", () => {
    const cellsLayer = byId(build(), "cells");
    const fill = cellsLayer.getFillColor as (d: (typeof data)[number]) => Rgba;
    for (const d of data) {
      expect(fill(d)).toEqual(
        d.outside
          ? [...hexToRgb(PALETTE.outside), Math.round(MAP_COLOURS.light.outsideOpacity * 255)]
          : [...hexToRgb(PALETTE.light[d.band]), Math.round(MAP_COLOURS.light.bandOpacity * 255)],
      );
    }
    expect(cellsLayer.pickable).toBe(true);
  });

  it("outlines the band-0 region once, 1 px, in the band-0 edge colour", () => {
    const outline = byId(build(), "band0-outline");
    expect(outline.data).toEqual(lowBandOutline(data));
    expect(outline.filled).toBe(false);
    expect(color(outline, undefined)).toEqual(lowBandOutlineColor("light"));
    expect(width(outline)).toBe(1);
  });

  it("outlines the outside region once, 1 px, in the outside edge grey", () => {
    const outline = byId(build(), "outside-outline");
    expect(outline.data).toEqual(outsideOutline(data));
    expect(outline.filled).toBe(false);
    expect(color(outline, undefined)).toEqual(outsideOutlineColor("light"));
    expect(width(outline)).toBe(1);
  });

  it("rings the selected cell in leaf green, wider than every other edge, over a cream halo", () => {
    const layers = build({ selected: 3, ranked: [3, 1] });
    const ring = byId(layers, "selected");
    const halo = byId(layers, "selected-halo");
    expect((ring.data as { idx: number }[]).map((d) => d.idx)).toEqual([3]);
    expect(color(ring, undefined)).toEqual([...hexToRgb(MAP_LEAF), 255]);
    expect(color(halo, undefined)).toEqual([...hexToRgb(MAP_HALO), 255]);
    expect(width(halo)).toBeGreaterThan(width(ring));
    for (const id of ["outside-outline", "ranked"]) {
      expect(width(ring)).toBeGreaterThan(width(byId(layers, id)));
    }
    // The selected cell is not ringed a second time as a ranked one.
    expect((byId(layers, "ranked").data as { idx: number }[]).map((d) => d.idx)).toEqual([1]);
  });

  it("draws no selection ring when nothing is selected", () => {
    expect(byId(build(), "selected").data).toEqual([]);
  });

  it("numbers the ranked cells 1..n at their centres, in rank order (AR opp. 6)", () => {
    const ranks = byId(build({ ranked: [4, 2, 5] }), "ranks");
    const items = ranks.data as { idx: number; text: string; position: [number, number] }[];
    expect(items.map((r) => [r.idx, r.text])).toEqual([
      [4, "1"],
      [2, "2"],
      [5, "3"],
    ]);
    for (const r of items) {
      expect(r.position[0]).toBeGreaterThan(0);
      expect(r.position[1]).toBeGreaterThan(40);
    }
    // Ranks read on any band: graphite ink with a cream outline, at least 14 px.
    expect(ranks.getColor).toEqual([...hexToRgb(MAP_INK), 255]);
    expect(ranks.outlineColor).toEqual([...hexToRgb(MAP_HALO), 255]);
    expect(ranks.getSize as number).toBeGreaterThanOrEqual(14);
  });

  it("hides the rank numbers when zoomed out (they would pile up), keeping the ranked rings", () => {
    const layers = build({ ranked: [4, 2, 5], showRanks: false });
    expect(byId(layers, "ranks").data).toEqual([]);
    expect((byId(layers, "ranked").data as { idx: number }[]).map((d) => d.idx)).toEqual([4, 2, 5]);
  });

  it("draws the finds labels in graphite ink, never #111", () => {
    const labels = byId(build({ labels: [{ idx: 5, position: [1, 41], text: "1/6", pres: 1, bg: 6 }] }), "labels");
    expect(labels.getColor).toEqual([...hexToRgb(MAP_INK), 255]);
  });

  it("makes the finds labels pickable for their tooltip, and a click on one opens its cell", () => {
    const opened: number[] = [];
    const label = { idx: 5, position: [1, 41] as [number, number], text: "1/6", pres: 1, bg: 6 };
    const labels = byId(build({ labels: [label], onCellClick: (i) => opened.push(i) }), "labels");
    expect(labels.pickable).toBe(true);
    (labels.onClick as (info: { object: unknown }) => void)({ object: label });
    expect(opened).toEqual([5]);
  });
});

describe("labelTooltip", () => {
  const info = (layerId: string | null, object: unknown) =>
    ({ layer: layerId === null ? null : { id: layerId }, object }) as unknown as PickingInfo;

  it("says what a finds label's numbers mean, with the right number of days", () => {
    const tip = labelTooltip(info("labels", { idx: 2, pres: 0, bg: 1 }));
    expect(tip).toMatchObject({ text: "0 dies amb rovellons de 1 dia amb registres de bolets" });
    expect(labelTooltip(info("labels", { idx: 2, pres: 2, bg: 9 }))).toMatchObject({
      text: "2 dies amb rovellons de 9 dies amb registres de bolets",
    });
  });

  it("is quiet: small muted type on the popover surface", () => {
    const tip = labelTooltip(info("labels", { idx: 2, pres: 1, bg: 3 }));
    expect(tip).toMatchObject({
      style: { color: "var(--muted-foreground)", backgroundColor: "var(--popover)" },
    });
  });

  it("shows nothing over cells, ranks or empty map", () => {
    expect(labelTooltip(info("cells", { idx: 2 }))).toBeNull();
    expect(labelTooltip(info("ranks", { idx: 2 }))).toBeNull();
    expect(labelTooltip(info("labels", null))).toBeNull();
    expect(labelTooltip(info(null, null))).toBeNull();
  });
});
