// The docs side of the shared light/dark choice: docs/overrides/partials/theme-sync.html runs in
// Material's <head> (extrahead), turns the site's stored choice into Material's own __palette
// before Material reads it, and writes the choice back when the docs toggle is used.
import { readFileSync } from "node:fs";
import path from "node:path";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { THEME_STORAGE_KEY } from "@/app/theme";

const root = path.resolve(__dirname, "../../..");
const partial = readFileSync(path.join(root, "docs/overrides/partials/theme-sync.html"), "utf8");
const main = readFileSync(path.join(root, "docs/overrides/main.html"), "utf8");
const mkdocs = readFileSync(path.join(root, "mkdocs.yml"), "utf8");

const script = partial.match(/<script>([\s\S]*?)<\/script>/)?.[1] ?? "";
// Material's __palette key: its storage scope (the docs' base URL) + ".__palette".
const PALETTE_KEY = "/docs/.__palette";
// Material's entries for mkdocs.yml's two schemes (index 0 light, index 1 dark).
const LIGHT_ENTRY = {
  index: 0,
  color: { media: "(prefers-color-scheme: light)", scheme: "default", primary: "custom", accent: "custom" },
};
const DARK_ENTRY = {
  index: 1,
  color: { media: "(prefers-color-scheme: dark)", scheme: "slate", primary: "custom", accent: "custom" },
};

type Globals = typeof globalThis & {
  __md_scope: URL;
  __md_get: (key: string) => unknown;
  __md_set: (key: string, value: unknown) => void;
};

const lightListeners = new Set<() => void>();
let systemLight = true;

/** Material's helpers (partials/javascripts/base.html), then the partial's script. */
function runPartial() {
  const g = globalThis as Globals;
  g.__md_scope = new URL("/docs/", location.href);
  g.__md_get = (key) => JSON.parse(localStorage.getItem(`${g.__md_scope.pathname}.${key}`) as string);
  g.__md_set = (key, value) => localStorage.setItem(`${g.__md_scope.pathname}.${key}`, JSON.stringify(value));
  new Function(script)();
}

function paletteInput(scheme: "default" | "slate"): HTMLInputElement {
  const input = document.createElement("input");
  input.type = "radio";
  input.name = "__palette";
  input.setAttribute("data-md-color-scheme", scheme);
  document.body.append(input);
  return input;
}

beforeEach(() => {
  localStorage.clear();
  document.body.innerHTML = "";
  lightListeners.clear();
  systemLight = true;
  vi.stubGlobal(
    "matchMedia",
    vi.fn((query: string) => ({
      get matches() {
        return query === "(prefers-color-scheme: light)" ? systemLight : !systemLight;
      },
      media: query,
      addEventListener: (_type: string, fn: () => void) => lightListeners.add(fn),
      removeEventListener: (_type: string, fn: () => void) => lightListeners.delete(fn),
      addListener: (fn: () => void) => lightListeners.add(fn),
      removeListener: (fn: () => void) => lightListeners.delete(fn),
    })),
  );
});

describe("docs theme sync (theme-sync.html)", () => {
  it("is included in Material's extrahead block, so it runs in <head> before the palette script", () => {
    expect(main).toMatch(/\{%\s*extends\s+"base\.html"\s*%\}/);
    expect(main).toMatch(/\{%\s*block extrahead\s*%\}[\s\S]*partials\/theme-sync\.html[\s\S]*\{%\s*endblock\s*%\}/);
    expect(script.length).toBeGreaterThan(0);
  });

  it("uses the site's storage key", () => {
    expect(script).toContain(JSON.stringify(THEME_STORAGE_KEY));
  });

  it("opens the docs dark after dark was chosen on the site", () => {
    localStorage.setItem(THEME_STORAGE_KEY, "dark");
    runPartial();
    expect(JSON.parse(localStorage.getItem(PALETTE_KEY) as string)).toEqual({
      index: 1,
      color: { media: "(prefers-color-scheme: dark)", scheme: "slate", primary: "custom", accent: "custom" },
    });
  });

  it("opens the docs light after light was chosen on the site, over an older docs choice", () => {
    localStorage.setItem(PALETTE_KEY, JSON.stringify({ index: 1, color: { scheme: "slate" } }));
    localStorage.setItem(THEME_STORAGE_KEY, "light");
    runPartial();
    expect(JSON.parse(localStorage.getItem(PALETTE_KEY) as string)).toEqual({
      index: 0,
      color: { media: "(prefers-color-scheme: light)", scheme: "default", primary: "custom", accent: "custom" },
    });
  });

  // Material's inline header script applies only a stored palette (the body ships "default"):
  // with nothing chosen, the system's scheme is written so a dark system opens dark, no flash.
  it("without a stored choice, writes the system's scheme over Material's remembered palette (dark system)", () => {
    systemLight = false;
    localStorage.setItem(PALETTE_KEY, JSON.stringify(LIGHT_ENTRY));
    runPartial();
    expect(JSON.parse(localStorage.getItem(PALETTE_KEY) as string)).toEqual(DARK_ENTRY);
    expect(localStorage.getItem(THEME_STORAGE_KEY)).toBeNull();
  });

  it("without a stored choice, writes the system's scheme over Material's remembered palette (light system)", () => {
    localStorage.setItem(PALETTE_KEY, JSON.stringify(DARK_ENTRY));
    runPartial();
    expect(JSON.parse(localStorage.getItem(PALETTE_KEY) as string)).toEqual(LIGHT_ENTRY);
  });

  it("follows a live system change while nothing is stored, and not after a choice", () => {
    runPartial();
    expect(JSON.parse(localStorage.getItem(PALETTE_KEY) as string)).toEqual(LIGHT_ENTRY);
    systemLight = false;
    for (const fn of lightListeners) fn();
    expect(JSON.parse(localStorage.getItem(PALETTE_KEY) as string)).toEqual(DARK_ENTRY);
    expect(localStorage.getItem(THEME_STORAGE_KEY)).toBeNull();

    localStorage.setItem(THEME_STORAGE_KEY, "light");
    localStorage.setItem(PALETTE_KEY, "{}");
    for (const fn of lightListeners) fn();
    expect(localStorage.getItem(PALETTE_KEY)).toBe("{}");
  });

  it("stores dark or light when the docs toggle is used", () => {
    runPartial();
    const slate = paletteInput("slate");
    const light = paletteInput("default");
    slate.dispatchEvent(new Event("change", { bubbles: true }));
    expect(localStorage.getItem(THEME_STORAGE_KEY)).toBe("dark");
    // Material's keyboard path dispatches a change that may not bubble: caught in the capture phase.
    light.dispatchEvent(new Event("change"));
    expect(localStorage.getItem(THEME_STORAGE_KEY)).toBe("light");
  });

  it("ignores other inputs' changes", () => {
    runPartial();
    const other = document.createElement("input");
    other.name = "__drawer";
    document.body.append(other);
    other.dispatchEvent(new Event("change", { bubbles: true }));
    expect(localStorage.getItem(THEME_STORAGE_KEY)).toBeNull();
  });

  it("mirrors mkdocs.yml's two palette schemes (light first, dark second)", () => {
    const entries = [...mkdocs.matchAll(/- media: "([^"]+)"\s+scheme: (\w+)\s+primary: (\w+)\s+accent: (\w+)/g)];
    expect(entries.map((m) => m.slice(1))).toEqual([
      ["(prefers-color-scheme: light)", "default", "custom", "custom"],
      ["(prefers-color-scheme: dark)", "slate", "custom", "custom"],
    ]);
  });
});
