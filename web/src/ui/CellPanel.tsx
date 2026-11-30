"use client";
import { XIcon } from "lucide-react";
import dynamic from "next/dynamic";
import { useEffect, useState } from "react";
import { Button } from "@/components/ui/button";
import { Separator } from "@/components/ui/separator";
import type { Cells, Manifest, Season, SeasonDetail } from "@/contract/types";
import { loadCells, loadDetail, loadManifest, loadSeason } from "@/data/bundle";
import {
  bandOf,
  cellAt,
  findsByCell,
  outsideSet,
  seasonOf,
  valueAt,
  weekIndex,
} from "@/data/decode";
import { findsSentence, pushSentences, shareSentence, totalsSentence } from "@/explain/templates";
import { cn } from "@/lib/utils";
import { ca } from "@/strings/ca";
import { CellSwatch } from "./CellHex";

// The season chart brings Recharts, so it loads with the first open panel, not with the map page.
// Until it arrives, an empty box of the chart's size (full width x 200 px) keeps the panel still.
const SeasonChart = dynamic(() => import("./SeasonChart"), {
  ssr: false,
  loading: () => <div aria-hidden="true" data-chart-placeholder="" className="h-[200px] w-full" />,
});

export interface CellPanelProps {
  idx: number;
  week: string;
  onClose: () => void;
}

type Base = { manifest: Manifest; cells: Cells; season: Season };
// Results are keyed by what they were loaded for, so a stale one is never shown for a new cell
// or season; moving to another week of the same season keeps the loaded data.
type BaseResult = { season: number; data: Base | null };
type DetailResult = { season: number; data: SeasonDetail | null };

export default function CellPanel({ idx, week, onClose }: CellPanelProps) {
  const seasonYear = seasonOf(week);
  const [base, setBase] = useState<BaseResult | null>(null);
  const [detail, setDetail] = useState<DetailResult | null>(null);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);

  useEffect(() => {
    let cancelled = false;
    Promise.all([loadManifest(), loadCells(), loadSeason(seasonYear)]).then(
      ([manifest, cells, season]) => {
        if (!cancelled) setBase({ season: seasonYear, data: { manifest, cells, season } });
      },
      () => {
        if (!cancelled) setBase({ season: seasonYear, data: null });
      },
    );
    return () => {
      cancelled = true;
    };
  }, [seasonYear]);

  // The detail file loads when the panel opens (memoised in the data layer).
  useEffect(() => {
    let cancelled = false;
    loadDetail(seasonYear).then(
      (data) => {
        if (!cancelled) setDetail({ season: seasonYear, data });
      },
      () => {
        if (!cancelled) setDetail({ season: seasonYear, data: null });
      },
    );
    return () => {
      cancelled = true;
    };
  }, [seasonYear]);

  const baseData = base && base.season === seasonYear ? base.data : undefined;
  const baseFailed = base !== null && base.season === seasonYear && base.data === null;
  const detailNow = detail && detail.season === seasonYear ? detail : null;

  let body: React.ReactNode = null;
  let heading: React.ReactNode = null;
  if (baseFailed) {
    body = <p role="alert">{ca.panel.errorSeason}</p>;
  } else if (!baseData) {
    body = <p role="status">{ca.panel.loadingDetail}</p>;
  } else {
    const { manifest, cells, season } = baseData;
    const wi = weekIndex(season, week);
    // A season file without this week or this cell's column gets the same readable error.
    const pE4 = wi < 0 ? undefined : cellAt(season.p_e4, wi, idx);
    if (pE4 === undefined) {
      body = <p role="alert">{ca.panel.errorSeason}</p>;
    } else {
      const outside = outsideSet(season, wi).has(idx);
      const band = bandOf(pE4, manifest.band_thresholds_e4);
      const bandName = outside ? ca.legend.outside : ca.bands[band];
      const f = findsByCell(season, wi).get(idx);
      // Same rule as the map's labels: this week's finds only before the latest week.
      const showWeekFinds = week < manifest.latest_week;
      const d = detailNow?.data;
      // A detail file without this week or cell counts as a failed one.
      const push = d ? cellAt(d.push, wi, idx) : undefined;
      const lo = d ? cellAt(d.lo_e4, wi, idx) : undefined;
      const hi = d ? cellAt(d.hi_e4, wi, idx) : undefined;
      const detailOk = push !== undefined && lo !== undefined && hi !== undefined;
      const pushes = detailOk ? pushSentences(push, week) : [];
      const chart = season.p_e4.map((row) => valueAt(row, idx));
      // The season's interval for the ribbon: only when every week of it is in the detail file.
      const loAll = d ? season.p_e4.map((_, w) => cellAt(d.lo_e4, w, idx)) : [];
      const hiAll = d ? season.p_e4.map((_, w) => cellAt(d.hi_e4, w, idx)) : [];
      const ribbonOk = d !== undefined && [...loAll, ...hiAll].every((v) => v !== undefined);
      // Weeks with records in this cell, past weeks only (the map's rule for its labels).
      const findsWeeks = season.finds
        .filter(([w, cell]) => cell === idx && season.weeks[w] && season.weeks[w].week_start < manifest.latest_week)
        .map(([w, , pres, bg]) => ({ week: w, pres, bg }));
      const findsTotal = valueAt(cells.finds_total, idx);
      const effortTotal = valueAt(cells.effort_total, idx);
      // The verdict is the panel's heading: the cell as the map draws it, its band in the serif.
      heading = (
        <h2 className="flex items-center gap-2.5 pt-1 text-[1.75rem] leading-tight">
          <CellSwatch band={band} outside={outside} className="size-7 shrink-0" />
          <span>{bandName}</span>
        </h2>
      );
      body = (
        <>
          <div className="flex flex-col gap-1.5">
            {outside && <p className="font-medium">{ca.outsideAoa}</p>}
            {detailOk ? (
              <p>{shareSentence(pE4, lo, hi)}</p>
            ) : detailNow ? (
              <p role="alert">{ca.panel.errorDetail}</p>
            ) : (
              <p role="status">{ca.panel.loadingDetail}</p>
            )}
          </div>
          {pushes.length > 0 && (
            <>
              <Separator />
              <div className="flex flex-col gap-1.5">
                <h3 className="text-lg">{ca.panel.pushTitle}</h3>
                <ul className="flex list-disc flex-col gap-1 pl-5 marker:text-rule-strong">
                  {pushes.map((s) => (
                    <li key={s}>{s}</li>
                  ))}
                </ul>
              </div>
            </>
          )}
          {showWeekFinds && <p>{findsSentence(f?.pres ?? 0, f?.bg ?? 0)}</p>}
          {chart.every((v) => v !== undefined) && chart.length === season.weeks.length && (
            <>
              <Separator />
              <div className="flex flex-col gap-1.5">
                <h3 className="text-lg">{ca.panel.chartTitle}</h3>
                <SeasonChart
                  season={season.season}
                  weeks={season.weeks.map((w) => w.week_start)}
                  values={chart as number[]}
                  lo={ribbonOk ? (loAll as number[]) : undefined}
                  hi={ribbonOk ? (hiAll as number[]) : undefined}
                  thresholdsE4={manifest.band_thresholds_e4}
                  findsWeeks={findsWeeks}
                  selected={wi}
                />
              </div>
            </>
          )}
          {findsTotal !== undefined && effortTotal !== undefined && (
            <p className="text-sm text-muted-foreground">{totalsSentence(findsTotal, effortTotal)}</p>
          )}
        </>
      );
    }
  }

  // The folio's material: the card surface with the engraved double rule on its inner edge (top
  // on phones, left from md), no shadow.
  return (
    <aside
      aria-label={ca.panel.title}
      className={cn(
        "absolute inset-x-0 bottom-0 z-20 max-h-[65%] overflow-y-auto overscroll-contain bg-card px-4 pt-3 pb-[max(1rem,env(safe-area-inset-bottom))] text-[0.9375rem] leading-normal text-card-foreground",
        "border-t border-rule-strong shadow-[inset_0_3px_0_var(--card),inset_0_4px_0_var(--border)]",
        "md:inset-x-auto md:top-0 md:right-0 md:bottom-0 md:max-h-none md:w-96 md:border-t-0 md:border-l md:px-5 md:pt-4",
        "md:shadow-[inset_3px_0_0_var(--card),inset_4px_0_0_var(--border)]",
      )}
    >
      {/* No label over the verdict (it would read as an eyebrow): the panel is named by its
          aria-label, and until the cell has loaded the heading is that name, for screen readers. */}
      <div className="flex items-start justify-between gap-2">
        {heading ?? <h2 className="sr-only">{ca.panel.title}</h2>}
        <Button variant="ghost" size="icon" className="-mr-2.5 ml-auto" onClick={onClose} aria-label={ca.panel.close}>
          <XIcon />
        </Button>
      </div>
      <div className="mt-1 flex flex-col gap-3">{body}</div>
    </aside>
  );
}
