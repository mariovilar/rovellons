import { describe, expect, it } from "vitest";
import type { Manifest } from "@/contract/types";
import { weekList } from "@/data/decode";
import { parseWeekParam, seasonJump, withWeekParam } from "@/data/weekParam";

// Synthetic weeks: the fixture bundle has no November weeks.
const NOVEMBER = ["2026-11-02", "2026-11-09", "2026-11-16", "2026-11-23"];

// Every Monday from August 2009 to November 2026, like a real bundle's week list.
const LONG = weekList({ first_week: "2009-08-03", latest_week: "2026-11-16" } as Manifest);

describe("parseWeekParam", () => {
  it("test_week_param_clamps", () => {
    expect(parseWeekParam(null, NOVEMBER)).toBe("2026-11-23");
    expect(parseWeekParam("1990-01-01", NOVEMBER)).toBe("2026-11-02");
    expect(parseWeekParam("2026-11-18", NOVEMBER)).toBe("2026-11-16");
    expect(parseWeekParam("garbage", NOVEMBER)).toBe("2026-11-23");
  });

  it("keeps a week that is in the list", () => {
    for (const w of NOVEMBER) expect(parseWeekParam(w, NOVEMBER)).toBe(w);
  });

  it("snaps to the nearest week by day distance", () => {
    expect(parseWeekParam("2026-11-19", NOVEMBER)).toBe("2026-11-16"); // 3 days vs 4
    expect(parseWeekParam("2026-11-20", NOVEMBER)).toBe("2026-11-23"); // 4 days vs 3
    expect(parseWeekParam("2099-01-01", NOVEMBER)).toBe("2026-11-23");
  });

  it("breaks a tie towards the earlier week", () => {
    expect(parseWeekParam("2026-11-09", ["2026-11-02", "2026-11-16"])).toBe("2026-11-02");
  });

  it("falls back to the latest week on empty or malformed values", () => {
    for (const raw of ["", "2026-02-30", "2026-13-01", "2026-11-18T00:00", " 2026-11-16", "26-11-16"]) {
      expect(parseWeekParam(raw, NOVEMBER)).toBe("2026-11-23");
    }
  });
});

describe("seasonJump", () => {
  it("moves the week's month and day into the chosen season", () => {
    // 2010-11-16 is a Tuesday: the nearest Monday is the 15th.
    expect(seasonJump("2026-11-16", 2010, LONG)).toBe("2010-11-15");
    expect(seasonJump("2010-11-15", 2026, LONG)).toBe("2026-11-16");
  });

  it("puts January to July in the second year of the season", () => {
    // Season 2025 runs August 2025 to July 2026; 2026-01-04 is a Sunday.
    expect(seasonJump("2010-01-04", 2025, LONG)).toBe("2026-01-05");
  });

  it("clamps a 29 February to the 28th in a common year", () => {
    // 2019-02-28 is a Thursday: 2019-02-25 is 3 days away, 2019-03-04 is 4.
    expect(seasonJump("2016-02-29", 2018, LONG)).toBe("2019-02-25");
  });

  it("snaps to the bundle when the target lies past its end", () => {
    expect(seasonJump("2010-07-05", 2026, LONG)).toBe("2026-11-16");
  });
});

describe("withWeekParam", () => {
  it("sets w and keeps the other parameters", () => {
    expect(withWeekParam("", "2026-11-16")).toBe("?w=2026-11-16");
    expect(withWeekParam("?a=1", "2026-11-16")).toBe("?a=1&w=2026-11-16");
    expect(withWeekParam("?a=1&w=1990-01-01&b=2", "2026-11-16")).toBe("?a=1&w=2026-11-16&b=2");
  });
});
