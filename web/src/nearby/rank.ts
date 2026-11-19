// The pure "a prop meu" ranking over the loaded bundle. No DOM, no fetch: the point never
// leaves this function.
import { cellToLatLng } from "h3-js";
import type { Cells, Season } from "@/contract/types";
import { outsideSet, valueAt } from "@/data/decode";

export interface LatLng {
  lat: number;
  lng: number;
}

export interface Ranked {
  idx: number;
  distanceKm: number;
  pE4: number;
}

// Earth radius for the haversine distance: the value the plan brief sets (plan 2, Task 6). A
// sphere is accurate enough within a 50 km search radius [INF].
export const EARTH_RADIUS_KM = 6371.0088;

const rad = (deg: number) => (deg * Math.PI) / 180;

/** Great-circle distance in km (haversine). */
export function haversineKm(a: LatLng, b: LatLng): number {
  const dLat = rad(b.lat - a.lat);
  const dLng = rad(b.lng - a.lng);
  const h =
    Math.sin(dLat / 2) ** 2 + Math.cos(rad(a.lat)) * Math.cos(rad(b.lat)) * Math.sin(dLng / 2) ** 2;
  return 2 * EARTH_RADIUS_KM * Math.asin(Math.min(1, Math.sqrt(h)));
}

/**
 * Cells whose centre is within radiusKm of point and that are inside the AOA in week weekIdx,
 * sorted by pE4 descending, then by distance ascending; at most k.
 */
export function rankNearby(
  point: LatLng,
  radiusKm: number,
  cells: Cells,
  season: Season,
  weekIdx: number,
  k = 5,
): Ranked[] {
  const row = season.p_e4[weekIdx];
  if (!row) return [];
  const outside = outsideSet(season, weekIdx);
  const out: Ranked[] = [];
  cells.h3.forEach((h3, idx) => {
    if (outside.has(idx)) return;
    // A row shorter than cells.json (malformed file): the cell has no value to rank.
    const pE4 = valueAt(row, idx);
    if (pE4 === undefined) return;
    const [lat, lng] = cellToLatLng(h3);
    const distanceKm = haversineKm(point, { lat, lng });
    if (distanceKm <= radiusKm) out.push({ idx, distanceKm, pE4 });
  });
  out.sort((a, b) => b.pE4 - a.pE4 || a.distanceKm - b.distanceKm);
  return out.slice(0, k);
}
