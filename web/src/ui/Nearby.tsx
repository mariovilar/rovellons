"use client";
import { useEffect, useId, useMemo, useRef, useState } from "react";
import type { Cells, Manifest, Season, SeasonDetail } from "@/contract/types";
import { loadCells, loadDetail, loadManifest, loadSeason } from "@/data/bundle";
import { bandOf, cellAt, seasonOf, valueAt, weekIndex } from "@/data/decode";
import { distanceLabel, pushSentences, shareSentence, totalsSentence } from "@/explain/templates";
import { type LatLng, rankNearby } from "@/nearby/rank";
import { ca } from "@/strings/ca";

// The point lives only in this component's state: never in the URL, storage, logs or a request.
// The ranking runs locally over the loaded bundle.

export interface NearbyProps {
  week: string;
  onSelect: (idx: number) => void;
  /** The page's latest map tap; a new value sets the point only while a tap is awaited. */
  tapPoint?: LatLng | null;
  /** True while the next map tap should set the point. */
  onWaitingChange?: (waiting: boolean) => void;
  /** Cell indexes of the current results, in rank order (empty when there are none). */
  onResults?: (idxs: number[]) => void;
  /** Called when the feature is closed, so the page forgets its tap point too. */
  onClose?: () => void;
}

// idle: closed. locating: waiting for the browser. denied: no location, waiting for a tap.
// picking: the user chose to tap a point. ready: a point is set.
type Mode = "idle" | "locating" | "denied" | "picking" | "ready";

type Base = { manifest: Manifest; cells: Cells; season: Season };
// Keyed by season year, so a stale file is never used for another season.
type BaseResult = { season: number; data: Base | null };
type DetailResult = { season: number; data: SeasonDetail | null };

const RADIUS_MIN = 5;
const RADIUS_MAX = 50;
const RADIUS_STEP = 5;
const RADIUS_DEFAULT = 15;
const NO_RESULTS: number[] = [];

const BUTTON =
  "h-9 shrink-0 rounded border px-2 text-sm font-medium whitespace-nowrap focus-visible:outline-2 focus-visible:outline-offset-2";
const PRIMARY = `${BUTTON} border-blue-800 bg-blue-800 text-white hover:bg-blue-900 dark:border-blue-300 dark:bg-blue-300 dark:text-neutral-950 dark:hover:bg-blue-200`;
const SECONDARY = `${BUTTON} border-neutral-400 bg-white text-neutral-900 hover:bg-neutral-100 dark:border-neutral-500 dark:bg-neutral-900 dark:text-neutral-100 dark:hover:bg-neutral-800`;

export default function Nearby({
  week,
  onSelect,
  tapPoint = null,
  onWaitingChange,
  onResults,
  onClose,
}: NearbyProps) {
  const radiusId = useId();
  const [mode, setMode] = useState<Mode>("idle");
  const [point, setPoint] = useState<LatLng | null>(null);
  const [radius, setRadius] = useState(RADIUS_DEFAULT);
  const [base, setBase] = useState<BaseResult | null>(null);
  const [detail, setDetail] = useState<DetailResult | null>(null);
  // Each request bumps this, so a late geolocation answer cannot override a newer choice.
  const request = useRef(0);
  const open = mode !== "idle";
  const waiting = mode === "denied" || mode === "picking";
  const seasonYear = seasonOf(week);

  // A new tap from the page sets the point only while one is awaited; an old tap value that
  // is still in the props is never reused (adjusting state on a prop change, during render).
  // No geolocation request is pending while waiting: "denied" follows its answer, and pick()
  // has already made any pending one stale.
  const [seenTap, setSeenTap] = useState(tapPoint);
  if (tapPoint !== seenTap) {
    setSeenTap(tapPoint);
    if (waiting && tapPoint) {
      setPoint(tapPoint);
      setMode("ready");
    }
  }

  useEffect(() => {
    onWaitingChange?.(waiting);
  }, [waiting, onWaitingChange]);

  // The bundle files load once the feature is opened (memoised in the data layer).
  useEffect(() => {
    if (!open) return;
    let cancelled = false;
    Promise.all([loadManifest(), loadCells(), loadSeason(seasonYear)]).then(
      ([manifest, cells, season]) => {
        if (!cancelled) setBase({ season: seasonYear, data: { manifest, cells, season } });
      },
      () => {
        if (!cancelled) setBase({ season: seasonYear, data: null });
      },
    );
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
  }, [open, seasonYear]);

  const baseNow = base && base.season === seasonYear ? base : null;
  const detailNow = detail && detail.season === seasonYear ? detail : null;
  const wi = baseNow?.data ? weekIndex(baseNow.data.season, week) : -1;

  const results = useMemo(() => {
    if (!point || !baseNow?.data || wi < 0) return null;
    return rankNearby(point, radius, baseNow.data.cells, baseNow.data.season, wi);
  }, [point, radius, baseNow, wi]);

  const resultIdxs = useMemo(
    () => (results && results.length > 0 ? results.map((r) => r.idx) : NO_RESULTS),
    [results],
  );
  useEffect(() => {
    onResults?.(resultIdxs);
  }, [resultIdxs, onResults]);

  const locate = () => {
    const id = ++request.current;
    const geo = typeof navigator === "undefined" ? undefined : navigator.geolocation;
    if (!geo) {
      setMode("denied");
      return;
    }
    setMode("locating");
    geo.getCurrentPosition(
      (pos) => {
        if (id !== request.current) return;
        setPoint({ lat: pos.coords.latitude, lng: pos.coords.longitude });
        setMode("ready");
      },
      () => {
        if (id === request.current) setMode("denied");
      },
      { enableHighAccuracy: false, timeout: 10_000, maximumAge: 60_000 },
    );
  };

  const pick = () => {
    request.current++;
    setMode("picking");
  };

  const close = () => {
    request.current++;
    setPoint(null);
    setMode("idle");
    onClose?.();
  };

  let status: React.ReactNode = null;
  if (mode === "locating") status = ca.nearby.locating;
  else if (mode === "denied") status = ca.nearby.fallback;
  else if (mode === "picking") status = ca.nearby.pickHint;
  else if (point && baseNow && (!baseNow.data || wi < 0)) status = ca.errors.season;
  else if (point && !results) status = ca.nearby.loading;
  else if (results && results.length === 0) status = ca.nearby.empty;

  const thresholds = baseNow?.data?.manifest.band_thresholds_e4 ?? [];
  const cells = baseNow?.data?.cells;
  const d = detailNow?.data;
  // A card's detail: undefined when the file lacks this week or cell (it counts as failed).
  const cardDetail = (idx: number) => {
    if (!d) return undefined;
    const push = cellAt(d.push, wi, idx);
    const lo = cellAt(d.lo_e4, wi, idx);
    const hi = cellAt(d.hi_e4, wi, idx);
    return push === undefined || lo === undefined || hi === undefined
      ? undefined
      : { push, lo, hi };
  };
  const detailBroken = results !== null && results.some((r) => d && !cardDetail(r.idx));

  return (
    <div className="pointer-events-none absolute inset-0 z-20 flex flex-col justify-between gap-2 md:right-auto md:w-80 md:justify-start md:p-2">
      <div className="pointer-events-auto m-2 flex flex-col gap-1 self-start rounded bg-white/95 p-1.5 text-neutral-900 shadow dark:bg-neutral-900/95 dark:text-neutral-100 md:m-0">
        <div className="flex flex-wrap gap-1">
          <button type="button" onClick={locate} className={PRIMARY}>
            {ca.nearby.button}
          </button>
          <button type="button" onClick={pick} className={SECONDARY}>
            {ca.nearby.pick}
          </button>
        </div>
        <p className="text-xs">{ca.nearby.privacy}</p>
      </div>
      {open && (
        <section
          aria-label={ca.nearby.title}
          className="pointer-events-auto max-h-[60%] min-h-0 overflow-y-auto rounded-t-lg border-t bg-white p-3 text-sm text-neutral-900 shadow-lg dark:bg-neutral-900 dark:text-neutral-100 md:max-h-none md:rounded-lg md:border"
        >
          <div className="flex items-start justify-between gap-2">
            <h2 className="text-base font-semibold">{ca.nearby.title}</h2>
            <button
              type="button"
              onClick={close}
              aria-label={ca.nearby.close}
              className="-mr-1 -mt-1 h-9 w-9 shrink-0 rounded text-xl leading-none hover:bg-neutral-100 dark:hover:bg-neutral-800"
            >
              <span aria-hidden="true">×</span>
            </button>
          </div>
          <div className="mt-1 flex items-center gap-2">
            <label htmlFor={radiusId} className="shrink-0 text-xs font-medium">
              {ca.nearby.radius}
            </label>
            <input
              id={radiusId}
              type="range"
              min={RADIUS_MIN}
              max={RADIUS_MAX}
              step={RADIUS_STEP}
              value={radius}
              aria-valuetext={ca.nearby.km(radius)}
              onChange={(e) => setRadius(Number(e.target.value))}
              className="h-9 min-w-0 flex-1 accent-blue-700 dark:accent-blue-400"
            />
            <output htmlFor={radiusId} className="w-12 shrink-0 text-right tabular-nums">
              {ca.nearby.km(radius)}
            </output>
          </div>
          {status && (
            <p role="status" className="mt-2">
              {status}
            </p>
          )}
          {results && results.length > 0 && cells && (
            <>
              {detailNow && (!d || detailBroken) && (
                <p role="alert" className="mt-2">
                  {ca.panel.errorDetail}
                </p>
              )}
              <ol aria-label={ca.nearby.results} className="mt-2 flex flex-col gap-2">
                {results.map((r, i) => {
                  const cd = cardDetail(r.idx);
                  const pushes = cd ? pushSentences(cd.push, week) : [];
                  const findsTotal = valueAt(cells.finds_total, r.idx);
                  const effortTotal = valueAt(cells.effort_total, r.idx);
                  return (
                    <li key={r.idx}>
                      <button
                        type="button"
                        onClick={() => {
                          // Choosing a card ends a pending "choose a point", so the next map
                          // tap opens a cell again.
                          if (waiting) setMode("ready");
                          onSelect(r.idx);
                        }}
                        className="w-full rounded border border-neutral-300 p-2 text-left hover:bg-neutral-50 focus-visible:outline-2 focus-visible:outline-offset-2 dark:border-neutral-600 dark:hover:bg-neutral-800"
                      >
                        <span className="flex items-baseline gap-2">
                          <span className="font-semibold tabular-nums">{ca.nearby.rank(i + 1)}</span>
                          <span className="font-semibold">
                            {ca.bands[bandOf(r.pE4, thresholds)]}
                          </span>
                          <span className="ml-auto whitespace-nowrap text-xs tabular-nums">
                            {distanceLabel(r.distanceKm)}
                          </span>
                        </span>
                        {cd && (
                          <span className="mt-1 block">{shareSentence(r.pE4, cd.lo, cd.hi)}</span>
                        )}
                        {pushes.map((s) => (
                          <span key={s} className="mt-1 block text-xs">
                            {s}
                          </span>
                        ))}
                        {findsTotal !== undefined && effortTotal !== undefined && (
                          <span className="mt-1 block text-xs text-neutral-700 dark:text-neutral-300">
                            {totalsSentence(findsTotal, effortTotal)}
                          </span>
                        )}
                      </button>
                    </li>
                  );
                })}
              </ol>
            </>
          )}
        </section>
      )}
    </div>
  );
}
