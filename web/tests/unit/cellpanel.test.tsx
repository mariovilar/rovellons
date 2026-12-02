import { readFileSync } from "node:fs";
import path from "node:path";
import { gunzipSync } from "node:zlib";
import { act, cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { Cells, Manifest, Season, SeasonDetail } from "@/contract/types";
import { loadCells, loadDetail, loadManifest, loadSeason } from "@/data/bundle";
import { bandOf } from "@/data/decode";
import { formatE4 } from "@/explain/templates";
import { ca } from "@/strings/ca";
import { sizeCharts } from "./chartSize";

vi.mock("@/data/bundle", () => ({
  loadManifest: vi.fn(),
  loadCells: vi.fn(),
  loadSeason: vi.fn(),
  loadDetail: vi.fn(),
}));

import CellPanel from "@/ui/CellPanel";
import { CHART_HIGH_RUNGS_E4 } from "@/ui/SeasonChart";

const FIXTURE = path.resolve(__dirname, "../../fixtures/bundle");
const readJson = <T,>(f: string): T => JSON.parse(readFileSync(path.join(FIXTURE, f), "utf8")) as T;
const readGz = <T,>(f: string): T =>
  JSON.parse(gunzipSync(readFileSync(path.join(FIXTURE, f))).toString()) as T;
const manifest = readJson<Manifest>("manifest.json");
const cells = readJson<Cells>("cells.json");
const season2026 = readGz<Season>("seasons/2026.json.gz");
const detail2026 = readGz<SeasonDetail>("seasons/2026.detail.json.gz");
const season2025 = readGz<Season>("seasons/2025.json.gz");

beforeEach(() => {
  vi.mocked(loadManifest).mockResolvedValue(manifest);
  vi.mocked(loadCells).mockResolvedValue(cells);
  vi.mocked(loadSeason).mockImplementation(async (s) => (s === 2026 ? season2026 : season2025));
  vi.mocked(loadDetail).mockResolvedValue(detail2026);
  sizeCharts();
});

afterEach(() => {
  cleanup();
  vi.mocked(loadDetail).mockReset();
  vi.mocked(HTMLElement.prototype.getBoundingClientRect).mockRestore();
});

describe("CellPanel", () => {
  it("shows the band name and the share sentence for a fixture cell", async () => {
    const week = manifest.latest_week;
    const wi = season2026.weeks.findIndex((w) => w.week_start === week);
    render(<CellPanel idx={3} week={week} onClose={() => {}} />);
    const band = ca.bands[bandOf(season2026.p_e4[wi][3], manifest.band_thresholds_e4)];
    expect(await screen.findByText(band)).toBeTruthy();
    const x = (season2026.p_e4[wi][3] / 100).toFixed(1).replace(".", ",");
    expect(await screen.findByText(new RegExp(`se n'esperen ${x} de rovellons`))).toBeTruthy();
    // The season chart loads lazily (next/dynamic): await it.
    expect(await screen.findByRole("img", { name: /.+/ })).toBeTruthy();
    // latest week: no "this week" finds line, totals always
    expect(screen.queryByText(ca.finds.none)).toBeNull();
    expect(screen.getByText(/En totes les temporades/)).toBeTruthy();
  });

  it("marks a cell outside the AOA first, with the outside label as its band", async () => {
    const week = manifest.latest_week;
    render(<CellPanel idx={0} week={week} onClose={() => {}} />);
    expect(await screen.findByText(ca.outsideAoa)).toBeTruthy();
    expect(screen.getByText(ca.legend.outside)).toBeTruthy();
  });

  it("shows this week's finds for a week before the latest", async () => {
    render(<CellPanel idx={3} week="2026-08-10" onClose={() => {}} />);
    await screen.findByText(/se n'esperen/);
    expect(screen.getByText(/Aquesta setmana/)).toBeTruthy();
  });

  it("shows a readable error when the detail file fails, keeping the rest", async () => {
    vi.mocked(loadDetail).mockRejectedValue(new Error("down"));
    render(<CellPanel idx={3} week={manifest.latest_week} onClose={() => {}} />);
    expect(await screen.findByText(ca.panel.errorDetail)).toBeTruthy();
    expect(screen.getByText(/En totes les temporades/)).toBeTruthy();
  });

  it("shows the readable season error when the season file lacks the cell's column", async () => {
    const week = manifest.latest_week;
    const wi = season2026.weeks.findIndex((w) => w.week_start === week);
    const broken: Season = {
      ...season2026,
      p_e4: season2026.p_e4.map((row, i) => (i === wi ? row.slice(0, 3) : row)),
    };
    vi.mocked(loadSeason).mockResolvedValue(broken);
    render(<CellPanel idx={3} week={week} onClose={() => {}} />);
    expect(await screen.findByText(ca.panel.errorSeason)).toBeTruthy();
  });

  it("shows the readable detail error when the detail file lacks the week's rows", async () => {
    const broken: SeasonDetail = { ...detail2026, push: [], lo_e4: [], hi_e4: [] };
    vi.mocked(loadDetail).mockResolvedValue(broken);
    const week = manifest.latest_week;
    const wi = season2026.weeks.findIndex((w) => w.week_start === week);
    render(<CellPanel idx={3} week={week} onClose={() => {}} />);
    expect(await screen.findByText(ca.panel.errorDetail)).toBeTruthy();
    const band = ca.bands[bandOf(season2026.p_e4[wi][3], manifest.band_thresholds_e4)];
    expect(screen.getByText(band)).toBeTruthy();
  });

  it("skips the totals line when cells.json lacks the cell", async () => {
    vi.mocked(loadCells).mockResolvedValue({ ...cells, finds_total: [], effort_total: [] });
    render(<CellPanel idx={3} week={manifest.latest_week} onClose={() => {}} />);
    await screen.findByText(/se n'esperen/);
    expect(screen.queryByText(/En totes les temporades/)).toBeNull();
  });

  it("closes with the button and with Escape", async () => {
    const onClose = vi.fn();
    render(<CellPanel idx={3} week={manifest.latest_week} onClose={onClose} />);
    await screen.findByText(/se n'esperen/);
    fireEvent.click(screen.getByRole("button", { name: ca.panel.close }));
    expect(onClose).toHaveBeenCalledTimes(1);
    fireEvent.keyDown(window, { key: "Escape" });
    expect(onClose).toHaveBeenCalledTimes(2);
  });

  it("closes with a folio Button carrying an icon, not a glyph (AR P3-1)", async () => {
    render(<CellPanel idx={3} week={manifest.latest_week} onClose={() => {}} />);
    await screen.findByText(/se n'esperen/);
    const close = screen.getByRole("button", { name: ca.panel.close });
    expect(close.dataset.slot).toBe("button");
    expect(close.querySelector("svg")).toBeTruthy();
    expect(close.textContent).toBe("");
  });

  it("makes the band verdict the panel's heading, with no label over it (Task 3 review)", async () => {
    const week = manifest.latest_week;
    const wi = season2026.weeks.findIndex((w) => w.week_start === week);
    render(<CellPanel idx={3} week={week} onClose={() => {}} />);
    const band = ca.bands[bandOf(season2026.p_e4[wi][3], manifest.band_thresholds_e4)];
    const heading = await screen.findByRole("heading", { level: 2 });
    expect(heading.textContent).toBe(band);
    // The panel keeps its name for assistive technology; the title is not drawn over the verdict.
    expect(screen.getByRole("complementary", { name: ca.panel.title })).toBeTruthy();
    expect(screen.queryByText(ca.panel.title)).toBeNull();
  });

  it("draws the season chart with the 95% ribbon once the detail is in, its axis fitted to a rung", async () => {
    const { container } = render(<CellPanel idx={3} week={manifest.latest_week} onClose={() => {}} />);
    await screen.findByText(/se n'esperen/);
    await waitFor(() => expect(container.querySelector(".season-ribbon path")).toBeTruthy());
    const t = manifest.band_thresholds_e4;
    const rungs = [...t.slice(1), ...CHART_HIGH_RUNGS_E4];
    // Recharts can draw the axis and the zones a render after the ribbon: wait for them too
    // (the push to main of 2026-12-01 found no zones yet).
    const rung = await waitFor(() => {
      const top = container.querySelector("[data-axis='top']")?.textContent;
      const r = rungs.find((x) => `${formatE4(x)}%` === top);
      expect(r).toBeDefined();
      return r!;
    });
    // One zone per band that starts below the top.
    await waitFor(() =>
      expect(container.querySelectorAll("[data-zone]")).toHaveLength(1 + t.filter((x) => x < rung).length),
    );
  });

  // The chart's tooltip, opened from the keyboard: focus, then ArrowRight lands on the second week.
  async function secondWeekTip(container: HTMLElement) {
    const svg = await waitFor(() => {
      const el = container.querySelector<SVGSVGElement>("svg[role='img'][tabindex='0']");
      expect(el).toBeTruthy();
      return el!;
    });
    await act(async () => {
      svg.focus();
      fireEvent.keyDown(svg, { key: "ArrowRight" });
    });
    return waitFor(() => {
      const tip = container.querySelector("[data-chart-tip]");
      expect(tip).toBeTruthy();
      return [...tip!.children].map((c) => c.textContent);
    });
  }

  it("shows the week's date, value, interval and band in the chart's tooltip", async () => {
    const { container } = render(<CellPanel idx={3} week={manifest.latest_week} onClose={() => {}} />);
    await screen.findByText(/se n'esperen/);
    await waitFor(() => expect(container.querySelector(".season-ribbon")).toBeTruthy());
    const p = season2026.p_e4[1][3];
    const fmt = (e4: number) => (Math.floor((Math.round(e4) + 5) / 10) / 10).toFixed(1).replace(".", ",");
    expect(await secondWeekTip(container)).toEqual([
      season2026.weeks[1].week_start.split("-").reverse().join("/"),
      `${fmt(p)}% (${fmt(detail2026.lo_e4[1][3])}–${fmt(detail2026.hi_e4[1][3])}%)`,
      ca.bands[bandOf(p, manifest.band_thresholds_e4)],
    ]);
  });

  it("shows only the value in the chart's tooltip while the detail file is loading", async () => {
    vi.mocked(loadDetail).mockReturnValue(new Promise(() => {}));
    const { container } = render(<CellPanel idx={3} week={manifest.latest_week} onClose={() => {}} />);
    await screen.findByText(ca.panel.loadingDetail);
    const p = season2026.p_e4[1][3];
    const fmt = (e4: number) => (Math.floor((Math.round(e4) + 5) / 10) / 10).toFixed(1).replace(".", ",");
    const lines = await secondWeekTip(container);
    expect(lines[1]).toBe(`${fmt(p)}%`);
    expect(container.querySelector(".season-ribbon")).toBeNull();
  });

  it("ticks only past weeks with records, the map's rule", async () => {
    // Fixture 2026: one record row, cell 5 in week 2 (the latest week), so no tick.
    const first = render(<CellPanel idx={5} week={manifest.latest_week} onClose={() => {}} />);
    await screen.findByText(/se n'esperen/);
    expect(first.container.querySelectorAll("[data-records]")).toHaveLength(0);
    first.unmount();
    const past: Season = { ...season2026, finds: [[1, 5, 1, 6], ...season2026.finds] };
    vi.mocked(loadSeason).mockResolvedValue(past);
    const again = render(<CellPanel idx={5} week={manifest.latest_week} onClose={() => {}} />);
    await screen.findByText(/se n'esperen/);
    expect(again.container.querySelectorAll("[data-records]")).toHaveLength(1);
    expect(again.container.querySelectorAll("[data-records][data-finds]")).toHaveLength(1);
  });
});
