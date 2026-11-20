"use client";
import { useCallback, useEffect, useMemo, useState } from "react";
import type { Manifest, Season, Week } from "@/contract/types";
import { loadManifest, loadSeason } from "@/data/bundle";
import { seasonOf, weekIndex, weekList } from "@/data/decode";
import { parseWeekParam, withWeekParam } from "@/data/weekParam";
import MapLoader from "@/map/MapLoader";
import type { LatLng } from "@/nearby/rank";
import { ca } from "@/strings/ca";
import CellPanel from "@/ui/CellPanel";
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

  const highlight = useMemo(() => {
    if (selectedCell === null || nearbyCells.includes(selectedCell)) return nearbyCells;
    return [...nearbyCells, selectedCell];
  }, [selectedCell, nearbyCells]);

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
      <main className="p-4">
        <h1 className="text-2xl font-semibold">{ca.site.name}</h1>
        <p role="alert">{ca.errors.bundle}</p>
      </main>
    );
  }

  return (
    <main className="flex h-[calc(100dvh-var(--header-h))] flex-col">
      <header className="px-4 pt-2">
        {/* The site header shows the name with the mark; the heading stays for the outline. */}
        <h1 className="sr-only">{ca.site.name}</h1>
        {state.kind === "ready" && <StatusBar manifest={state.manifest} />}
      </header>
      <div className="relative min-h-0 flex-1">
        {state.kind === "ready" ? (
          <>
            <MapLoader
              week={state.week}
              onCellClick={onCellClick}
              highlight={highlight}
              focus={focus}
              onMapClick={waitingForTap ? onMapClick : undefined}
            />
            {/* Phones: hidden (not unmounted) while the cell panel's sheet is open. */}
            <div className={selectedCell === null ? undefined : "max-md:hidden"}>
              <Nearby
                week={state.week}
                onSelect={onNearbySelect}
                tapPoint={tapPoint}
                onWaitingChange={setWaitingForTap}
                onResults={setNearbyCells}
                onClose={onNearbyClose}
              />
            </div>
            {selectedCell !== null && (
              <CellPanel idx={selectedCell} week={state.week} onClose={closePanel} />
            )}
          </>
        ) : (
          <div role="status" className="flex h-full items-center justify-center text-sm">
            {ca.map.loading}
          </div>
        )}
      </div>
      <footer className="flex flex-col gap-2 px-4 py-2">
        {state.kind === "ready" && (
          <WeekSlider
            weeks={state.weeks}
            seasons={state.manifest.seasons}
            value={state.week}
            onChange={setWeek}
            labelOf={labelOf}
          />
        )}
        <Legend />
      </footer>
    </main>
  );
}
