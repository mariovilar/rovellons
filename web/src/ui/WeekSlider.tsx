"use client";
import { ChevronLeftIcon, ChevronRightIcon, CircleDashedIcon } from "lucide-react";
import { useEffect, useMemo, useRef, useState } from "react";
import { Button } from "@/components/ui/button";
import { NativeSelect, NativeSelectOption } from "@/components/ui/native-select";
import { Slider, THUMB_INSET_PX } from "@/components/ui/slider";
import type { Season, Week } from "@/contract/types";
import { seasonOf } from "@/data/decode";
import { seasonJump } from "@/data/weekParam";
import { formatDate } from "@/lib/dates";
import { cn } from "@/lib/utils";
import { ca } from "@/strings/ca";
import SeasonProfile from "./SeasonProfile";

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
  /** The selected week's season file, for the season profile over the stage line. */
  season?: Season | null;
  /** manifest.band_thresholds_e4, for the season profile. */
  thresholdsE4?: readonly number[];
  /** Shown between the week's heading and the controls (the map page puts the key there). */
  children?: React.ReactNode;
}

/** First and one-past-last index in `weeks` of the season holding weeks[at]. */
function seasonSpan(weeks: string[], at: number): [number, number] {
  const s = seasonOf(weeks[at]);
  let start = at;
  while (start > 0 && seasonOf(weeks[start - 1]) === s) start--;
  let end = at + 1;
  while (end < weeks.length && seasonOf(weeks[end]) === s) end++;
  return [start, end];
}

export default function WeekSlider({
  weeks,
  seasons,
  value,
  onChange,
  labelOf,
  season,
  thresholdsE4,
  children,
}: WeekSliderProps) {
  const [draft, setDraft] = useState<number | null>(null);
  // The draft also lives in a ref, so a release right after a drag sees it before a re-render.
  const draftRef = useRef<number | null>(null);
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
  // The scrubber covers only the shown week's season, about 52 steps (AR P1-2); the buttons
  // still step across seasons and the select jumps between them.
  const [start, end] = useMemo(() => seasonSpan(weeks, shown), [weeks, shown]);
  const steps = end - start;
  const shownSeason = seasonOf(shownWeek);

  function setDraftIdx(idx: number | null) {
    draftRef.current = idx;
    setDraft(idx);
  }

  function commit(target: string) {
    if (timer.current) clearTimeout(timer.current);
    timer.current = null;
    setDraftIdx(null);
    onChangeRef.current(target);
  }

  function drag(idx: number) {
    setDraftIdx(idx);
    if (timer.current) clearTimeout(timer.current);
    timer.current = setTimeout(() => commit(weeks[idx]), COMMIT_DELAY_MS);
  }

  // Released (pointer up) or stepped with a key: commit what the slider shows at once.
  function release(idx: number) {
    if (draftRef.current !== null || weeks[idx] !== value) commit(weeks[idx]);
  }

  // In-sample training weeks look different from the others (AR P2-9): ink instead of muted
  // text, led by a dashed circle, the folio's mark for "not an out-of-sample result".
  const training = entry?.label === "training";
  const profileSeason = season && season.season === shownSeason ? season : null;

  // Month initials under the stage line, at the first week of each month in this season.
  const months = useMemo(() => {
    const out: { at: number; label: string }[] = [];
    let prev = -1;
    for (let i = start; i < end; i++) {
      const m = Number(weeks[i].slice(5, 7)) - 1;
      if (m !== prev) out.push({ at: i - start, label: ca.week.monthInitials[(m + 5) % 12] });
      prev = m;
    }
    return out;
  }, [weeks, start, end]);
  const pos = (at: number) => (steps <= 1 ? 50 : (at / (steps - 1)) * 100);

  // One grid in every layout, in reading order (WCAG 2.4.3, 1.3.2): the heading, the week's label
  // (both pinned), the key (the only part that scrolls when the page caps the panel), the
  // scrubber on its own full-width row (the season profile over the dotted stage line), then the
  // week buttons and, last, the season jump. Narrow columns (side, phones under 360 px) show the
  // buttons' arrows only; the accessible name stays the full label.
  return (
    <section
      aria-label={ca.week.controls}
      className={cn(
        "grid min-h-0 grid-cols-[auto_auto_minmax(0,1fr)_auto] grid-rows-[auto_auto_minmax(0,1fr)_auto_auto] gap-x-1.5 gap-y-3",
        "[grid-template-areas:'h_h_h_h'_'l_l_l_l'_'k_k_k_k'_'s_s_s_s'_'p_n_._y']",
        "short:gap-y-2 side:short:gap-y-1",
      )}
    >
      {/* The week is the map page's heading (AR P2-10). */}
      <h1 className="font-display text-[1.375rem] leading-tight font-medium lining-nums tabular-nums [grid-area:h] side:short:text-[1.25rem] md:text-[1.5rem]">
        {shownText}
      </h1>
      <p data-week-label={entry?.label ?? "loading"} className="-mt-2 text-sm leading-snug text-muted-foreground [grid-area:l] side:short:mt-0">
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
      {/* The key: scrolls between the pinned rows when the panel is capped, with a cue at its
          bottom edge while more of it waits below. */}
      {children && (
        <div
          data-key-scroll=""
          className="scroll-cue -mx-1 min-h-0 overflow-y-auto overscroll-contain px-1 pt-0.5 pb-1 [grid-area:k]"
        >
          {children}
        </div>
      )}
      {/* The scrubber: the season profile, then the dotted stage line with the selected week as
          a filled dot, then the month initials. The slider's touch area overlaps the profile, so a
          tap on a week's column picks that week. */}
      <div className="relative flex min-w-0 flex-col [grid-area:s]">
        <div aria-hidden={profileSeason ? undefined : true} style={{ paddingInline: THUMB_INSET_PX }}>
          {profileSeason && thresholdsE4 ? (
            <SeasonProfile
              season={profileSeason}
              thresholdsE4={thresholdsE4}
              selected={shown - start}
              className="h-6 sheet:h-7 side:h-6 side:short:h-4"
            />
          ) : (
            <div className="h-6 sheet:h-7 side:h-6 side:short:h-4" />
          )}
        </div>
        <Slider
          className="-mt-3 h-11 side:short:-mt-2.5 side:short:h-8"
          min={0}
          // A one-week season keeps a two-step range (Radix divides by max - min); the slider is
          // then disabled, so the empty step cannot be chosen.
          max={Math.max(steps - 1, 1)}
          step={1}
          disabled={steps <= 1}
          value={[shown - start]}
          onValueChange={([i]) => drag(start + i)}
          onValueCommit={([i]) => release(start + i)}
          thumbProps={{ "aria-label": ca.week.slider, "aria-valuetext": shownText }}
        />
        <div
          aria-hidden="true"
          className="relative -mt-2.5 h-4 text-xs leading-4 text-muted-foreground side:short:hidden"
          style={{ marginInline: THUMB_INSET_PX }}
        >
          {months.map((m) => (
            <span key={m.at} className="absolute -translate-x-1/2" style={{ left: `${pos(m.at)}%` }}>
              {m.label}
            </span>
          ))}
        </div>
      </div>
      {/* The controls last, nearest the thumb on phones. */}
      <Button
        variant="outline"
        size="sm"
        className="h-11 justify-self-start px-2.5 float:h-9 has-[>svg]:px-2.5 [grid-area:p] side:size-11 side:px-0 side:short:size-9 max-[23.4rem]:size-11 max-[23.4rem]:px-0"
        aria-label={ca.week.prevLabel}
        disabled={shown <= 0}
        onClick={() => commit(weeks[shown - 1])}
      >
        <ChevronLeftIcon data-icon="inline-start" />
        <span className="side:hidden max-[23.4rem]:hidden">{ca.week.prev}</span>
      </Button>
      <Button
        variant="outline"
        size="sm"
        className="h-11 justify-self-start px-2.5 float:h-9 has-[>svg]:px-2.5 [grid-area:n] side:size-11 side:px-0 side:short:size-9 max-[23.4rem]:size-11 max-[23.4rem]:px-0"
        aria-label={ca.week.nextLabel}
        disabled={shown >= last}
        onClick={() => commit(weeks[shown + 1])}
      >
        <span className="side:hidden max-[23.4rem]:hidden">{ca.week.next}</span>
        <ChevronRightIcon data-icon="inline-end" />
      </Button>
      <label className="flex items-center justify-self-end [grid-area:y]">
        <span className="sr-only">{ca.week.season}</span>
        <NativeSelect
          className="min-w-[7.5rem] pr-8 pl-2.5 text-sm lining-nums tabular-nums side:short:h-9 float:h-9"
          value={shownSeason}
          onChange={(e) => commit(seasonJump(shownWeek, Number(e.target.value), weeks))}
        >
          {seasons.map((s) => (
            <NativeSelectOption key={s} value={s}>
              {ca.week.seasonSpan(s)}
            </NativeSelectOption>
          ))}
        </NativeSelect>
      </label>
    </section>
  );
}
