import { readFileSync } from "node:fs";
import path from "node:path";
import { gunzipSync } from "node:zlib";
import { describe, expect, it } from "vitest";
import type { Cells, Season } from "@/contract/types";
import { distanceLabel } from "@/explain/templates";
import { haversineKm, rankNearby } from "@/nearby/rank";

const FIXTURE = path.resolve(__dirname, "../../fixtures/bundle");
const cells = JSON.parse(readFileSync(path.join(FIXTURE, "cells.json"), "utf8")) as Cells;
const season2026 = JSON.parse(
  gunzipSync(readFileSync(path.join(FIXTURE, "seasons/2026.json.gz"))).toString(),
) as Season;
// Latest week of the fixture (2026-08-17).
const WI = 2;
const PRADES = { lat: 41.31, lng: 0.99 };
const SOLSONA = { lat: 41.99, lng: 1.52 };

describe("rankNearby", () => {
  it("test_rank_nearby_order_and_radius", () => {
    const out = rankNearby(PRADES, 15, cells, season2026, WI);
    expect(out.map((r) => r.idx).sort()).toEqual([3, 4, 5]);
    const p = out.map((r) => r.pE4);
    expect(p).toEqual([...p].sort((a, b) => b - a));
    expect(p).toEqual(out.map((r) => season2026.p_e4[WI][r.idx]));
    for (const r of out) expect(r.distanceKm).toBeLessThanOrEqual(15);
  });

  it("test_rank_nearby_excludes_outside_aoa", () => {
    expect(season2026.outside_aoa[WI]).toContain(0);
    const out = rankNearby(SOLSONA, 15, cells, season2026, WI);
    expect(out.map((r) => r.idx).sort()).toEqual([1, 2]);
  });

  it("test_rank_nearby_empty_message (ranking part): a point in the sea gives []", () => {
    expect(rankNearby({ lat: 41.0, lng: 3.5 }, 50, cells, season2026, WI)).toEqual([]);
  });

  it("skips cells whose value is missing from a short row", () => {
    const short: Season = {
      ...season2026,
      p_e4: season2026.p_e4.map((row, i) => (i === WI ? row.slice(0, 4) : row)),
    };
    const out = rankNearby(PRADES, 15, cells, short, WI);
    expect(out.map((r) => r.idx)).toEqual([3]);
  });

  it("breaks pE4 ties by distance and keeps at most k", () => {
    const tied: Season = {
      ...season2026,
      p_e4: [[0, 0, 0, 500, 500, 500]],
      outside_aoa: [[]],
    };
    const out = rankNearby(PRADES, 50, cells, tied, 0, 2);
    expect(out).toHaveLength(2);
    expect(out[0].distanceKm).toBeLessThanOrEqual(out[1].distanceKm);
    // Cell 4 is the closest to Prades.
    expect(out[0].idx).toBe(4);
  });

  it("measures haversine distances with R = 6371.0088 km", () => {
    // One degree of latitude along a meridian: R * pi / 180.
    expect(haversineKm({ lat: 41, lng: 1 }, { lat: 42, lng: 1 })).toBeCloseTo(
      (6371.0088 * Math.PI) / 180,
      9,
    );
    expect(haversineKm(PRADES, PRADES)).toBe(0);
  });
});

describe("distanceLabel", () => {
  it("shows one decimal with a comma, rounded half up", () => {
    expect(distanceLabel(4.349)).toBe("a 4,3 km");
    expect(distanceLabel(4.35)).toBe("a 4,4 km");
    expect(distanceLabel(0.04)).toBe("a 0,0 km");
    expect(distanceLabel(14.96)).toBe("a 15,0 km");
  });
});
