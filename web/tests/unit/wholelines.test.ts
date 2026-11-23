// The key's notes show whole lines only (finish review: a cut line once faded over the season
// strip). wholeLinesHeight picks where the notes' viewport may end.
import { describe, expect, it } from "vitest";
import { wholeLinesHeight } from "@/ui/wholeLines";

const line = (top: number, h = 20) => ({ top, bottom: top + h });

describe("wholeLinesHeight", () => {
  it("ends the viewport under the last line that fits whole", () => {
    expect(wholeLinesHeight([line(0), line(20), line(40)], 55)).toBe(40);
  });

  it("keeps every line when all fit", () => {
    expect(wholeLinesHeight([line(0), line(20)], 60)).toBe(40);
  });

  it("shows nothing when not even the first line fits", () => {
    expect(wholeLinesHeight([line(2), line(22)], 19)).toBe(0);
  });

  it("never cuts through a box that spans lines (a swatch beside wrapped text)", () => {
    // A 28 px chip beside one text line, then a second row from 28.
    const rows = [{ top: 0, bottom: 28 }, line(6, 16), line(28)];
    expect(wholeLinesHeight(rows, 30)).toBe(28);
    expect(wholeLinesHeight(rows, 27)).toBe(0);
    // A chip from 0 to 28 beside text wrapped on two lines (4-20, 20-36): 20 would cut the chip,
    // 28 the second line.
    expect(wholeLinesHeight([{ top: 0, bottom: 28 }, line(4, 16), line(20, 16)], 30)).toBe(0);
    expect(wholeLinesHeight([{ top: 0, bottom: 28 }, line(4, 16), line(20, 16)], 36)).toBe(36);
  });

  it("tolerates sub-pixel rounding at the edges", () => {
    expect(wholeLinesHeight([line(0), line(20.3)], 40.5)).toBe(40.3);
  });
});
