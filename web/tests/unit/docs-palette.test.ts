// The docs theme (docs/stylesheets/extra.css) repeats the site's folio colours as --rv-* tokens,
// because MkDocs cannot read globals.css. This test keeps the two copies equal in both schemes.
import { readFileSync } from "node:fs";
import path from "node:path";
import { describe, expect, it } from "vitest";
import { BAND0_EDGE, PALETTE } from "@/map/palette";

const root = path.resolve(__dirname, "../../..");
const site = readFileSync(path.join(root, "web/src/app/globals.css"), "utf8");
const docs = readFileSync(path.join(root, "docs/stylesheets/extra.css"), "utf8");

/** The text of the first block that starts with `opener`, braces balanced. */
function block(css: string, opener: string): string {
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

const siteLight = colours(block(site, ":root {"));
const siteDark = { ...siteLight, ...colours(block(site, ':root[data-theme="dark"] {')) };
const docsLight = colours(block(docs, '[data-md-color-scheme="default"] {'));
const docsDark = colours(block(docs, '[data-md-color-scheme="slate"] {'));

// docs token → site token.
const SHARED: Record<string, string> = {
  "rv-ground": "background",
  "rv-card": "card",
  "rv-ink": "foreground",
  "rv-ink-muted": "muted-foreground",
  "rv-green": "primary",
  "rv-rule-strong": "rule-strong",
  "rv-rule": "border",
  "rv-tint": "secondary",
  "rv-selection": "selection",
};

describe.each([
  ["light", docsLight, siteLight],
  ["dark", docsDark, siteDark],
] as const)("%s scheme", (_name, d, s) => {
  it.each(Object.entries(SHARED))("docs --%s equals site --%s", (docsKey, siteKey) => {
    expect(d[docsKey], docsKey).toMatch(/^#[0-9a-f]{6}$/);
    expect(d[docsKey]).toBe(s[siteKey]);
  });
});

describe("the etched mark's zones", () => {
  it("are the band colours in light mode (band 0 as its outline colour)", () => {
    const expected = [BAND0_EDGE, ...PALETTE.light.slice(1)];
    expect([0, 1, 2, 3, 4].map((z) => docsLight[`rv-mark-zone-${z}`])).toEqual(expected);
  });

  it("match the site's night tints in dark mode", () => {
    for (const z of [0, 1, 2, 3, 4]) {
      expect(docsDark[`rv-mark-zone-${z}`], `zone ${z}`).toBe(siteDark[`mark-zone-${z}`]);
    }
  });
});
