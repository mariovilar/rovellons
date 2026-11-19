import { describe, expect, it } from "vitest";
import { formatDate } from "@/lib/dates";

describe("formatDate", () => {
  it("keeps a date-only field on its calendar date", () => {
    expect(formatDate("2026-08-16")).toBe("16/08/2026");
  });

  it("reads a timestamp in Europe/Madrid (CEST and CET)", () => {
    expect(formatDate("2026-08-22T23:30:00Z")).toBe("23/08/2026");
    expect(formatDate("2026-01-15T23:30:00Z")).toBe("16/01/2026");
    expect(formatDate("2026-01-15T22:30:00Z")).toBe("15/01/2026");
  });
});
