import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { ca } from "@/strings/ca";

// A browser without WebGL: MapLibre's constructor throws. The data layer never answers, so
// only the map's own failure is under test.
vi.mock("maplibre-gl", () => ({
  Map: class {
    constructor() {
      throw new Error("Failed to initialize WebGL");
    }
  },
  LngLat: class {},
}));
vi.mock("@deck.gl/mapbox", () => ({ MapboxOverlay: class {} }));
vi.mock("@deck.gl/geo-layers", () => ({ H3HexagonLayer: class {} }));
vi.mock("@deck.gl/layers", () => ({
  TextLayer: class {},
  PolygonLayer: class {},
  // forestLayer.ts subclasses it at import time.
  BitmapLayer: class {
    static defaultProps = {};
  },
}));
vi.mock("@/data/bundle", () => ({
  loadManifest: () => new Promise(() => {}),
  loadCells: () => new Promise(() => {}),
  loadSeason: () => new Promise(() => {}),
}));

import MapView from "@/map/MapView";

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

describe("MapView without WebGL", () => {
  it("shows a readable Catalan message instead of crashing", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(() => new Promise(() => {})),
    );
    render(<MapView week="2026-08-17" onCellClick={() => {}} />);
    expect(await screen.findByText(ca.errors.webgl)).toBeTruthy();
    expect(screen.getByRole("region", { name: ca.map.label })).toBeTruthy();
  });
});
