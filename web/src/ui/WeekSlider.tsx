"use client";
import { ChevronLeftIcon, ChevronRightIcon, CircleDashedIcon } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { Button } from "@/components/ui/button";
import type { Week } from "@/contract/types";
import { seasonOf } from "@/data/decode";
import { seasonJump } from "@/data/weekParam";
import { formatDate } from "@/lib/dates";
import { cn } from "@/lib/utils";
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

  // Pinned: the heading with the season jump, the week's label (always visible) and the
  // controls. Only the key between them scrolls when the page caps the panel's height.
  // Side layout (a docked column as narrow as 18rem, on screens as low as 320 px): one grid
  // whose wrappers step aside (contents). The heading takes its own row, the slider a full-width
  // row of its own, and the week buttons (arrows only) share the last row with the season jump,
  // so the slider keeps a usable track and the key keeps room for its plates (Task 2 review,
  // fix round 4).
  return (
    <section
      aria-label={ca.week.controls}
      className={cn(
        "flex min-h-0 flex-col gap-3 short:gap-2",
        "side:grid side:grid-cols-[auto_auto_minmax(0,1fr)_auto] side:grid-rows-[auto_auto_minmax(0,1fr)_auto_auto] side:gap-x-2 side:short:gap-y-1",
        "side:[grid-template-areas:'h_h_h_h'_'l_l_l_l'_'k_k_k_k'_'s_s_s_s'_'p_n_._y']",
      )}
    >
      <div className="shrink-0 side:contents">
        {/* The week is the map page's heading (AR P2-10); the season jump sits beside it. */}
        <div className="flex flex-wrap items-center justify-between gap-x-3 gap-y-1 side:contents">
          <h1 className="font-display text-[1.375rem] leading-tight font-medium lining-nums tabular-nums side:[grid-area:h] side:short:text-[1.25rem] md:text-[1.5rem]">
            {shownText}
          </h1>
          <label className="flex shrink-0 items-center side:justify-self-end side:[grid-area:y]">
            <span className="sr-only">{ca.week.season}</span>
            <select
              className="h-9 rounded-sm border border-input bg-card px-1.5 text-sm text-foreground lining-nums tabular-nums side:short:h-8"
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
        <p data-week-label={entry?.label ?? "loading"} className="mt-1 text-sm leading-snug text-muted-foreground side:mt-0 side:[grid-area:l]">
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
      </div>
      {/* The key: scrolls between the pinned rows when the panel is capped, with a cue at its
          bottom edge while more of it waits below. */}
      {children && (
        <div
          data-key-scroll=""
          className="scroll-cue -mx-1 min-h-0 overflow-y-auto overscroll-contain px-1 pt-0.5 pb-1 side:[grid-area:k]"
        >
          {children}
        </div>
      )}
      {/* The controls last, nearest the thumb on phones. Side: the buttons show their arrow only
          (the accessible name stays the full label). */}
      <div className="flex shrink-0 items-center gap-2 side:contents">
        <Button
          variant="outline"
          size="sm"
          className="h-11 px-2.5 side:size-10 side:px-0 side:[grid-area:p] side:short:size-9 md:h-9"
          aria-label={ca.week.prevLabel}
          disabled={shown <= 0}
          onClick={() => commit(weeks[shown - 1])}
        >
          <span className="side:hidden">{ca.week.prev}</span>
          <ChevronLeftIcon aria-hidden="true" className="hidden side:block" />
        </Button>
        <input
          type="range"
          className="h-11 min-w-0 flex-1 accent-primary side:h-8 side:w-full side:short:h-7 side:[grid-area:s] md:h-9"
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
          className="h-11 px-2.5 side:size-10 side:px-0 side:[grid-area:n] side:short:size-9 md:h-9"
          aria-label={ca.week.nextLabel}
          disabled={shown >= last}
          onClick={() => commit(weeks[shown + 1])}
        >
          <span className="side:hidden">{ca.week.next}</span>
          <ChevronRightIcon aria-hidden="true" className="hidden side:block" />
        </Button>
      </div>
    </section>
  );
}
