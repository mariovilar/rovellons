import { readFileSync } from "node:fs";
import path from "node:path";
import { gunzipSync } from "node:zlib";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { Manifest, Season } from "@/contract/types";
import { loadManifest, loadSeason } from "@/data/bundle";
import type { LatLng } from "@/nearby/rank";

vi.mock("@/data/bundle", () => ({ loadManifest: vi.fn(), loadSeason: vi.fn() }));
vi.mock("@/map/MapLoader", () => ({
  default: ({ onMapClick }: { onMapClick?: (p: LatLng) => void }) => (
    <button type="button" onClick={() => onMapClick?.({ lat: 41.312345, lng: 0.987654 })}>
      map-tap
    </button>
  ),
}));
// A stand-in "a prop meu" that shows the tap point the page holds for it.
vi.mock("@/ui/Nearby", () => ({
  default: ({
    tapPoint,
    onWaitingChange,
    onClose,
  }: {
    tapPoint?: LatLng | null;
    onWaitingChange?: (w: boolean) => void;
    onClose?: () => void;
  }) => (
    <div data-testid="nearby" data-tap={tapPoint ? JSON.stringify(tapPoint) : ""}>
      <button type="button" onClick={() => onWaitingChange?.(true)}>
        wait
      </button>
      <button type="button" onClick={() => onClose?.()}>
        forget
      </button>
    </div>
  ),
}));

import Home from "@/app/page";

const FIXTURE = path.resolve(__dirname, "../../fixtures/bundle");
const manifest = JSON.parse(readFileSync(path.join(FIXTURE, "manifest.json"), "utf8")) as Manifest;
const season2026 = JSON.parse(
  gunzipSync(readFileSync(path.join(FIXTURE, "seasons/2026.json.gz"))).toString(),
) as Season;

beforeEach(() => {
  window.history.replaceState(null, "", "/");
  vi.mocked(loadManifest).mockResolvedValue(manifest);
  vi.mocked(loadSeason).mockResolvedValue(season2026);
});

afterEach(() => cleanup());

describe("page and the tap point", () => {
  it("forgets the tapped point when \"a prop meu\" is closed", async () => {
    render(<Home />);
    const nearby = await screen.findByTestId("nearby");
    fireEvent.click(screen.getByRole("button", { name: "wait" }));
    fireEvent.click(screen.getByRole("button", { name: "map-tap" }));
    expect(nearby.dataset.tap).toContain("41.312345");
    fireEvent.click(screen.getByRole("button", { name: "forget" }));
    expect(screen.getByTestId("nearby").dataset.tap).toBe("");
  });
});
