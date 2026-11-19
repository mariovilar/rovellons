// Date formatting shared by the UI: dd/mm/yyyy, calendar dates in Europe/Madrid.
import { ca } from "@/strings/ca";

const DATE_PREFIX = /^(\d{4})-(\d{2})-(\d{2})/;
const DATE_ONLY = /^(\d{4})-(\d{2})-(\d{2})$/;
// ISO 8601 timestamp; any number of fractional digits, Z or a numeric offset. The bundle writes
// six fractional digits, outside the ECMAScript date-time string format, so how a browser's Date
// parses them is up to the browser [INF]; this parses them by hand instead.
const TIMESTAMP =
  /^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2})(?::(\d{2})(?:[.,](\d+))?)?(Z|([+-])(\d{2}):?(\d{2}))$/;

const madrid = new Intl.DateTimeFormat("en-GB", {
  timeZone: "Europe/Madrid",
  day: "2-digit",
  month: "2-digit",
  year: "numeric",
});

/** "dd/mm/yyyy" for a real calendar date; null for anything else (2026-02-30, 2026-13-01). */
function calendarDate(y: string, m: string, d: string): string | null {
  const t = new Date(Date.UTC(Number(y), Number(m) - 1, Number(d)));
  const ok =
    t.getUTCFullYear() === Number(y) &&
    t.getUTCMonth() === Number(m) - 1 &&
    t.getUTCDate() === Number(d);
  return ok ? `${d}/${m}/${y}` : null;
}

/** Milliseconds since the epoch, parsed by hand; null when any field is out of range. */
function timestampMs(value: string): number | null {
  const t = TIMESTAMP.exec(value);
  if (!t) return null;
  const [, y, mo, d, h, mi, s = "0", frac = "", zone, sign, oh, om] = t;
  if (calendarDate(y, mo, d) === null) return null;
  if (Number(h) > 23 || Number(mi) > 59 || Number(s) > 59) return null;
  if (zone !== "Z" && (Number(oh) > 23 || Number(om) > 59)) return null;
  const ms = Number(frac.slice(0, 3).padEnd(3, "0"));
  const offsetMin = zone === "Z" ? 0 : (sign === "-" ? -1 : 1) * (Number(oh) * 60 + Number(om));
  const utc = Date.UTC(Number(y), Number(mo) - 1, Number(d), Number(h), Number(mi), Number(s), ms);
  return utc - offsetMin * 60_000;
}

/**
 * A date-only field (YYYY-MM-DD) keeps its calendar date; a timestamp is read in Europe/Madrid.
 * Never throws: a timestamp it cannot read shows its own date part, anything else a placeholder.
 */
export function formatDate(value: string): string {
  const dateOnly = DATE_ONLY.exec(value);
  if (dateOnly) return calendarDate(dateOnly[1], dateOnly[2], dateOnly[3]) ?? ca.dates.unknown;
  const ms = timestampMs(value);
  if (ms !== null && Number.isFinite(ms)) {
    try {
      return madrid.format(new Date(ms));
    } catch {
      // Fall through to the date part.
    }
  }
  const prefix = DATE_PREFIX.exec(value);
  return (prefix && calendarDate(prefix[1], prefix[2], prefix[3])) ?? ca.dates.unknown;
}
