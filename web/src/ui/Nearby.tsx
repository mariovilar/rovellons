"use client";
import { LocateFixedIcon, XIcon } from "lucide-react";
import { useEffect, useId, useMemo, useRef, useState } from "react";
import { Button } from "@/components/ui/button";
import { Slider } from "@/components/ui/slider";
import type { Cells, Manifest, Season, SeasonDetail } from "@/contract/types";
import { loadCells, loadDetail, loadManifest, loadSeason } from "@/data/bundle";
import { bandOf, cellAt, seasonOf, valueAt, weekIndex } from "@/data/decode";
import { distanceLabel, pushSentences, shareSentence, totalsSentence } from "@/explain/templates";
import { cn } from "@/lib/utils";
import { type LatLng, rankNearby } from "@/nearby/rank";
import { ca } from "@/strings/ca";
import { CellSwatch } from "./CellHex";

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


// The folio's material for a slip over the map: the card surface inside a sepia frame with the
// engraved inner hairline 3 px in (the double rule of the panels), square, no shadow.
const SLIP =
  "pointer-events-auto border border-rule-strong bg-card text-card-foreground shadow-[inset_0_0_0_3px_var(--card),inset_0_0_0_4px_var(--border)]";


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
    // Docked layouts (sheet, side): an overlay on the map column, the buttons' slip at the top and
    // the results at the bottom. Side: the results take at most three quarters of the map column's
    // width and 60% of its height, so the ranked cells stay in view beside them. Float: in flow
    // in the left column, the results filling what the week panel leaves. Phone sheet with
    // results (page.tsx): the results flow at the top of the bottom sheet, and the buttons' slip
    // stays over the map's top-left corner, placed against the page's <main>.
    <div className="pointer-events-none absolute inset-0 z-20 flex flex-col justify-between gap-2 p-2 float:justify-start float:gap-3 float:p-0 nearby-sheet:static nearby-sheet:block nearby-sheet:p-0">
      <div className={cn(SLIP, "flex flex-col gap-1.5 self-start p-2 pb-1.5 nearby-sheet:absolute nearby-sheet:top-2 nearby-sheet:left-2 nearby-sheet:z-20")}>
        <div className="flex flex-wrap gap-1.5 short:gap-1">
          <Button size="overlay" onClick={locate}>
            <LocateFixedIcon data-icon="inline-start" />
            {ca.nearby.button}
          </Button>
          <Button variant="outline" size="overlay" onClick={pick}>
            {ca.nearby.pick}
          </Button>
        </div>
        <p className="px-0.5 text-[0.8125rem] leading-snug text-muted-foreground">{ca.nearby.privacy}</p>
      </div>
      {open && (
        <section
          aria-label={ca.nearby.title}
          className={cn(
            SLIP,
            // The scroll padding keeps a card brought into view clear of the sticky header.
            "flex max-h-[52%] min-h-0 scroll-pt-24 flex-col overflow-y-auto overscroll-contain px-3 pb-1 low:scroll-pt-0",
            "side:max-h-[60%] side:w-[min(22rem,max(75%,16rem))] float:max-h-none",
            // In the phone sheet the sheet is the frame and the scroll area.
            "nearby-sheet:max-h-none nearby-sheet:overflow-visible nearby-sheet:border-0 nearby-sheet:bg-transparent nearby-sheet:px-4 nearby-sheet:shadow-none",
          )}
        >
          {/* The title and radius rows stay put while the results scroll under them (on low screens,
              where the slip is too small to spare them, they scroll with the results). The header
              redraws the slip's inner hairline at its top, which its card fill would hide. */}
          <div className="sticky top-0 z-10 flex shrink-0 flex-col bg-card pt-2 shadow-[inset_0_3px_0_var(--card),inset_0_4px_0_var(--border)] low:static">
            <div className="flex items-center justify-between gap-2">
              <h2 className="text-xl short:text-lg">{ca.nearby.title}</h2>
              <Button variant="ghost" size="icon-overlay" className="-mr-2" onClick={close} aria-label={ca.nearby.close}>
                <XIcon />
              </Button>
            </div>
            <div className="flex items-center gap-3">
              <span id={radiusId} className="shrink-0 text-sm">
                {ca.nearby.radius}
              </span>
              <Slider
                className="h-11 min-w-0 flex-1 short:h-9 float:h-9 max-[23.4rem]:h-9"
                min={RADIUS_MIN}
                max={RADIUS_MAX}
                step={RADIUS_STEP}
                value={[radius]}
                onValueChange={([r]) => setRadius(r)}
                thumbProps={{ "aria-labelledby": radiusId, "aria-valuetext": ca.nearby.km(radius) }}
              />
              <output className="w-12 shrink-0 text-right text-sm lining-nums tabular-nums">{ca.nearby.km(radius)}</output>
            </div>
          </div>
          {status && (
            <p role="status" className="shrink-0 pb-2 text-sm">
              {status}
            </p>
          )}
          {results && results.length > 0 && cells && (
            <>
              {detailNow && (!d || detailBroken) && (
                <p role="alert" className="shrink-0 pb-2 text-sm">
                  {ca.panel.errorDetail}
                </p>
              )}
              {/* The results: a folio list, hairline rules between the entries; the slip scrolls round them when capped. */}
              <ol
                aria-label={ca.nearby.results}
                className="-mx-1 divide-y divide-border border-t border-border"
              >
                {results.map((r, i) => {
                  const cd = cardDetail(r.idx);
                  const pushes = cd ? pushSentences(cd.push, week) : [];
                  const findsTotal = valueAt(cells.finds_total, r.idx);
                  const effortTotal = valueAt(cells.effort_total, r.idx);
                  const band = bandOf(r.pE4, thresholds);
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
                        className="flex w-full flex-col gap-1 px-1 py-2 text-left text-sm leading-snug transition-colors hover:bg-accent motion-reduce:transition-none"
                      >
                        <span className="flex items-center gap-2">
                          {/* The rank in the serif's lining figures: the number drawn on the map. */}
                          <span className="font-display text-xl leading-none lining-nums">{ca.nearby.rank(i + 1)}</span>
                          <CellSwatch band={band} className="size-4 shrink-0" />
                          <span className="font-display text-lg leading-tight">{ca.bands[band]}</span>
                          <span className="ml-auto whitespace-nowrap text-muted-foreground lining-nums tabular-nums">
                            {distanceLabel(r.distanceKm)}
                          </span>
                        </span>
                        {cd && <span className="block">{shareSentence(r.pE4, cd.lo, cd.hi)}</span>}
                        {pushes.length > 0 && (
                          <span className="block text-[0.8125rem] leading-tight">
                            {pushes.map((s) => (
                              <span key={s} className="block">
                                {s}
                              </span>
                            ))}
                          </span>
                        )}
                        {findsTotal !== undefined && effortTotal !== undefined && (
                          <span className="block text-[0.8125rem] leading-tight text-muted-foreground">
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
