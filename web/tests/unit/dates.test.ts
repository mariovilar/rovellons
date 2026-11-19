import { afterEach, describe, expect, it, vi } from "vitest";
import { formatDate } from "@/lib/dates";
import { ca } from "@/strings/ca";

// A Date that, like some browsers, cannot parse a timestamp with more than three fractional
// digits (outside the ECMAScript date-time string format).
const RealDate = Date;
class StrictDate extends RealDate {
  constructor(...args: unknown[]) {
    if (typeof args[0] === "string" && /\.\d{4,}/.test(args[0])) super(Number.NaN);
    else super(...(args as []));
  }
}

afterEach(() => vi.unstubAllGlobals());

describe("formatDate", () => {
  it("keeps a date-only field on its calendar date", () => {
    expect(formatDate("2026-08-16")).toBe("16/08/2026");
  });

  it("reads a timestamp in Europe/Madrid (CEST and CET)", () => {
    expect(formatDate("2026-08-22T23:30:00Z")).toBe("23/08/2026");
    expect(formatDate("2026-01-15T23:30:00Z")).toBe("16/01/2026");
    expect(formatDate("2026-01-15T22:30:00Z")).toBe("15/01/2026");
  });

  it("reads a timestamp with six fractional digits without relying on Date parsing", () => {
    vi.stubGlobal("Date", StrictDate);
    // The real manifest's generated_at.
    expect(formatDate("2026-11-17T22:39:54.789672Z")).toBe("17/11/2026");
    // 23:39 UTC is past midnight in Madrid (CET, UTC+1).
    expect(formatDate("2026-11-17T23:39:54.789672Z")).toBe("18/11/2026");
  });

  it("reads a timestamp with a numeric offset", () => {
    expect(formatDate("2026-11-17T00:30:00+02:00")).toBe("16/11/2026");
  });

  it("never throws: an unparseable value gives a readable fallback", () => {
    for (const bad of ["", "ahir", "2026-13-45", "2026-02-30T10:00:00Z", "2026-11-17T25:00:00Z"]) {
      expect(() => formatDate(bad)).not.toThrow();
    }
    expect(formatDate("ahir")).toBe(ca.dates.unknown);
    expect(formatDate("2026-13-45")).toBe(ca.dates.unknown);
  });

  it("falls back to the date part of a timestamp it cannot read", () => {
    expect(formatDate("2026-11-17T22:39:54.789672 UTC")).toBe("17/11/2026");
  });
});
