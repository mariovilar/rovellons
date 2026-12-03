import { describe, expect, it } from "vitest";
import { findsSentence, formatE4, pushSentences, shareSentence, totalsSentence } from "@/explain/templates";
import { ca } from "@/strings/ca";

describe("templates", () => {
  it("test_share_sentence", () => {
    const s = shareSentence(1234, 980, 1500);
    expect(s).toContain("12,3");
    expect(s).toContain("9,8");
    expect(s).toContain("15,0");
    expect(s).toContain("interval del 95%");
  });

  it("formats e4 values with one decimal and a comma", () => {
    expect(formatE4(1234)).toBe("12,3");
    expect(formatE4(1500)).toBe("15,0");
    expect(formatE4(0)).toBe("0,0");
  });

  it("rounds half up with integer arithmetic", () => {
    expect(formatE4(5)).toBe("0,1");
    expect(formatE4(15)).toBe("0,2");
    expect(formatE4(25)).toBe("0,3");
    expect(formatE4(1035)).toBe("10,4");
    expect(formatE4(1235)).toBe("12,4");
    expect(formatE4(1245)).toBe("12,5");
    expect(formatE4(9995)).toBe("100,0");
    expect(formatE4(10000)).toBe("100,0");
  });

  it("test_push_sentences_order_and_limit", () => {
    // 32 = digits (rain, october, tmax, tmin) = (+1, 0, -1, 0)
    expect(pushSentences(32, "2026-11-16")).toEqual([ca.push.rain.up, ca.push.tmax.down]);
    // 80 = all four up: limited to the first two, rain and october
    expect(pushSentences(80, "2026-11-16")).toEqual([ca.push.rain.up, ca.push.october.up]);
    expect(pushSentences(40, "2026-11-16")).toEqual([]);
  });

  it("test_october_only_in_nov_dec", () => {
    // 40 + 3 = october up only
    expect(pushSentences(43, "2026-10-05")).toEqual([]);
    expect(pushSentences(43, "2026-11-02")).toEqual([ca.push.october.up]);
    expect(pushSentences(43, "2026-09-28")).toEqual([]);
    // 80 in October: rain, tmax (october skipped)
    expect(pushSentences(80, "2026-10-05")).toEqual([ca.push.rain.up, ca.push.tmax.up]);
  });

  it("down variants are the up sentences with sota / baixes", () => {
    expect(ca.push.rain.down).toBe(
      "Pluja dels últims 28 dies per sota del normal en aquesta zona",
    );
    expect(ca.push.tmin.down).toBe("Mínimes de les dues últimes setmanes més baixes que de costum");
    expect(pushSentences(0, "2026-11-16")).toEqual([ca.push.rain.down, ca.push.october.down]);
  });

  it("test_finds_sentences", () => {
    expect(findsSentence(0, 0)).toBe(ca.finds.none);
    expect(findsSentence(2, 5)).toBe(
      "Aquesta setmana: 2 dies amb rovellons de 5 dies amb registres de bolets.",
    );
    expect(findsSentence(1, 1)).toBe(
      "Aquesta setmana: 1 dia amb rovellons de 1 dia amb registres de bolets.",
    );
    expect(totalsSentence(0, 1)).toMatch(/^En totes les temporades: 0 dies amb rovellons de 1 dia amb registres/);
  });
});
