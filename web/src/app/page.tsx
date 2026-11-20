"use client";
import { useCallback, useEffect, useRef, useState } from "react";
import { Skeleton } from "@/components/ui/skeleton";
import type { Manifest, Season, Week } from "@/contract/types";
import { loadManifest, loadSeason } from "@/data/bundle";
import { seasonOf, weekIndex, weekList } from "@/data/decode";
import { parseWeekParam, withWeekParam } from "@/data/weekParam";
import { cn } from "@/lib/utils";
import MapLoader from "@/map/MapLoader";
import { MD_QUERY, mapPadding } from "@/map/view";
import type { LatLng } from "@/nearby/rank";
import { ca } from "@/strings/ca";
import CellPanel from "@/ui/CellPanel";
import FolioFrame from "@/ui/FolioFrame";
import Legend from "@/ui/Legend";
import Nearby from "@/ui/Nearby";
import StatusBar from "@/ui/StatusBar";
import WeekSlider from "@/ui/WeekSlider";

// `week` is the page's single selected week: the map, the URL (?w=), the cell panel and
// "a prop meu" all follow it.
type State =
  | { kind: "loading" }
  | { kind: "error" }
  | { kind: "ready"; manifest: Manifest; weeks: string[]; week: string };

const NO_HIGHLIGHT: number[] = [];

export default function Home() {
  const [state, setState] = useState<State>({ kind: "loading" });
  // The season file of the selected week (the memoised one MapView also loads), for its labels.
  const [labelSeason, setLabelSeason] = useState<Season | null>(null);

  useEffect(() => {
    let cancelled = false;
    loadManifest().then(
      (manifest) => {
        if (cancelled) return;
        const weeks = weekList(manifest);
        // Read once: a ?w= outside the bundle or malformed snaps to a valid week.
        const raw = new URLSearchParams(window.location.search).get("w");
        setState({ kind: "ready", manifest, weeks, week: parseWeekParam(raw, weeks) });
      },
      () => {
        if (!cancelled) setState({ kind: "error" });
      },
    );
    return () => {
      cancelled = true;
    };
  }, []);

  // The cell whose panel is open; the panel follows the selected week.
  const [selectedCell, setSelectedCell] = useState<number | null>(null);
  // The cell the map should centre on: set by a "a prop meu" card, cleared when the panel
  // closes or a cell is tapped, so that a later card re-centres even on the same cell.
  const [focus, setFocus] = useState<number | null>(null);
  const closePanel = useCallback(() => {
    setSelectedCell(null);
    setFocus(null);
  }, []);
  const onCellClick = useCallback((idx: number) => {
    setSelectedCell(idx);
    setFocus(null);
  }, []);
  const onNearbySelect = useCallback((idx: number) => {
    setSelectedCell(idx);
    setFocus(idx);
  }, []);

  // "A prop meu": while it waits for a point, every map tap goes to it (as tapPoint) instead
  // of opening a cell. The tap is held in React state only.
  const [waitingForTap, setWaitingForTap] = useState(false);
  const [tapPoint, setTapPoint] = useState<LatLng | null>(null);
  const onMapClick = useCallback((p: LatLng) => setTapPoint(p), []);
  // "Oblida el punt": closing "a prop meu" also drops the page's copy of the tap.
  const onNearbyClose = useCallback(() => setTapPoint(null), []);
  const [nearbyCells, setNearbyCells] = useState<number[]>(NO_HIGHLIGHT);

  // Phones: whether the key shows its notes (from md it always does).
  const [keyOpen, setKeyOpen] = useState(false);
  // The week panel, measured when the map starts so Catalonia opens clear of it (view.ts).
  const panelRef = useRef<HTMLElement>(null);
  // Only a floating panel (from md) covers the map; the phone sheet sits below it.
  const padding = useCallback((width: number, height: number) => {
    const r = panelRef.current?.getBoundingClientRect();
    const floating = r && typeof window.matchMedia === "function" && window.matchMedia(MD_QUERY).matches;
    return mapPadding(width, height, floating ? { width: r.width, height: r.height } : null);
  }, []);

  const week = state.kind === "ready" ? state.week : null;
  const season = week === null ? null : seasonOf(week);

  // The URL always shows the selected week, also right after snapping an incoming value.
  useEffect(() => {
    if (week === null) return;
    const { pathname, search, hash } = window.location;
    const url = pathname + withWeekParam(search, week) + hash;
    window.history.replaceState(window.history.state, "", url);
  }, [week]);

  useEffect(() => {
    if (season === null) return;
    let cancelled = false;
    loadSeason(season).then(
      (s) => {
        if (!cancelled) setLabelSeason(s);
      },
      // MapView shows the season error; the badge keeps its placeholder.
      () => {},
    );
    return () => {
      cancelled = true;
    };
  }, [season]);

  const setWeek = useCallback((w: string) => {
    setState((s) => (s.kind === "ready" ? { ...s, week: w } : s));
  }, []);

  const labelOf = useCallback(
    (w: string): Week | undefined => {
      if (!labelSeason || labelSeason.season !== seasonOf(w)) return undefined;
      const i = weekIndex(labelSeason, w);
      return i < 0 ? undefined : labelSeason.weeks[i];
    },
    [labelSeason],
  );

  if (state.kind === "error") {
    return (
      <main className="mx-auto flex w-full max-w-[65ch] flex-col gap-3 px-4 py-10">
        <h1>{ca.site.name}</h1>
        <p role="alert" className="font-display text-lg">
          {ca.errors.bundle}
        </p>
      </main>
    );
  }

  // Layout (the direction contract's first viewport): the map is full-bleed and the folio frames
  // only the controls. From md, one framed plate floats over the map's bottom-left corner, under
  // the "a prop meu" column; below md, the same panel is a sheet under the map with the week
  // controls last, in thumb reach. One grid: on phones the column wrapper is `display: contents`,
  // so "a prop meu" overlays the map cell and the panel takes the second row.
  return (
    <main
      data-cell={selectedCell === null ? undefined : "open"}
      className="group/map grid h-[calc(100dvh-var(--header-h))] grid-cols-1 grid-rows-[minmax(0,1fr)_auto] overflow-hidden md:grid-rows-[minmax(0,1fr)]"
    >
      <div className="relative col-start-1 row-start-1 min-h-0 bg-basemap">
        {state.kind === "ready" && (
          <MapLoader
            week={state.week}
            onCellClick={onCellClick}
            selected={selectedCell}
            ranked={nearbyCells}
            focus={focus}
            onMapClick={waitingForTap ? onMapClick : undefined}
            padding={padding}
          />
        )}
      </div>
      {/* From md the column is bounded by the map's height: "a prop meu" keeps its buttons on
          top, the panel sits at the bottom, and whatever does not fit scrolls inside them (the
          key between the panel's pinned heading and controls, the results inside "a prop meu"). */}
      <div className="contents md:pointer-events-none md:relative md:z-20 md:col-start-1 md:row-start-1 md:m-4 md:flex md:min-h-0 md:w-[26rem] md:flex-col md:gap-3 md:justify-self-start">
        {state.kind === "ready" && (
          // Phones: hidden (not unmounted) while the cell panel's sheet is open. From md the
          // "a prop meu" box is in flow (static) so the column can share its height.
          <div
            className={cn(
              "pointer-events-none relative z-20 col-start-1 row-start-1 min-h-0",
              "md:z-auto md:flex md:flex-initial md:flex-col md:[&>div]:static md:[&>div]:min-h-0",
              selectedCell !== null && "max-md:hidden",
            )}
          >
            <Nearby
              week={state.week}
              onSelect={onNearbySelect}
              tapPoint={tapPoint}
              onWaitingChange={setWaitingForTap}
              onResults={setNearbyCells}
              onClose={onNearbyClose}
            />
          </div>
        )}
        <section
          ref={panelRef}
          data-map-panel=""
          className={cn(
            "pointer-events-auto relative z-20 col-start-1 row-start-2 flex min-h-0 flex-col md:mt-auto",
            // Phones: a sheet under the map, topped by the header's engraved double rule, at most
            // 55% of the screen (45% on a landscape phone) so the map keeps the rest; the key
            // scrolls inside it if needed.
            "max-md:max-h-[55dvh] max-md:border-t max-md:border-rule-strong max-md:bg-card short:max-md:max-h-[45dvh]",
            "max-md:shadow-[inset_0_3px_0_var(--card),inset_0_4px_0_var(--border)]",
          )}
        >
          {/* The folio's engraved frame from md, passing the column's height limit down; on
              phones its boxes step aside (contents). */}
          <FolioFrame className="flex min-h-0 flex-col bg-card max-md:contents max-md:[&>div]:contents max-md:[&>svg]:hidden md:[&>div]:flex md:[&>div]:min-h-0 md:[&>div]:flex-col">
            <div className="flex min-h-0 flex-col gap-3 px-4 pt-4 pb-[max(0.75rem,env(safe-area-inset-bottom))] short:gap-2 short:pt-3 md:px-5 md:pt-4 md:pb-4">
              {state.kind === "ready" ? (
                <>
                  <WeekSlider
                    weeks={state.weeks}
                    seasons={state.manifest.seasons}
                    value={state.week}
                    onChange={setWeek}
                    labelOf={labelOf}
                  >
                    <Legend
                      thresholdsE4={state.manifest.band_thresholds_e4}
                      expanded={keyOpen}
                      onExpandedChange={setKeyOpen}
                    />
                  </WeekSlider>
                  <StatusBar manifest={state.manifest} compact={!keyOpen} />
                </>
              ) : (
                <PanelSkeleton />
              )}
            </div>
          </FolioFrame>
        </section>
      </div>
      {/* The cell panel: on phones a sheet over 65% of the whole page below the header (the week
          sheet included), so it never shrinks to the map's leftover height; from md the right
          column over the map. The wrapper lets every tap outside the panel reach the map. */}
      {state.kind === "ready" && selectedCell !== null && (
        <div className="pointer-events-none relative z-30 col-start-1 row-span-2 row-start-1 min-h-0 md:row-span-1 [&>aside]:pointer-events-auto">
          <CellPanel idx={selectedCell} week={state.week} onClose={closePanel} />
        </div>
      )}
    </main>
  );
}

// Loading (AR P3-2): the panel's shape in quiet blocks over the basemap's colour, and one status
// line for screen readers.
function PanelSkeleton() {
  return (
    <>
      {/* The week heading takes the h1 once the data is in; until then the site's name. */}
      <h1 className="sr-only">{ca.site.name}</h1>
      <p role="status" className="sr-only">
        {ca.map.loading}
      </p>
      <div aria-hidden="true" className="flex flex-col gap-3">
        <Skeleton className="h-8 w-60 max-w-full rounded-sm bg-muted" />
        <Skeleton className="h-4 w-44 rounded-sm bg-muted" />
        <Skeleton className="h-4 w-32 rounded-sm bg-muted" />
        <div className="grid grid-cols-5 gap-1.5 md:gap-2">
          {[0, 1, 2, 3, 4].map((i) => (
            <Skeleton key={i} className="aspect-[5/6] rounded-none rounded-t-full bg-muted md:aspect-[4/5]" />
          ))}
        </div>
        <Skeleton className="h-11 w-full rounded-sm bg-muted md:h-9" />
      </div>
    </>
  );
}
