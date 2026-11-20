// End-to-end smoke test of the static export (out/) built from the fixture bundle
// (web/fixtures/bundle: 6 cells, latest week 2026-08-17). Run: npm run build && npm run e2e.
import { expect, type Page, test } from "@playwright/test";
import { cellToLatLng } from "h3-js";
import { initialView, mapPadding } from "../../src/map/view";
import { ca } from "../../src/strings/ca";

const FIXTURE_CELLS = "6";
const LATEST_WEEK = "2026-08-17";
const PREVIOUS_WEEK = "2026-08-10";
// A Solsona cell: p_e4 = 460 at the latest week, between the thresholds 293 and 513, so "mitjà".
const CLICK_CELL = { h3: "873944d68ffffff", band: ca.bands[2] };
const PRADES = { latitude: 41.31, longitude: 0.99 };

// The basemap is not under test: the ICGC style is replaced by a plain background (no tiles,
// no glyphs) and every other off-site request is refused, so the run needs no network.
const BLANK_BASEMAP = {
  version: 8,
  sources: {},
  layers: [{ id: "paper", type: "background", paint: { "background-color": "#f4f2ee" } }],
};

const VIEWPORTS = [
  { name: "desktop", width: 1280, height: 800 },
  { name: "phone", width: 360, height: 640 },
];

/** Page errors, console errors and failed requests seen while the test runs. */
function watch(page: Page): string[] {
  const problems: string[] = [];
  page.on("pageerror", (e) => problems.push(`pageerror: ${e.message}`));
  page.on("console", (m) => {
    if (m.type() === "error") problems.push(`console: ${m.text()}`);
  });
  page.on("requestfailed", (r) => {
    if (new URL(r.url()).hostname === "localhost") {
      problems.push(`requestfailed: ${r.url()} ${r.failure()?.errorText}`);
    }
  });
  return problems;
}

async function open(page: Page, path = "/"): Promise<void> {
  await page.route("**/*", (route) => {
    const url = new URL(route.request().url());
    if (url.hostname === "localhost") return route.continue();
    if (url.pathname.endsWith("/icgc_mapa_base_gris.json")) {
      return route.fulfill({ json: BLANK_BASEMAP, headers: { "access-control-allow-origin": "*" } });
    }
    return route.abort();
  });
  await page.goto(path);
  const map = page.getByRole("region", { name: ca.map.label });
  await expect(map).toHaveAttribute("data-cells", FIXTURE_CELLS, { timeout: 30_000 });
  await expect(map).toHaveAttribute("aria-busy", "false");
}

/** Viewport position of a cell centre in the initial view (Web Mercator, 512 px tiles). */
async function cellPoint(page: Page, h3: string): Promise<{ x: number; y: number }> {
  const box = await page.getByRole("region", { name: ca.map.label }).boundingBox();
  if (!box) throw new Error("map has no box");
  // The first view fits Catalonia clear of the week panel (the same functions MapView uses).
  const panel = await page.locator("[data-map-panel]").boundingBox();
  const view = initialView(box.width, box.height, mapPadding(box.width, box.height, panel));
  const scale = 512 * 2 ** view.zoom;
  const merc = (lng: number, lat: number) => {
    const r = (lat * Math.PI) / 180;
    return [
      ((lng + 180) / 360) * scale,
      (0.5 - Math.log(Math.tan(Math.PI / 4 + r / 2)) / (2 * Math.PI)) * scale,
    ];
  };
  const [lat, lng] = cellToLatLng(h3);
  const [cx, cy] = merc(view.lng, view.lat);
  const [px, py] = merc(lng, lat);
  return { x: box.x + box.width / 2 + (px - cx), y: box.y + box.height / 2 + (py - cy) };
}

async function scrollWidth(page: Page): Promise<number> {
  return page.evaluate(() => document.documentElement.scrollWidth);
}

for (const vp of VIEWPORTS) {
  test.describe(`${vp.name} ${vp.width}x${vp.height}`, () => {
    test.use({
      viewport: { width: vp.width, height: vp.height },
      geolocation: PRADES,
      permissions: ["geolocation"],
    });

    test("shows the map canvas and the status bar, without horizontal scroll", async ({ page }) => {
      const problems = watch(page);
      await open(page);
      const canvas = page.locator("canvas.maplibregl-canvas");
      await expect(canvas).toBeVisible();
      const box = await canvas.boundingBox();
      expect(box?.width).toBeGreaterThan(0);
      expect(box?.height).toBeGreaterThan(0);
      // "Actualitzat: <date>"
      await expect(page.getByText(new RegExp(`^${ca.status.updated("")}`))).toBeVisible();
      await expect(page.getByRole("slider", { name: ca.week.slider })).toBeVisible();
      await expect(page.getByText(ca.legend.title)).toBeVisible();
      expect(await scrollWidth(page)).toBeLessThanOrEqual(vp.width);
      expect(problems).toEqual([]);
    });

    test("moving the slider back one week changes the URL week", async ({ page }) => {
      const problems = watch(page);
      await open(page);
      await expect(page).toHaveURL(new RegExp(`[?&]w=${LATEST_WEEK}`));
      await page.getByRole("button", { name: ca.week.prevLabel }).click();
      await expect(page).toHaveURL(new RegExp(`[?&]w=${PREVIOUS_WEEK}`));
      await expect(page.getByRole("region", { name: ca.map.label })).toHaveAttribute(
        "aria-busy",
        "false",
      );
      expect(problems).toEqual([]);
    });

    test("a prop meu, located at Prades, lists 1 to 5 cells", async ({ page }) => {
      const problems = watch(page);
      await open(page);
      await page.getByRole("button", { name: ca.nearby.button, exact: true }).click();
      const cards = page.getByRole("list", { name: ca.nearby.results }).getByRole("listitem");
      await expect(cards.first()).toBeVisible();
      const n = await cards.count();
      expect(n).toBeGreaterThanOrEqual(1);
      expect(n).toBeLessThanOrEqual(5);
      await expect(page.getByRole("slider", { name: ca.week.slider })).toBeVisible();
      expect(await scrollWidth(page)).toBeLessThanOrEqual(vp.width);
      expect(problems).toEqual([]);
    });

    test("a click on a cell opens its panel with the band name", async ({ page }) => {
      const problems = watch(page);
      await open(page);
      const { x, y } = await cellPoint(page, CLICK_CELL.h3);
      expect(x).toBeGreaterThan(0);
      expect(x).toBeLessThan(vp.width);
      const panel = page.getByRole("complementary", { name: ca.panel.title });
      // deck.gl may not have drawn the layer on the very first frame: retry the click.
      await expect(async () => {
        await page.mouse.click(x, y);
        await expect(panel).toBeVisible({ timeout: 1_000 });
      }).toPass({ timeout: 15_000 });
      await expect(panel.getByText(CLICK_CELL.band, { exact: true })).toBeVisible();
      await expect(panel.getByRole("button", { name: ca.panel.close })).toBeVisible();
      expect(await scrollWidth(page)).toBeLessThanOrEqual(vp.width);
      expect(problems).toEqual([]);
    });
  });
}
