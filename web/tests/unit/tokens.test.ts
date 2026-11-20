// The site's colour tokens in globals.css, checked by computation in both schemes: text at
// least 4.5:1 (WCAG 1.4.3), control boundaries at least 3:1 (WCAG 1.4.11), and the world's
// rules (plate white, pine-green dark ground, verdigris action, saffron bands).
import { readFileSync } from "node:fs";
import path from "node:path";
import { describe, expect, it } from "vitest";
import { PALETTE } from "@/map/palette";
import { contrast, oklch } from "./color";

const css = readFileSync(path.resolve(__dirname, "../../src/app/globals.css"), "utf8");

/** The `--color-*: #hex` declarations inside the first block that starts with `opener`. */
function colours(opener: string): Record<string, string> {
  const start = css.indexOf(opener);
  if (start < 0) throw new Error(`no block ${opener}`);
  let depth = 0;
  let end = start;
  for (let i = css.indexOf("{", start); i < css.length; i++) {
    if (css[i] === "{") depth++;
    if (css[i] === "}" && --depth === 0) {
      end = i;
      break;
    }
  }
  const block = css.slice(start, end);
  const out: Record<string, string> = {};
  for (const m of block.matchAll(/--color-([a-z0-9-]+):\s*(#[0-9a-fA-F]{6})\s*;/g)) out[m[1]] = m[2].toLowerCase();
  return out;
}

const light = colours("@theme static");
const dark = { ...light, ...colours("@media (prefers-color-scheme: dark)") };
const schemes = { light, dark } as const;

describe.each(Object.entries(schemes))("%s scheme", (_name, t) => {
  it("defines every token of the interface", () => {
    for (const key of ["ground", "plate", "ink", "ink-muted", "rule", "rule-strong", "verdet", "verdet-ink"]) {
      expect(t[key], key).toMatch(/^#[0-9a-f]{6}$/);
    }
  });

  it("sets text at least 4.5:1 on the ground and on plates", () => {
    for (const surface of [t.ground, t.plate]) {
      expect(contrast(t.ink, surface)).toBeGreaterThanOrEqual(4.5);
      expect(contrast(t["ink-muted"], surface)).toBeGreaterThanOrEqual(4.5);
      // Links and the focus ring are verdigris.
      expect(contrast(t.verdet, surface)).toBeGreaterThanOrEqual(4.5);
    }
    expect(contrast(t["verdet-ink"], t.verdet)).toBeGreaterThanOrEqual(4.5);
  });

  it("draws control boundaries at least 3:1", () => {
    for (const surface of [t.ground, t.plate]) {
      expect(contrast(t["rule-strong"], surface)).toBeGreaterThanOrEqual(3);
    }
  });

  it("keeps verdigris for actions: a blue-green hue", () => {
    const h = oklch(t.verdet)[2];
    expect(h).toBeGreaterThanOrEqual(160);
    expect(h).toBeLessThanOrEqual(200);
  });

  it("gives the bands the forecast ramp, unchanged in dark mode", () => {
    expect([0, 1, 2, 3, 4].map((b) => t[`band-${b}`])).toEqual(PALETTE.light);
  });
});

describe("grounds", () => {
  it("light: plate white, not cream", () => {
    const [L, C] = oklch(light.ground);
    expect(L).toBeGreaterThan(0.97);
    expect(C).toBeLessThan(0.01);
  });

  it("dark: a pine-needle green-black, not a neutral near-black", () => {
    const [L, C, h] = oklch(dark.ground);
    expect(L).toBeLessThan(0.25);
    expect(C).toBeGreaterThan(0.012);
    expect(h).toBeGreaterThanOrEqual(140);
    expect(h).toBeLessThanOrEqual(180);
  });
});
