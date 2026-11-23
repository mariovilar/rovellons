import { readFileSync } from "node:fs";
import path from "node:path";
import { gunzipSync } from "node:zlib";
import { act, cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { Cells, Manifest, Season, SeasonDetail } from "@/contract/types";
import { loadCells, loadDetail, loadManifest, loadSeason } from "@/data/bundle";
import { ca } from "@/strings/ca";

vi.mock("@/data/bundle", () => ({
  loadManifest: vi.fn(),
  loadCells: vi.fn(),
  loadSeason: vi.fn(),
  loadDetail: vi.fn(),
}));

type MapProps = {
  week: string;
  ranked?: number[];
  selected?: number | null;
  focus?: number | null;
  onCellClick: (idx: number) => void;
  onMapClick?: (p: { lat: number; lng: number }) => void;
};
// The page test needs a stand-in map: it shows what the page passes and can simulate a tap.
vi.mock("@/map/MapLoader", () => ({
  default: ({ week, ranked = [], selected = null, focus, onMapClick }: MapProps) => (
    <div
      data-testid="map"
      data-week={week}
      data-ranked={ranked.join(",")}
      data-selected={selected ?? ""}
      data-focus={focus ?? ""}
    >
      <button type="button" onClick={() => onMapClick?.({ lat: 41.31, lng: 0.99 })}>
        map-tap
      </button>
    </div>
  ),
}));

import Home from "@/app/page";
import Nearby from "@/ui/Nearby";

const FIXTURE = path.resolve(__dirname, "../../fixtures/bundle");
const readJson = <T,>(f: string): T => JSON.parse(readFileSync(path.join(FIXTURE, f), "utf8")) as T;
const readGz = <T,>(f: string): T =>
  JSON.parse(gunzipSync(readFileSync(path.join(FIXTURE, f))).toString()) as T;
const manifest = readJson<Manifest>("manifest.json");
const cells = readJson<Cells>("cells.json");
const season2026 = readGz<Season>("seasons/2026.json.gz");
const season2025 = readGz<Season>("seasons/2025.json.gz");
const detail2026 = readGz<SeasonDetail>("seasons/2026.detail.json.gz");
const detail2025 = readGz<SeasonDetail>("seasons/2025.detail.json.gz");

const LATEST = manifest.latest_week;
const PRADES = { lat: 41.31, lng: 0.99 };

type Coords = { latitude: number; longitude: number };
function mockGeolocation(result: Coords | "denied" | "missing") {
  const getCurrentPosition = vi.fn(
    (ok: (p: { coords: Coords }) => void, err: (e: { code: number; message: string }) => void) => {
      if (result === "denied") err({ code: 1, message: "User denied Geolocation" });
      else if (result !== "missing") ok({ coords: result });
    },
  );
  Object.defineProperty(navigator, "geolocation", {
    configurable: true,
    value: result === "missing" ? undefined : { getCurrentPosition },
  });
  return getCurrentPosition;
}

beforeEach(() => {
  window.history.replaceState(null, "", "/");
  vi.mocked(loadManifest).mockResolvedValue(manifest);
  vi.mocked(loadCells).mockResolvedValue(cells);
  vi.mocked(loadSeason).mockImplementation(async (s) => (s === 2026 ? season2026 : season2025));
  vi.mocked(loadDetail).mockImplementation(async (s) => (s === 2026 ? detail2026 : detail2025));
});

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
});

const cardsList = () => screen.findByRole("list", { name: ca.nearby.results });

describe("Nearby", () => {
  it("test_rank_nearby_empty_message", async () => {
    mockGeolocation({ latitude: 41.0, longitude: 3.5 });
    render(<Nearby week={LATEST} onSelect={() => {}} />);
    fireEvent.click(screen.getByRole("button", { name: ca.nearby.button }));
    expect(await screen.findByText(ca.nearby.empty)).toBeTruthy();
    expect(screen.queryByRole("list", { name: ca.nearby.results })).toBeNull();
    expect(screen.getByText(ca.nearby.privacy)).toBeTruthy();
  });

  it("test_nearby_falls_back_to_tap_when_denied", async () => {
    mockGeolocation("denied");
    const { rerender } = render(<Nearby week={LATEST} onSelect={() => {}} tapPoint={null} />);
    fireEvent.click(screen.getByRole("button", { name: ca.nearby.button }));
    expect(await screen.findByText(ca.nearby.fallback)).toBeTruthy();
    // A simulated map tap at Prades.
    rerender(<Nearby week={LATEST} onSelect={() => {}} tapPoint={{ ...PRADES }} />);
    const list = await cardsList();
    const items = within(list).getAllByRole("listitem");
    expect(items).toHaveLength(3);
    expect(screen.queryByText(ca.nearby.fallback)).toBeNull();
  });

  it("falls back to a tap when the browser has no geolocation", async () => {
    mockGeolocation("missing");
    render(<Nearby week={LATEST} onSelect={() => {}} />);
    fireEvent.click(screen.getByRole("button", { name: ca.nearby.button }));
    expect(await screen.findByText(ca.nearby.fallback)).toBeTruthy();
  });

  it("ignores a tap when it is not waiting for one", async () => {
    mockGeolocation("denied");
    const { rerender } = render(<Nearby week={LATEST} onSelect={() => {}} tapPoint={null} />);
    rerender(<Nearby week={LATEST} onSelect={() => {}} tapPoint={{ ...PRADES }} />);
    await act(async () => {});
    expect(screen.queryByRole("list", { name: ca.nearby.results })).toBeNull();
  });

  it("lets the user choose a point on the map without asking for the location", async () => {
    const geo = mockGeolocation("denied");
    const { rerender } = render(<Nearby week={LATEST} onSelect={() => {}} tapPoint={null} />);
    fireEvent.click(screen.getByRole("button", { name: ca.nearby.pick }));
    expect(geo).not.toHaveBeenCalled();
    expect(screen.getByText(ca.nearby.pickHint)).toBeTruthy();
    rerender(<Nearby week={LATEST} onSelect={() => {}} tapPoint={{ ...PRADES }} />);
    expect(within(await cardsList()).getAllByRole("listitem")).toHaveLength(3);
  });

  it("stops waiting for a tap when a card is chosen", async () => {
    mockGeolocation({ latitude: PRADES.lat, longitude: PRADES.lng });
    const onWaitingChange = vi.fn();
    render(<Nearby week={LATEST} onSelect={() => {}} onWaitingChange={onWaitingChange} />);
    fireEvent.click(screen.getByRole("button", { name: ca.nearby.button }));
    const list = await cardsList();
    fireEvent.click(screen.getByRole("button", { name: ca.nearby.pick }));
    expect(onWaitingChange).toHaveBeenLastCalledWith(true);
    fireEvent.click(within(within(list).getAllByRole("listitem")[0]).getByRole("button"));
    expect(onWaitingChange).toHaveBeenLastCalledWith(false);
  });

  it("shows cards with rank, band, distance, share, pushes and totals", async () => {
    mockGeolocation({ latitude: PRADES.lat, longitude: PRADES.lng });
    const onSelect = vi.fn();
    render(<Nearby week={LATEST} onSelect={onSelect} />);
    fireEvent.click(screen.getByRole("button", { name: ca.nearby.button }));
    const list = await cardsList();
    const items = within(list).getAllByRole("listitem");
    // Latest week: p_e4 of cells 3, 4, 5 is 300, 760, 1000, so the order is 5, 4, 3.
    const first = items[0];
    expect(first.textContent).toContain("1.");
    expect(first.textContent).toContain(ca.bands[4]);
    expect(first.textContent).toMatch(/a \d+,\d km/);
    expect(await within(first).findByText(/se n'esperen 10,0 de rovellons/)).toBeTruthy();
    expect(first.textContent).toContain(ca.finds.total(1, 6));
    // Cell 5, push code 39: base-3 digits 0, 1, 1, 1 = rain down, the others zero.
    expect(first.textContent).toContain(ca.push.rain.down);
    expect(first.textContent).not.toContain(ca.push.tmax.up);
    fireEvent.click(within(first).getByRole("button"));
    expect(onSelect).toHaveBeenCalledWith(5);
  });

  it("keeps the cards and shows the detail error when the detail file lacks the week", async () => {
    vi.mocked(loadDetail).mockResolvedValue({ ...detail2026, push: [], lo_e4: [], hi_e4: [] });
    mockGeolocation({ latitude: PRADES.lat, longitude: PRADES.lng });
    render(<Nearby week={LATEST} onSelect={() => {}} />);
    fireEvent.click(screen.getByRole("button", { name: ca.nearby.button }));
    expect(within(await cardsList()).getAllByRole("listitem")).toHaveLength(3);
    expect(await screen.findByText(ca.panel.errorDetail)).toBeTruthy();
    expect(screen.queryByText(/se n'esperen/)).toBeNull();
  });

  it("re-ranks when the week changes, for the same point", async () => {
    mockGeolocation({ latitude: PRADES.lat, longitude: PRADES.lng });
    const { rerender } = render(<Nearby week={LATEST} onSelect={() => {}} />);
    fireEvent.click(screen.getByRole("button", { name: ca.nearby.button }));
    await cardsList();
    const third = () => within(screen.getByRole("list")).getAllByRole("listitem")[2].textContent;
    // Latest week: the last card is cell 3 (300, "mitjà").
    expect(third()).toContain(ca.bands[2]);
    // 2026-08-03: p_e4 of cells 3, 4, 5 is 230, 880, 140, so the last card is cell 5 ("molt baix").
    rerender(<Nearby week="2026-08-03" onSelect={() => {}} />);
    await vi.waitFor(() => expect(third()).toContain(ca.bands[0]));
  });

  it("re-ranks when the radius changes, for the same point", async () => {
    // North-east of Prades: cell 3 is about 3 km away, cells 4 and 5 more than 5 km.
    mockGeolocation({ latitude: 41.36, longitude: 1.05 });
    render(<Nearby week={LATEST} onSelect={() => {}} />);
    fireEvent.click(screen.getByRole("button", { name: ca.nearby.button }));
    expect(within(await cardsList()).getAllByRole("listitem")).toHaveLength(3);
    const slider = screen.getByRole("slider", { name: ca.nearby.radius });
    expect(slider.getAttribute("aria-valuenow")).toBe("15");
    expect(slider.getAttribute("aria-valuemin")).toBe("5");
    expect(slider.getAttribute("aria-valuemax")).toBe("50");
    expect(slider.getAttribute("aria-valuetext")).toBe(ca.nearby.km(15));
    // One key step is 5 km.
    fireEvent.keyDown(slider, { key: "ArrowRight" });
    expect(slider.getAttribute("aria-valuenow")).toBe("20");
    fireEvent.keyDown(slider, { key: "Home" });
    expect(screen.getByText(ca.nearby.km(5))).toBeTruthy();
    expect(within(await cardsList()).getAllByRole("listitem")).toHaveLength(1);
  });

  it("draws its actions as folio Buttons: one leaf action, the rest outline, icon close", async () => {
    mockGeolocation({ latitude: PRADES.lat, longitude: PRADES.lng });
    render(<Nearby week={LATEST} onSelect={() => {}} />);
    const locate = screen.getByRole("button", { name: ca.nearby.button });
    const pick = screen.getByRole("button", { name: ca.nearby.pick });
    expect(locate.dataset.slot).toBe("button");
    expect(locate.dataset.variant).toBe("default");
    // Sized by the Button's own variant, not by overrides (Task 3 review, minor 7).
    expect(locate.dataset.size).toBe("overlay");
    expect(pick.dataset.size).toBe("overlay");
    expect(pick.dataset.slot).toBe("button");
    expect(pick.dataset.variant).toBe("outline");
    fireEvent.click(locate);
    await cardsList();
    const close = screen.getByRole("button", { name: ca.nearby.close });
    expect(close.dataset.slot).toBe("button");
    expect(close.querySelector("svg")).toBeTruthy();
    expect(close.textContent).toBe("");
    // Only one leaf (default) button in the whole feature.
    expect(document.querySelectorAll('[data-slot="button"][data-variant="default"]')).toHaveLength(1);
  });

  it("keeps the title, close and radius in a sticky header over the scrolling results", async () => {
    mockGeolocation({ latitude: PRADES.lat, longitude: PRADES.lng });
    render(<Nearby week={LATEST} onSelect={() => {}} />);
    fireEvent.click(screen.getByRole("button", { name: ca.nearby.button }));
    const list = await cardsList();
    const header = screen.getByRole("heading", { name: ca.nearby.title }).closest(".sticky");
    expect(header).toBeTruthy();
    expect(header?.contains(screen.getByRole("button", { name: ca.nearby.close }))).toBe(true);
    expect(header?.contains(screen.getByRole("slider", { name: ca.nearby.radius }))).toBe(true);
    expect(header?.contains(list)).toBe(false);
  });
});

describe("Nearby on the page", () => {
  it("highlights the results, and a card centres the map and opens the panel", async () => {
    mockGeolocation({ latitude: PRADES.lat, longitude: PRADES.lng });
    render(<Home />);
    await screen.findByTestId("map");
    fireEvent.click(screen.getByRole("button", { name: ca.nearby.button }));
    const list = await cardsList();
    // The page receives the results in an effect, one render after the list.
    await vi.waitFor(() =>
      expect(screen.getByTestId("map").dataset.ranked?.split(",").sort()).toEqual([
        "3",
        "4",
        "5",
      ]),
    );
    fireEvent.click(within(within(list).getAllByRole("listitem")[0]).getByRole("button"));
    expect(screen.getByTestId("map").dataset.focus).toBe("5");
    expect(screen.getByTestId("map").dataset.selected).toBe("5");
    expect(await screen.findByRole("complementary", { name: ca.panel.title })).toBeTruthy();
  });

  it("sets the point from a map tap after a denial", async () => {
    mockGeolocation("denied");
    render(<Home />);
    await screen.findByTestId("map");
    fireEvent.click(screen.getByRole("button", { name: ca.nearby.button }));
    expect(await screen.findByText(ca.nearby.fallback)).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "map-tap" }));
    expect(within(await cardsList()).getAllByRole("listitem")).toHaveLength(3);
    // The tap set the point; it did not open a cell panel.
    expect(screen.queryByRole("complementary", { name: ca.panel.title })).toBeNull();
  });

  it("passes only season years to the data loaders", async () => {
    mockGeolocation({ latitude: 41.312345, longitude: 0.987654 });
    render(<Home />);
    await screen.findByTestId("map");
    fireEvent.click(screen.getByRole("button", { name: ca.nearby.button }));
    await cardsList();
    for (const call of vi.mocked(loadSeason).mock.calls) expect(typeof call[0]).toBe("number");
    for (const call of vi.mocked(loadDetail).mock.calls) expect(typeof call[0]).toBe("number");
    expect(vi.mocked(loadDetail)).toHaveBeenCalled();
  });
  // The privacy test over real loaders and requests: privacy.test.tsx.
});
