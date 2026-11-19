// Pure data preparation for the map layers (no deck.gl, no DOM).
import { cellToLatLng } from "h3-js";
import type { Cells, Season } from "@/contract/types";
import { bandOf, findsByCell, outsideSet } from "@/data/decode";
import { hexToRgb, OUTSIDE_EDGE, PALETTE, type Scheme } from "./palette";

export type Rgba = [number, number, number, number];

// Outside-AOA cells are filled at 50%; their edge and every band cell are opaque.
const OUTSIDE_FILL_ALPHA = 128;
const NO_EDGE: Rgba = [0, 0, 0, 0];

/** Fill colour of a cell: its band's colour, or the outside grey at 50%. */
export function cellFill(d: Pick<HexDatum, "band" | "outside">, scheme: Scheme): Rgba {
  if (d.outside) return [...hexToRgb(PALETTE.outside), OUTSIDE_FILL_ALPHA];
  return [...hexToRgb(PALETTE[scheme][d.band]), 255];
}

/** Edge colour of a cell: the outside edge grey, or fully transparent (no edge) for a band cell. */
export function cellEdge(d: Pick<HexDatum, "outside">): Rgba {
  return d.outside ? [...hexToRgb(OUTSIDE_EDGE), 255] : NO_EDGE;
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
export function labelData(data: HexDatum[], week: string, latestWeek: string): LabelDatum[] {
  const out: LabelDatum[] = [];
  if (week >= latestWeek) return out;
  for (const d of data) {
    if (d.bg <= 0) continue;
    const [lat, lng] = cellToLatLng(d.h3);
    out.push({ idx: d.idx, position: [lng, lat], text: `${d.pres}/${d.bg}` });
  }
  return out;
}
