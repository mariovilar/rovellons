import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { Week } from "@/contract/types";
import { ca } from "@/strings/ca";
import WeekSlider from "@/ui/WeekSlider";

const WEEKS = ["2025-11-10", "2025-11-17", "2025-11-24", "2026-07-27", "2026-08-03", "2026-08-10"];
const SEASONS = [2025, 2026];

function week(week_start: string, over: Partial<Week> = {}): Week {
  return { week_start, label: "test", computed_at: null, evaluated_window: true, ...over };
}

function setup(value: string, labelOf: (w: string) => Week | undefined = (w) => week(w)) {
  const onChange = vi.fn();
  render(
    <WeekSlider weeks={WEEKS} seasons={SEASONS} value={value} onChange={onChange} labelOf={labelOf} />,
  );
  return onChange;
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
    const slider = screen.getByRole("slider", { name: ca.week.slider });
    expect(slider.getAttribute("aria-valuetext")).toBe(ca.week.weekOf("17/11/2025"));
    expect((slider as HTMLInputElement).value).toBe("1");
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

  it("steps one week with the buttons, disabled at the ends", () => {
    let onChange = setup("2025-11-17");
    fireEvent.click(screen.getByRole("button", { name: ca.week.prevLabel }));
    expect(onChange).toHaveBeenLastCalledWith("2025-11-10");
    fireEvent.click(screen.getByRole("button", { name: ca.week.nextLabel }));
    expect(onChange).toHaveBeenLastCalledWith("2025-11-24");
    cleanup();

    onChange = setup(WEEKS[0]);
    expect(screen.getByRole<HTMLButtonElement>("button", { name: ca.week.prevLabel }).disabled).toBe(true);
    expect(screen.getByRole<HTMLButtonElement>("button", { name: ca.week.nextLabel }).disabled).toBe(false);
    cleanup();

    onChange = setup(WEEKS[WEEKS.length - 1]);
    expect(screen.getByRole<HTMLButtonElement>("button", { name: ca.week.nextLabel }).disabled).toBe(true);
    expect(onChange).not.toHaveBeenCalled();
  });

  it("jumps to the same time of year in the chosen season", () => {
    const onChange = setup("2026-08-10");
    const select = screen.getByRole<HTMLSelectElement>("combobox", { name: ca.week.season });
    expect(select.value).toBe("2026");
    expect([...select.options].map((o) => o.text)).toEqual(SEASONS.map(ca.week.seasonSpan));
    fireEvent.change(select, { target: { value: "2025" } });
    // 2025-08-10 is not in the list: the nearest week is 2025-11-10.
    expect(onChange).toHaveBeenLastCalledWith("2025-11-10");
  });

  it("commits a slider drag after a pause, showing the dragged date meanwhile", () => {
    vi.useFakeTimers();
    const onChange = setup("2025-11-10");
    const slider = screen.getByRole("slider", { name: ca.week.slider });
    fireEvent.change(slider, { target: { value: "2" } });
    fireEvent.change(slider, { target: { value: "4" } });
    expect(onChange).not.toHaveBeenCalled();
    expect(screen.getByText(ca.week.weekOf("03/08/2026"))).toBeTruthy();
    act(() => {
      vi.runAllTimers();
    });
    expect(onChange).toHaveBeenCalledTimes(1);
    expect(onChange).toHaveBeenLastCalledWith("2026-08-03");
  });

  it("commits at once when the pointer is released", () => {
    vi.useFakeTimers();
    const onChange = setup("2025-11-10");
    const slider = screen.getByRole("slider", { name: ca.week.slider });
    fireEvent.change(slider, { target: { value: "3" } });
    fireEvent.pointerUp(slider);
    expect(onChange).toHaveBeenCalledTimes(1);
    expect(onChange).toHaveBeenLastCalledWith("2026-07-27");
    act(() => {
      vi.runAllTimers();
    });
    expect(onChange).toHaveBeenCalledTimes(1);
  });
});
