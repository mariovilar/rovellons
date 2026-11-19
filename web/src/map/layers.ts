// Pure data preparation for the map layers (no deck.gl, no DOM).
import { cellToLatLng } from "h3-js";
import type { Cells, Season } from "@/contract/types";
import { bandOf, findsByCell, outsideSet } from "@/data/decode";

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
