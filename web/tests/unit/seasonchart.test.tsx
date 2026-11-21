import { cleanup, render } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import { formatE4 } from "@/explain/templates";
import { ca } from "@/strings/ca";
import SeasonChart, { chartTop, niceMax } from "@/ui/SeasonChart";

const THRESHOLDS = [144, 293, 513, 870];
const WEEKS = ["2025-09-01", "2025-09-08", "2025-09-15", "2025-09-22"];

function chart(props: Partial<React.ComponentProps<typeof SeasonChart>> = {}) {
  return render(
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
}

const topLabel = (c: HTMLElement) => c.querySelector("[data-axis='top']")?.textContent;

afterEach(cleanup);

describe("SeasonChart (AR P1-5, opp. 3)", () => {
  it("rounds axis ends to 1, 2 or 5 times a power of ten", () => {
    expect(niceMax(1740)).toBe(2000);
    expect(niceMax(900)).toBe(1000);
    expect(niceMax(0)).toBe(100);
  });

  it("uses one fixed top for every cell: twice the highest band boundary, rounded up", () => {
    expect(chartTop(THRESHOLDS)).toBe(2000);
    const low = chart({ values: [10, 20, 30, 40] }).container;
    const lowTop = topLabel(low);
    cleanup();
    const high = chart({ values: [100, 900, 1500, 600] }).container;
    expect(lowTop).toBe(`${formatE4(2000)}%`);
    expect(topLabel(high)).toBe(lowTop);
  });

  it("draws the five band zones behind the line", () => {
    const { container } = chart();
    const zones = container.querySelectorAll("[data-zone]");
    expect(zones).toHaveLength(5);
    const line = container.querySelector("[data-line]");
    expect(line).toBeTruthy();
    for (const z of zones) {
      expect(z.compareDocumentPosition(line!) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    }
  });

  it("draws the 95% ribbon when lo and hi are given, and only then", () => {
    const withRibbon = chart({ lo: [50, 150, 250, 350], hi: [150, 260, 380, 520] }).container;
    expect(withRibbon.querySelector("[data-ribbon]")?.getAttribute("d")).toMatch(/^M/);
    expect(withRibbon.textContent).toContain(ca.panel.chartInterval);
    cleanup();
    const without = chart().container;
    expect(without.querySelector("[data-ribbon]")).toBeNull();
  });

  it("clips values above the scale with a marker", () => {
    const { container } = chart({ values: [100, 2600, 3000, 400], hi: [200, 2900, 3500, 500], lo: [0, 2000, 2500, 300] });
    expect(container.querySelectorAll("[data-clipped]")).toHaveLength(2);
    const ys = [...container.querySelectorAll("[data-line]")].map((l) => l.getAttribute("d") ?? "");
    // Every point of the line stays inside the plot (no negative y).
    expect(ys.join(" ")).not.toMatch(/ -\d/);
  });

  it("ticks the weeks with records, marking those with rovellons", () => {
    const { container } = chart({
      findsWeeks: [
        { week: 0, pres: 0, bg: 3 },
        { week: 2, pres: 1, bg: 4 },
      ],
    });
    expect(container.querySelectorAll("[data-records]")).toHaveLength(2);
    expect(container.querySelectorAll("[data-records][data-finds]")).toHaveLength(1);
    expect(container.textContent).toContain(ca.panel.chartRecords);
  });

  it("marks the selected week and keeps its readable label", () => {
    const { container } = chart();
    expect(container.querySelector("[data-testid='chart-marker']")).toBeTruthy();
    expect(container.querySelector("svg[role='img']")?.getAttribute("aria-label")).toBe(
      ca.panel.chartLabel(2025, "08/09/2025", formatE4(200), formatE4(100), formatE4(400)),
    );
  });
});
