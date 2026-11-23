// The docs wear the site's chrome and keep their tables and evidence labels legible (finish
// review, final fix wave): the same header as the site (height, rule, mark, toggle icon, link
// spacing), tables that fit or show they scroll, a 65-75 character measure, evidence chips at 12 px
// or more. Needs the docs in out/docs: run `npm run build:site` before `npm run e2e`.
import { expect, type Page, test } from "@playwright/test";
import { ca } from "../../src/strings/ca";

async function local(page: Page): Promise<string[]> {
  const problems: string[] = [];
  page.on("pageerror", (e) => problems.push(`pageerror: ${e.message}`));
  await page.route("**/*", (route) =>
    new URL(route.request().url()).hostname === "localhost" ? route.continue() : route.abort(),
  );
  return problems;
}

interface Chrome {
  height: number;
  rule: string;
  shadow: string;
  mark: { x: number; w: number; cy: number };
  titleX: number;
  toggle: { d: string | null; w: number; x: number };
  /** From the end of the last site link's text to the toggle's icon (wide screens). */
  gap: number | null;
}

/** The header's geometry on the site (/sobre) or in the docs. */
async function chrome(page: Page, docs: boolean): Promise<Chrome> {
  return page.evaluate((docs) => {
    const q = (s: string) => document.querySelector(s) as HTMLElement | null;
    const box = (el: Element | null) => (el as HTMLElement).getBoundingClientRect();
    const header = docs ? q(".md-header")! : q("body > header, header")!;
    const css = getComputedStyle(header);
    const mark = box(docs ? q(".md-header .md-logo svg") : header.querySelector("a[aria-label] svg"));
    const title = docs ? q(".md-header__topic .md-ellipsis")! : (header.querySelector("a[aria-label] span") as HTMLElement);
    const range = document.createRange();
    range.selectNodeContents(title.firstChild!);
    const titleX = range.getBoundingClientRect().left;
    const toggleEl = docs
      ? [...document.querySelectorAll('label.md-header__button[for^="__palette_"]')].find((l) => !(l as HTMLElement).hidden)!
      : header.querySelector("[data-theme-toggle]")!;
    const icon = [...toggleEl.querySelectorAll("svg")].find((s) => s.getBoundingClientRect().width > 0)!;
    const iconBox = icon.getBoundingClientRect();
    let gap: number | null = null;
    const last = docs ? q(".rv-sitenav--header .rv-sitenav__lang") : [...header.querySelectorAll("nav a")].at(-1);
    if (last && box(last).width > 0) {
      const r = document.createRange();
      r.selectNodeContents(last);
      const rects = [...r.getClientRects()].filter((x) => x.width > 0);
      gap = iconBox.left - Math.max(...rects.map((x) => x.right));
    }
    return {
      height: box(header).height,
      rule: `${css.borderBottomWidth} ${css.borderBottomStyle} ${css.borderBottomColor}`,
      shadow: css.boxShadow,
      mark: { x: mark.left, w: mark.width, cy: mark.top + mark.height / 2 },
      titleX,
      toggle: { d: icon.querySelector("path")?.getAttribute("d") ?? null, w: iconBox.width, x: iconBox.left },
      gap,
    };
  }, docs);
}

for (const vp of [
  { width: 1280, height: 800 },
  { width: 320, height: 640 },
]) {
  test.describe(`docs header ${vp.width}x${vp.height}`, () => {
    test.use({ viewport: vp });

    test("matches the site's header: height, rule, mark, title, toggle icon and spacing", async ({ page }) => {
      const problems = await local(page);
      await page.goto("/sobre");
      await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
      const site = await chrome(page, false);
      await page.goto("/docs/");
      await expect(page.locator(".md-header")).toBeVisible();
      const docs = await chrome(page, true);
      expect(site.height).toBeCloseTo(56, 0);
      expect(docs.height, "header height").toBeCloseTo(site.height, 0);
      expect(docs.rule, "header rule").toBe(site.rule);
      expect(docs.shadow, "no hard offset shadow").toBe("none");
      expect(Math.abs(docs.mark.x - site.mark.x), "mark x").toBeLessThanOrEqual(1);
      expect(Math.abs(docs.mark.w - site.mark.w), "mark size").toBeLessThanOrEqual(0.5);
      expect(Math.abs(docs.mark.cy - site.mark.cy), "mark centre").toBeLessThanOrEqual(1);
      expect(Math.abs(docs.titleX - site.titleX), "name x").toBeLessThanOrEqual(2);
      expect(docs.toggle.d, "toggle icon").toBe(site.toggle.d);
      expect(Math.abs(docs.toggle.w - site.toggle.w), "toggle icon size").toBeLessThanOrEqual(0.5);
      if (site.gap !== null && docs.gap !== null) {
        expect(site.gap, "site link-toggle gap").toBeGreaterThanOrEqual(16);
        expect(site.gap, "site link-toggle gap").toBeLessThanOrEqual(32);
        expect(Math.abs(docs.gap - site.gap), "docs link-toggle gap").toBeLessThanOrEqual(3);
      }
      // The name is never cut.
      const cut = await page.locator(".md-header__topic .md-ellipsis").first().evaluate((el) => el.scrollWidth > el.clientWidth + 1);
      expect(cut, "docs name truncated").toBe(false);
      expect(problems).toEqual([]);
    });
  });
}

test.describe("docs header with search open", () => {
  test.use({ viewport: { width: 1280, height: 800 } });

  test("keeps the name whole", async ({ page }) => {
    const problems = await local(page);
    await page.goto("/docs/");
    await page.locator(".md-search__input").click();
    await expect(page.locator(".md-search__input")).toBeFocused();
    await expect(page.locator(".md-search__output")).toBeVisible();
    // The field widens over Material's 250 ms transition before the name is measured.
    await page.waitForTimeout(600);
    const cut = await page.locator(".md-header__topic .md-ellipsis").first().evaluate((el) => el.scrollWidth > el.clientWidth + 1);
    expect(cut, "docs name truncated with search open").toBe(false);
    expect(problems).toEqual([]);
  });
});

/** The register table's geometry and its scroll box's cue (Material's .md-typeset__scrollwrap). */
async function register(page: Page) {
  return page.locator(".md-typeset table:not([class])").first().evaluate((t) => {
    const ths = [...t.querySelectorAll("thead th")];
    const status = ths.find((th) => th.textContent?.trim() === "Status")!;
    const wrap = t.closest(".md-typeset__scrollwrap") as HTMLElement;
    const css = getComputedStyle(wrap);
    return {
      overflow: wrap.scrollWidth - wrap.clientWidth,
      minCol: Math.min(...ths.slice(1).map((th) => th.getBoundingClientRect().width)),
      status: status.getBoundingClientRect().width,
      first: ths[0].getBoundingClientRect().width,
      thirdLeft: ths[2].getBoundingClientRect().left,
      idLines: (() => {
        const range = document.createRange();
        range.selectNodeContents(t.querySelector("tbody td") as Node);
        return new Set([...range.getClientRects()].filter((x) => x.width > 0).map((x) => Math.round(x.top))).size;
      })(),
      cue: (css.backgroundImage.match(/linear-gradient/g) ?? []).length,
      attach: css.backgroundAttachment,
    };
  });
}

test.describe("docs tables", () => {
  test("at 1440 the register fits its column, the status column readable", async ({ page }) => {
    await page.setViewportSize({ width: 1440, height: 900 });
    const problems = await local(page);
    await page.goto("/docs/modeling/hypotheses/");
    const r = await register(page);
    expect(r.overflow, "register overflows its column").toBeLessThanOrEqual(1);
    expect(r.minCol, "narrowest column after the ID").toBeGreaterThanOrEqual(64);
    expect(r.status, "status column").toBeGreaterThanOrEqual(120);
    expect(problems).toEqual([]);
  });

  test("on a phone the register scrolls with a cue at its edges", async ({ page }) => {
    await page.setViewportSize({ width: 390, height: 844 });
    const problems = await local(page);
    await page.goto("/docs/modeling/hypotheses/");
    const r = await register(page);
    expect(r.overflow, "the register is wider than a phone").toBeGreaterThan(1);
    expect(r.status, "status column").toBeGreaterThanOrEqual(120);
    // The narrow ID column stays narrow, so the evidence column starts on screen.
    expect(r.first, "ID column").toBeLessThanOrEqual(72);
    expect(r.idLines, "an ID on one line").toBe(1);
    expect(r.thirdLeft, "evidence column's left edge").toBeLessThan(390 - 60);
    // Scroll shadows: covers that scroll with the content over shades fixed to the edges.
    expect(r.cue).toBeGreaterThanOrEqual(4);
    expect(r.attach).toContain("local");
    expect(r.attach).toContain("scroll");
    expect(problems).toEqual([]);
  });
});

test.describe("docs text", () => {
  test.use({ viewport: { width: 1440, height: 900 } });

  test("running text keeps a 65-75 character measure, in the serif with a serif fallback", async ({ page }) => {
    const problems = await local(page);
    await page.goto("/docs/modeling/hypotheses/");
    const p = page.locator(".md-content__inner > p").first();
    const em = await p.evaluate((el) => el.getBoundingClientRect().width / parseFloat(getComputedStyle(el).fontSize));
    expect(em).toBeGreaterThanOrEqual(30);
    expect(em).toBeLessThanOrEqual(33);
    const wrap = await p.evaluate((el) => getComputedStyle(el).textWrap || getComputedStyle(el).getPropertyValue("text-wrap-style"));
    expect(wrap).toContain("pretty");
    const font = await page.evaluate(() => getComputedStyle(document.documentElement).getPropertyValue("--md-text-font"));
    expect(font).toMatch(/Georgia, serif/);
    expect(problems).toEqual([]);
  });

  test("evidence chips are at least 12 px in tables, and an inference is set apart", async ({ page }) => {
    const problems = await local(page);
    await page.goto("/docs/data/weekly-table/");
    const chips = await page.locator("td code.rv-evidence").evaluateAll((els) =>
      els.map((el) => ({ size: parseFloat(getComputedStyle(el).fontSize), kind: el.getAttribute("data-evidence"), style: getComputedStyle(el).fontStyle })),
    );
    expect(chips.length).toBeGreaterThan(0);
    for (const c of chips) expect(c.size, `${c.kind} chip size`).toBeGreaterThanOrEqual(12);
    const inf = chips.filter((c) => c.kind === "INF");
    expect(inf.length).toBeGreaterThan(0);
    for (const c of inf) expect(c.style).toBe("italic");
    for (const c of chips.filter((c) => c.kind !== "INF")) expect(c.style).toBe("normal");
    expect(problems).toEqual([]);
  });

  test("the admonition's icon is drawn large enough to read", async ({ page }) => {
    const problems = await local(page);
    await page.goto("/docs/");
    const icon = await page.locator(".admonition-title").first().evaluate((el) => {
      const s = getComputedStyle(el, "::before");
      return { w: parseFloat(s.width), mask: s.maskImage || s.getPropertyValue("-webkit-mask-image") };
    });
    expect(icon.w).toBeGreaterThanOrEqual(16);
    expect(icon.mask).toMatch(/svg/);
    expect(problems).toEqual([]);
  });
});

// The site's own label for the docs link is unchanged (ca.ts); a guard that this spec reads the
// right header on /sobre.
test("the site header names the docs link", async ({ page }) => {
  await local(page);
  await page.goto("/sobre");
  await expect(page.locator("header").getByText(ca.nav.docsLang).first()).toBeAttached();
});
