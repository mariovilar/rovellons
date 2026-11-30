// The site's shadcn semantic tokens in globals.css, checked by computation in both schemes: text
// at least 4.5:1 (WCAG 1.4.3), control boundaries at least 3:1 (WCAG 1.4.11), and the folio's
// rules (cream background, walnut-sepia night, leaf-green primary, saffron bands).
import { readFileSync } from "node:fs";
import path from "node:path";
import { describe, expect, it } from "vitest";
import { THEME_COLOR } from "@/app/theme";
import { MAP_COLOURS, PALETTE, type Scheme } from "@/map/palette";
import { FLOAT_QUERY } from "@/map/view";
import { NAV_QUERY } from "@/ui/SiteNav";
import { contrast, oklch } from "./color";

const css = readFileSync(path.resolve(__dirname, "../../src/app/globals.css"), "utf8");

/** The text of the first block that starts with `opener`, braces balanced. */
function block(opener: string): string {
  const start = css.indexOf(opener);
  if (start < 0) throw new Error(`no block ${opener}`);
  let depth = 0;
  for (let i = css.indexOf("{", start); i < css.length; i++) {
    if (css[i] === "{") depth++;
    if (css[i] === "}" && --depth === 0) return css.slice(start, i);
  }
  throw new Error(`unclosed block ${opener}`);
}

/** The `--name: #hex` declarations of a block. */
function colours(text: string): Record<string, string> {
  const out: Record<string, string> = {};
  for (const m of text.matchAll(/--([a-z0-9-]+):\s*(#[0-9a-fA-F]{6})\s*;/g)) out[m[1]] = m[2].toLowerCase();
  return out;
}

const theme = block("@theme static");
const light = colours(block(":root {"));
// The dark tokens follow the theme attribute next-themes sets on <html> (the reader's choice, or
// the system's scheme while nothing is chosen), not the media query alone.
const dark = { ...light, ...colours(block(':root[data-theme="dark"] {')) };
const schemes = { light, dark } as const;

describe.each(Object.entries(schemes))("%s scheme", (name, t) => {
  it("defines every token of the interface", () => {
    for (const key of [
      "background", "foreground", "card", "card-foreground", "popover", "popover-foreground",
      "primary", "primary-foreground", "secondary", "secondary-foreground", "muted",
      "muted-foreground", "accent", "accent-foreground", "destructive", "border", "input", "ring",
      "rule-strong", "sage",
    ]) {
      expect(t[key], key).toMatch(/^#[0-9a-f]{6}$/);
    }
  });

  it("sets text at least 4.5:1 on the background and on cards", () => {
    for (const surface of [t.background, t.card]) {
      expect(contrast(t.foreground, surface)).toBeGreaterThanOrEqual(4.5);
      expect(contrast(t["muted-foreground"], surface)).toBeGreaterThanOrEqual(4.5);
      // Links, the focus ring and the active mark are leaf green.
      expect(contrast(t.primary, surface)).toBeGreaterThanOrEqual(4.5);
      expect(contrast(t.destructive, surface)).toBeGreaterThanOrEqual(4.5);
    }
    expect(t.ring).toBe(t.primary);
    expect(contrast(t["primary-foreground"], t.primary)).toBeGreaterThanOrEqual(4.5);
    for (const fill of ["secondary", "muted", "accent"]) {
      expect(contrast(t[`${fill}-foreground`] ?? t.foreground, t[fill])).toBeGreaterThanOrEqual(4.5);
    }
    expect(contrast(t["muted-foreground"], t.muted)).toBeGreaterThanOrEqual(4.5);
    expect(t["card-foreground"]).toBe(t.foreground);
    expect(t["popover-foreground"]).toBe(t.foreground);
  });

  it("draws control boundaries at least 3:1", () => {
    for (const surface of [t.background, t.card]) {
      expect(contrast(t["rule-strong"], surface)).toBeGreaterThanOrEqual(3);
      expect(contrast(t.input, surface)).toBeGreaterThanOrEqual(3);
    }
  });

  it("keeps leaf green for actions (primary): a green hue, not the forecast's", () => {
    const h = oklch(t.primary)[2];
    expect(h).toBeGreaterThanOrEqual(130);
    expect(h).toBeLessThanOrEqual(165);
  });

  it("keeps the light band tokens off the map, and follows the scheme's basemap with --basemap", () => {
    expect([0, 1, 2, 3, 4].map((b) => t[`band-${b}`])).toEqual(PALETTE.light);
    expect(t.basemap).toBe(MAP_COLOURS[name as Scheme].surface);
    // The attribution's map ink on the map's colour.
    expect(contrast(t["map-ink"], t.basemap)).toBeGreaterThanOrEqual(4.5);
  });
});

describe("grounds", () => {
  it("light: plate cream, warm and pale", () => {
    const [L, C, h] = oklch(light.background);
    expect(L).toBeGreaterThan(0.93);
    expect(C).toBeGreaterThan(0.01);
    expect(C).toBeLessThan(0.04);
    expect(h).toBeGreaterThanOrEqual(70);
    expect(h).toBeLessThanOrEqual(100);
  });

  it("dark: the folio at night, a walnut-sepia ground, not a neutral near-black", () => {
    const [L, C, h] = oklch(dark.background);
    expect(L).toBeLessThan(0.28);
    expect(C).toBeGreaterThan(0.01);
    expect(h).toBeGreaterThanOrEqual(40);
    expect(h).toBeLessThanOrEqual(80);
  });
});

describe("theme switch", () => {
  it("switches the tokens on the theme attribute, so a chosen light beats a dark system", () => {
    expect(css).toMatch(/:root\[data-theme="dark"\]\s*\{/);
    // The media query only ever reaches a page without the attribute (no JavaScript).
    const media = block("@media (prefers-color-scheme: dark)");
    expect(media).toMatch(/^@media \(prefers-color-scheme: dark\) \{\s*:root:not\(\[data-theme\]\) \{/);
    expect(css.match(/prefers-color-scheme/g)).toHaveLength(1);
  });

  it("keeps the no-JS dark block identical to the attribute's dark block", () => {
    const noJs = colours(block("@media (prefers-color-scheme: dark)"));
    const attr = colours(block(':root[data-theme="dark"] {'));
    expect(Object.keys(attr).length).toBeGreaterThan(20);
    expect(noJs).toEqual(attr);
    const scheme = (text: string) => text.match(/color-scheme:\s*(\w+)/)?.[1];
    expect(scheme(block("@media (prefers-color-scheme: dark)"))).toBe("dark");
    expect(scheme(block(':root[data-theme="dark"] {'))).toBe("dark");
  });

  it("points Tailwind's dark variant at the same attribute", () => {
    expect(css).toMatch(/@custom-variant dark \(&:where\(\[data-theme="dark"\], \[data-theme="dark"\] \*\)\);/);
  });
});

describe("values kept in step outside the CSS", () => {
  it("colours the browser bar with each scheme's background", () => {
    expect(THEME_COLOR.light).toBe(light.background);
    expect(THEME_COLOR.dark).toBe(dark.background);
  });

  it("swaps the menu for the inline links at --breakpoint-nav", () => {
    const bp = theme.match(/--breakpoint-nav:\s*([0-9.]+rem)\s*;/)?.[1];
    expect(bp).toBeTruthy();
    expect(NAV_QUERY).toBe(`(min-width: ${bp})`);
  });

  it("lays out the floating panel at the `float` variant's media query", () => {
    // mapPadding and the focus offset read FLOAT_QUERY; the page lays out with `float:`.
    const q = css.match(/@custom-variant float \(@media ([^;]+)\);/)?.[1];
    expect(q).toBeTruthy();
    expect(FLOAT_QUERY).toBe(q);
  });

  it("makes the interface face Tailwind's default sans", () => {
    expect(theme).toMatch(/--font-sans:\s*var\(--font-ui\)\s*;/);
  });
});
