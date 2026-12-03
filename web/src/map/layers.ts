// The map's data and its deck.gl layers. The data functions are pure; mapLayers only builds
// layer descriptions (deck.gl draws them later, in MapView), so all of it runs without WebGL.
import type { DeckProps, Layer, PickingInfo } from "@deck.gl/core";
import { H3HexagonLayer } from "@deck.gl/geo-layers";
import { PolygonLayer, TextLayer } from "@deck.gl/layers";
import { cellsToMultiPolygon, cellToLatLng } from "h3-js";
import type { Cells, Season } from "@/contract/types";
import { bandOf, findsByCell, outsideSet } from "@/data/decode";
import { ca } from "@/strings/ca";
import { ForestLayer, type ForestPalette, INDEX_TEXTURE_PARAMETERS } from "./forestLayer";
import { FOREST_TINT_OPACITY, hexToRgb, MAP_COLOURS, MAP_HALO, MAP_INK, MAP_LEAF, type Scheme } from "./palette";

export type Rgba = [number, number, number, number];

// Cells are translucent, at their scheme's opacities (palette.ts MAP_COLOURS), so the basemap
// shows through. No cell has an edge of its own:
// the outside region gets one outline (outsideOutline), so it no longer draws a wire mesh over
// the Pyrenees and the Barcelona belt (AR P2-11). The band-0 region gets one too
// (lowBandOutline): its pale fill is below 3:1 on the basemap, its boundary is not (palette.ts).
const alpha = (opacity: number) => Math.round(opacity * 255);
const opaque = (hex: string): Rgba => [...hexToRgb(hex), 255];

/** The outline of the merged outside region, in ``scheme``'s edge colour. */
export const outsideOutlineColor = (scheme: Scheme): Rgba => opaque(MAP_COLOURS[scheme].outsideEdge);
/** The outline of the merged band-0 region, in ``scheme``'s edge colour. */
export const lowBandOutlineColor = (scheme: Scheme): Rgba => opaque(MAP_COLOURS[scheme].band0Edge);
// Rings and numbers keep the light scheme's ink, leaf and cream in both schemes: each sits on a
// cream halo, which carries it on the dark basemap too (8.99:1 on #4d4439) [INF: computed, WCAG 2].
const INK = opaque(MAP_INK);
const LEAF = opaque(MAP_LEAF);
const HALO = opaque(MAP_HALO);

// Line widths in px. The selected cell's leaf ring is the widest edge on the map (the chosen
// object burns brightest); "a prop meu" cells get a thinner ink ring; both sit on a cream halo
// that keeps them readable on the darkest band.
const OUTLINE_PX = 1;
const RANKED_PX = 2;
const RANKED_HALO_PX = 5;
const SELECTED_PX = 3.5;
const SELECTED_HALO_PX = 7.5;

// Numbers on the map in Atkinson Hyperlegible Next, the map's operational face (globals.css
// --font-ui); deck.gl draws them into its own glyph atlas from the page's loaded font.
const MAP_FONT = '"Atkinson Hyperlegible Next", ui-sans-serif, system-ui, sans-serif';
// At least 14 px on phones (AR P2-13).
const LABEL_PX = 14;
const RANK_PX = 16;

/** Fill colour of a cell in ``scheme``: its band's colour, or the outside fill, both translucent.
 * With ``forestTint`` (the forest layer is drawn) a band cell is only a faint tint. */
export function cellFill(
  d: Pick<HexDatum, "band" | "outside">,
  scheme: Scheme,
  forestTint = false,
): Rgba {
  const m = MAP_COLOURS[scheme];
  if (d.outside) return [...hexToRgb(m.outside), alpha(m.outsideOpacity)];
  return [...hexToRgb(m.ramp[d.band]), alpha(forestTint ? FOREST_TINT_OPACITY : m.bandOpacity)];
}

export interface HexDatum {
  h3: string;
  band: number;
  outside: boolean;
  pres: number;
  bg: number;
  idx: number;
}

export interface LabelDatum {
  idx: number;
  position: [number, number];
  text: string;
}

/** A finds label: its counts as well, for the tooltip. */
export interface FindsLabel extends LabelDatum {
  pres: number;
  bg: number;
}

/** A polygon as GeoJSON rings of [lng, lat]: the outer ring first, then any holes. */
export type Rings = [number, number][][];

/** One datum per cell of cells.json for one week of a season. Empty when weekIdx is not in the season. */
export function hexLayerData(
  cells: Cells,
  season: Season,
  weekIdx: number,
  thresholds: number[],
): HexDatum[] {
  const row = season.p_e4[weekIdx];
  if (!row) return [];
  const finds = findsByCell(season, weekIdx);
  const outside = outsideSet(season, weekIdx);
  return cells.h3.map((h3, idx) => {
    const f = finds.get(idx);
    return {
      h3,
      band: bandOf(row[idx], thresholds),
      outside: outside.has(idx),
      pres: f?.pres ?? 0,
      bg: f?.bg ?? 0,
      idx,
    };
  });
}

/**
 * "pres/bg" labels at the cell centres, only where observer-days were recorded and only for
 * weeks before the latest one (ISO dates compare as strings).
 */
export function labelData(data: HexDatum[], week: string, latestWeek: string): FindsLabel[] {
  const out: FindsLabel[] = [];
  if (week >= latestWeek) return out;
  for (const d of data) {
    if (d.bg <= 0) continue;
    const [lat, lng] = cellToLatLng(d.h3);
    out.push({ idx: d.idx, position: [lng, lat], text: `${d.pres}/${d.bg}`, pres: d.pres, bg: d.bg });
  }
  return out;
}

/** Cells merged into polygons (their shared edges dissolved), GeoJSON order. */
function regionOutline(data: HexDatum[], keep: (d: HexDatum) => boolean): Rings[] {
  const h3 = data.filter(keep).map((d) => d.h3);
  if (h3.length === 0) return [];
  return cellsToMultiPolygon(h3, true) as Rings[];
}

/** The outside-AOA cells as one region. */
export function outsideOutline(data: HexDatum[]): Rings[] {
  return regionOutline(data, (d) => d.outside);
}

/**
 * The band-0 cells inside the area of applicability as one region. On the live bundle (3,387
 * cells) this takes a median 7-16 ms per week and at most 61 ms (a week with 3,385 band-0
 * cells) in Node [INF: measured, Task 2 fix round]; callers memoise it per week.
 */
export function lowBandOutline(data: HexDatum[]): Rings[] {
  return regionOutline(data, (d) => d.band === 0 && !d.outside);
}

export interface MapLayersInput {
  data: HexDatum[];
  /** outsideOutline(data), memoised by the caller. */
  outline: Rings[];
  /** lowBandOutline(data), memoised by the caller. */
  lowOutline: Rings[];
  /** "pres/bg" labels (labelData), empty below the local zoom. */
  labels: FindsLabel[];
  /** The cell whose panel is open. */
  selected: number | null;
  /** "A prop meu" results, in rank order: drawn ringed and numbered 1..n. */
  ranked: number[];
  /** Whether the rank numbers are drawn: only zoomed in enough that neighbours do not pile up. */
  showRanks?: boolean;
  scheme: Scheme;
  /** The basemap layer the cells go under (its place names stay on top). */
  beforeId?: string;
  /** The forest layer's images and this week's palette; when given, band cells are only tinted
   * and their conifer forest is coloured (ADR-0026). */
  forest?: ForestInput | null;
  onCellClick: (idx: number) => void;
}

export interface ForestInput {
  tiles: { url: string; bounds: [number, number, number, number] }[];
  palette: ForestPalette;
}

interface RankDatum extends LabelDatum {
  h3: string;
}

/** The deck.gl layers of the map, bottom to top. */
export function mapLayers({
  data,
  outline,
  lowOutline,
  labels,
  selected,
  ranked,
  showRanks = true,
  scheme,
  beforeId,
  forest = null,
  onCellClick,
}: MapLayersInput): Layer[] {
  // MapboxOverlay reads beforeId from each layer's props; deck.gl's layer types omit it.
  const under: { beforeId?: string } = { beforeId };
  const byIdx = new Map(data.map((d) => [d.idx, d]));
  const selectedData = selected === null ? [] : [byIdx.get(selected)].filter((d) => d !== undefined);
  const ranks: RankDatum[] = [];
  ranked.forEach((idx, i) => {
    const d = byIdx.get(idx);
    if (!d) return;
    const [lat, lng] = cellToLatLng(d.h3);
    ranks.push({ idx, h3: d.h3, position: [lng, lat], text: String(i + 1) });
  });
  // The selected cell gets the leaf ring only, not the ranked ring under it.
  const rankedRings = ranks.filter((r) => r.idx !== selected);

  const region = (id: string, rows: Rings[], color: Rgba) =>
    new PolygonLayer<Rings>({
      id,
      ...under,
      data: rows,
      filled: false,
      stroked: true,
      getPolygon: (d) => d,
      getLineColor: color,
      getLineWidth: OUTLINE_PX,
      lineWidthUnits: "pixels",
      lineJointRounded: true,
    });

  const ring = (id: string, rows: { h3: string }[], color: Rgba, width: number) =>
    new H3HexagonLayer<{ h3: string }>({
      id,
      ...under,
      data: rows,
      extruded: false,
      filled: false,
      stroked: true,
      highPrecision: true,
      getHexagon: (d) => d.h3,
      getLineColor: color,
      getLineWidth: width,
      lineWidthUnits: "pixels",
    });

  return [
    new H3HexagonLayer<HexDatum>({
      id: "cells",
      ...under,
      data,
      pickable: true,
      extruded: false,
      stroked: false,
      // Exact polygons: the instanced approximation left hairline seams between cells.
      highPrecision: true,
      getHexagon: (d) => d.h3,
      getFillColor: (d) => cellFill(d, scheme, forest !== null),
      updateTriggers: { getFillColor: [scheme, forest !== null] },
      onClick: (info) => {
        if (info.object) onCellClick(info.object.idx);
      },
    }),
    ...(forest?.tiles ?? []).map(
      (tile) =>
        new ForestLayer({
          id: `forest-${tile.url}`,
          ...under,
          image: tile.url,
          bounds: tile.bounds,
          palette: forest!.palette,
          textureParameters: INDEX_TEXTURE_PARAMETERS,
          pickable: false,
        }),
    ),
    region("band0-outline", lowOutline, lowBandOutlineColor(scheme)),
    region("outside-outline", outline, outsideOutlineColor(scheme)),
    ring("ranked-halo", rankedRings, HALO, RANKED_HALO_PX),
    ring("ranked", rankedRings, INK, RANKED_PX),
    ring("selected-halo", selectedData, HALO, SELECTED_HALO_PX),
    ring("selected", selectedData, LEAF, SELECTED_PX),
    new TextLayer<FindsLabel>({
      id: "labels",
      data: labels,
      // Pickable for its tooltip (labelTooltip); a click on it still opens its cell.
      pickable: true,
      onClick: (info) => {
        if (info.object) onCellClick(info.object.idx);
      },
      getPosition: (d) => d.position,
      getText: (d) => d.text,
      getSize: LABEL_PX,
      getColor: INK,
      fontFamily: MAP_FONT,
      fontSettings: { sdf: true },
      outlineWidth: 3,
      outlineColor: HALO,
      characterSet: "0123456789/",
    }),
    new TextLayer<RankDatum>({
      id: "ranks",
      data: showRanks ? ranks : [],
      getPosition: (d) => d.position,
      getText: (d) => d.text,
      getSize: RANK_PX,
      getColor: INK,
      fontFamily: MAP_FONT,
      fontWeight: 700,
      fontSettings: { sdf: true },
      outlineWidth: 4,
      outlineColor: HALO,
      characterSet: "0123456789",
    }),
  ];
}

/**
 * The overlay's getTooltip: on a finds label only, what its "pres/bg" means, in small muted type
 * beside the pointer. Nothing elsewhere; hover only, so phones never see it (the cell panel says
 * the same in full).
 */
// deck.gl 9.4 does not export TooltipContent from its root.
type TooltipContent = ReturnType<NonNullable<DeckProps["getTooltip"]>>;

export function labelTooltip(info: PickingInfo): TooltipContent {
  if (info.layer?.id !== "labels" || !info.object) return null;
  const { pres, bg } = info.object as FindsLabel;
  return {
    text: ca.finds.label(pres, bg),
    style: {
      margin: "14px 0 0 12px",
      padding: "2px 6px",
      maxWidth: "16rem",
      font: "12px/1.35 var(--font-ui)",
      color: "var(--muted-foreground)",
      backgroundColor: "var(--popover)",
      border: "1px solid var(--border)",
      borderRadius: "2px",
    },
  };
}
