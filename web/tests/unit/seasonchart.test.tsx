import { act, cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { formatE4 } from "@/explain/templates";
import { PALETTE } from "@/map/palette";
import { ca } from "@/strings/ca";
import SeasonChart, { CHART_TOP_E4, chartTop, WeekTip, type WeekRow } from "@/ui/SeasonChart";
import { sizeCharts } from "./chartSize";

const THRESHOLDS = [144, 293, 513, 870];
const WEEKS = ["2025-09-01", "2025-09-08", "2025-09-15", "2025-09-22"];

// Recharts draws its layers (zones, marks, the selected dot) in portals that register on the
// first render and fill on the next, so wait until the last layer, the selected dot, is in.
async function chart(props: Partial<React.ComponentProps<typeof SeasonChart>> = {}) {
  const r = render(
    <SeasonChart
      season={2025}
      weeks={WEEKS}
      values={[100, 200, 300, 400]}
      thresholdsE4={THRESHOLDS}
      findsWeeks={[]}
      selected={1}
      {...props}
    />,
  );
  await waitFor(() => {
    expect(r.container.querySelector("[data-testid='chart-marker']")).toBeTruthy();
    expect(r.container.querySelectorAll("[data-zone]").length).toBeGreaterThan(0);
  });
  return r;
}

const topLabel = (c: HTMLElement) => c.querySelector("[data-axis='top']")?.textContent;
const row = (r: Partial<WeekRow> = {}): WeekRow => ({
  i: 1,
  week: "2025-09-08",
  p: 880,
  band: 3,
  pDrawn: 880,
  ...r,
});

beforeEach(() => {
  sizeCharts();
});

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
});

describe("SeasonChart (AR P1-5, opp. 3)", () => {
  it("tops the plate at the first rung above the cell's values: band edges, then 15, 25, 30%", () => {
    expect(CHART_TOP_E4).toBe(3000);
    expect(chartTop(40, THRESHOLDS)).toBe(293);
    expect(chartTop(293, THRESHOLDS)).toBe(293);
    expect(chartTop(450, THRESHOLDS)).toBe(513);
    expect(chartTop(600, THRESHOLDS)).toBe(870);
    expect(chartTop(1200, THRESHOLDS)).toBe(1500);
    expect(chartTop(2400, THRESHOLDS)).toBe(2500);
    expect(chartTop(2600, THRESHOLDS)).toBe(3000);
    expect(chartTop(4552, THRESHOLDS)).toBe(3000);
  });

  it("fits the axis to the cell, and to its upper bound once loaded", async () => {
    const low = (await chart({ values: [10, 20, 30, 40] })).container;
    expect(topLabel(low)).toBe(`${formatE4(293)}%`);
    expect(low.querySelectorAll("[data-zone]")).toHaveLength(2);
    cleanup();
    const mid = (await chart({ values: [200, 300, 400, 350] })).container;
    expect(topLabel(mid)).toBe(`${formatE4(513)}%`);
    cleanup();
    const ribbon = (await chart({ values: [200, 300, 400, 350], lo: [100, 200, 300, 250], hi: [300, 450, 600, 500] })).container;
    expect(topLabel(ribbon)).toBe(`${formatE4(870)}%`);
    cleanup();
    const high = (await chart({ values: [100, 900, 1500, 2900] })).container;
    expect(topLabel(high)).toBe(`${formatE4(3000)}%`);
  });

  it("draws the five band zones behind the line, in the map's colours", async () => {
    const { container } = await chart({ values: [100, 200, 300, 1200] });
    const zones = [...container.querySelectorAll("[data-zone]")];
    expect(zones).toHaveLength(5);
    expect(zones.map((z) => z.getAttribute("fill"))).toEqual(PALETTE.light);
    expect(zones.map((z) => z.getAttribute("fill-opacity"))).toEqual(["0.32", "0.16", "0.16", "0.16", "0.1"]);
    const line = container.querySelector(".season-line path");
    expect(line).toBeTruthy();
    for (const z of zones) {
      expect(z.compareDocumentPosition(line!) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    }
  });

  it("draws the 95% ribbon when lo and hi are given, and only then", async () => {
    const withRibbon = (await chart({ lo: [50, 150, 250, 350], hi: [150, 260, 380, 520] })).container;
    expect(withRibbon.querySelector(".season-ribbon path")?.getAttribute("d")).toMatch(/^M/);
    expect(withRibbon.textContent).toContain(ca.panel.chartInterval);
    cleanup();
    const without = (await chart()).container;
    expect(without.querySelector(".season-ribbon")).toBeNull();
  });

  it("clips values above 30% at the top edge with a caret", async () => {
    const { container } = await chart({
      values: [100, 3100, 4552, 3000],
      hi: [200, 3500, 5000, 3400],
      lo: [0, 2000, 2500, 2600],
    });
    // 31% and 45.5% are above the scale; exactly 30% is not.
    const carets = container.querySelectorAll("[data-clipped]");
    expect(carets).toHaveLength(2);
    expect(carets[0].textContent).toBe(ca.panel.chartAbove);
    // Every point of the line and the ribbon stays inside the plot (no y above its top edge).
    const zones = container.querySelectorAll("[data-zone]");
    const plotTop = Number(zones[zones.length - 1]?.getAttribute("y"));
    for (const sel of [".season-line path", ".season-ribbon path"]) {
      const d = container.querySelector(sel)?.getAttribute("d") ?? "";
      const ys = [...d.matchAll(/[ML]?[\d.]+,([\d.-]+)/g)].map((m) => Number(m[1]));
      expect(ys.length).toBeGreaterThan(0);
      for (const y of ys) expect(y).toBeGreaterThanOrEqual(plotTop - 0.01);
    }
  });

  it("ticks the weeks with records, marking those with rovellons", async () => {
    const { container } = await chart({
      findsWeeks: [
        { week: 0, pres: 0, bg: 3 },
        { week: 2, pres: 1, bg: 4 },
      ],
    });
    expect(container.querySelectorAll("[data-records]")).toHaveLength(2);
    expect(container.querySelectorAll("[data-records][data-finds]")).toHaveLength(1);
    expect(container.textContent).toContain(ca.panel.chartRecords);
  });

  it("marks the selected week and keeps its readable label", async () => {
    const { container } = await chart();
    expect(container.querySelector("[data-testid='chart-marker']")).toBeTruthy();
    expect(container.querySelector("svg[role='img']")?.getAttribute("aria-label")).toBe(
      ca.panel.chartLabel(2025, "08/09/2025", formatE4(200), formatE4(100), formatE4(400)),
    );
  });

  it("shows the start and end dates on the x axis", async () => {
    const { container } = await chart();
    expect(container.textContent).toContain("01/09/2025");
    expect(container.textContent).toContain("22/09/2025");
  });
});

describe("SeasonChart tooltip", () => {
  it("reads date, value with its 95% interval, and band", async () => {
    render(<WeekTip row={row({ p: 880, lo: 500, hi: 1500, band: 4 })} />);
    const tip = document.querySelector("[data-chart-tip]")!;
    const lines = [...tip.children].map((c) => c.textContent);
    expect(lines).toEqual(["08/09/2025", "8,8% (5,0–15,0%)", ca.bands[4]]);
    expect(tip.querySelector("[data-band-dot]")?.getAttribute("style")).toContain("background-color");
  });

  it("shows only the value while the interval has not loaded", async () => {
    render(<WeekTip row={row({ p: 880, band: 3 })} />);
    const lines = [...document.querySelector("[data-chart-tip]")!.children].map((c) => c.textContent);
    expect(lines).toEqual(["08/09/2025", "8,8%", ca.bands[3]]);
  });

  it("gives the real value of a week above the scale, not the clipped one", async () => {
    render(<WeekTip row={row({ p: 4552, pDrawn: 3000, lo: 3000, hi: 6000, band: 4 })} />);
    expect(screen.getByText("45,5% (30,0–60,0%)")).toBeTruthy();
  });

  it("opens from the keyboard: the chart takes focus and the arrow keys move along the weeks", async () => {
    const { container } = await chart({ lo: [50, 150, 250, 350], hi: [150, 260, 380, 520] });
    const svg = container.querySelector("svg[role='img']") as SVGSVGElement;
    expect(svg.getAttribute("tabindex")).toBe("0");
    await act(async () => {
      svg.focus();
      fireEvent.keyDown(svg, { key: "ArrowRight" });
    });
    const tip = await screen.findByText(/\(\d+,\d–\d+,\d%\)/);
    expect(tip.closest("[data-chart-tip]")).toBeTruthy();
    // The tooltip holds no focusable element: it never takes focus from the chart.
    expect(tip.closest("[data-chart-tip]")!.querySelector("a, button, input, [tabindex]")).toBeNull();
  });
});
