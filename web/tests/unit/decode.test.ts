import { readFileSync } from "node:fs";
import path from "node:path";
import { gunzipSync } from "node:zlib";
import { describe, expect, it } from "vitest";
import type { Manifest, Season } from "@/contract/types";
import {
  bandOf,
  decodePush,
  findsByCell,
  outsideSet,
  seasonOf,
  weekIndex,
  weekList,
} from "@/data/decode";

const root = path.resolve(__dirname, "../../fixtures/bundle");
const manifest = JSON.parse(
  readFileSync(path.join(root, "manifest.json"), "utf8"),
) as Manifest;
const season = (s: number) =>
  JSON.parse(
    gunzipSync(readFileSync(path.join(root, "seasons", `${s}.json.gz`))).toString("utf8"),
  ) as Season;

describe("bandOf", () => {
  const t = [100, 200, 400, 800];
  it("counts thresholds <= value", () => {
    expect(bandOf(99, t)).toBe(0);
    expect(bandOf(100, t)).toBe(1);
    expect(bandOf(399, t)).toBe(2);
    expect(bandOf(800, t)).toBe(4);
  });
});

describe("decodePush", () => {
  it("decodes base 3, least significant digit first", () => {
    expect(decodePush(32)).toEqual({ rain: 1, october: 0, tmax: -1, tmin: 0 });
    expect(decodePush(40)).toEqual({ rain: 0, october: 0, tmax: 0, tmin: 0 });
  });
});

describe("seasonOf", () => {
  it("runs August to July", () => {
    expect(seasonOf("2026-07-27")).toBe(2025);
    expect(seasonOf("2026-08-03")).toBe(2026);
    expect(seasonOf("2027-01-04")).toBe(2026);
  });
});

describe("weekList", () => {
  it("is contiguous 7-day steps from first to latest week", () => {
    const weeks = weekList(manifest);
    expect(weeks[0]).toBe(manifest.first_week);
    expect(weeks[weeks.length - 1]).toBe(manifest.latest_week);
    for (let i = 1; i < weeks.length; i++) {
      const d = Date.parse(weeks[i]) - Date.parse(weeks[i - 1]);
      expect(d).toBe(7 * 86400000);
    }
  });
  it("is not shifted by DST changes", () => {
    const weeks = weekList({ ...manifest, first_week: "2026-03-16", latest_week: "2026-04-06" });
    expect(weeks).toEqual(["2026-03-16", "2026-03-23", "2026-03-30", "2026-04-06"]);
  });
});

describe("weekIndex", () => {
  it("indexes into season.weeks, -1 when absent", () => {
    const s = season(2026);
    expect(weekIndex(s, "2026-08-03")).toBe(0);
    expect(weekIndex(s, "2026-08-17")).toBe(2);
    expect(weekIndex(s, "2026-07-27")).toBe(-1);
  });
});

describe("findsByCell", () => {
  it("maps rows of the requested week to cells", () => {
    expect(findsByCell(season(2025), 1)).toEqual(new Map([[2, { pres: 2, bg: 9 }]]));
    expect(findsByCell(season(2026), 2)).toEqual(new Map([[5, { pres: 1, bg: 6 }]]));
    expect(findsByCell(season(2026), 0).size).toBe(0);
  });
});

describe("outsideSet", () => {
  it("holds the cells outside the AOA that week", () => {
    const s = season(2025);
    const set = outsideSet(s, 0);
    expect(set).toEqual(new Set(s.outside_aoa[0]));
    expect(set.has(0)).toBe(true);
  });
});
