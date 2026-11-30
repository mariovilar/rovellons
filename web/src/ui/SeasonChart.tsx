"use client";
import { Area, ComposedChart, Line, ReferenceArea, ReferenceDot, ReferenceLine, XAxis, YAxis } from "recharts";
import { ChartContainer, ChartTooltip, type ChartConfig } from "@/components/ui/chart";
import { bandOf, type Band } from "@/data/decode";
import { formatE4 } from "@/explain/templates";
import { formatDate } from "@/lib/dates";
import { cn } from "@/lib/utils";
import { BAND0_EDGE, PALETTE } from "@/map/palette";
import { ca } from "@/strings/ca";

// One cell's forecast over its season, as a plate (AR P1-5, opp. 3). The y-axis fits the cell:
// its top is the first rung of a fixed ladder at or above the season's highest value and 95% upper
// bound, so a cell between 2 and 5% is not a flat line at the foot of a 30% scale (owner,
// 2026-11-28, replacing the one fixed 30% top set the same day). The low rungs are the band
// boundaries above the first (2.9, 5.1 and 8.7%), so the plate ends on a band edge; then 15, 25 and
// 30%. 30% stays the ceiling, from the cloud hindcast over forest cells: max p 45.5%, 99.9th
// percentile 25.2%, p_hi above 30% in 0.96% of cell-weeks [DATA: cloud hindcast, 2026-11-28]. The
// band zones and the band name in the tooltip keep each plate's scale readable. Behind the line, the five band zones in the map's colours; the 95% interval as a
// ribbon; the line in ink; the selected week as a leaf dot on a dashed hairline; weeks with
// fungal records ticked under the baseline (filled where rovellons were recorded). Values above
// the scale run along the top edge with a small caret. Drawn with shadcn's chart (Recharts): a
// hover or tap on any week shows its date, value and interval, and band; the arrow keys move it
// once the chart has focus. Colours come from the theme's CSS variables and the map palette.
export const CHART_TOP_E4 = 3000;
/** Rungs above the band boundaries, up to the ceiling CHART_TOP_E4. */
export const CHART_HIGH_RUNGS_E4 = [1500, 2500, CHART_TOP_E4] as const;

/** The plate's top: the first rung at or above ``maxE4``, the rungs being the band boundaries
 * after the first, then CHART_HIGH_RUNGS_E4; CHART_TOP_E4 when nothing is high enough. */
export function chartTop(maxE4: number, thresholdsE4: readonly number[]): number {
  const rungs = [...thresholdsE4.slice(1), ...CHART_HIGH_RUNGS_E4]
    .filter((r) => r <= CHART_TOP_E4)
    .sort((a, b) => a - b);
  return rungs.find((r) => r >= maxE4) ?? CHART_TOP_E4;
}
const HEIGHT = 200;
const MARGIN = { top: 10, right: 6, bottom: 0, left: 0 };
const TICK = 6;
// Paint order (Recharts z-index layers): zones, rules, ribbon (area, 100), the selected week's
// hairline, the line (400), record ticks and carets, the selected week's dot.
const Z = { zone: -90, rule: -80, selected: 300, mark: 600, dot: 1300 } as const;

// Recharts reads series colours from the config only for its own legend and tooltip; this chart
// draws both itself, so the config only names the series.
const CONFIG = {
  p: { label: ca.panel.chartTitle },
  range: { label: ca.panel.chartInterval },
} satisfies ChartConfig;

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

/** One week of the chart: the values as read (for the tooltip) and as drawn (clipped at the top). */
export interface WeekRow {
  i: number;
  week: string;
  p: number;
  lo?: number;
  hi?: number;
  band: Band;
  pDrawn: number;
  range?: [number, number];
}


/** The tooltip for one week: its date, its value (with the 95% interval once loaded) and its band. */
export function WeekTip({ row }: { row: WeekRow | undefined }) {
  if (!row) return null;
  const value =
    row.lo !== undefined && row.hi !== undefined
      ? ca.panel.chartTipValue(formatE4(row.p), formatE4(row.lo), formatE4(row.hi))
      : ca.panel.chartTipValueOnly(formatE4(row.p));
  return (
    <div
      data-chart-tip=""
      className="grid gap-0.5 rounded-sm border border-rule-strong bg-popover px-2.5 py-1.5 text-[0.8125rem] leading-snug text-popover-foreground tabular-nums lining-nums"
    >
      <span className="text-muted-foreground">{formatDate(row.week)}</span>
      <span className="font-medium">{value}</span>
      <span className="inline-flex items-center gap-1.5">
        {/* The band's map colour (the same in both schemes): band 0 edged as on the map; on the
            dark card the darker bands get a hairline in the rule colour so the dot still reads. */}
        <span
          aria-hidden="true"
          data-band-dot={row.band}
          className={cn("inline-block size-2.5 shrink-0 rounded-full", row.band > 0 && "dark:ring-1 dark:ring-rule-strong")}
          style={{
            backgroundColor: PALETTE.light[row.band],
            boxShadow: row.band === 0 ? `inset 0 0 0 1px ${BAND0_EDGE}` : undefined,
          }}
        />
        {ca.bands[row.band]}
      </span>
    </div>
  );
}

type TickProps = { x?: number | string; y?: number | string; payload?: { value: number } };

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
  const n = values.length;
  const thresholds = [...thresholdsE4];
  const hasRibbon = lo !== undefined && hi !== undefined && lo.length === n && hi.length === n;
  // The upper bound counts once it has loaded; the plate may then step up a rung.
  const top = chartTop(Math.max(...values, ...(hasRibbon ? hi : [])), thresholds);
  const clip = (v: number) => Math.min(Math.max(v, 0), top);
  const rows: WeekRow[] = values.map((p, i) => ({
    i,
    week: weeks[i],
    p,
    lo: hasRibbon ? lo[i] : undefined,
    hi: hasRibbon ? hi[i] : undefined,
    band: bandOf(p, thresholds),
    pDrawn: clip(p),
    range: hasRibbon ? [clip(lo[i]), clip(hi[i])] : undefined,
  }));
  const sel = Math.min(Math.max(selected, 0), n - 1);
  const label = ca.panel.chartLabel(
    season,
    formatDate(weeks[sel]),
    formatE4(values[sel]),
    formatE4(Math.min(...values)),
    formatE4(Math.max(...values)),
  );
  // Band zones: [0, t1), [t1, t2), …, up to the top, each in its band colour, faint behind the
  // line; bands wholly above the top are not drawn.
  const below = thresholds.filter((t) => t < top);
  const edges = [0, ...below, top];
  const clipped = values.map((v, i) => (v > top ? i : -1)).filter((i) => i >= 0);
  const findsShown = findsWeeks.filter((f) => f.week >= 0 && f.week < n && f.bg > 0);
  const xTicks = n === 1 ? [0] : [0, n - 1];

  const xTick = ({ x, y, payload }: TickProps) => {
    const i = payload?.value ?? 0;
    const anchor = n === 1 ? "middle" : i === 0 ? "start" : "end";
    return (
      <text x={Number(x)} y={Number(y) + 12} textAnchor={anchor} dominantBaseline="hanging" fill="var(--muted-foreground)">
        {formatDate(weeks[i])}
      </text>
    );
  };
  const yTick = ({ x, y, payload }: TickProps) => {
    const v = payload?.value ?? 0;
    return (
      <text
        data-axis={v === top ? "top" : "base"}
        x={Number(x)}
        y={Number(y)}
        textAnchor="end"
        dominantBaseline="middle"
        fill="var(--muted-foreground)"
      >
        {v === 0 ? "0%" : `${formatE4(v)}%`}
      </text>
    );
  };

  return (
    <figure className="flex flex-col gap-1.5">
      <ChartContainer
        config={CONFIG}
        initialDimension={{ width: 320, height: HEIGHT }}
        className="aspect-auto h-[200px] w-full rounded-xs text-xs has-[.recharts-surface:focus-visible]:ring-2 has-[.recharts-surface:focus-visible]:ring-ring has-[.recharts-surface:focus-visible]:ring-offset-2 has-[.recharts-surface:focus-visible]:ring-offset-card"
      >
        <ComposedChart data={rows} margin={MARGIN} role="img" aria-label={label} tabIndex={0}>
          <XAxis
            dataKey="i"
            ticks={xTicks}
            interval={0}
            tickLine={false}
            axisLine={false}
            height={30}
            tick={xTick}
          />
          <YAxis
            type="number"
            domain={[0, top]}
            allowDataOverflow
            ticks={[0, top]}
            tickLine={false}
            axisLine={false}
            width={40}
            tickSize={0}
            tickMargin={5}
            tick={yTick}
          />
          {edges.slice(0, -1).map((from, band) => (
            <ReferenceArea
              key={band}
              y1={from}
              y2={edges[band + 1]}
              ifOverflow="hidden"
              zIndex={Z.zone}
              shape={(p: { x?: number; y?: number; width?: number; height?: number }) => (
                <rect
                  data-zone={band}
                  x={p.x}
                  y={p.y}
                  width={p.width}
                  height={Math.max(0, p.height ?? 0)}
                  fill={PALETTE.light[band]}
                  fillOpacity={band === 0 ? 0.32 : band === 4 ? 0.1 : 0.16}
                />
              )}
            />
          ))}
          {/* Hairlines at the band boundaries, the plate's engraved rules; the base and the top. */}
          {below.map((t) => (
            <ReferenceLine key={t} y={t} stroke="var(--border)" strokeWidth={1} zIndex={Z.rule} />
          ))}
          <ReferenceLine y={0} stroke="var(--rule-strong)" strokeWidth={1} zIndex={Z.rule} />
          <ReferenceLine y={top} stroke="var(--rule-strong)" strokeWidth={0.75} zIndex={Z.rule} />
          {hasRibbon && (
            <Area
              className="season-ribbon"
              dataKey="range"
              type="linear"
              fill="var(--foreground)"
              fillOpacity={0.14}
              stroke="none"
              isAnimationActive={false}
              activeDot={false}
            />
          )}
          <ReferenceLine
            x={sel}
            stroke="var(--primary)"
            strokeDasharray="2 3"
            strokeWidth={1}
            zIndex={Z.selected}
          />
          <Line
            className="season-line"
            dataKey="pDrawn"
            type="linear"
            stroke="var(--foreground)"
            strokeWidth={1.75}
            strokeLinejoin="round"
            strokeLinecap="round"
            dot={false}
            activeDot={{ r: 3.5, fill: "var(--foreground)", stroke: "var(--card)", strokeWidth: 1.5 }}
            isAnimationActive={false}
          />
          {/* Records: a hairline tick under the baseline for a week with fungal records, a filled
              one where rovellons were among them. */}
          {findsShown.map((f) => (
            <ReferenceDot
              key={`r${f.week}`}
              x={f.week}
              y={0}
              ifOverflow="visible"
              zIndex={Z.mark}
              shape={(p: { cx?: number; cy?: number }) => (
                <rect
                  data-records=""
                  data-finds={f.pres > 0 ? "" : undefined}
                  x={(p.cx ?? 0) - (f.pres > 0 ? 1.5 : 0.5)}
                  y={(p.cy ?? 0) + 3}
                  width={f.pres > 0 ? 3 : 1}
                  height={TICK}
                  fill={f.pres > 0 ? "var(--foreground)" : "var(--rule-strong)"}
                />
              )}
            />
          ))}
          {/* Clipped weeks: a caret on the top edge, pointing up. */}
          {clipped.map((i) => (
            <ReferenceDot
              key={`c${i}`}
              x={i}
              y={top}
              ifOverflow="visible"
              zIndex={Z.mark}
              shape={(p: { cx?: number; cy?: number }) => {
                const cx = p.cx ?? 0;
                const cy = p.cy ?? 0;
                return (
                  <path
                    data-clipped=""
                    d={`M${(cx - 4).toFixed(1)} ${(cy + 1).toFixed(1)}L${cx.toFixed(1)} ${(cy - 5).toFixed(1)}L${(cx + 4).toFixed(1)} ${(cy + 1).toFixed(1)}Z`}
                    fill="var(--foreground)"
                  >
                    <title>{ca.panel.chartAbove}</title>
                  </path>
                );
              }}
            />
          ))}
          <ReferenceDot
            x={sel}
            y={clip(values[sel])}
            ifOverflow="visible"
            zIndex={Z.dot}
            shape={(p: { cx?: number; cy?: number }) => (
              <circle
                data-testid="chart-marker"
                cx={p.cx}
                cy={p.cy}
                r={4.5}
                strokeWidth={2}
                fill="var(--primary)"
                stroke="var(--card)"
              >
                <title>{ca.panel.chartMarker}</title>
              </circle>
            )}
          />
          <ChartTooltip
            isAnimationActive={false}
            cursor={{ stroke: "var(--rule-strong)", strokeWidth: 1 }}
            content={({ active, payload }) =>
              active ? <WeekTip row={payload?.[0]?.payload as WeekRow | undefined} /> : null
            }
          />
        </ComposedChart>
      </ChartContainer>
      {/* The plate's notes: what the ribbon and the ticks are (only those drawn). */}
      {(hasRibbon || findsShown.length > 0) && (
        <figcaption className="flex flex-wrap gap-x-4 gap-y-1 text-[0.8125rem] leading-snug text-muted-foreground">
          {hasRibbon && (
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
