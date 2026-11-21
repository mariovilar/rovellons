"use client";
import "maplibre-gl/dist/maplibre-gl.css";
import { MapboxOverlay } from "@deck.gl/mapbox";
import { cellToLatLng } from "h3-js";
import {
  type LayerSpecification,
  LngLat,
  Map as MapLibreMap,
  type StyleSpecification,
} from "maplibre-gl";
import { useEffect, useMemo, useRef, useState } from "react";
import type { Cells, Manifest, Season } from "@/contract/types";
import { loadCells, loadManifest, loadSeason } from "@/data/bundle";
import { seasonOf, weekIndex } from "@/data/decode";
import { cn } from "@/lib/utils";
import { ca } from "@/strings/ca";
import {
  type HexDatum,
  hexLayerData,
  labelData,
  lowBandOutline,
  mapLayers,
  outsideOutline,
} from "./layers";
import { BASEMAP_SURFACE } from "./palette";
import { useScheme } from "./useScheme";
import {
  constrainView,
  initialView,
  MAX_ZOOM,
  MIN_ZOOM,
  FLOAT_QUERY,
  MD_QUERY,
  mapPadding,
  type Padding,
} from "./view";

const ICGC_STYLE = "https://geoserveis.icgc.cat/contextmaps/icgc_mapa_base_gris.json";
const FALLBACK_STYLE = "https://tiles.openfreemap.org/styles/positron";
const STYLE_TIMEOUT_MS = 10_000;
// Shown until the basemap style arrives: just the basemap's paper colour.
const BLANK_STYLE: StyleSpecification = {
  version: 8,
  sources: {},
  layers: [{ id: "paper", type: "background", paint: { "background-color": BASEMAP_SURFACE } }],
};
// From this zoom on, cells show their "pres/bg" numbers.
const LOCAL_ZOOM = 10;
// From this zoom on, "a prop meu" ranks show as numbers: a cell is about 23 px across (2.6 km
// at 41.7 N), wide enough for a 16 px digit. Below it neighbouring ranks pile into one
// unreadable cluster, so only their rings show [INF: computed, Web Mercator, 512 px tiles].
const RANK_ZOOM = 9;
// Panels over the map (Tailwind md = 48rem): the cell panel covers the right 24rem from md and,
// below md, the bottom 65% of the page under the header (src/app/page.tsx); from md the left
// column ("a prop meu" over the week panel) covers 26rem plus its 1rem margins.
const PANEL_RIGHT_PX = 384;
const LEFT_COLUMN_PX = 448;
const SHEET_SHARE = 0.65;
// How far inside the uncovered strip a tapped cell must sit to count as visible.
const CELL_MARGIN_PX = 24;

/**
 * Phones: the map's own y (from its top) where the cell sheet starts. The map's top is the
 * page's top under the header and the sheet covers 65% of everything below it.
 */
function uncoveredBottom(map: MapLibreMap): number {
  const top = map.getContainer().getBoundingClientRect().top;
  return (window.innerHeight - top) * (1 - SHEET_SHARE);
}

type Basemap = "icgc" | "openfreemap";

const NO_CELLS: number[] = [];

export interface MapViewProps {
  week: string;
  onCellClick: (idx: number) => void;
  /** The cell whose panel is open: ringed in leaf green. */
  selected?: number | null;
  /** "A prop meu" results in rank order: ringed and numbered 1..n on the map (AR opp. 6). */
  ranked?: number[];
  /**
   * Padding for the first view, from the map's size: Catalonia opens whole and clear of the
   * panels (view.ts mapPadding). Read once, when the map starts.
   */
  padding?: (width: number, height: number) => Padding;
  /** Cell index to centre on; the map moves each time it changes to a cell. */
  focus?: number | null;
  /**
   * When set, every tap (on a cell or not) goes here with its position, and onCellClick is not
   * called. The position is passed on and not kept.
   */
  onMapClick?: (point: { lat: number; lng: number }) => void;
}

type Loaded = { manifest: Manifest; cells: Cells; season: Season; weekIdx: number };
type Result = { week: string; data: Loaded | null };

async function fetchIcgcStyle(): Promise<StyleSpecification> {
  const res = await fetch(ICGC_STYLE, { signal: AbortSignal.timeout(STYLE_TIMEOUT_MS) });
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  return (await res.json()) as StyleSpecification;
}

/** Id of the first layer of the style's trailing run of label layers (symbols and circles). */
function labelsStart(layers: LayerSpecification[]): string | undefined {
  let i = layers.length;
  while (i > 0 && (layers[i - 1].type === "symbol" || layers[i - 1].type === "circle")) i--;
  return layers[i]?.id;
}

export default function MapView({
  week,
  onCellClick,
  selected = null,
  ranked = NO_CELLS,
  padding,
  focus = null,
  onMapClick,
}: MapViewProps) {
  const container = useRef<HTMLDivElement>(null);
  const mapRef = useRef<MapLibreMap | null>(null);
  const overlayRef = useRef<MapboxOverlay | null>(null);
  const clickRef = useRef(onCellClick);
  const mapClickRef = useRef(onMapClick);
  // Only the first value matters: it sets the first view.
  const paddingRef = useRef(padding);
  // Set once the reader (or a "a prop meu" card) has moved the map: no more refits.
  const movedRef = useRef(false);
  const scheme = useScheme();
  const [basemap, setBasemap] = useState<Basemap | null>(null);
  const [beforeId, setBeforeId] = useState<string | undefined>(undefined);
  const [local, setLocal] = useState(false);
  const [showRanks, setShowRanks] = useState(false);
  const [result, setResult] = useState<Result>({ week: "", data: null });
  // True when MapLibre could not start (no WebGL): a message replaces the map.
  const [mapFailed, setMapFailed] = useState(false);
  const status = result.week !== week ? "loading" : result.data ? "ready" : "error";

  useEffect(() => {
    clickRef.current = onCellClick;
  }, [onCellClick]);
  useEffect(() => {
    mapClickRef.current = onMapClick;
  }, [onMapClick]);

  // Map and deck.gl overlay: created once on the client.
  useEffect(() => {
    if (!container.current) return;
    let map: MapLibreMap;
    // The whole of Catalonia, clear of the panels, on any screen (AR P1-1).
    const { clientWidth: w, clientHeight: h } = container.current;
    const view = initialView(w, h, paddingRef.current?.(w, h) ?? mapPadding(w, h, null));
    try {
      map = new MapLibreMap({
        container: container.current,
        style: BLANK_STYLE,
        center: [view.lng, view.lat],
        zoom: view.zoom,
        minZoom: MIN_ZOOM,
        maxZoom: MAX_ZOOM,
        // Keep the centre near Catalonia (view.ts) instead of maxBounds.
        transformConstrain: (lngLat, zoom) => {
          const v = constrainView({ lng: lngLat.lng, lat: lngLat.lat, zoom });
          return { center: new LngLat(v.lng, v.lat), zoom: v.zoom };
        },
        attributionControl: false,
      });
    } catch {
      // MapLibre throws when the browser cannot give it a WebGL context. It only reports this
      // by throwing here, so the effect records it; one extra render, once, on a fatal error.
      // eslint-disable-next-line react-hooks/set-state-in-effect
      setMapFailed(true);
      return;
    }
    // Until the reader moves the map, a resize (the week panel settling as its label loads, a
    // phone turned) fits Catalonia again; after that, MapLibre keeps the reader's view.
    movedRef.current = false;
    map.on("movestart", (e) => {
      if ((e as { originalEvent?: Event }).originalEvent) movedRef.current = true;
    });
    map.on("resize", () => {
      if (movedRef.current) return;
      const el = map.getContainer();
      const { clientWidth: cw, clientHeight: ch } = el;
      const v = initialView(cw, ch, paddingRef.current?.(cw, ch) ?? mapPadding(cw, ch, null));
      map.jumpTo({ center: [v.lng, v.lat], zoom: v.zoom });
    });
    // Cells sit above roads and boundaries but under the place names.
    map.on("style.load", () => setBeforeId(labelsStart(map.getStyle().layers)));
    const syncZoom = () => {
      setLocal(map.getZoom() >= LOCAL_ZOOM);
      setShowRanks(map.getZoom() >= RANK_ZOOM);
    };
    map.on("zoom", syncZoom);
    // deck.gl's layer onClick and this listener run in the same synchronous dispatch of
    // MapLibre's click event, so both see the same mapClickRef value.
    map.on("click", (e) => {
      mapClickRef.current?.({ lat: e.lngLat.lat, lng: e.lngLat.lng });
    });
    const overlay = new MapboxOverlay({ interleaved: true, layers: [] });
    map.addControl(overlay);
    overlayRef.current = overlay;
    mapRef.current = map;

    // The ICGC style if it loads; otherwise OpenFreeMap's Positron.
    let cancelled = false;
    fetchIcgcStyle().then(
      (style) => {
        if (cancelled) return;
        setBasemap("icgc");
        map.setStyle(style, { diff: false });
      },
      () => {
        if (cancelled) return;
        setBasemap("openfreemap");
        map.setStyle(FALLBACK_STYLE, { diff: false });
      },
    );
    return () => {
      cancelled = true;
      overlayRef.current = null;
      mapRef.current = null;
      map.remove();
    };
  }, []);

  // Centre on the focused cell, clear of the panels, zooming in to where finds labels show.
  useEffect(() => {
    if (focus === null) return;
    let cancelled = false;
    loadCells().then(
      (cells) => {
        const map = mapRef.current;
        const h3 = cells.h3[focus];
        if (cancelled || !map || !h3) return;
        const [lat, lng] = cellToLatLng(h3);
        // The cell goes to the middle of the uncovered area. An offset, unlike padding, does
        // not stay on the map after the move.
        // Float: between the left column and the cell panel. Side from md: the map column has
        // only the cell panel on its right. Below md: above the cell sheet.
        const offset: [number, number] = window.matchMedia(FLOAT_QUERY).matches
          ? [(LEFT_COLUMN_PX - PANEL_RIGHT_PX) / 2, 0]
          : window.matchMedia(MD_QUERY).matches
            ? [-PANEL_RIGHT_PX / 2, 0]
            : [0, uncoveredBottom(map) / 2 - map.getContainer().clientHeight / 2];
        movedRef.current = true;
        map.easeTo({ center: [lng, lat], zoom: Math.max(map.getZoom(), LOCAL_ZOOM), offset });
      },
      // The data effect already shows a load error.
      () => {},
    );
    return () => {
      cancelled = true;
    };
  }, [focus]);

  // Phones: a tapped cell under the cell sheet slides up into the strip the sheet leaves, so the
  // reader still sees which cell the panel describes. A "a prop meu" card (focus) has its own move.
  const dataRef = useRef<HexDatum[]>([]);
  useEffect(() => {
    if (selected === null || selected === focus) return;
    const map = mapRef.current;
    if (!map || window.matchMedia(MD_QUERY).matches) return;
    const h3 = dataRef.current.find((d) => d.idx === selected)?.h3;
    if (!h3) return;
    const [lat, lng] = cellToLatLng(h3);
    const p = map.project([lng, lat]);
    const bottom = uncoveredBottom(map);
    if (p.y >= CELL_MARGIN_PX && p.y <= bottom - CELL_MARGIN_PX) return;
    movedRef.current = true;
    map.panBy([0, p.y - bottom / 2]);
  }, [selected, focus]);

  // Data for the requested week.
  useEffect(() => {
    let cancelled = false;
    (async () => {
      const [manifest, cells] = await Promise.all([loadManifest(), loadCells()]);
      const season = await loadSeason(seasonOf(week));
      const weekIdx = weekIndex(season, week);
      if (weekIdx < 0) throw new Error(`week ${week} is not in season ${season.season}`);
      return { manifest, cells, season, weekIdx };
    })().then(
      (data) => {
        if (!cancelled) setResult({ week, data });
      },
      () => {
        if (!cancelled) setResult({ week, data: null });
      },
    );
    return () => {
      cancelled = true;
    };
  }, [week]);

  const data: HexDatum[] = useMemo(() => {
    if (!result.data) return [];
    const { manifest, cells, season, weekIdx } = result.data;
    return hexLayerData(cells, season, weekIdx, manifest.band_thresholds_e4);
  }, [result]);
  useEffect(() => {
    dataRef.current = data;
  }, [data]);

  const labels = useMemo(
    () =>
      local && result.data ? labelData(data, result.week, result.data.manifest.latest_week) : [],
    [local, result, data],
  );
  // Both region outlines change only with the week (data), not with selection or zoom.
  const outline = useMemo(() => outsideOutline(data), [data]);
  const lowOutline = useMemo(() => lowBandOutline(data), [data]);

  useEffect(() => {
    const overlay = overlayRef.current;
    if (!overlay) return;
    overlay.setProps({
      layers: mapLayers({
        data,
        outline,
        lowOutline,
        labels,
        selected,
        ranked,
        showRanks,
        scheme,
        beforeId,
        // While a point is being chosen, the map click listener takes every tap.
        onCellClick: (idx) => {
          if (!mapClickRef.current) clickRef.current(idx);
        },
      }),
    });
  }, [data, outline, lowOutline, labels, selected, ranked, showRanks, scheme, beforeId]);

  const attribution = basemap ? ca.map.attribution[basemap] : [];
  // Messages over the map: a cream slip in the folio's hairline frame, under the "a prop meu"
  // buttons on phones, at the top centre from lg.
  const slip =
    "absolute left-1/2 top-28 z-30 w-max max-w-[90%] -translate-x-1/2 rounded-sm border border-rule-strong bg-card px-3 py-1.5 text-sm text-foreground lg:top-3";

  return (
    <div
      role="region"
      aria-label={ca.map.label}
      aria-busy={status === "loading"}
      data-cells={data.length}
      className="relative h-full w-full"
    >
      {/* MapLibre's stylesheet makes this element position: relative, so it is sized in flow. */}
      <div ref={container} className="h-full w-full" />
      {mapFailed && (
        <div role="alert" className={cn(slip, "text-destructive")}>
          {ca.errors.webgl}
        </div>
      )}
      {!mapFailed && status === "loading" && (
        <div role="status" className={slip}>
          {ca.map.loading}
        </div>
      )}
      {!mapFailed && status === "error" && (
        <div role="alert" className={cn(slip, "text-destructive")}>
          {ca.errors.season}
        </div>
      )}
      {/* On the map, which stays light in both schemes: map ink on the basemap's colour. */}
      {attribution.length > 0 && (
        // Floating, it stays right of the left column; from md, left of the cell panel when open.
        // Side layout with a cell open: at the map's top edge, clear of the cell sheet (below md)
        // and within the strip the cell column leaves (from md) (Task 2 review, fix round 4).
        <p
          className={cn(
            "absolute right-0 bottom-0 z-10 max-w-full bg-basemap/90 px-1 text-[11px] text-map-ink float:max-w-[calc(100%-29rem)]",
            "md:group-data-[cell=open]/map:right-96 md:group-data-[cell=open]/map:max-w-[max(12rem,calc(100%-53rem))]",
            "side:group-data-[cell=open]/map:top-0 side:group-data-[cell=open]/map:bottom-auto md:side:group-data-[cell=open]/map:max-w-[calc(100%-24rem)]! md:side:group-data-[cell=open]/map:[overflow-wrap:anywhere]",
          )}
        >
          {attribution.map((a, i) => (
            <span key={a.href}>
              {i > 0 && " · "}
              <a href={a.href} target="_blank" rel="noreferrer" className="underline">
                {a.text}
              </a>
            </span>
          ))}
        </p>
      )}
    </div>
  );
}
