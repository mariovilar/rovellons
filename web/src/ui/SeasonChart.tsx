import { formatE4 } from "@/explain/templates";
import { formatDate } from "@/lib/dates";
import { PALETTE } from "@/map/palette";
import { ca } from "@/strings/ca";

// One cell's forecast over its season, as a plate at the folio's one fixed scale (AR P1-5, opp. 3):
// the same y-axis for every cell (twice the highest band boundary, rounded up), so a "molt baix"
// cell's line stays low; the five band zones behind it in the map's colours; the 95% interval
// as a ribbon; the line in ink; the selected week as a leaf dot on a dashed hairline; weeks with
// fungal records ticked under the baseline (filled where rovellons were recorded). Values above
// the scale are clipped at the top edge with a small caret. Hand-drawn SVG; text in the page's
// muted ink through currentColor.
const W = 320;
const H = 132;
const PAD = { l: 36, r: 8, t: 10, b: 30 };
const TICK = 6;

export interface FindsWeek {
  /** Index into weeks. */
  week: number;
  /** Rovellon observer-days that week in the cell. */
  pres: number;
  /** Fungal observer-days that week in the cell (> 0). */
  bg: number;
}

export interface SeasonChartProps {
  season: number;
  weeks: string[];
  /** p_e4 per week of the season, for one cell. */
  values: number[];
  /** The 95% interval per week (detail file), when it has loaded. */
  lo?: number[];
  hi?: number[];
  /** manifest.band_thresholds_e4: the 4 band boundaries. */
  thresholdsE4: readonly number[];
  /** Weeks with records in this cell; the caller keeps only past weeks (the map's rule). */
  findsWeeks: FindsWeek[];
  /** Index into weeks of the selected week. */
  selected: number;
}

/** Round a maximum up to a tidy axis end (in e4): 1, 2, 5 or 10 times a power of ten. */
export function niceMax(maxE4: number): number {
  if (maxE4 <= 0) return 100;
  const mag = 10 ** Math.floor(Math.log10(maxE4));
  for (const m of [1, 2, 5, 10]) if (m * mag >= maxE4) return m * mag;
  return 10 * mag;
}

/** The chart's fixed top for every cell and week: twice the highest band boundary, rounded up. */
export function chartTop(thresholdsE4: readonly number[]): number {
  return niceMax(2 * Math.max(...thresholdsE4));
}

export default function SeasonChart({
  season,
  weeks,
  values,
  lo,
  hi,
  thresholdsE4,
  findsWeeks,
  selected,
}: SeasonChartProps) {
  if (values.length === 0) return null;
  const top = chartTop(thresholdsE4);
  const n = values.length;
  const x = (i: number) => PAD.l + (n === 1 ? (W - PAD.l - PAD.r) / 2 : (i / (n - 1)) * (W - PAD.l - PAD.r));
  const y = (v: number) => PAD.t + (1 - Math.min(v, top) / top) * (H - PAD.t - PAD.b);
  const base = y(0);
  const pts = (vs: number[]) => vs.map((v, i) => `${x(i).toFixed(1)} ${y(v).toFixed(1)}`);
  const line = pts(values).map((p, i) => `${i === 0 ? "M" : "L"}${p}`).join("");
  const ribbon =
    lo && hi && lo.length === n && hi.length === n
      ? `M${pts(hi).join("L")}L${pts(lo).reverse().join("L")}Z`
      : null;
  const sel = Math.min(Math.max(selected, 0), n - 1);
  const label = ca.panel.chartLabel(
    season,
    formatDate(weeks[sel]),
    formatE4(values[sel]),
    formatE4(Math.min(...values)),
    formatE4(Math.max(...values)),
  );
  // Band zones: [0, t1), [t1, t2), …, [t4, top], each in its band colour, faint behind the line.
  const edges = [0, ...thresholdsE4.map((t) => Math.min(t, top)), top];
  const clipped = values.map((v, i) => (v > top ? i : -1)).filter((i) => i >= 0);
  const findsShown = findsWeeks.filter((f) => f.week >= 0 && f.week < n && f.bg > 0);

  return (
    <figure className="flex flex-col gap-1.5">
      <svg role="img" aria-label={label} viewBox={`0 0 ${W} ${H}`} className="h-auto w-full text-muted-foreground">
        {edges.slice(0, -1).map((from, band) => (
          <rect
            key={band}
            data-zone={band}
            x={PAD.l}
            width={W - PAD.l - PAD.r}
            y={y(edges[band + 1])}
            height={Math.max(0, y(from) - y(edges[band + 1]))}
            fill={PALETTE.light[band]}
            fillOpacity={band === 0 ? 0.32 : band === 4 ? 0.1 : 0.16}
          />
        ))}
        {/* Hairlines at the band boundaries, the plate's engraved rules. */}
        {thresholdsE4.map((t) => (
          <line
            key={t}
            x1={PAD.l}
            x2={W - PAD.r}
            y1={y(t)}
            y2={y(t)}
            stroke="var(--border)"
            strokeWidth="1"
          />
        ))}
        <line x1={PAD.l} x2={W - PAD.r} y1={base} y2={base} stroke="var(--rule-strong)" strokeWidth="1" />
        <line x1={PAD.l} x2={W - PAD.r} y1={y(top)} y2={y(top)} stroke="var(--rule-strong)" strokeWidth="0.75" />
        <text x={PAD.l - 5} y={base} textAnchor="end" dominantBaseline="middle" fontSize="11" fill="currentColor">
          0%
        </text>
        <text
          data-axis="top"
          x={PAD.l - 5}
          y={y(top)}
          textAnchor="end"
          dominantBaseline="middle"
          fontSize="11"
          fill="currentColor"
        >
          {`${formatE4(top)}%`}
        </text>
        <text x={PAD.l} y={H - 4} fontSize="11" fill="currentColor">
          {formatDate(weeks[0])}
        </text>
        <text x={W - PAD.r} y={H - 4} textAnchor="end" fontSize="11" fill="currentColor">
          {formatDate(weeks[n - 1])}
        </text>
        {ribbon && (
          <path data-ribbon="" d={ribbon} fill="var(--foreground)" fillOpacity="0.14" stroke="none" />
        )}
        {/* Records: a hairline tick under the baseline for a week with fungal records, a filled
            one where rovellons were among them. */}
        {findsShown.map((f) => (
          <rect
            key={f.week}
            data-records=""
            data-finds={f.pres > 0 ? "" : undefined}
            x={x(f.week) - (f.pres > 0 ? 1.5 : 0.5)}
            y={base + 3}
            width={f.pres > 0 ? 3 : 1}
            height={TICK}
            fill={f.pres > 0 ? "var(--foreground)" : "var(--rule-strong)"}
          />
        ))}
        <line
          x1={x(sel)}
          x2={x(sel)}
          y1={y(top)}
          y2={base}
          strokeDasharray="2 3"
          stroke="var(--primary)"
          strokeWidth="1"
        />
        <path
          data-line=""
          d={line}
          fill="none"
          stroke="var(--foreground)"
          strokeWidth="1.75"
          strokeLinejoin="round"
          strokeLinecap="round"
        />
        {/* Clipped weeks: a caret on the top edge, pointing up. */}
        {clipped.map((i) => (
          <path
            key={i}
            data-clipped=""
            d={`M${(x(i) - 4).toFixed(1)} ${(PAD.t + 1).toFixed(1)}L${x(i).toFixed(1)} ${(PAD.t - 5).toFixed(1)}L${(x(i) + 4).toFixed(1)} ${(PAD.t + 1).toFixed(1)}Z`}
            fill="var(--foreground)"
          >
            <title>{ca.panel.chartAbove}</title>
          </path>
        ))}
        <circle
          data-testid="chart-marker"
          cx={x(sel)}
          cy={y(values[sel])}
          r="4.5"
          strokeWidth="2"
          fill="var(--primary)"
          stroke="var(--card)"
        >
          <title>{ca.panel.chartMarker}</title>
        </circle>
      </svg>
      {/* The plate's notes: what the ribbon and the ticks are (only those drawn). */}
      {(ribbon || findsShown.length > 0) && (
        <figcaption className="flex flex-wrap gap-x-4 gap-y-1 text-[0.8125rem] leading-snug text-muted-foreground">
          {ribbon && (
            <span className="inline-flex items-center gap-1.5">
              <span aria-hidden="true" className="inline-block h-2.5 w-4 bg-foreground/15" />
              {ca.panel.chartInterval}
            </span>
          )}
          {findsShown.length > 0 && (
            <span className="inline-flex items-center gap-1.5">
              <span aria-hidden="true" className="inline-block h-2.5 w-px bg-rule-strong" />
              {ca.panel.chartRecords}
            </span>
          )}
          {findsShown.some((f) => f.pres > 0) && (
            <span className="inline-flex items-center gap-1.5">
              <span aria-hidden="true" className="inline-block h-2.5 w-[3px] bg-foreground" />
              {ca.panel.chartFinds}
            </span>
          )}
        </figcaption>
      )}
    </figure>
  );
}
