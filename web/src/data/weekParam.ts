// Pure helpers for the selected week: the ?w= URL parameter and the season jump. No DOM.
const DAY_MS = 86_400_000;
const DATE_ONLY = /^(\d{4})-(\d{2})-(\d{2})$/;

/** UTC midnight of a real YYYY-MM-DD calendar date; null for anything else. */
function parseDay(raw: string): number | null {
  const m = DATE_ONLY.exec(raw);
  if (!m) return null;
  const [y, mo, d] = [Number(m[1]), Number(m[2]), Number(m[3])];
  const t = Date.UTC(y, mo - 1, d);
  const back = new Date(t);
  if (back.getUTCFullYear() !== y || back.getUTCMonth() !== mo - 1 || back.getUTCDate() !== d) {
    return null;
  }
  return t;
}

function pad(n: number, width = 2): string {
  return String(n).padStart(width, "0");
}

/**
 * The week of `weeks` (ascending ISO Mondays, non-empty) nearest to `raw` by day distance; a tie
 * goes to the earlier week. Null, empty or malformed values give the latest week.
 */
export function parseWeekParam(raw: string | null, weeks: string[]): string {
  if (weeks.length === 0) throw new Error("parseWeekParam: no weeks");
  const latest = weeks[weeks.length - 1];
  const t = raw === null ? null : parseDay(raw);
  if (t === null) return latest;
  let best = latest;
  let bestDist = Infinity;
  for (const w of weeks) {
    const dist = Math.abs((parseDay(w) ?? NaN) - t) / DAY_MS;
    // Strictly smaller: on a tie the earlier week (seen first) stays.
    if (dist < bestDist) {
      best = w;
      bestDist = dist;
    }
  }
  return best;
}

/**
 * The week of `weeks` nearest to `current`'s month and day moved into season `season`
 * (August of `season` to July of `season + 1`). A 29 February becomes the 28th in a common year.
 */
export function seasonJump(current: string, season: number, weeks: string[]): string {
  const t = parseDay(current);
  if (t === null) return parseWeekParam(null, weeks);
  const d = new Date(t);
  const month = d.getUTCMonth();
  const year = month >= 7 ? season : season + 1;
  const lastDay = new Date(Date.UTC(year, month + 1, 0)).getUTCDate();
  const day = Math.min(d.getUTCDate(), lastDay);
  return parseWeekParam(`${pad(year, 4)}-${pad(month + 1)}-${pad(day)}`, weeks);
}

/** `search` (a location.search string) with w set to `week`; other parameters keep their place. */
export function withWeekParam(search: string, week: string): string {
  const params = new URLSearchParams(search);
  params.set("w", week);
  return `?${params.toString()}`;
}
