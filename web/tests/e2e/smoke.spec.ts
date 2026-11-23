// End-to-end smoke test of the static export (out/) built from the fixture bundle
// (web/fixtures/bundle: 6 cells, latest week 2026-08-17). Run: npm run build && npm run e2e.
import { expect, type Locator, type Page, test } from "@playwright/test";
import { cellToLatLng } from "h3-js";
import { FLOAT_QUERY, initialView, mapPadding } from "../../src/map/view";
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
  // MapLibre's container, measured as MapView measures it to fit the view: whole pixels
  // (clientWidth/clientHeight), not the fractional box (at 360x640 the difference once moved the
  // fitted view by about the width of a fixture cell).
  const box = await page.locator(".maplibregl-map").evaluate((el) => {
    const r = el.getBoundingClientRect();
    return { x: r.left, y: r.top, width: el.clientWidth, height: el.clientHeight };
  });
  // The first view fits Catalonia clear of the week panel (the same functions MapView uses);
  // only a floating panel (the page's `float` layout) covers the map.
  const floating = await page.evaluate((q) => window.matchMedia(q).matches, FLOAT_QUERY);
  const panel = floating ? await page.locator("[data-map-panel]").boundingBox() : null;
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
      // deck.gl may not have drawn the layer on the very first frame: retry the click. On a
      // phone the fixture cell is 1-3 px wide at country zoom, beside other fixture cells, so
      // the point must be exact (cellPoint measures the map as MapView does) and every try hits
      // the same point: a try that opens a neighbour pans the map (the phone's cell sheet), and
      // no later try could recover.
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

/**
 * The locator's centre is inside the viewport and is not covered by another element. The centre
 * of its first line box is used, so a link wrapped onto two lines is tested on its own text.
 */
async function expectReachable(page: Page, name: string, locator: Locator): Promise<void> {
  const vp = page.viewportSize();
  if (!vp) throw new Error("no viewport");
  const at = await locator.evaluate((el) => {
    const r = el.getClientRects()[0] ?? el.getBoundingClientRect();
    const x = r.left + r.width / 2;
    const y = r.top + r.height / 2;
    const top = document.elementFromPoint(x, y);
    return { x, y, hit: !!top && (el === top || el.contains(top)) };
  });
  expect(at.x, `${name} x`).toBeGreaterThanOrEqual(0);
  expect(at.x, `${name} x`).toBeLessThanOrEqual(vp.width);
  expect(at.y, `${name} y`).toBeGreaterThanOrEqual(0);
  expect(at.y, `${name} y`).toBeLessThanOrEqual(vp.height);
  expect(at.hit, `${name} is not covered at its centre`).toBe(true);
}

/** Everything a reader needs on a short screen, each on screen and uncovered. */
async function expectShortScreenReachable(page: Page): Promise<void> {
  await expectReachable(page, "privacy line", page.getByText(ca.nearby.privacy));
  await expectReachable(page, "week label", page.locator("[data-week-label]"));
  await expectReachable(page, "slider", page.getByRole("slider", { name: ca.week.slider }));
  await expectReachable(page, "previous week", page.getByRole("button", { name: ca.week.prevLabel }));
  await expectReachable(page, "next week", page.getByRole("button", { name: ca.week.nextLabel }));
  await expectReachable(page, "a prop meu", page.getByRole("button", { name: ca.nearby.button, exact: true }));
  await expectReachable(page, "attribution", page.getByRole("link", { name: ca.map.attribution.icgc[0].text }));
}

/**
 * The week slider keeps a usable track (at least 120 px) and, with `plates`, the key shows its
 * row of five band plates, each on screen and uncovered (Task 2 review, fix round 4: in a narrow
 * side column the slider once shrank to its thumb and the key to its title).
 */
async function expectSliderAndKey(page: Page, plates: boolean): Promise<void> {
  // The slider role sits on the thumb (Radix); the track is its root, the shadcn slider's box.
  const slider = await page
    .getByRole("slider", { name: ca.week.slider })
    .locator('xpath=ancestor::*[@data-slot="slider"][1]')
    .boundingBox();
  if (!slider) throw new Error("slider has no box");
  expect(slider.width, "slider track width").toBeGreaterThanOrEqual(120);
  if (!plates) return;
  const items = page.getByRole("list", { name: ca.legend.title }).getByRole("listitem");
  await expect(items).toHaveCount(ca.bands.length);
  for (let band = 0; band < ca.bands.length; band++) {
    await expectReachable(page, `band plate ${ca.bands[band]}`, items.nth(band));
  }
}

// Short and landscape viewports (Task 2 review): the week panel's pinned rows, "a prop meu" (with
// its results) and the basemap attribution stay on screen and uncovered, at rest and with results.
// The slider keeps a usable track; the key's plates show in the docked side column (568x320 is a
// 320 px phone turned; since the Task 3 review every screen up to 45rem tall docks, 1280x620
// included, so the plates are checked with results open everywhere here).
for (const vp of [
  { width: 568, height: 320, side: true },
  { width: 667, height: 375, side: true },
  { width: 844, height: 390, side: true },
  { width: 1280, height: 620, side: true },
]) {
  test.describe(`short ${vp.width}x${vp.height}`, () => {
    test.use({ viewport: { width: vp.width, height: vp.height }, geolocation: PRADES, permissions: ["geolocation"] });

    test("keeps the week controls, the key, 'a prop meu' and the attribution reachable", async ({ page }) => {
      test.setTimeout(60_000);
      const problems = watch(page);
      await open(page);
      // One week back, so both week buttons are enabled (a disabled button takes no pointer
      // events, so elementFromPoint looks through it).
      await page.getByRole("button", { name: ca.week.prevLabel }).click();
      await expect(page).toHaveURL(new RegExp(`[?&]w=${PREVIOUS_WEEK}`));
      await expectShortScreenReachable(page);
      await expectPinnedRowsApart(page);
      await expectSliderAndKey(page, true);

      // With "a prop meu" open and its results listed, the same, plus the first result card.
      await page.getByRole("button", { name: ca.nearby.button, exact: true }).click();
      const cards = page.getByRole("list", { name: ca.nearby.results }).getByRole("listitem");
      await expect(cards.first()).toBeVisible();
      await expectShortScreenReachable(page);
      // The results are a scroll area: the first card is brought into view inside it, centred
      // (no other box on the page scrolls; on the smallest screens a card is taller than the
      // area, so it is centred rather than aligned at its top), then it must be uncovered.
      const first = cards.first().getByRole("button");
      await first.evaluate((el) => el.scrollIntoView({ block: "center" }));
      await expectReachable(page, "first result card", first);
      await expectShortScreenReachable(page);
      await expectPinnedRowsApart(page);
      await expectSliderAndKey(page, vp.side);
      expect(await scrollWidth(page)).toBeLessThanOrEqual(vp.width);
      expect(problems).toEqual([]);
    });
  });
}

/**
 * The key's five plates are whole: each plate (arch, name and range) lies inside the viewport and
 * inside the week panel's visible box, and its arch and both caption lines are uncovered (Task 3
 * review: the season scrubber once squeezed the plates to their arch tops or out of sight).
 */
async function expectPlatesWhole(page: Page): Promise<void> {
  const items = page.getByRole("list", { name: ca.legend.title }).getByRole("listitem");
  await expect(items).toHaveCount(ca.bands.length);
  for (let band = 0; band < ca.bands.length; band++) {
    const r = await items.nth(band).evaluate((li) => {
      const box = li.getBoundingClientRect();
      const panel = li.closest("section")?.getBoundingClientRect();
      const hits = (el: Element | null) => {
        if (!el) return false;
        const b = el.getBoundingClientRect();
        const top = document.elementFromPoint(b.left + b.width / 2, b.top + b.height / 2);
        return !!top && (el === top || el.contains(top));
      };
      const caption = li.querySelector("figcaption");
      return {
        box: [box.top, box.bottom, box.left, box.right],
        panel: panel ? [panel.top, panel.bottom] : null,
        arch: hits(li.querySelector("[data-arch]")?.parentElement ?? null),
        name: hits(caption?.children[0] ?? null),
        range: hits(caption?.children[1] ?? null),
      };
    });
    const vp = page.viewportSize();
    if (!vp || !r.panel) throw new Error("no viewport or panel");
    const name = ca.bands[band];
    expect(r.box[0], `${name} plate top in view`).toBeGreaterThanOrEqual(Math.max(0, r.panel[0]) - 0.5);
    expect(r.box[1], `${name} plate bottom in view`).toBeLessThanOrEqual(Math.min(vp.height, r.panel[1]) + 0.5);
    expect(r.box[2], `${name} plate left`).toBeGreaterThanOrEqual(-0.5);
    expect(r.box[3], `${name} plate right`).toBeLessThanOrEqual(vp.width + 0.5);
    expect(r.arch, `${name} arch uncovered`).toBe(true);
    expect(r.name, `${name} name uncovered`).toBe(true);
    expect(r.range, `${name} range uncovered`).toBe(true);
  }
}

// The key's plates are the map's scale (AR P1-4): readable whole at rest in every layout, and not
// given up to "a prop meu" when its results are open. Floating (1280x800), the results also keep
// one whole card in view at rest (finish review: the slip once showed about one cut card).
for (const vp of [
  { width: 1024, height: 560, results: true, wholeCard: false },
  { width: 1280, height: 620, results: false, wholeCard: false },
  { width: 320, height: 568, results: false, wholeCard: false },
  { width: 1280, height: 800, results: true, wholeCard: true },
]) {
  test.describe(`key plates ${vp.width}x${vp.height}`, () => {
    test.use({ viewport: { width: vp.width, height: vp.height }, geolocation: PRADES, permissions: ["geolocation"] });

    test("shows the five plates whole, with names and ranges", async ({ page }) => {
      test.setTimeout(60_000);
      const problems = watch(page);
      await open(page);
      await expectPlatesWhole(page);
      if (vp.results) {
        await page.getByRole("button", { name: ca.nearby.button, exact: true }).click();
        const cards = page.getByRole("list", { name: ca.nearby.results }).getByRole("listitem");
        await expect(cards.first()).toBeVisible();
        await expectPlatesWhole(page);
        if (vp.wholeCard) await expectWholeAtRest(page, "first result card", cards.first());
        // The results keep room for a card: its centre can be brought into view, uncovered.
        const first = cards.first().getByRole("button");
        await first.evaluate((el) => el.scrollIntoView({ block: "center" }));
        await expectReachable(page, "first result card", first);
      }
      expect(problems).toEqual([]);
    });
  });
}

// Mid-height phones (Task 3 review, round 2): a 390x844 iPhone in Safari leaves about 664 px of
// viewport. The week controls stay pinned in the sheet, on screen and uncovered, and the plates
// stay whole, at rest.
for (const vp of [
  { width: 390, height: 664 },
  { width: 375, height: 667 },
  { width: 412, height: 732 },
]) {
  test.describe(`phone ${vp.width}x${vp.height}`, () => {
    test.use({ viewport: { width: vp.width, height: vp.height } });

    test("keeps the week controls in view and the plates whole", async ({ page }) => {
      const problems = watch(page);
      await open(page);
      await expectReachable(page, "week heading", page.getByRole("heading", { level: 1 }));
      await expectReachable(page, "slider", page.getByRole("slider", { name: ca.week.slider }));
      await expectReachable(page, "previous week", page.getByRole("button", { name: ca.week.prevLabel }));
      await expectReachable(page, "season", page.getByRole("combobox", { name: ca.week.season }));
      // The latest week: "next" is disabled (no pointer events), so it is checked for its box only.
      const next = await page.getByRole("button", { name: ca.week.nextLabel }).boundingBox();
      expect(next && next.y + next.height, "next week inside the viewport").toBeLessThanOrEqual(vp.height + 0.5);
      await expectPlatesWhole(page);
      expect(problems).toEqual([]);
    });
  });
}

test.describe("phone 390x844, cell open", () => {
  test.use({ viewport: { width: 390, height: 844 }, geolocation: PRADES, permissions: ["geolocation"] });

  test("the cell sheet covers 65% of the page below the header, not of the map", async ({ page }) => {
    const problems = watch(page);
    await open(page);
    // A fixture cell is 2-3 px wide at this zoom, so the cell is opened from a "a prop meu"
    // card (the same panel) rather than by a tap on it.
    await page.getByRole("button", { name: ca.nearby.button, exact: true }).click();
    const cards = page.getByRole("list", { name: ca.nearby.results }).getByRole("listitem");
    await cards.first().getByRole("button").click();
    const panel = page.getByRole("complementary", { name: ca.panel.title });
    await expect(panel).toBeVisible();
    const box = await panel.boundingBox();
    const header = await page.locator("header").first().boundingBox();
    if (!box || !header) throw new Error("no boxes");
    const below = 844 - (header.y + header.height);
    expect(box.height / below).toBeGreaterThan(0.6);
    expect(box.height / below).toBeLessThan(0.7);
    expect(Math.abs(box.y + box.height - 844)).toBeLessThan(2);
    expect(problems).toEqual([]);
  });
});

/**
 * The locator is whole on screen without scrolling: its box lies inside the viewport, and points
 * just inside its top, middle and bottom edges are not covered by another element.
 */
async function expectWholeAtRest(page: Page, name: string, locator: Locator): Promise<void> {
  const vp = page.viewportSize();
  if (!vp) throw new Error("no viewport");
  const r = await locator.evaluate((el) => {
    const b = el.getBoundingClientRect();
    const x = b.left + b.width / 2;
    const hit = (y: number) => {
      const top = document.elementFromPoint(x, y);
      return !!top && (el === top || el.contains(top));
    };
    return { top: b.top, bottom: b.bottom, hits: [hit(b.top + 3), hit(b.top + b.height / 2), hit(b.bottom - 3)] };
  });
  expect(r.top, `${name} top in view`).toBeGreaterThanOrEqual(-0.5);
  expect(r.bottom, `${name} bottom in view`).toBeLessThanOrEqual(vp.height + 0.5);
  expect(r.hits, `${name} uncovered at its top, middle and bottom`).toEqual([true, true, true]);
}

/** The share of the map's box that no other element covers, sampled on a 20 px grid. */
async function mapUncovered(page: Page): Promise<{ share: number; height: number }> {
  return page.getByRole("region", { name: ca.map.label }).evaluate((map) => {
    const b = map.getBoundingClientRect();
    let seen = 0;
    let free = 0;
    for (let y = b.top + 10; y < Math.min(b.bottom, innerHeight); y += 20) {
      for (let x = b.left + 10; x < Math.min(b.right, innerWidth); x += 20) {
        seen++;
        const top = document.elementFromPoint(x, y);
        // The basemap's attribution is part of the map.
        if (top && map.contains(top)) free++;
      }
    }
    return { share: seen ? free / seen : 0, height: b.height };
  });
}

// Phones with "a prop meu" results (finish review): the results move into the bottom sheet, above
// the week controls, and the sheet scrolls. The map keeps most of its strip uncovered, at least
// a third of the page below the header, and one whole result card reads at rest; the week
// controls are a scroll away in the same sheet.
for (const vp of [
  { width: 390, height: 844 },
  { width: 375, height: 667 },
  { width: 320, height: 568 },
]) {
  test.describe(`phone ${vp.width}x${vp.height}, a prop meu`, () => {
    test.use({ viewport: { width: vp.width, height: vp.height }, geolocation: PRADES, permissions: ["geolocation"] });

    test("keeps the map in view and one whole result card at rest", async ({ page }) => {
      const problems = watch(page);
      await open(page);
      await page.getByRole("button", { name: ca.nearby.button, exact: true }).click();
      const cards = page.getByRole("list", { name: ca.nearby.results }).getByRole("listitem");
      await expect(cards.first()).toBeVisible();
      await expectWholeAtRest(page, "first result card", cards.first());
      const header = await page.locator("header").first().boundingBox();
      if (!header) throw new Error("no header");
      const below = vp.height - (header.y + header.height);
      const map = await mapUncovered(page);
      expect(map.share, "share of the map strip uncovered").toBeGreaterThanOrEqual(0.45);
      expect(map.height / below, "map strip, share of the page below the header").toBeGreaterThanOrEqual(1 / 3);
      await expectReachable(page, "a prop meu", page.getByRole("button", { name: ca.nearby.button, exact: true }));
      await expectReachable(page, "close a prop meu", page.getByRole("button", { name: ca.nearby.close }));
      // The week controls follow the results in the same sheet: scrolled to, they are uncovered.
      const slider = page.getByRole("slider", { name: ca.week.slider });
      await slider.evaluate((el) => el.scrollIntoView({ block: "nearest" }));
      await expectReachable(page, "slider", slider);
      const prev = page.getByRole("button", { name: ca.week.prevLabel });
      await prev.evaluate((el) => el.scrollIntoView({ block: "nearest" }));
      await expectReachable(page, "previous week", prev);
      expect(await scrollWidth(page)).toBeLessThanOrEqual(vp.width);
      expect(problems).toEqual([]);
    });
  });
}

/**
 * The key's notes show whole lines only: every line of text (and every swatch or button) in the
 * notes' viewport is either fully inside it or fully outside it (finish review: on a quiet week
 * at 390x844 the share note once faded half-visible over the season strip).
 */
async function expectNotesWholeLines(page: Page): Promise<void> {
  const cut = await page.locator("[data-key-scroll]").evaluate((sc) => {
    const view = sc.getBoundingClientRect();
    const boxes: DOMRect[] = [];
    const walker = document.createTreeWalker(sc, NodeFilter.SHOW_TEXT);
    const range = document.createRange();
    for (let n = walker.nextNode(); n; n = walker.nextNode()) {
      if (!n.textContent?.trim()) continue;
      range.selectNodeContents(n);
      boxes.push(...range.getClientRects());
    }
    for (const el of sc.querySelectorAll("li, svg, button")) boxes.push(el.getBoundingClientRect());
    const cutLines: number[] = [];
    for (const b of boxes) {
      if (b.width <= 1 || b.height <= 1) continue;
      const seen = Math.min(b.bottom, view.bottom) - Math.max(b.top, view.top);
      if (seen > 0.5 && seen < b.height - 0.5) cutLines.push(Math.round(seen));
    }
    return cutLines;
  });
  expect(cut, "lines of the key's notes cut by the viewport's edge (px seen)").toEqual([]);
}

// The key's notes on a quiet week (the fixture's latest, outside the evaluated window, so the
// week's label takes two lines) and the week before, in each layout.
for (const vp of [
  { width: 390, height: 844 },
  { width: 375, height: 667 },
  { width: 360, height: 640 },
  { width: 320, height: 568 },
  { width: 844, height: 390 },
  { width: 1280, height: 800 },
]) {
  test.describe(`key notes ${vp.width}x${vp.height}`, () => {
    test.use({ viewport: { width: vp.width, height: vp.height } });

    test("show whole lines or none, never a cut line", async ({ page }) => {
      const problems = watch(page);
      await open(page);
      await expect(page.locator("[data-week-label]")).not.toHaveAttribute("data-week-label", "loading");
      await expectNotesWholeLines(page);
      await page.getByRole("button", { name: ca.week.prevLabel }).click();
      await expect(page).toHaveURL(new RegExp(`[?&]w=${PREVIOUS_WEEK}`));
      await expect(page.locator("[data-week-label]")).not.toHaveAttribute("data-week-label", "loading");
      await expectNotesWholeLines(page);
      expect(problems).toEqual([]);
    });
  });
}

/**
 * No focusable element of the week panel sits in a region clipped to nothing: outside an inert
 * subtree, no element that takes the focus has a clipping ancestor whose content box is under
 * 1 px tall or wide (code review of the fix wave: a folded notes area once kept its toggle and
 * link in the Tab order at 0 px). An element merely scrolled out of a real scroll area is fine:
 * the focus scrolls it into view.
 */
async function expectNoFocusableInZeroArea(page: Page): Promise<void> {
  const hidden = await page.locator("[data-map-panel]").evaluate((panel) => {
    const out: string[] = [];
    for (const el of panel.querySelectorAll<HTMLElement>("a[href], button:not([disabled]), input, select, [tabindex]")) {
      if (el.closest("[inert]") || el.getClientRects().length === 0) continue;
      for (let a = el.parentElement; a && a !== document.body; a = a.parentElement) {
        const cs = getComputedStyle(a);
        if (cs.overflowX === "visible" && cs.overflowY === "visible") continue;
        const h = a.clientHeight - parseFloat(cs.paddingTop) - parseFloat(cs.paddingBottom);
        const w = a.clientWidth - parseFloat(cs.paddingLeft) - parseFloat(cs.paddingRight);
        if (h < 1 || w < 1) {
          out.push(el.outerHTML.slice(0, 80));
          break;
        }
      }
    }
    return out;
  });
  expect(hidden, "focusable elements clipped to nothing").toEqual([]);
}

// Low screens where the key's notes fold to nothing (code review of the fix wave): the notes'
// toggle stays pinned beside the week's heading, on screen and uncovered; opened, the notes show
// the share note whole; nothing focusable hides in a 0 px area.
for (const vp of [
  { width: 320, height: 568 },
  { width: 568, height: 320 },
]) {
  test.describe(`key notes toggle ${vp.width}x${vp.height}`, () => {
    test.use({ viewport: { width: vp.width, height: vp.height } });

    test("keeps the share note one tap away", async ({ page }) => {
      const problems = watch(page);
      await open(page);
      await expect(page.locator("[data-week-label]")).not.toHaveAttribute("data-week-label", "loading");
      await expectNoFocusableInZeroArea(page);
      const toggle = page.getByRole("button", { name: ca.legend.toggle });
      await expect(toggle).toHaveCount(1);
      await expectReachable(page, "notes toggle", toggle);
      await toggle.click();
      await expect(toggle).toHaveAttribute("aria-expanded", "true");
      // The column scrolls the share note clear of the pinned controls.
      await expect(async () => {
        await expectWholeAtRest(page, "share note", page.locator("[data-key-share]"));
      }).toPass({ timeout: 3_000 });
      await expectNoFocusableInZeroArea(page);
      expect(problems).toEqual([]);
    });
  });
}

/** The week panel's pinned rows, top to bottom: none overlaps the next, each uncovered. */
async function expectPinnedRowsApart(page: Page): Promise<void> {
  const rows: [string, Locator][] = [
    ["week heading", page.getByRole("heading", { level: 1 })],
    ["week label", page.locator("[data-week-label]")],
    ["slider", page.getByRole("slider", { name: ca.week.slider })],
    ["status", page.getByText(new RegExp(`^${ca.status.updated("")}`))],
  ];
  let bottom = -Infinity;
  let above = "top";
  for (const [name, locator] of rows) {
    const box = await locator.boundingBox();
    if (!box) throw new Error(`${name} has no box`);
    expect(box.y, `${name} starts below ${above}`).toBeGreaterThanOrEqual(bottom - 0.5);
    bottom = box.y + box.height;
    above = name;
    await expectReachable(page, name, locator);
  }
  await expectReachable(page, "previous week", page.getByRole("button", { name: ca.week.prevLabel }));
  await expectReachable(page, "next week", page.getByRole("button", { name: ca.week.nextLabel }));
}

// The cell panel lands on screen in every layout (Task 2 review, fix round 3: in float and side
// a grid shorthand once pushed it into an empty row below the map). Opened from a "a prop meu"
// card: a fixture cell is 2-3 px wide at country zoom, too small for a reliable tap. With the
// results and the cell open, the week panel keeps its pinned rows apart and uncovered, the slider
// a usable track and the basemap attribution stays uncovered; in the docked side column the key's
// plates still show (fix round 4).
for (const vp of [
  { width: 1280, height: 800, side: false },
  { width: 1024, height: 560, side: true },
  { width: 1024, height: 500, side: true },
  { width: 844, height: 390, side: true },
  { width: 667, height: 375, side: true },
  { width: 568, height: 320, side: true },
]) {
  test.describe(`cell panel ${vp.width}x${vp.height}`, () => {
    test.use({ viewport: { width: vp.width, height: vp.height }, geolocation: PRADES, permissions: ["geolocation"] });

    test("opens on screen, at least half the map's height, the week panel intact", async ({ page }) => {
      // Many steps (open, a week back, "a prop meu", a card, a dozen hit tests): software WebGL
      // can take longer than the default 30 s on a loaded machine.
      test.setTimeout(60_000);
      const problems = watch(page);
      await open(page);
      // One week back, so both week buttons are enabled.
      await page.getByRole("button", { name: ca.week.prevLabel }).click();
      await expect(page).toHaveURL(new RegExp(`[?&]w=${PREVIOUS_WEEK}`));
      await page.getByRole("button", { name: ca.nearby.button, exact: true }).click();
      const cards = page.getByRole("list", { name: ca.nearby.results }).getByRole("listitem");
      await cards.first().getByRole("button").click();
      const panel = page.getByRole("complementary", { name: ca.panel.title });
      await expect(panel).toBeVisible();
      const box = await panel.boundingBox();
      const map = await page.getByRole("region", { name: ca.map.label }).boundingBox();
      if (!box || !map) throw new Error("no boxes");
      expect(box.x).toBeGreaterThanOrEqual(-0.5);
      expect(box.y).toBeGreaterThanOrEqual(-0.5);
      expect(box.x + box.width).toBeLessThanOrEqual(vp.width + 0.5);
      expect(box.y + box.height).toBeLessThanOrEqual(vp.height + 0.5);
      expect(box.height).toBeGreaterThanOrEqual(map.height * 0.5);
      await expectReachable(page, "cell panel close", panel.getByRole("button", { name: ca.panel.close }));
      await expectPinnedRowsApart(page);
      await expectSliderAndKey(page, vp.side);
      await expectReachable(page, "attribution", page.getByRole("link", { name: ca.map.attribution.icgc[0].text }));
      expect(await scrollWidth(page)).toBeLessThanOrEqual(vp.width);
      expect(problems).toEqual([]);
    });
  });
}
