"use client";
import "maplibre-gl/dist/maplibre-gl.css";
import { H3HexagonLayer } from "@deck.gl/geo-layers";
import { TextLayer } from "@deck.gl/layers";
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
import { ca } from "@/strings/ca";
import { cellEdge, cellFill, type HexDatum, hexLayerData, labelData } from "./layers";
import { BASEMAP_SURFACE } from "./palette";
import { CENTER, constrainView, MAX_ZOOM, MIN_ZOOM, ZOOM } from "./view";
import { useScheme } from "./useScheme";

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
// Panels over the map (Tailwind md = 48rem): the cell panel covers the right 24rem from md and
// the bottom 65% below it; "a prop meu" covers the left 20rem (+ margins) from md.
const MD_QUERY = "(min-width: 48rem)";
const PANEL_RIGHT_PX = 384;
const NEARBY_LEFT_PX = 336;
const SHEET_SHARE = 0.65;

type Basemap = "icgc" | "openfreemap";

export interface MapViewProps {
  week: string;
  onCellClick: (idx: number) => void;
  highlight: number[];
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
  highlight,
  focus = null,
  onMapClick,
}: MapViewProps) {
  const container = useRef<HTMLDivElement>(null);
  const mapRef = useRef<MapLibreMap | null>(null);
  const overlayRef = useRef<MapboxOverlay | null>(null);
  const clickRef = useRef(onCellClick);
  const mapClickRef = useRef(onMapClick);
  const scheme = useScheme();
  const [basemap, setBasemap] = useState<Basemap | null>(null);
  const [beforeId, setBeforeId] = useState<string | undefined>(undefined);
  const [local, setLocal] = useState(false);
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
    try {
      map = new MapLibreMap({
        container: container.current,
        style: BLANK_STYLE,
        center: [CENTER.lng, CENTER.lat],
        zoom: ZOOM,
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
    // Cells sit above roads and boundaries but under the place names.
    map.on("style.load", () => setBeforeId(labelsStart(map.getStyle().layers)));
    const syncZoom = () => {
      setLocal(map.getZoom() >= LOCAL_ZOOM);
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
        const wide = window.matchMedia(MD_QUERY).matches;
        const offset: [number, number] = wide
          ? [(NEARBY_LEFT_PX - PANEL_RIGHT_PX) / 2, 0]
          : [0, (-map.getContainer().clientHeight * SHEET_SHARE) / 2];
        map.easeTo({ center: [lng, lat], zoom: Math.max(map.getZoom(), LOCAL_ZOOM), offset });
      },
      // The data effect already shows a load error.
      () => {},
    );
    return () => {
      cancelled = true;
    };
  }, [focus]);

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

  const labels = useMemo(
    () =>
      local && result.data ? labelData(data, result.week, result.data.manifest.latest_week) : [],
    [local, result, data],
  );
  const highlighted = useMemo(() => {
    const set = new Set(highlight);
    return data.filter((d) => set.has(d.idx));
  }, [data, highlight]);

  useEffect(() => {
    const overlay = overlayRef.current;
    if (!overlay) return;
    // MapboxOverlay reads beforeId from each layer's props; deck.gl's layer types omit it.
    const under: { beforeId?: string } = { beforeId };
    overlay.setProps({
      layers: [
        new H3HexagonLayer<HexDatum>({
          id: "cells",
          ...under,
          data,
          pickable: true,
          extruded: false,
          // Only outside-AOA cells have an edge; band cells get a transparent one (cellEdge).
          stroked: true,
          // Exact polygons: the instanced approximation left hairline seams between cells.
          highPrecision: true,
          getHexagon: (d) => d.h3,
          getFillColor: (d) => cellFill(d, scheme),
          getLineColor: (d) => cellEdge(d),
          getLineWidth: 1,
          lineWidthUnits: "pixels",
          updateTriggers: { getFillColor: [scheme] },
          onClick: (info) => {
            // While a point is being chosen, the map click listener takes every tap.
            if (info.object && !mapClickRef.current) clickRef.current(info.object.idx);
          },
        }),
        // Highlight: a light halo under a dark outline, readable on any band colour.
        new H3HexagonLayer<HexDatum>({
          id: "highlight-halo",
          ...under,
          data: highlighted,
          extruded: false,
          filled: false,
          stroked: true,
          getHexagon: (d) => d.h3,
          getLineColor: [255, 255, 255, 255],
          getLineWidth: 5,
          lineWidthUnits: "pixels",
        }),
        new H3HexagonLayer<HexDatum>({
          id: "highlight",
          ...under,
          data: highlighted,
          extruded: false,
          filled: false,
          stroked: true,
          getHexagon: (d) => d.h3,
          getLineColor: [17, 17, 17, 255],
          getLineWidth: 2,
          lineWidthUnits: "pixels",
        }),
        new TextLayer({
          id: "labels",
          data: labels,
          getPosition: (d) => d.position,
          getText: (d) => d.text,
          getSize: 13,
          getColor: [17, 17, 17, 255],
          fontSettings: { sdf: true },
          outlineWidth: 3,
          outlineColor: [255, 255, 255, 255],
          characterSet: "0123456789/",
        }),
      ],
    });
  }, [data, highlighted, labels, scheme, beforeId]);

  const attribution = basemap ? ca.map.attribution[basemap] : [];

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
        <div
          role="alert"
          className="absolute left-1/2 top-24 z-30 lg:top-3 w-max max-w-[90%] -translate-x-1/2 rounded bg-white px-3 py-2 text-sm text-red-800 shadow"
        >
          {ca.errors.webgl}
        </div>
      )}
      {!mapFailed && status === "loading" && (
        <div
          role="status"
          className="absolute left-1/2 top-24 z-30 lg:top-3 -translate-x-1/2 rounded bg-white/95 px-3 py-1 text-sm text-neutral-900 shadow"
        >
          {ca.map.loading}
        </div>
      )}
      {!mapFailed && status === "error" && (
        <div
          role="alert"
          className="absolute left-1/2 top-24 z-30 lg:top-3 w-max max-w-[90%] -translate-x-1/2 rounded bg-white px-3 py-2 text-sm text-red-800 shadow"
        >
          {ca.errors.season}
        </div>
      )}
      {attribution.length > 0 && (
        <p className="absolute bottom-0 right-0 z-10 max-w-full bg-white/85 px-1 text-[11px] text-neutral-800">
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
