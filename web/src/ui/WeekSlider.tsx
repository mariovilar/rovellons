"use client";
import { useEffect, useRef, useState } from "react";
import type { Week } from "@/contract/types";
import { seasonOf } from "@/data/decode";
import { seasonJump } from "@/data/weekParam";
import { formatDate } from "@/lib/dates";
import { ca } from "@/strings/ca";

// A drag shows its date at once but only reaches onChange after this pause (or on release), so
// the map does not load and redraw every week the thumb passes over.
const COMMIT_DELAY_MS = 250;

export interface WeekSliderProps {
  /** Ascending ISO Mondays (weekList of the manifest). */
  weeks: string[];
  /** Seasons offered by the jump select (manifest.seasons). */
  seasons: number[];
  /** The selected week; one of `weeks`. */
  value: string;
  onChange: (week: string) => void;
  /** The week's entry in its season file; undefined until that file has loaded. */
  labelOf: (week: string) => Week | undefined;
}

const BUTTON =
  "h-9 shrink-0 rounded border border-neutral-400 px-2 text-sm whitespace-nowrap " +
  "hover:bg-neutral-100 disabled:cursor-not-allowed disabled:opacity-40 " +
  "dark:border-neutral-500 dark:hover:bg-neutral-800";

export default function WeekSlider({ weeks, seasons, value, onChange, labelOf }: WeekSliderProps) {
  const [draft, setDraft] = useState<number | null>(null);
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const onChangeRef = useRef(onChange);

  useEffect(() => {
    onChangeRef.current = onChange;
  }, [onChange]);

  useEffect(
    () => () => {
      if (timer.current) clearTimeout(timer.current);
    },
    [],
  );

  const last = weeks.length - 1;
  const shown = draft ?? Math.max(0, weeks.indexOf(value));
  const shownWeek = weeks[shown];
  const shownText = ca.week.weekOf(formatDate(shownWeek));
  const entry = labelOf(shownWeek);

  function commit(target: string) {
    if (timer.current) clearTimeout(timer.current);
    timer.current = null;
    setDraft(null);
    onChangeRef.current(target);
  }

  function drag(idx: number) {
    setDraft(idx);
    if (timer.current) clearTimeout(timer.current);
    timer.current = setTimeout(() => commit(weeks[idx]), COMMIT_DELAY_MS);
  }

  function release() {
    if (draft !== null) commit(weeks[draft]);
  }

  return (
    <section aria-label={ca.week.controls} className="text-sm">
      <div className="flex items-center gap-2">
        <button
          type="button"
          className={BUTTON}
          aria-label={ca.week.prevLabel}
          disabled={shown <= 0}
          onClick={() => commit(weeks[shown - 1])}
        >
          {ca.week.prev}
        </button>
        <input
          type="range"
          className="h-9 min-w-0 flex-1 accent-blue-700 dark:accent-blue-400"
          aria-label={ca.week.slider}
          aria-valuetext={shownText}
          min={0}
          max={last}
          step={1}
          value={shown}
          onChange={(e) => drag(Number(e.target.value))}
          onPointerUp={release}
          onKeyUp={release}
          onBlur={release}
        />
        <button
          type="button"
          className={BUTTON}
          aria-label={ca.week.nextLabel}
          disabled={shown >= last}
          onClick={() => commit(weeks[shown + 1])}
        >
          {ca.week.next}
        </button>
      </div>
      {/* Phone: date and season on one line, label badge below. From sm: one line, season last. */}
      <div className="mt-1 flex flex-wrap items-center gap-x-3 gap-y-1">
        <span className="font-medium tabular-nums">{shownText}</span>
        <span aria-hidden="true" className="order-3 h-0 basis-full sm:hidden" />
        <span className="order-4 rounded border border-neutral-400 px-1.5 text-xs dark:border-neutral-500">
          {entry ? ca.weekLabels[entry.label] : ca.week.labelLoading}
        </span>
        {entry && !entry.evaluated_window && (
          <span className="order-4 text-xs text-neutral-700 dark:text-neutral-300">
            {ca.week.outsideWindow}
          </span>
        )}
        <label className="order-2 ml-auto flex items-center gap-1 text-xs sm:order-5">
          <span className="sr-only sm:not-sr-only">{ca.week.season}</span>
          <select
            className="h-8 rounded border border-neutral-400 bg-white px-1 text-sm text-neutral-900 dark:border-neutral-500 dark:bg-neutral-900 dark:text-neutral-100"
            value={seasonOf(shownWeek)}
            onChange={(e) => commit(seasonJump(shownWeek, Number(e.target.value), weeks))}
          >
            {seasons.map((s) => (
              <option key={s} value={s}>
                {ca.week.seasonSpan(s)}
              </option>
            ))}
          </select>
        </label>
      </div>
    </section>
  );
}
