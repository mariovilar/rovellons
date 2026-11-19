"use client";
import { useEffect, useState } from "react";
import type { Cells, Manifest, Season, SeasonDetail } from "@/contract/types";
import { loadCells, loadDetail, loadManifest, loadSeason } from "@/data/bundle";
import { bandOf, findsByCell, outsideSet, seasonOf, weekIndex } from "@/data/decode";
import { findsSentence, pushSentences, shareSentence, totalsSentence } from "@/explain/templates";
import { ca } from "@/strings/ca";
import SeasonChart from "./SeasonChart";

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
  if (baseFailed) {
    body = <p role="alert">{ca.panel.errorSeason}</p>;
  } else if (!baseData) {
    body = <p role="status">{ca.panel.loadingDetail}</p>;
  } else {
    const { manifest, cells, season } = baseData;
    const wi = weekIndex(season, week);
    if (wi < 0) {
      body = <p role="alert">{ca.panel.errorSeason}</p>;
    } else {
      const pE4 = season.p_e4[wi][idx];
      const outside = outsideSet(season, wi).has(idx);
      const bandName = outside
        ? ca.legend.outside
        : ca.bands[bandOf(pE4, manifest.band_thresholds_e4)];
      const f = findsByCell(season, wi).get(idx);
      // Same rule as the map's labels: this week's finds only before the latest week.
      const showWeekFinds = week < manifest.latest_week;
      const d = detailNow?.data;
      const pushes = d ? pushSentences(d.push[wi][idx], week) : [];
      body = (
        <>
          {outside && <p className="font-medium">{ca.outsideAoa}</p>}
          <p className="text-lg font-semibold">{bandName}</p>
          {d ? (
            <p>{shareSentence(pE4, d.lo_e4[wi][idx], d.hi_e4[wi][idx])}</p>
          ) : detailNow ? (
            <p role="alert">{ca.panel.errorDetail}</p>
          ) : (
            <p role="status">{ca.panel.loadingDetail}</p>
          )}
          {pushes.length > 0 && (
            <div>
              <h3 className="font-medium">{ca.panel.pushTitle}</h3>
              <ul className="list-disc pl-5">
                {pushes.map((s) => (
                  <li key={s}>{s}</li>
                ))}
              </ul>
            </div>
          )}
          {showWeekFinds && <p>{findsSentence(f?.pres ?? 0, f?.bg ?? 0)}</p>}
          <div>
            <h3 className="font-medium">{ca.panel.chartTitle}</h3>
            <SeasonChart
              season={season.season}
              weeks={season.weeks.map((w) => w.week_start)}
              values={season.p_e4.map((row) => row[idx])}
              selected={wi}
            />
          </div>
          <p>{totalsSentence(cells.finds_total[idx], cells.effort_total[idx])}</p>
        </>
      );
    }
  }

  return (
    <aside
      aria-label={ca.panel.title}
      className="absolute inset-x-0 bottom-0 z-20 max-h-[65%] overflow-y-auto rounded-t-lg border-t bg-white p-3 text-sm text-neutral-900 shadow-lg dark:bg-neutral-900 dark:text-neutral-100 md:inset-x-auto md:bottom-0 md:right-0 md:top-0 md:max-h-none md:w-96 md:rounded-none md:border-l md:border-t-0"
    >
      <div className="flex items-start justify-between gap-2">
        <h2 className="text-base font-semibold">{ca.panel.title}</h2>
        <button
          type="button"
          onClick={onClose}
          aria-label={ca.panel.close}
          className="-mr-1 -mt-1 h-9 w-9 shrink-0 rounded text-xl leading-none hover:bg-neutral-100 dark:hover:bg-neutral-800"
        >
          <span aria-hidden="true">×</span>
        </button>
      </div>
      <div className="mt-2 flex flex-col gap-3">{body}</div>
    </aside>
  );
}
