import { describe, expect, it } from "vitest";
import { CENTER, CENTER_BOUNDS, constrainView, MAX_ZOOM, MIN_ZOOM, ZOOM } from "@/map/view";

// Width in degrees of longitude that a map `px` pixels wide shows at `zoom` (512 px tiles).
const spanLng = (px: number, zoom: number) => (px * 360) / (512 * 2 ** zoom);

describe("constrainView", () => {
  it("keeps the initial view as it is", () => {
    expect(constrainView({ ...CENTER, zoom: ZOOM })).toEqual({ ...CENTER, zoom: ZOOM });
  });

  it("returns any zoom in [MIN_ZOOM, MAX_ZOOM] unchanged, anywhere in the box", () => {
    // The input has no screen size, so a map wider than the box (2560 px at zoom 7.4) keeps its
    // zoom as long as the zoom itself is in range.
    expect(spanLng(2560, ZOOM)).toBeGreaterThan(CENTER_BOUNDS.east - CENTER_BOUNDS.west);
    const corners = [
      { lng: CENTER_BOUNDS.west, lat: CENTER_BOUNDS.south },
      { lng: CENTER_BOUNDS.east, lat: CENTER_BOUNDS.north },
      CENTER,
    ];
    for (const c of corners) {
      for (const zoom of [MIN_ZOOM, 6.5, ZOOM, 12, MAX_ZOOM]) {
        expect(constrainView({ ...c, zoom })).toEqual({ ...c, zoom });
      }
    }
  });

  it("keeps zoom within [MIN_ZOOM, MAX_ZOOM]", () => {
    expect(constrainView({ ...CENTER, zoom: 3 }).zoom).toBe(MIN_ZOOM);
    expect(constrainView({ ...CENTER, zoom: 25 }).zoom).toBe(MAX_ZOOM);
    expect(constrainView({ ...CENTER, zoom: MAX_ZOOM + 0.01 }).zoom).toBe(MAX_ZOOM);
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

  it("lets a 320 px wide map zoom out far enough to show Catalonia's full width", () => {
    // Catalonia's box without the 0.5 degree margin: 0.16 to 3.33 E.
    expect(spanLng(320, MIN_ZOOM)).toBeGreaterThan(3.33 - 0.16);
  });
});
