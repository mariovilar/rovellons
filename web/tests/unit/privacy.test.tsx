import { readFileSync } from "node:fs";
import path from "node:path";
import { act, cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { __resetBundleCache } from "@/data/bundle";
import { ca } from "@/strings/ca";

// The real data loaders run over a fetch that serves the fixture bundle, so every request the
// page makes is seen. Only the map is a stand-in (it needs WebGL).
vi.mock("@/map/MapLoader", () => ({
  default: ({ week }: { week: string }) => <div data-testid="map" data-week={week} />,
}));

import Home from "@/app/page";

const FIXTURE = path.resolve(__dirname, "../../fixtures/bundle");
const LAT = 41.312345;
const LNG = 0.987654;
const leaks = (s: string) => s.includes("41.31") || s.includes("0.98");

type Sent = { url: string; body: string };
let requests: Sent[] = [];

function serveFixture() {
  return vi.fn(async (input: string | URL | Request, init?: RequestInit) => {
    const url = input instanceof Request ? input.url : String(input);
    requests.push({ url, body: init?.body == null ? "" : String(init.body) });
    if (!url.startsWith("/data/")) return new Response("not found", { status: 404 });
    const bytes = readFileSync(path.join(FIXTURE, url.slice("/data/".length)));
    return new Response(new Uint8Array(bytes), { status: 200 });
  });
}

function mockGeolocation(latitude: number, longitude: number) {
  Object.defineProperty(navigator, "geolocation", {
    configurable: true,
    value: {
      getCurrentPosition: (ok: (p: { coords: { latitude: number; longitude: number } }) => void) =>
        ok({ coords: { latitude, longitude } }),
    },
  });
}

beforeEach(() => {
  __resetBundleCache();
  requests = [];
  window.history.replaceState(null, "", "/");
  vi.stubGlobal("fetch", serveFixture());
});

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

describe("privacy", () => {
  it("keeps the location out of the url, storage, cookies, logs and requests", async () => {
    mockGeolocation(LAT, LNG);
    const spies = [
      vi.spyOn(window.history, "replaceState"),
      vi.spyOn(window.history, "pushState"),
      vi.spyOn(Storage.prototype, "setItem"),
      vi.spyOn(console, "log"),
      vi.spyOn(console, "info"),
      vi.spyOn(console, "warn"),
      vi.spyOn(console, "error"),
      vi.spyOn(console, "debug"),
    ];
    render(<Home />);
    const latest = (await screen.findByTestId("map")).dataset.week;
    fireEvent.click(screen.getByRole("button", { name: ca.nearby.button }));
    const list = await screen.findByRole("list", { name: ca.nearby.results });
    // The cards come from the real loaders: the detail file was fetched and read.
    expect(await within(list).findAllByText(/se n'esperen/)).not.toHaveLength(0);
    fireEvent.click(within(within(list).getAllByRole("listitem")[0]).getByRole("button"));
    // A radius change (three 5 km steps: 15 to 30 km).
    const radius = screen.getByRole("slider", { name: ca.nearby.radius });
    for (let i = 0; i < 3; i++) fireEvent.keyDown(radius, { key: "ArrowRight" });
    await act(async () => {});

    // The requests are real, and none of them carries the point.
    const urls = requests.map((r) => r.url);
    expect(urls).toContain("/data/manifest.json");
    expect(urls).toContain("/data/cells.json");
    expect(urls).toContain("/data/seasons/2026.json.gz");
    expect(urls).toContain("/data/seasons/2026.detail.json.gz");
    for (const r of requests) {
      expect(leaks(r.url)).toBe(false);
      expect(leaks(r.body)).toBe(false);
      expect(r.url).toMatch(/^\/data\/(manifest|cells)\.json$|^\/data\/seasons\/\d{4}(\.detail)?\.json\.gz$/);
    }

    for (const spy of spies) expect(leaks(JSON.stringify(spy.mock.calls))).toBe(false);
    expect(leaks(window.location.href)).toBe(false);
    expect(window.location.search).toBe(`?w=${latest}`);
    expect(window.localStorage.length).toBe(0);
    expect(window.sessionStorage.length).toBe(0);
    expect(document.cookie).toBe("");
  });
});
