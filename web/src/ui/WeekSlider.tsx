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
import { fitNotes } from "./wholeLines";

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
  /** The key's plates, under the week's label: pinned, never scrolled away (the map's scale). */
  plates?: React.ReactNode;
  /** The key's notes, under the plates: they scroll when the page caps the panel's height. */
  children?: React.ReactNode;
  /** Phones: the reader opened the key's notes; they then take their whole height and the column scrolls. */
  notesOpen?: boolean;
  /** Beside the heading, pinned (on low screens, the key's notes toggle). */
  headingAside?: React.ReactNode;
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

/**
 * The key's notes viewport, in whole lines (wholeLines.ts). The notes' box gets the room the
 * pinned rows leave; when the notes need more, the viewport ends under the last line that fits
 * whole (height 0 when none does, and then inert) and the result is true (the hairline under it
 * takes 1 px). The box's room is measured with the viewport unbounded, since a capped panel sizes
 * it from its content; the cap is then set on the element directly, not through React state, so
 * the measurement never feeds on itself.
 */
function useWholeLines<T extends HTMLElement>(): [React.RefObject<T | null>, boolean] {
  const ref = useRef<T>(null);
  const [more, setMore] = useState(false);
  useEffect(() => {
    const el = ref.current;
    const box = el?.parentElement;
    if (!el || !box) return;
    const check = () => {
      el.style.maxHeight = "";
      setMore(fitNotes(el, box.clientHeight - 1));
    };
    check();
    const ro = typeof ResizeObserver === "undefined" ? null : new ResizeObserver(check);
    ro?.observe(box);
    if (box.parentElement) ro?.observe(box.parentElement);
    for (const child of el.children) ro?.observe(child);
    return () => ro?.disconnect();
  }, []);
  return [ref, more];
}

export default function WeekSlider({
  weeks,
  seasons,
  value,
  onChange,
  labelOf,
  season,
  thresholdsE4,
  plates,
  children,
  notesOpen = false,
  headingAside,
}: WeekSliderProps) {
  const [draft, setDraft] = useState<number | null>(null);
  // The draft also lives in a ref, so a release right after a drag sees it before a re-render.
  const draftRef = useRef<number | null>(null);
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const [notesRef, moreNotes] = useWholeLines<HTMLDivElement>();
  const columnRef = useRef<HTMLElement>(null);
  const controlsRef = useRef<HTMLDivElement>(null);

  // Opened on a phone, the notes take their whole height and the column scrolls: bring their
  // first block (the share note) clear of the pinned controls, keeping as much above it as fits.
  useEffect(() => {
    if (!notesOpen) return;
    const frame = requestAnimationFrame(() => {
      const column = columnRef.current;
      const notes = notesRef.current;
      const first = notes?.querySelector("[data-key-share]") ?? notes?.firstElementChild;
      const controls = controlsRef.current;
      if (!column || !notes?.parentElement || !first || !controls) return;
      // Lift a fold left from before the notes opened (the resize observer may not have run yet).
      notes.style.maxHeight = "";
      fitNotes(notes, notes.parentElement.clientHeight - 1);
      const below = first.getBoundingClientRect().bottom - controls.getBoundingClientRect().top;
      if (below > 0) column.scrollTop += below + 8;
    });
    return () => cancelAnimationFrame(frame);
  }, [notesOpen, notesRef]);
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

  // One column in every layout, in reading order (WCAG 2.4.3, 1.3.2): the heading, the week's
  // label, the key's plates (all pinned), the key's notes (the only part that gives up height:
  // they scroll, and hide while "a prop meu" lists results over a floating panel), the scrubber
  // (the season profile over the dotted stage line), then the week buttons and, last, the season
  // jump. The side column and phones under 375 px show the buttons' arrows only; the accessible
  // name stays the full label. If even the pinned rows do not fit, the column itself scrolls.
  return (
    <section
      ref={columnRef}
      aria-label={ca.week.controls}
      // In the phone sheet with "a prop meu" results the whole sheet scrolls instead (page.tsx).
      // The 4 px gutter (-mx-1 px-1) holds the notes' own gutter, so the column never scrolls sideways.
      className="-mx-1 flex min-h-0 flex-col gap-3 overflow-y-auto overscroll-contain px-1 low:gap-2 side:flex-1 side:short:gap-1 float:group-data-[nearby=open]/map:gap-2 nearby-sheet:overflow-visible"
    >
      {/* The week is the map page's heading (AR P2-10), with its pinned companion on low screens:
          the key's notes toggle, so the notes stay one tap away even when no line of them fits. */}
      <div className="flex shrink-0 items-center justify-between gap-1">
        <h1 className="min-w-0 font-display whitespace-nowrap text-[1.375rem] leading-tight font-medium lining-nums tabular-nums max-[23.4rem]:low:text-[1.25rem] side:short:text-[1.1875rem] md:text-[1.5rem]">
          {shownText}
        </h1>
        {headingAside}
      </div>
      <p
        data-week-label={entry?.label ?? "loading"}
        className="-mt-2 shrink-0 text-sm leading-snug text-muted-foreground low:-mt-1.5 side:short:mt-0"
      >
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
      {plates && (
        <div data-key-plates="" className="shrink-0">
          {plates}
        </div>
      )}
      {/* The key's notes take the room the pinned rows leave. When they need more, they show
          whole lines only, or none, and scroll; a sepia hairline right under the last whole line
          marks the edge, so no line is ever cut or faded over the season strip (finish review).
          Opened on a phone, or in the phone sheet under "a prop meu" results, they take their
          whole height and the column (or the sheet) scrolls instead. */}
      {children && (
        <div
          data-more={moreNotes ? "" : undefined}
          className={cn(
            "group/notes flex min-h-0 flex-1 flex-col float:group-data-[nearby=open]/map:hidden nearby-sheet:flex-none",
            notesOpen && "max-md:flex-none",
          )}
        >
          <div
            ref={notesRef}
            data-key-scroll=""
            className="-mx-1 min-h-0 shrink-0 overflow-y-auto overscroll-contain px-1 pt-0.5 pb-1 group-data-[more]/notes:pb-0"
          >
            {children}
          </div>
          <span aria-hidden="true" className="pointer-events-none hidden h-px shrink-0 bg-rule-strong group-data-[more]/notes:block" />
        </div>
      )}
      {/* The scrubber and the week buttons stay pinned at the column's foot: if the rows above
          ever overflow (the column then scrolls), they scroll under them and the controls stay
          in view (Task 3 review, round 2). */}
      <div ref={controlsRef} className="sticky bottom-0 z-10 flex shrink-0 flex-col gap-3 bg-card low:gap-2 side:short:gap-1 float:group-data-[nearby=open]/map:gap-2">
        {/* The scrubber: the season profile, then the dotted stage line with the selected week as
            a filled dot, then the month initials. The slider's touch area overlaps the profile, so a
            tap on a week's column picks that week. */}
        <div className="relative flex min-w-0 shrink-0 flex-col">
          <div aria-hidden={profileSeason ? undefined : true} style={{ paddingInline: THUMB_INSET_PX }}>
            {profileSeason && thresholdsE4 ? (
              <SeasonProfile
                season={profileSeason}
                thresholdsE4={thresholdsE4}
                selected={shown - start}
                className="h-6 sheet:h-7 low:h-4 sheet:low:h-4"
              />
            ) : (
              <div className="h-6 sheet:h-7 low:h-4 sheet:low:h-4" />
            )}
          </div>
          <Slider
            className="-mt-3 h-11 low:-mt-2.5 low:h-9 side:short:h-8"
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
            className="relative -mt-2.5 h-4 text-xs leading-4 text-muted-foreground low:hidden float:group-data-[nearby=open]/map:hidden"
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
        <div className="flex shrink-0 items-center gap-1.5">
          <Button
            variant="outline"
            size="step"
            aria-label={ca.week.prevLabel}
            disabled={shown <= 0}
            onClick={() => commit(weeks[shown - 1])}
          >
            <ChevronLeftIcon data-icon="inline-start" />
            <span className="side:hidden max-[23.4rem]:hidden">{ca.week.prev}</span>
          </Button>
          <Button
            variant="outline"
            size="step"
            aria-label={ca.week.nextLabel}
            disabled={shown >= last}
            onClick={() => commit(weeks[shown + 1])}
          >
            <span className="side:hidden max-[23.4rem]:hidden">{ca.week.next}</span>
            <ChevronRightIcon data-icon="inline-end" />
          </Button>
          <label className="ml-auto flex items-center">
            <span className="sr-only">{ca.week.season}</span>
            <NativeSelect
              size="step"
              className="lining-nums tabular-nums"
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
        </div>
      </div>
    </section>
  );
}
