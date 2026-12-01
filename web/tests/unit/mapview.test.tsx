import { readFileSync } from "node:fs";
import path from "node:path";
import { gunzipSync } from "node:zlib";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { Manifest, Season } from "@/contract/types";
import { loadManifest, loadSeason } from "@/data/bundle";
import { ca } from "@/strings/ca";

vi.mock("@/data/bundle", () => ({ loadManifest: vi.fn(), loadSeason: vi.fn() }));
// MapLibre and deck.gl need WebGL; the page only needs a stand-in that shows its week.
vi.mock("@/map/MapLoader", () => ({
  default: ({ week }: { week: string }) => <div data-testid="map" data-week={week} />,
}));

import Home from "@/app/page";

const FIXTURE = path.resolve(__dirname, "../../fixtures/bundle");
const manifest = JSON.parse(readFileSync(path.join(FIXTURE, "manifest.json"), "utf8")) as Manifest;
const seasons = new Map<number, Season>(
  manifest.seasons.map((s) => [
    s,
    JSON.parse(gunzipSync(readFileSync(path.join(FIXTURE, `seasons/${s}.json.gz`))).toString()),
  ]),
);

beforeEach(() => {
  window.history.replaceState(null, "", "/");
  vi.mocked(loadSeason).mockImplementation(async (s) => seasons.get(s)!);
});

afterEach(() => {
  cleanup();
  vi.mocked(loadManifest).mockReset();
  vi.mocked(loadSeason).mockReset();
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
    expect(window.location.search).toBe(`?w=${manifest.latest_week}`);
    expect(screen.getByText(ca.status.updated("23/08/2026"))).toBeTruthy();
    expect(screen.getByText(ca.status.dataThrough("16/08/2026", "14/08/2026"))).toBeTruthy();
    for (const band of ca.bands) expect(screen.getByText(band)).toBeTruthy();
    expect(screen.getByText(ca.legend.outside)).toBeTruthy();
  });

  it("names Open-Meteo in the status bar when the newest temperature days were filled (ADR-0024)", async () => {
    const filled = { ...manifest, data_through: { ...manifest.data_through, temperature_fill: "2026-08-15" } };
    vi.mocked(loadManifest).mockResolvedValue(filled);
    render(<Home />);
    await screen.findByTestId("map");
    expect(screen.getByText(ca.status.dataThrough("16/08/2026", "14/08/2026", "15/08/2026"))).toBeTruthy();
    expect(ca.status.dataThrough("16/08/2026", "14/08/2026", "15/08/2026")).toContain("Open-Meteo 15/08/2026");
  });

  it("makes the week the page's heading and shows the key's fixed ranges (AR P2-10, P1-4)", async () => {
    vi.mocked(loadManifest).mockResolvedValue(manifest);
    render(<Home />);
    await screen.findByTestId("map");
    const h1 = screen.getByRole("heading", { level: 1 });
    expect(h1.textContent).toBe(ca.week.weekOf("17/08/2026"));
    expect(screen.getByText("0–1,4%")).toBeTruthy();
    expect(screen.getByText(ca.notProbability)).toBeTruthy();
  });

  it("shows a skeleton of the panel while the manifest loads (AR P3-2)", () => {
    vi.mocked(loadManifest).mockReturnValue(new Promise(() => {}));
    const { container } = render(<Home />);
    expect(screen.getByRole("status").textContent).toBe(ca.map.loading);
    expect(container.querySelectorAll('[data-slot="skeleton"]').length).toBeGreaterThan(0);
    // The page keeps an h1 while it loads.
    expect(screen.getByRole("heading", { level: 1 }).textContent).toBe(ca.site.name);
  });

  it("shows the week's label from its season file", async () => {
    vi.mocked(loadManifest).mockResolvedValue(manifest);
    render(<Home />);
    expect(await screen.findByText(ca.weekLabels.live)).toBeTruthy();
    expect(screen.getByText(ca.week.weekOf("17/08/2026"))).toBeTruthy();
    expect(screen.getByText(ca.week.outsideWindow)).toBeTruthy();
    expect(loadSeason).toHaveBeenCalledWith(2026);
  });

  it("snaps a ?w= outside the bundle to the first week and writes it back", async () => {
    vi.mocked(loadManifest).mockResolvedValue(manifest);
    window.history.replaceState(null, "", "/?x=1&w=1990-01-01");
    render(<Home />);
    const map = await screen.findByTestId("map");
    expect(map.dataset.week).toBe(manifest.first_week);
    expect(window.location.search).toBe(`?x=1&w=${manifest.first_week}`);
    expect(await screen.findByText(ca.weekLabels.test)).toBeTruthy();
  });

  it("moves the map and the url one week back", async () => {
    vi.mocked(loadManifest).mockResolvedValue(manifest);
    render(<Home />);
    await screen.findByTestId("map");
    fireEvent.click(screen.getByRole("button", { name: ca.week.prevLabel }));
    expect(screen.getByTestId("map").dataset.week).toBe("2026-08-10");
    expect(window.location.search).toBe("?w=2026-08-10");
    expect(await screen.findAllByText(ca.weekLabels.retro)).toHaveLength(1);
  });
});
