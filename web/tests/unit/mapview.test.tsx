import { readFileSync } from "node:fs";
import path from "node:path";
import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { Manifest } from "@/contract/types";
import { loadManifest } from "@/data/bundle";
import { ca } from "@/strings/ca";

vi.mock("@/data/bundle", () => ({ loadManifest: vi.fn() }));
// MapLibre and deck.gl need WebGL; the page only needs a stand-in that shows its week.
vi.mock("@/map/MapLoader", () => ({
  default: ({ week }: { week: string }) => <div data-testid="map" data-week={week} />,
}));

import Home from "@/app/page";

const manifest = JSON.parse(
  readFileSync(path.resolve(__dirname, "../../fixtures/bundle/manifest.json"), "utf8"),
) as Manifest;

afterEach(() => {
  cleanup();
  vi.mocked(loadManifest).mockReset();
});

describe("page", () => {
  it("test_map_shows_error_when_manifest_fails", async () => {
    vi.mocked(loadManifest).mockRejectedValue(new Error("manifest down"));
    render(<Home />);
    expect(await screen.findByText(ca.errors.bundle)).toBeTruthy();
    expect(screen.queryByTestId("map")).toBeNull();
  });

  it("shows a loading state, then the map at the latest week and the status bar", async () => {
    vi.mocked(loadManifest).mockResolvedValue(manifest);
    render(<Home />);
    expect(screen.getByRole("status").textContent).toBe(ca.map.loading);
    const map = await screen.findByTestId("map");
    expect(map.dataset.week).toBe(manifest.latest_week);
    expect(screen.getByText(ca.status.updated("23/08/2026"))).toBeTruthy();
    expect(screen.getByText(ca.status.dataThrough("16/08/2026", "14/08/2026"))).toBeTruthy();
    for (const band of ca.bands) expect(screen.getByText(band)).toBeTruthy();
    expect(screen.getByText(ca.legend.outside)).toBeTruthy();
  });
});
