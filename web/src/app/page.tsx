"use client";
import { useCallback, useEffect, useId, useRef, useState } from "react";
import { Skeleton } from "@/components/ui/skeleton";
import type { Manifest, Season, Week } from "@/contract/types";
import { loadManifest, loadSeason } from "@/data/bundle";
import { seasonOf, weekIndex, weekList } from "@/data/decode";
import { parseWeekParam, withWeekParam } from "@/data/weekParam";
import { cn } from "@/lib/utils";
import MapLoader from "@/map/MapLoader";
import { FLOAT_QUERY, mapPadding } from "@/map/view";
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
  // The key is drawn in two parts (plates, notes); the phone toggle in either controls the notes.
  const keyNotesId = useId();
  // The week panel, measured when the map starts so Catalonia opens clear of it (view.ts).
  const panelRef = useRef<HTMLElement>(null);
  // Only a floating panel covers the map; the docked sheet and side column sit beside it.
  const padding = useCallback((width: number, height: number) => {
    const r = panelRef.current?.getBoundingClientRect();
    const floating = r && typeof window.matchMedia === "function" && window.matchMedia(FLOAT_QUERY).matches;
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
  // only the controls. Three layouts (globals.css variants), one grid:
  // - float (md, taller than 45rem): one framed plate floats over the map's bottom-left corner,
  //   under "a prop meu" in the same column;
  // - sheet (phones upright): the panel is a sheet under the map, the week controls last, in
  //   thumb reach; the column wrapper is `display: contents`, so "a prop meu" overlays the map;
  // - side (short screens, landscape phones): the panel docks as a full-height left column and
  //   "a prop meu" overlays the map beside it, so two boxes never share a short column. The
  //   column is 45% of the width, at least 18rem (a 568 px landscape phone needs it for a full
  //   row of key plates) and at most 26rem.
  // Sheet with "a prop meu" results (`nearby-sheet`): the column wrapper becomes the bottom sheet
  // and scrolls, the results first and the week panel under them; the buttons' slip stays over
  // the map's top-left corner (placed against <main>), so the map strip keeps the ranked cells in
  // view (finish review: the results once covered almost the whole strip on phones).
  return (
    <main
      data-cell={selectedCell === null ? undefined : "open"}
      data-nearby={nearbyCells.length > 0 ? "open" : undefined}
      className={cn(
        "group/map relative grid h-[calc(100dvh-var(--header-h))] grid-cols-1 grid-rows-[minmax(0,1fr)_auto] overflow-hidden",
        "float:grid-rows-[minmax(0,1fr)] side:grid-cols-[min(26rem,max(45%,18rem))_minmax(0,1fr)] side:grid-rows-[minmax(0,1fr)]",
      )}
    >
      <div className="relative col-start-1 row-start-1 min-h-0 bg-basemap side:col-start-2">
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
      {/* Float: the column is bounded by the map's height. The panel takes what it needs up to a
          cap that always leaves the "a prop meu" buttons room (while its results are open, the
          key's notes step aside); "a prop meu" takes the rest and scrolls. Inside the panel only
          the key's notes scroll (WeekSlider). */}
      <div
        className={cn(
          "contents float:pointer-events-none float:relative float:z-20 float:col-start-1 float:row-start-1 float:m-4 float:flex float:min-h-0 float:w-[26rem] float:flex-col float:gap-3 float:justify-self-start",
          // Sheet with results: one scrolling sheet under the map, topped by the engraved double
          // rule, at most 58% of the screen (one whole result card fits at rest from 320x568).
          "nearby-sheet:z-20 nearby-sheet:col-start-1 nearby-sheet:row-start-2 nearby-sheet:flex nearby-sheet:max-h-[58dvh] nearby-sheet:min-h-0 nearby-sheet:flex-col",
          "nearby-sheet:overflow-y-auto nearby-sheet:overscroll-contain nearby-sheet:border-t nearby-sheet:border-rule-strong nearby-sheet:bg-card",
          "nearby-sheet:shadow-[inset_0_3px_0_var(--card),inset_0_4px_0_var(--border)]",
        )}
      >
        {state.kind === "ready" && (
          // Phones and side: hidden (not unmounted) while the cell panel is open (it would cover
          // it in the map column). Docked (sheet, side): over the map, ending above the two-line
          // attribution strip. Float: in flow (static) in the column, filling what the panel
          // leaves. Sheet with results: in flow at the top of the sheet.
          <div
            className={cn(
              "pointer-events-none relative z-20 col-start-1 row-start-1 mb-9 min-h-0 side:col-start-2 float:mb-0",
              "float:z-auto float:flex float:flex-1 float:basis-0 float:flex-col float:[&>div]:static float:[&>div]:min-h-0",
              "nearby-sheet:static nearby-sheet:mb-0 nearby-sheet:shrink-0",
              selectedCell !== null && "max-md:hidden side:hidden",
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
            "pointer-events-auto relative z-20 col-start-1 row-start-2 flex min-h-0 flex-col",
            // Float: capped so the "a prop meu" buttons (about 6.75rem with their gap) always fit
            // above. While its results are open the key's notes step aside (WeekSlider), so the
            // panel shrinks to its pinned rows and plates and the results take the rest: the key's
            // plates never give up height to the results (Task 3 review).
            "float:mt-auto float:shrink-0 float:max-h-[calc(100%-6.75rem)]",
            // Sheet: under the map, topped by the header's engraved double rule, at most 55% of the
            // screen so the map keeps the rest.
            "sheet:max-h-[55dvh] sheet:border-t sheet:border-rule-strong sheet:bg-card",
            "sheet:shadow-[inset_0_3px_0_var(--card),inset_0_4px_0_var(--border)]",
            // Sheet with results: under them in the one scrolling sheet, set off by a hairline.
            "nearby-sheet:max-h-none nearby-sheet:shrink-0 nearby-sheet:border-border nearby-sheet:bg-transparent nearby-sheet:shadow-none",
            // Side: a full-height left column, the engraved double rule on its right edge.
            "side:row-start-1 side:border-r side:border-rule-strong side:bg-card",
            "side:shadow-[inset_-3px_0_0_var(--card),inset_-4px_0_0_var(--border)]",
          )}
        >
          {/* The folio's engraved frame when floating, passing the column's height limit down;
              docked (sheet, side) its boxes step aside (contents). */}
          <FolioFrame className="flex min-h-0 flex-col bg-card sheet:contents sheet:[&>div]:contents sheet:[&>svg]:hidden side:contents side:[&>div]:contents side:[&>svg]:hidden float:[&>div]:flex float:[&>div]:min-h-0 float:[&>div]:flex-col">
            <div className="flex min-h-0 flex-col gap-3 px-4 pt-4 pb-[max(0.75rem,env(safe-area-inset-bottom))] low:gap-2 low:pt-3 short:gap-2 short:pt-3 side:short:gap-1 side:short:px-3 side:short:pt-2 side:short:pb-[max(0.5rem,env(safe-area-inset-bottom))] float:px-5 float:pt-4 float:pb-4">
              {state.kind === "ready" ? (
                <>
                  <WeekSlider
                    weeks={state.weeks}
                    seasons={state.manifest.seasons}
                    value={state.week}
                    onChange={setWeek}
                    labelOf={labelOf}
                    season={labelSeason}
                    thresholdsE4={state.manifest.band_thresholds_e4}
                    notesOpen={keyOpen}
                    headingAside={
                      <Legend
                        part="toggle"
                        notesId={keyNotesId}
                        thresholdsE4={state.manifest.band_thresholds_e4}
                        expanded={keyOpen}
                        onExpandedChange={setKeyOpen}
                      />
                    }
                    plates={
                      <Legend
                        part="plates"
                        notesId={keyNotesId}
                        thresholdsE4={state.manifest.band_thresholds_e4}
                        expanded={keyOpen}
                        onExpandedChange={setKeyOpen}
                      />
                    }
                  >
                    <Legend
                      part="notes"
                      notesId={keyNotesId}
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
          column over the map; side: over the map column. The wrapper lets every tap outside the
          panel reach the map. Grid lines are given as start/end pairs: a `row-span-*` utility
          sets the `grid-row` shorthand, which resets the start line and auto-places the wrapper
          in an implicit empty row below the map (Task 2 review, fix round 3). */}
      {state.kind === "ready" && selectedCell !== null && (
        <div className="pointer-events-none relative z-30 col-[1/2] row-[1/3] min-h-0 float:row-[1/2] side:col-[2/3] side:row-[1/2] [&>aside]:pointer-events-auto">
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
