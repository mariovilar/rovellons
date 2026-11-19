import { formatE4 } from "@/explain/templates";
import { formatDate } from "@/lib/dates";
import { ca } from "@/strings/ca";

// One cell's p over one season: a single 2 px line with the selected week marked. Hand-drawn SVG;
// one series, so no legend; the panel title names it. Colours are the map's band blues
// (palette.ts), at the step that reads on each surface; text uses the page's ink via currentColor.
const W = 320;
const H = 120;
const PAD = { l: 34, r: 8, t: 8, b: 22 };

export interface SeasonChartProps {
  season: number;
  weeks: string[];
  /** p_e4 per week of the season, for one cell. */
  values: number[];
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

export default function SeasonChart({ season, weeks, values, selected }: SeasonChartProps) {
  if (values.length === 0) return null;
  const top = niceMax(Math.max(...values));
  const n = values.length;
  const x = (i: number) => PAD.l + (n === 1 ? 0 : (i / (n - 1)) * (W - PAD.l - PAD.r));
  const y = (v: number) => PAD.t + (1 - v / top) * (H - PAD.t - PAD.b);
  const line = values.map((v, i) => `${i === 0 ? "M" : "L"}${x(i).toFixed(1)} ${y(v).toFixed(1)}`);
  const sel = Math.min(Math.max(selected, 0), n - 1);
  const label = ca.panel.chartLabel(
    season,
    formatDate(weeks[sel]),
    formatE4(values[sel]),
    formatE4(Math.min(...values)),
    formatE4(Math.max(...values)),
  );
  return (
    <svg
      role="img"
      aria-label={label}
      viewBox={`0 0 ${W} ${H}`}
      className="h-auto w-full text-neutral-700 dark:text-neutral-300"
    >
      {/* recessive grid: baseline and top */}
      <line x1={PAD.l} x2={W - PAD.r} y1={y(0)} y2={y(0)} className="stroke-current opacity-40" />
      <line
        x1={PAD.l}
        x2={W - PAD.r}
        y1={y(top)}
        y2={y(top)}
        className="stroke-current opacity-15"
      />
      <text x={PAD.l - 4} y={y(0)} textAnchor="end" dominantBaseline="middle" fontSize="10" fill="currentColor">
        0%
      </text>
      <text x={PAD.l - 4} y={y(top)} textAnchor="end" dominantBaseline="middle" fontSize="10" fill="currentColor">
        {`${formatE4(top)}%`}
      </text>
      <text x={PAD.l} y={H - 6} fontSize="10" fill="currentColor">
        {formatDate(weeks[0])}
      </text>
      <text x={W - PAD.r} y={H - 6} textAnchor="end" fontSize="10" fill="currentColor">
        {formatDate(weeks[n - 1])}
      </text>
      <path
        d={line.join("")}
        fill="none"
        strokeWidth="2"
        strokeLinejoin="round"
        strokeLinecap="round"
        className="stroke-[#1c5cab] dark:stroke-[#3987e5]"
      />
      <line
        x1={x(sel)}
        x2={x(sel)}
        y1={y(top)}
        y2={y(0)}
        strokeDasharray="3 3"
        className="stroke-current opacity-60"
      />
      <circle
        data-testid="chart-marker"
        cx={x(sel)}
        cy={y(values[sel])}
        r="4.5"
        strokeWidth="2"
        className="fill-[#1c5cab] stroke-white dark:fill-[#3987e5] dark:stroke-neutral-900"
      >
        <title>{ca.panel.chartMarker}</title>
      </circle>
    </svg>
  );
}
