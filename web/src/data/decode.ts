// Pure decoders for the bundle (rules: contracts/README.md). No fetch, no DOM.
import type { Manifest, Season } from "@/contract/types";

export type Band = 0 | 1 | 2 | 3 | 4;
export type Push = -1 | 0 | 1;
export interface PushTerms {
  rain: Push;
  october: Push;
  tmax: Push;
  tmin: Push;
}

const DAY_MS = 86_400_000;

/** Number of thresholds that are <= pE4. */
export function bandOf(pE4: number, thresholdsE4: number[]): Band {
  let n = 0;
  for (const t of thresholdsE4) if (t <= pE4) n++;
  return n as Band;
}

/** Base 3, least significant digit first: rain, october, tmax, tmin; each digit minus 1. */
export function decodePush(code: number): PushTerms {
  const digit = (k: number) => (Math.floor(code / 3 ** k) % 3) - 1;
  return {
    rain: digit(0) as Push,
    october: digit(1) as Push,
    tmax: digit(2) as Push,
    tmin: digit(3) as Push,
  };
}

function parseUtc(iso: string): number {
  return Date.parse(`${iso}T00:00:00Z`);
}

function formatUtc(ms: number): string {
  return new Date(ms).toISOString().slice(0, 10);
}

/** ISO Mondays from first_week to latest_week, inclusive. */
export function weekList(manifest: Manifest): string[] {
  const out: string[] = [];
  const end = parseUtc(manifest.latest_week);
  for (let t = parseUtc(manifest.first_week); t <= end; t += 7 * DAY_MS) {
    out.push(formatUtc(t));
  }
  return out;
}

/** Season year S of a week: August of S to July of S+1. */
export function seasonOf(weekStart: string): number {
  const d = new Date(parseUtc(weekStart));
  const year = d.getUTCFullYear();
  return d.getUTCMonth() >= 7 ? year : year - 1;
}

/** Index of weekStart in season.weeks; -1 when absent. */
export function weekIndex(season: Season, weekStart: string): number {
  return season.weeks.findIndex((w) => w.week_start === weekStart);
}

/**
 * rows[weekIdx][idx] when it is a finite number; undefined when a row or column is missing or
 * the value is not a number (a file whose shape does not match cells.json or its weeks).
 */
export function cellAt(
  rows: readonly (readonly number[] | undefined)[] | undefined,
  weekIdx: number,
  idx: number,
): number | undefined {
  const v = rows?.[weekIdx]?.[idx];
  return typeof v === "number" && Number.isFinite(v) ? v : undefined;
}

/** values[idx] when it is a finite number; undefined otherwise. */
export function valueAt(values: readonly number[] | undefined, idx: number): number | undefined {
  const v = values?.[idx];
  return typeof v === "number" && Number.isFinite(v) ? v : undefined;
}

/** Observer-day counts per cell index for one week of a season. */
export function findsByCell(
  season: Season,
  weekIdx: number,
): Map<number, { pres: number; bg: number }> {
  const out = new Map<number, { pres: number; bg: number }>();
  for (const [w, cell, pres, bg] of season.finds) {
    if (w === weekIdx) out.set(cell, { pres, bg });
  }
  return out;
}

/** Cell indexes outside the AOA in one week of a season. */
export function outsideSet(season: Season, weekIdx: number): Set<number> {
  return new Set(season.outside_aoa[weekIdx] ?? []);
}
