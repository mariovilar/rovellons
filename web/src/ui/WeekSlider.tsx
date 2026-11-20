"use client";
import { CircleDashedIcon } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { Button } from "@/components/ui/button";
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
  /** Shown between the week's heading and the controls (the map page puts the key there). */
  children?: React.ReactNode;
}

export default function WeekSlider({ weeks, seasons, value, onChange, labelOf, children }: WeekSliderProps) {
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

  // In-sample training weeks look different from the others (AR P2-9): ink instead of muted
  // text, led by a dashed circle, the folio's mark for "not an out-of-sample result".
  const training = entry?.label === "training";

  // On a landscape phone (short, below md) the docked sheet is too low for one column: heading
  // and controls on the left, label and key scrolling on the right.
  return (
    <section aria-label={ca.week.controls} className="flex min-h-0 flex-col gap-3 short:max-md:grid short:max-md:grid-cols-2 short:max-md:grid-rows-[auto_minmax(0,1fr)_auto] short:max-md:gap-x-4 short:max-md:gap-y-2">
      {/* The week is the map page's heading (AR P2-10); the season jump sits beside it. */}
      <div className="flex shrink-0 flex-wrap items-center justify-between gap-x-3 gap-y-1 short:max-md:col-start-1 short:max-md:row-start-1">
        <h1 className="font-display text-[1.375rem] leading-tight font-medium lining-nums tabular-nums md:text-[1.5rem]">
          {shownText}
        </h1>
        <label className="flex shrink-0 items-center">
          <span className="sr-only">{ca.week.season}</span>
          <select
            className="h-9 rounded-sm border border-input bg-card px-1.5 text-sm text-foreground lining-nums tabular-nums"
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
      {/* Between the pinned heading and the pinned controls: scrolls when a short phone's sheet
          (capped by the page) cannot hold it all. */}
      <div className="-mx-1 -mt-2 flex min-h-0 flex-col gap-3 overflow-y-auto overscroll-contain px-1 py-0.5 short:max-md:col-start-2 short:max-md:row-span-3 short:max-md:row-start-1 short:max-md:mt-0">
        <p data-week-label={entry?.label ?? "loading"} className="text-sm leading-snug text-muted-foreground">
          {/* A plain text label, not a chip (AR P2-9). */}
          <span className={training ? "text-foreground" : undefined}>
            {training && (
              <CircleDashedIcon
                aria-hidden="true"
                className="mr-1.5 inline-block size-4 -translate-y-px align-middle text-rule-strong"
              />
            )}
            <span className="font-display text-[1.0625rem] italic">
              {entry ? ca.weekLabels[entry.label] : ca.week.labelLoading}
            </span>
          </span>
          {entry && !entry.evaluated_window && <span className="ml-2">{ca.week.outsideWindow}</span>}
        </p>
        {children}
      </div>
      {/* The controls last, nearest the thumb on phones. */}
      <div className="flex shrink-0 items-center gap-2 short:max-md:col-start-1 short:max-md:row-start-3">
        <Button
          variant="outline"
          size="sm"
          className="h-11 px-2.5 md:h-9"
          aria-label={ca.week.prevLabel}
          disabled={shown <= 0}
          onClick={() => commit(weeks[shown - 1])}
        >
          {ca.week.prev}
        </Button>
        <input
          type="range"
          className="h-11 min-w-0 flex-1 accent-primary md:h-9"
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
        <Button
          variant="outline"
          size="sm"
          className="h-11 px-2.5 md:h-9"
          aria-label={ca.week.nextLabel}
          disabled={shown >= last}
          onClick={() => commit(weeks[shown + 1])}
        >
          {ca.week.next}
        </Button>
      </div>
    </section>
  );
}
