import { useMemo } from "react";
import type { Season } from "@/contract/types";
import { bandOf } from "@/data/decode";
import { cn } from "@/lib/utils";
import { PALETTE } from "@/map/palette";
import { ca } from "@/strings/ca";

// The season's profile (AR opp. 2): one thin column per week, stacked by the share of that
// week's cells inside the area of applicability in each band, at one fixed scale (the full
// height is the whole of that week's in-area forest). Band 0 ("molt baix") is left unfilled, so a
// column's height is the share of the forest in bands 1-4: the season's rise reads as rust
// climbing the strip, the strongest band on the baseline, and a quiet week is an empty slot
// rather than a pale bar (Task 3 review). It lies over the week scrubber's stage line,
// column i above the thumb's position for week i (both inset by the thumb's half width). Every
// cell of cells.json is a shown forest cell, so the shares are of the forest the map shows.

/** Per week, the share (0-1) of its in-area cells in each of the five bands. */
export function seasonProfile(season: Season, thresholdsE4: readonly number[]): number[][] {
  return season.p_e4.map((row, w) => {
    const outside = new Set(season.outside_aoa[w] ?? []);
    const counts = [0, 0, 0, 0, 0];
    let inside = 0;
    row.forEach((v, idx) => {
      if (outside.has(idx) || typeof v !== "number" || !Number.isFinite(v)) return;
      counts[bandOf(v, thresholdsE4 as number[])]++;
      inside++;
    });
    return counts.map((c) => (inside === 0 ? 0 : c / inside));
  });
}

// Drawn in a 100-unit-tall box stretched to the strip's size (preserveAspectRatio none): the
// columns are rectangles, so stretching keeps them exact.
const H = 100;

export interface SeasonProfileProps {
  season: Season;
  thresholdsE4: readonly number[];
  /** Index into season.weeks of the selected week. */
  selected: number;
  className?: string;
}

export default function SeasonProfile({ season, thresholdsE4, selected, className }: SeasonProfileProps) {
  // Computed once per season file, not on every drag render.
  const shares = useMemo(() => seasonProfile(season, thresholdsE4), [season, thresholdsE4]);
  const n = shares.length;
  if (n === 0) return null;
  // Column centres at i/(n-1) of the width (one centred column for a one-week season); each
  // column fills 72% of its slot, so a thin gap of the card shows between weeks.
  const slot = n === 1 ? 1 : 1 / (n - 1);
  const width = Math.min(slot * 0.72, 0.06);
  const centre = (i: number) => (n === 1 ? 0.5 : i / (n - 1));
  const sel = Math.min(Math.max(selected, 0), n - 1);
  return (
    <svg
      role="img"
      aria-label={ca.week.profile(season.season)}
      viewBox={`0 0 1 ${H}`}
      preserveAspectRatio="none"
      className={cn("block h-7 w-full overflow-visible", className)}
    >
      {shares.map((bands, i) => {
        const x = centre(i) - width / 2;
        let y = H;
        return (
          <g key={season.weeks[i]?.week_start ?? i} data-week={i} data-selected={i === sel ? "" : undefined}>
            {[4, 3, 2, 1].map((band) => {
              const h = bands[band] * H;
              if (h <= 0) return null;
              y -= h;
              return (
                <rect
                  key={band}
                  data-band={band}
                  x={x}
                  y={y}
                  width={width}
                  height={h}
                  fill={PALETTE.light[band]}
                  opacity={i === sel ? 1 : 0.85}
                />
              );
            })}
          </g>
        );
      })}
      {/* The selected week: a leaf hairline frame round its column (the chosen object's
          colour), kept one pixel wide whatever the stretch. */}
      <rect
        aria-hidden="true"
        x={centre(sel) - width / 2}
        y={0}
        width={width}
        height={H}
        fill="none"
        stroke="var(--primary)"
        strokeWidth={1.5}
        vectorEffect="non-scaling-stroke"
      />
    </svg>
  );
}
