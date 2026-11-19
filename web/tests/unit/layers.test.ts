import { readFileSync } from "node:fs";
import path from "node:path";
import { gunzipSync } from "node:zlib";
import { describe, expect, it } from "vitest";
import type { Cells, Manifest, Season } from "@/contract/types";
import { bandOf } from "@/data/decode";
import { cellEdge, cellFill, hexLayerData, labelData } from "@/map/layers";
import { BASEMAP_SURFACE, hexToRgb, OUTSIDE_EDGE, PALETTE } from "@/map/palette";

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
  const surface = hexToRgb(BASEMAP_SURFACE);

  it("fills bands from the palette, opaque, and outside cells grey at 50%", () => {
    for (const scheme of ["light", "dark"] as const) {
      PALETTE[scheme].forEach((hex, band) => {
        expect(cellFill({ band, outside: false }, scheme)).toEqual([...hexToRgb(hex), 255]);
      });
      expect(cellFill({ band: 3, outside: true }, scheme)).toEqual([
        ...hexToRgb(PALETTE.outside),
        128,
      ]);
    }
  });

  it("fills every band at least 3:1 against the basemap, in both schemes", () => {
    for (const scheme of ["light", "dark"] as const) {
      for (let band = 0; band < 5; band++) {
        const fill = cellFill({ band, outside: false }, scheme);
        expect(contrast(fill.slice(0, 3), surface)).toBeGreaterThanOrEqual(3);
      }
    }
  });

  it("orders the bands light to dark", () => {
    const lums = PALETTE.light.map((hex) => lum(hexToRgb(hex)));
    for (let band = 1; band < 5; band++) expect(lums[band]).toBeLessThan(lums[band - 1]);
  });

  it("edges outside cells in an opaque grey of at least 3:1, and band cells not at all", () => {
    const edge = cellEdge({ outside: true });
    expect(edge).toEqual([...hexToRgb(OUTSIDE_EDGE), 255]);
    expect(contrast(edge.slice(0, 3), surface)).toBeGreaterThanOrEqual(3);
    expect(cellEdge({ outside: false })[3]).toBe(0);
  });
});
