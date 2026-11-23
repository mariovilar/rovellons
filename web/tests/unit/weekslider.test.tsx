import { readFileSync } from "node:fs";
import path from "node:path";
import { gunzipSync } from "node:zlib";
import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { Manifest, Season, Week } from "@/contract/types";
import { bandOf } from "@/data/decode";
import { ca } from "@/strings/ca";
import SeasonProfile, { seasonProfile } from "@/ui/SeasonProfile";
import WeekSlider from "@/ui/WeekSlider";

// Season 2025 (August 2025 to July 2026) holds the first four weeks, season 2026 the last two.
const WEEKS = ["2025-11-10", "2025-11-17", "2025-11-24", "2026-07-27", "2026-08-03", "2026-08-10"];
const SEASONS = [2025, 2026];

function week(week_start: string, over: Partial<Week> = {}): Week {
  return { week_start, label: "test", computed_at: null, evaluated_window: true, ...over };
}

function setup(value: string, labelOf: (w: string) => Week | undefined = (w) => week(w)) {
  const onChange = vi.fn();
  const view = render(
    <WeekSlider weeks={WEEKS} seasons={SEASONS} value={value} onChange={onChange} labelOf={labelOf} />,
  );
  return { onChange, ...view };
}

const slider = () => screen.getByRole("slider", { name: ca.week.slider });

/** The slider's root, sized for pointer maths (jsdom has no layout): 300 px wide from x = 0. */
function sliderRoot(container: HTMLElement): HTMLElement {
  const root = container.querySelector<HTMLElement>('[data-slot="slider"]');
  if (!root) throw new Error("no slider root");
  root.getBoundingClientRect = () =>
    ({ left: 0, top: 0, right: 300, bottom: 20, width: 300, height: 20, x: 0, y: 0, toJSON() {} }) as DOMRect;
  return root;
}

afterEach(() => {
  cleanup();
  vi.useRealTimers();
});

describe("WeekSlider", () => {
  it("shows the Monday as dd/mm/yyyy, the week label and the slider's value text", () => {
    setup("2025-11-17");
    expect(screen.getByText(ca.week.weekOf("17/11/2025"))).toBeTruthy();
    expect(screen.getByText(ca.weekLabels.test)).toBeTruthy();
    expect(screen.queryByText(ca.week.outsideWindow)).toBeNull();
    expect(slider().getAttribute("aria-valuetext")).toBe(ca.week.weekOf("17/11/2025"));
    // The position inside the season (AR P1-2).
    expect(slider().getAttribute("aria-valuenow")).toBe("1");
  });

  it("covers only the selected season: its first and last weeks are the range's ends (AR P1-2)", () => {
    const { onChange } = setup("2025-11-17");
    expect(slider().getAttribute("aria-valuemin")).toBe("0");
    expect(slider().getAttribute("aria-valuemax")).toBe("3");
    fireEvent.keyDown(slider(), { key: "End" });
    expect(onChange).toHaveBeenLastCalledWith("2026-07-27");
    fireEvent.keyDown(slider(), { key: "Home" });
    expect(onChange).toHaveBeenLastCalledWith("2025-11-10");
    cleanup();

    setup("2026-08-10");
    expect(slider().getAttribute("aria-valuemax")).toBe("1");
    expect(slider().getAttribute("aria-valuenow")).toBe("1");
  });

  it("steps one week with the arrow keys, inside the season", () => {
    const { onChange } = setup("2025-11-17");
    fireEvent.keyDown(slider(), { key: "ArrowRight" });
    expect(onChange).toHaveBeenLastCalledWith("2025-11-24");
  });

  it("says when the week is outside the evaluated window", () => {
    setup("2026-08-03", (w) => week(w, { label: "retro", evaluated_window: false }));
    expect(screen.getByText(ca.weekLabels.retro)).toBeTruthy();
    expect(screen.getByText(ca.week.outsideWindow)).toBeTruthy();
  });

  it("shows a placeholder, never a label, until the season file has loaded", () => {
    setup("2026-08-03", () => undefined);
    expect(screen.getByText(ca.week.labelLoading)).toBeTruthy();
    for (const label of Object.values(ca.weekLabels)) expect(screen.queryByText(label)).toBeNull();
    expect(screen.queryByText(ca.week.outsideWindow)).toBeNull();
  });

  it("steps one week with the buttons, across seasons, disabled at the ends", () => {
    let { onChange } = setup("2025-11-17");
    fireEvent.click(screen.getByRole("button", { name: ca.week.prevLabel }));
    expect(onChange).toHaveBeenLastCalledWith("2025-11-10");
    fireEvent.click(screen.getByRole("button", { name: ca.week.nextLabel }));
    expect(onChange).toHaveBeenLastCalledWith("2025-11-24");
    cleanup();

    // The last week of a season steps into the next one.
    ({ onChange } = setup("2026-07-27"));
    fireEvent.click(screen.getByRole("button", { name: ca.week.nextLabel }));
    expect(onChange).toHaveBeenLastCalledWith("2026-08-03");
    cleanup();

    ({ onChange } = setup(WEEKS[0]));
    expect(screen.getByRole<HTMLButtonElement>("button", { name: ca.week.prevLabel }).disabled).toBe(true);
    expect(screen.getByRole<HTMLButtonElement>("button", { name: ca.week.nextLabel }).disabled).toBe(false);
    cleanup();

    ({ onChange } = setup(WEEKS[WEEKS.length - 1]));
    expect(screen.getByRole<HTMLButtonElement>("button", { name: ca.week.nextLabel }).disabled).toBe(true);
    expect(onChange).not.toHaveBeenCalled();
  });

  it("draws the week buttons with icons, not glyphs, and keeps the word 'setmana' (AR P3-1)", () => {
    setup("2025-11-17");
    for (const name of [ca.week.prevLabel, ca.week.nextLabel]) {
      const button = screen.getByRole("button", { name });
      expect(button.dataset.slot).toBe("button");
      // Sized by the Button's own variant, not by overrides (Task 3 review, minor 7).
      expect(button.dataset.size).toBe("step");
      expect(button.querySelector("svg[data-icon]")).toBeTruthy();
      expect(button.textContent).toBe("setmana");
    }
    expect(JSON.stringify(ca.week)).not.toMatch(/[◀▶]/);
  });

  it("jumps to the same time of year in the chosen season", () => {
    const { onChange } = setup("2026-07-27");
    const select = screen.getByRole<HTMLSelectElement>("combobox", { name: ca.week.season });
    expect(select.value).toBe("2025");
    expect([...select.options].map((o) => o.text)).toEqual(SEASONS.map(ca.week.seasonSpan));
    fireEvent.change(select, { target: { value: "2026" } });
    // 2027-07-27 is past the bundle's end: the nearest week of season 2026 is its last.
    expect(onChange).toHaveBeenLastCalledWith("2026-08-10");
    cleanup();

    const again = setup("2026-08-10").onChange;
    fireEvent.change(screen.getByRole("combobox", { name: ca.week.season }), { target: { value: "2025" } });
    // 2025-08-10 is not in the list: the nearest week is 2025-11-10.
    expect(again).toHaveBeenLastCalledWith("2025-11-10");
  });

  it("keeps the position in the season when the season changes, clamped to its weeks", () => {
    const { onChange } = setup("2025-11-17");
    fireEvent.change(screen.getByRole("combobox", { name: ca.week.season }), { target: { value: "2026" } });
    // Season 2026 holds only August so far: the November position clamps to its last week.
    expect(onChange).toHaveBeenLastCalledWith("2026-08-10");
  });

  it("puts the season jump after the week controls in the reading order (WCAG 2.4.3)", () => {
    setup("2025-11-17");
    const order = [
      screen.getByRole("heading", { level: 1 }),
      slider(),
      screen.getByRole("button", { name: ca.week.prevLabel }),
      screen.getByRole("button", { name: ca.week.nextLabel }),
      screen.getByRole("combobox", { name: ca.week.season }),
    ];
    for (let i = 1; i < order.length; i++) {
      expect(order[i - 1].compareDocumentPosition(order[i]) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    }
  });

  it("commits a slider drag after a pause, showing the dragged date meanwhile", () => {
    vi.useFakeTimers();
    const { onChange, container } = setup("2025-11-10");
    const root = sliderRoot(container);
    // 300 px for 3 steps: x = 100 is the second week, x = 300 the fourth.
    fireEvent.pointerDown(root, { pointerId: 1, clientX: 100, button: 0 });
    fireEvent.pointerMove(root, { pointerId: 1, clientX: 300 });
    expect(onChange).not.toHaveBeenCalled();
    expect(screen.getByText(ca.week.weekOf("27/07/2026"))).toBeTruthy();
    act(() => {
      vi.runAllTimers();
    });
    expect(onChange).toHaveBeenCalledTimes(1);
    expect(onChange).toHaveBeenLastCalledWith("2026-07-27");
  });

  it("commits at once when the pointer is released", () => {
    vi.useFakeTimers();
    const { onChange, container } = setup("2025-11-10");
    const root = sliderRoot(container);
    fireEvent.pointerDown(root, { pointerId: 1, clientX: 200, button: 0 });
    fireEvent.pointerUp(root, { pointerId: 1, clientX: 200 });
    expect(onChange).toHaveBeenCalledTimes(1);
    expect(onChange).toHaveBeenLastCalledWith("2025-11-24");
    act(() => {
      vi.runAllTimers();
    });
    expect(onChange).toHaveBeenCalledTimes(1);
  });

  it("pins the key's plates and lets only its notes scroll", () => {
    render(
      <WeekSlider weeks={WEEKS} seasons={SEASONS} value="2025-11-17" onChange={() => {}} labelOf={(w) => week(w)} plates={<p>plates</p>}>
        <p>notes</p>
      </WeekSlider>,
    );
    const plates = screen.getByText("plates");
    const notes = screen.getByText("notes");
    expect(plates.closest("[data-key-scroll]")).toBeNull();
    expect(plates.closest("[data-key-plates]")).toBeTruthy();
    expect(notes.closest("[data-key-scroll]")).toBeTruthy();
    // In reading order: plates, notes, then the scrubber.
    expect(plates.compareDocumentPosition(notes) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(notes.compareDocumentPosition(slider()) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
  });

  it("sets the heading's companion (the low-screen key toggle) beside the heading, before the plates", () => {
    render(
      <WeekSlider weeks={WEEKS} seasons={SEASONS} value="2025-11-17" onChange={() => {}} labelOf={(w) => week(w)} headingAside={<button type="button">aside</button>} plates={<p>plates</p>}>
        <p>notes</p>
      </WeekSlider>,
    );
    const aside = screen.getByRole("button", { name: "aside" });
    const heading = screen.getByRole("heading", { level: 1 });
    expect(aside.closest("[data-key-scroll]")).toBeNull();
    expect(aside.parentElement).toBe(heading.parentElement);
    expect(aside.compareDocumentPosition(screen.getByText("plates")) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
  });

  it("draws the season profile under the slider when given the season file", () => {
    const season: Season = {
      schema_version: 1,
      season: 2025,
      weeks: WEEKS.slice(0, 4).map((w) => week(w)),
      p_e4: [
        [100, 900],
        [100, 900],
        [100, 900],
        [100, 900],
      ],
      outside_aoa: [[], [], [], []],
      finds: [],
    };
    render(
      <WeekSlider
        weeks={WEEKS}
        seasons={SEASONS}
        value="2025-11-24"
        onChange={() => {}}
        labelOf={(w) => week(w)}
        season={season}
        thresholdsE4={[144, 293, 513, 870]}
      />,
    );
    const profile = screen.getByRole("img", { name: ca.week.profile(2025) });
    expect(profile.querySelectorAll("[data-week]")).toHaveLength(4);
    expect(profile.querySelector("[data-week][data-selected]")?.getAttribute("data-week")).toBe("2");
  });
});

const FIXTURE = path.resolve(__dirname, "../../fixtures/bundle");
const manifest = JSON.parse(readFileSync(path.join(FIXTURE, "manifest.json"), "utf8")) as Manifest;
const season2026 = JSON.parse(
  gunzipSync(readFileSync(path.join(FIXTURE, "seasons/2026.json.gz"))).toString(),
) as Season;

describe("SeasonProfile (AR opp. 2)", () => {
  const thresholds = manifest.band_thresholds_e4;

  it("gives each week the share of its in-area cells in each band, the outside cells left out", () => {
    const shares = seasonProfile(season2026, thresholds);
    expect(shares).toHaveLength(season2026.weeks.length);
    season2026.weeks.forEach((_, w) => {
      const outside = new Set(season2026.outside_aoa[w]);
      const inside = season2026.p_e4[w].filter((_, i) => !outside.has(i));
      const expected = [0, 0, 0, 0, 0];
      for (const v of inside) expected[bandOf(v, thresholds)] += 1 / inside.length;
      expect(shares[w]).toHaveLength(5);
      shares[w].forEach((s, band) => expect(s).toBeCloseTo(expected[band], 10));
      expect(shares[w].reduce((a, b) => a + b, 0)).toBeCloseTo(1, 10);
    });
  });

  it("gives an empty column to a week with no cell inside the area", () => {
    const allOut: Season = { ...season2026, outside_aoa: season2026.weeks.map(() => [0, 1, 2, 3, 4, 5]) };
    expect(seasonProfile(allOut, thresholds)[0]).toEqual([0, 0, 0, 0, 0]);
  });

  it("draws one column per week, stacked in the band colours, with the selected week marked", () => {
    const { container } = render(<SeasonProfile season={season2026} thresholdsE4={thresholds} selected={1} />);
    const columns = container.querySelectorAll("[data-week]");
    expect(columns).toHaveLength(3);
    expect(columns[1].hasAttribute("data-selected")).toBe(true);
    expect(columns[0].hasAttribute("data-selected")).toBe(false);
    // Week 0: cells 1..5 inside; p 300, 520, 230, 880, 140 give bands 2, 3, 1, 4, 0: one each.
    // Band 0 is left unfilled, so the column holds four fills and is 4/5 of the strip's height.
    const fills = [...columns[0].querySelectorAll("[data-band]")];
    expect(fills.map((r) => r.getAttribute("data-band"))).toEqual(["4", "3", "2", "1"]);
    const height = fills.reduce((h, r) => h + Number(r.getAttribute("height")), 0);
    expect(height).toBeCloseTo(80, 6);
  });
});
