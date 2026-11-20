// The forecast ramp, checked by computation: WCAG 2 contrast against the basemap surface, and
// OKLCH lightness and hue (OKLab, Ottosson 2020) so the bands read light to dark without hue.
import { describe, expect, it } from "vitest";
import { BAND0_EDGE, BASEMAP_SURFACE, OUTSIDE_EDGE, PALETTE } from "@/map/palette";
import { contrast, luminance, oklch } from "./color";

describe("helpers", () => {
  it("compute known reference values", () => {
    expect(contrast("#000000", "#ffffff")).toBeCloseTo(21, 5);
    const [L, C] = oklch("#ffffff");
    expect(L).toBeCloseTo(1, 3);
    expect(C).toBeCloseTo(0, 3);
    // sRGB red in OKLCH: L 0.628, C 0.258, h 29.2 (Ottosson's reference).
    const red = oklch("#ff0000");
    expect(red[0]).toBeCloseTo(0.628, 2);
    expect(red[2]).toBeCloseTo(29.2, 0);
  });
});

describe("forecast ramp", () => {
  const ramp = PALETTE.light;

  it("has five bands", () => {
    expect(ramp).toHaveLength(5);
  });

  it("fills bands 1-4 at least 3:1 against the basemap surface", () => {
    for (const hex of ramp.slice(1)) expect(contrast(hex, BASEMAP_SURFACE)).toBeGreaterThanOrEqual(3);
  });

  it("keeps band 0 light and quiet (below 3:1), its region outlined at least 3:1 (WCAG 1.4.11)", () => {
    expect(contrast(ramp[0], BASEMAP_SURFACE)).toBeLessThan(3);
    expect(contrast(BAND0_EDGE, BASEMAP_SURFACE)).toBeGreaterThanOrEqual(3);
    // The outline is of the forecast's own hue family, not a grey.
    const h = oklch(BAND0_EDGE)[2];
    expect(h).toBeGreaterThanOrEqual(30);
    expect(h).toBeLessThanOrEqual(75);
  });

  it("darkens strictly from band 0 to band 4, each step at least 0.06 in OKLCH lightness", () => {
    const L = ramp.map((hex) => oklch(hex)[0]);
    for (let band = 1; band < 5; band++) {
      expect(L[band - 1] - L[band]).toBeGreaterThanOrEqual(0.06);
    }
  });

  it("stays in the saffron-to-rust hues (OKLCH h 30 to 75 degrees)", () => {
    for (const hex of ramp) {
      const h = oklch(hex)[2];
      expect(h).toBeGreaterThanOrEqual(30);
      expect(h).toBeLessThanOrEqual(75);
    }
  });

  it("lets the low bands read quiet: chroma rises from band 0 to band 2", () => {
    const C = ramp.map((hex) => oklch(hex)[1]);
    expect(C[1]).toBeGreaterThanOrEqual(C[0]);
    expect(C[2]).toBeGreaterThanOrEqual(C[1]);
    // Band 0 is clearly the least saturated of the ramp.
    for (let band = 1; band < 5; band++) expect(C[0]).toBeLessThan(C[band]);
  });

  it("is the same in dark mode (the basemap stays light)", () => {
    expect(PALETTE.dark).toEqual(PALETTE.light);
  });

  it("greys the outside cells in a cool hue, edged at least 3:1 but quieter than before", () => {
    expect(contrast(OUTSIDE_EDGE, BASEMAP_SURFACE)).toBeGreaterThanOrEqual(3);
    // The previous edge #6f6f6f was 4.59:1 (AR P2-11): the new one must be lighter.
    expect(luminance(OUTSIDE_EDGE)).toBeGreaterThan(luminance("#6f6f6f"));
    // Cool, not orange: outside the forecast hues.
    for (const hex of [PALETTE.outside, OUTSIDE_EDGE]) {
      const h = oklch(hex)[2];
      expect(h < 30 || h > 75).toBe(true);
    }
  });
});
