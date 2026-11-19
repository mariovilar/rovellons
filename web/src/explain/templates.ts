// Template sentences for the cell panel and the "a prop meu" cards. Pure: no DOM, no fetch.
import { decodePush, type Push } from "@/data/decode";
import { ca } from "@/strings/ca";

/**
 * An e4 value as a percentage with one decimal and a comma, rounded half up: 1234 -> "12,3".
 * Integer arithmetic (toFixed rounds binary halves inconsistently); monotone, so lo <= p <= hi
 * still holds after display.
 */
export function formatE4(e4: number): string {
  const tenths = Math.floor((Math.round(e4) + 5) / 10);
  return `${Math.floor(tenths / 10)},${tenths % 10}`;
}

/**
 * A distance as "a {d} km" with one decimal, rounded half up like formatE4: km in hundredths
 * (truncated, after rounding to the metre so 4.35 stored as 4.3499… stays 4.35), which formatE4
 * reads as hundredths of its unit.
 */
export function distanceLabel(km: number): string {
  const hundredths = Math.floor(Math.round(km * 1000) / 10);
  return ca.nearby.distance(formatE4(hundredths));
}

export function shareSentence(pE4: number, loE4: number, hiE4: number): string {
  return ca.share(formatE4(pE4), formatE4(loE4), formatE4(hiE4));
}

export function findsSentence(pres: number, bg: number): string {
  return bg <= 0 ? ca.finds.none : ca.finds.week(pres, bg);
}

export function totalsSentence(pres: number, bg: number): string {
  return ca.finds.total(pres, bg);
}

const MAX_PUSHES = 2;

/**
 * Up to two sentences for the non-zero push terms, in the fixed order rain, october, tmax, tmin.
 * The October term is only used for weeks whose Monday is in November or December.
 */
export function pushSentences(push: number, weekStart: string): string[] {
  const terms = decodePush(push);
  const month = Number(weekStart.slice(5, 7));
  const octoberApplies = month === 11 || month === 12;
  const pick = (name: "rain" | "october" | "tmax" | "tmin", p: Push): string | null => {
    if (p === 0) return null;
    return ca.push[name][p > 0 ? "up" : "down"];
  };
  const out: string[] = [];
  for (const name of ["rain", "october", "tmax", "tmin"] as const) {
    if (name === "october" && !octoberApplies) continue;
    const s = pick(name, terms[name]);
    if (s) out.push(s);
  }
  return out.slice(0, MAX_PUSHES);
}
