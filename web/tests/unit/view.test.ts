import { describe, expect, it } from "vitest";
import {
  CATALONIA_BOUNDS,
  CENTER_BOUNDS,
  constrainView,
  initialView,
  MAX_ZOOM,
  MIN_ZOOM,
  mapPadding,
  type Padding,
  type View,
} from "@/map/view";

// Width in degrees of longitude that a map `px` pixels wide shows at `zoom` (512 px tiles).
const spanLng = (px: number, zoom: number) => (px * 360) / (512 * 2 ** zoom);

/** Viewport pixel of a point for a map of width x height showing `view` (Web Mercator). */
function project(view: View, width: number, height: number, lng: number, lat: number) {
  const scale = 512 * 2 ** view.zoom;
  const merc = (lo: number, la: number) => {
    const r = (la * Math.PI) / 180;
    return [
      ((lo + 180) / 360) * scale,
      (0.5 - Math.log(Math.tan(Math.PI / 4 + r / 2)) / (2 * Math.PI)) * scale,
    ];
  };
  const [cx, cy] = merc(view.lng, view.lat);
  const [px, py] = merc(lng, lat);
  return { x: width / 2 + (px - cx), y: height / 2 + (py - cy) };
}

const corners = () => {
  const [[w, s], [e, n]] = CATALONIA_BOUNDS;
  return [
    [w, s],
    [w, n],
    [e, s],
    [e, n],
  ] as const;
};

describe("initialView (AR P1-1: the whole of Catalonia in the first view)", () => {
  const cases: { name: string; width: number; height: number; padding: Padding }[] = [
    { name: "phone 390x844", width: 390, height: 844, padding: { top: 84, right: 16, bottom: 16, left: 16 } },
    { name: "desktop 1280x800", width: 1280, height: 800, padding: { top: 16, right: 16, bottom: 16, left: 448 } },
    { name: "phone 320x400, no padding", width: 320, height: 400, padding: { top: 0, right: 0, bottom: 0, left: 0 } },
  ];

  it.each(cases)("$name: all four corners of CATALONIA_BOUNDS sit inside the padded area", ({ width, height, padding }) => {
    const view = initialView(width, height, padding);
    for (const [lng, lat] of corners()) {
      const { x, y } = project(view, width, height, lng, lat);
      expect(x).toBeGreaterThanOrEqual(padding.left - 0.5);
      expect(x).toBeLessThanOrEqual(width - padding.right + 0.5);
      expect(y).toBeGreaterThanOrEqual(padding.top - 0.5);
      expect(y).toBeLessThanOrEqual(height - padding.bottom + 0.5);
    }
  });

  it.each(cases)("$name: fits tightly (one side of the box touches the padded area)", ({ width, height, padding }) => {
    const view = initialView(width, height, padding);
    const pts = corners().map(([lng, lat]) => project(view, width, height, lng, lat));
    const boxW = Math.max(...pts.map((p) => p.x)) - Math.min(...pts.map((p) => p.x));
    const boxH = Math.max(...pts.map((p) => p.y)) - Math.min(...pts.map((p) => p.y));
    const fillW = boxW / (width - padding.left - padding.right);
    const fillH = boxH / (height - padding.top - padding.bottom);
    expect(Math.max(fillW, fillH)).toBeCloseTo(1, 2);
  });

  it("accepts a single number as equal padding on every side", () => {
    expect(initialView(800, 600, 20)).toEqual(
      initialView(800, 600, { top: 20, right: 20, bottom: 20, left: 20 }),
    );
  });

  it("returns a view that constrainView keeps as it is", () => {
    for (const [w, h] of [
      [320, 400],
      [390, 844],
      [1280, 800],
      [1920, 1080],
    ]) {
      const v = initialView(w, h, 16);
      expect(constrainView(v)).toEqual(v);
    }
  });
});

describe("mapPadding", () => {
  it("docked (no floating panel): the 'a prop meu' card is padded above a tall map", () => {
    const p = mapPadding(390, 520, null);
    expect(p.top).toBeGreaterThan(p.bottom);
    expect(p.left).toBe(p.right);
  });

  it("docked on a landscape phone: the card is padded on the left when that leaves more map", () => {
    const p = mapPadding(667, 190, null);
    expect(p.left).toBeGreaterThan(p.right);
    expect(p.top).toBeLessThan(p.left);
  });

  it("wide desktop: the floating panel takes a left column", () => {
    const p = mapPadding(1280, 744, { width: 416, height: 470 });
    expect(p.left).toBeGreaterThan(416);
    expect(p.bottom).toBeLessThan(100);
  });

  it("portrait tablet: padding the panel's height below gives the larger map", () => {
    const p = mapPadding(768, 968, { width: 416, height: 470 });
    expect(p.bottom).toBeGreaterThan(470);
    expect(p.left).toBeLessThan(100);
  });

  it("keeps the whole box in view at 320, 390, 768, 1280 and 1440 px", () => {
    for (const [w, h, panel] of [
      [320, 300, null],
      // 320 x 568 with the sheet at its 55dvh cap: the map is about 200 px tall.
      [320, 200, null],
      [390, 520, null],
      [768, 968, { width: 416, height: 470 }],
      [1280, 744, { width: 416, height: 470 }],
      [1440, 844, { width: 416, height: 470 }],
      // Landscape phone at md (844 x 390): the panel bounded by its column.
      [844, 334, { width: 416, height: 302 }],
      // Landscape phone below md (667 x 375): the docked sheet leaves a wide, low map.
      [667, 190, null],
    ] as const) {
      const padding = mapPadding(w, h, panel);
      const view = initialView(w, h, padding);
      for (const [lng, lat] of corners()) {
        const { x, y } = project(view, w, h, lng, lat);
        expect(x).toBeGreaterThanOrEqual(0);
        expect(x).toBeLessThanOrEqual(w);
        expect(y).toBeGreaterThanOrEqual(0);
        expect(y).toBeLessThanOrEqual(h);
      }
    }
  });
});

describe("constrainView", () => {
  const SAMPLE: View = { lng: 1.6, lat: 41.8, zoom: 7.4 };

  it("returns any zoom in [MIN_ZOOM, MAX_ZOOM] unchanged, anywhere in the box", () => {
    const points = [
      { lng: CENTER_BOUNDS.west, lat: CENTER_BOUNDS.south },
      { lng: CENTER_BOUNDS.east, lat: CENTER_BOUNDS.north },
      { lng: SAMPLE.lng, lat: SAMPLE.lat },
    ];
    for (const c of points) {
      for (const zoom of [MIN_ZOOM, 6.5, 7.4, 12, MAX_ZOOM]) {
        expect(constrainView({ ...c, zoom })).toEqual({ ...c, zoom });
      }
    }
  });

  it("keeps zoom within [MIN_ZOOM, MAX_ZOOM]", () => {
    expect(constrainView({ ...SAMPLE, zoom: 3 }).zoom).toBe(MIN_ZOOM);
    expect(constrainView({ ...SAMPLE, zoom: 25 }).zoom).toBe(MAX_ZOOM);
    expect(constrainView({ ...SAMPLE, zoom: MAX_ZOOM + 0.01 }).zoom).toBe(MAX_ZOOM);
  });

  it("pulls a centre outside the box back to its edge", () => {
    expect(constrainView({ lng: -5, lat: 50, zoom: 9 })).toEqual({
      lng: CENTER_BOUNDS.west,
      lat: CENTER_BOUNDS.north,
      zoom: 9,
    });
    expect(constrainView({ lng: 10, lat: 30, zoom: 9 })).toEqual({
      lng: CENTER_BOUNDS.east,
      lat: CENTER_BOUNDS.south,
      zoom: 9,
    });
  });

  it("lets a 288 px wide map zoom out far enough to show Catalonia's full width", () => {
    const [[w], [e]] = CATALONIA_BOUNDS;
    expect(spanLng(288, MIN_ZOOM)).toBeGreaterThan(e - w);
  });
});
