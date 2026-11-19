import { describe, expect, it } from "vitest";
import { CENTER, CENTER_BOUNDS, constrainView, MIN_ZOOM, ZOOM } from "@/map/view";

// Width in degrees of longitude that a map `px` pixels wide shows at `zoom` (512 px tiles).
const spanLng = (px: number, zoom: number) => (px * 360) / (512 * 2 ** zoom);

describe("constrainView", () => {
  it("keeps the initial view as it is", () => {
    expect(constrainView({ ...CENTER, zoom: ZOOM })).toEqual({ ...CENTER, zoom: ZOOM });
  });

  it("never forces a zoom-in, whatever the screen size (only the centre is bounded)", () => {
    // The view a 2560 px map would show at zoom 7.4 is wider than the box, and still allowed.
    expect(spanLng(2560, ZOOM)).toBeGreaterThan(CENTER_BOUNDS.east - CENTER_BOUNDS.west);
    expect(constrainView({ ...CENTER, zoom: ZOOM }).zoom).toBe(ZOOM);
    expect(constrainView({ ...CENTER, zoom: MIN_ZOOM }).zoom).toBe(MIN_ZOOM);
  });

  it("floors zoom at MIN_ZOOM", () => {
    expect(constrainView({ ...CENTER, zoom: 3 }).zoom).toBe(MIN_ZOOM);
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
