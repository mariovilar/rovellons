// The light/dark choice shared between the site and the docs (one origin, one localStorage key):
// next-themes on the site, docs/overrides/partials/theme-sync.html in the docs. Needs the docs in
// out/docs: run `npm run build:site` before `npm run e2e`.
import { expect, type Page, test } from "@playwright/test";
import { THEME_COLOR, THEME_STORAGE_KEY } from "../../src/app/theme";
import { ca } from "../../src/strings/ca";

/** "#rrggbb" as getComputedStyle prints it. */
function rgb(hex: string): string {
  const n = Number.parseInt(hex.slice(1), 16);
  return `rgb(${(n >> 16) & 255}, ${(n >> 8) & 255}, ${n & 255})`;
}

const LIGHT = rgb(THEME_COLOR.light);
const DARK = rgb(THEME_COLOR.dark);

/** Local requests only (no basemap is needed on these pages); page errors collected. */
async function local(page: Page): Promise<string[]> {
  const problems: string[] = [];
  page.on("pageerror", (e) => problems.push(`pageerror: ${e.message}`));
  page.on("console", (m) => {
    if (m.type() === "error") problems.push(`console: ${m.text()}`);
  });
  await page.route("**/*", (route) =>
    new URL(route.request().url()).hostname === "localhost" ? route.continue() : route.abort(),
  );
  return problems;
}

const siteTheme = (page: Page) => page.locator("html").getAttribute("data-theme");
const siteGround = (page: Page) => page.evaluate(() => getComputedStyle(document.body).backgroundColor);
const docsScheme = (page: Page) => page.locator("body").getAttribute("data-md-color-scheme");
const docsGround = (page: Page) =>
  page.evaluate(() => getComputedStyle(document.querySelector(".md-header") as Element).backgroundColor);
const stored = (page: Page) => page.evaluate((key) => localStorage.getItem(key), THEME_STORAGE_KEY);
/** Material's visible palette toggle (the label of the scheme it switches to). */
const docsToggle = (page: Page) => page.locator('label.md-header__button[for^="__palette_"]:not([hidden])');

test.describe("light/dark shared by the site and the docs", () => {
  test("dark chosen on /sobre survives a reload and opens the docs dark", async ({ page }) => {
    await page.emulateMedia({ colorScheme: "light" });
    const problems = await local(page);
    await page.goto("/sobre");
    expect(await siteTheme(page)).toBe("light");
    expect(await siteGround(page)).toBe(LIGHT);

    await page.getByRole("banner").getByRole("button", { name: ca.theme.toDark }).click();
    await expect(page.locator("html")).toHaveAttribute("data-theme", "dark");
    expect(await siteGround(page)).toBe(DARK);
    expect(await stored(page)).toBe("dark");
    await expect(page.locator('meta[name="theme-color"]').first()).toHaveAttribute("content", THEME_COLOR.dark);

    await page.reload();
    expect(await siteTheme(page)).toBe("dark");
    expect(await siteGround(page)).toBe(DARK);
    await expect(page.getByRole("banner").getByRole("button", { name: ca.theme.toLight })).toBeVisible();

    await page.goto("/docs/");
    expect(await docsScheme(page)).toBe("slate");
    expect(await docsGround(page)).toBe(DARK);
    await expect(docsToggle(page)).toHaveAttribute("title", "Switch to light mode");
    expect(problems).toEqual([]);
  });

  test("light chosen in the docs on a dark system opens /troballes light", async ({ page }) => {
    await page.emulateMedia({ colorScheme: "dark" });
    const problems = await local(page);
    await page.goto("/docs/");
    expect(await docsScheme(page)).toBe("slate");

    await docsToggle(page).click();
    await expect(page.locator("body")).toHaveAttribute("data-md-color-scheme", "default");
    expect(await stored(page)).toBe("light");

    await page.goto("/troballes");
    expect(await siteTheme(page)).toBe("light");
    expect(await siteGround(page)).toBe(LIGHT);
    await expect(page.getByRole("banner").getByRole("button", { name: ca.theme.toDark })).toBeVisible();

    // And back from the docs by keyboard (Material's Enter path), to dark.
    await page.goto("/docs/");
    expect(await docsScheme(page)).toBe("default");
    await docsToggle(page).focus();
    await page.keyboard.press("Enter");
    await expect(page.locator("body")).toHaveAttribute("data-md-color-scheme", "slate");
    expect(await stored(page)).toBe("dark");
    await page.goto("/sobre");
    expect(await siteTheme(page)).toBe("dark");
    expect(problems).toEqual([]);
  });

  test("with nothing chosen, both follow the system, even after a docs visit", async ({ page }) => {
    const problems = await local(page);
    await page.emulateMedia({ colorScheme: "dark" });
    await page.goto("/sobre");
    expect(await siteTheme(page)).toBe("dark");
    await page.goto("/docs/");
    expect(await docsScheme(page)).toBe("slate");

    await page.emulateMedia({ colorScheme: "light" });
    await page.goto("/docs/");
    expect(await docsScheme(page)).toBe("default");
    await page.goto("/sobre");
    expect(await siteTheme(page)).toBe("light");
    expect(await stored(page)).toBeNull();
    expect(problems).toEqual([]);
  });

  test("no flash in the docs on a dark system with nothing chosen", async ({ page }) => {
    await page.emulateMedia({ colorScheme: "dark" });
    await local(page);
    // Without Material's bundle only the inline scripts can set the scheme; the body ships the
    // light "default", so dark here means it is applied before anything is painted.
    await page.route("**/docs/assets/javascripts/bundle.*.js", (route) => route.abort());
    await page.goto("/docs/");
    expect(await docsScheme(page)).toBe("slate");
    expect(await docsGround(page)).toBe(DARK);
    // Also on a later page (Material would have saved a palette on the first one).
    await page.goto("/docs/model-card/");
    expect(await docsScheme(page)).toBe("slate");
    expect(await stored(page)).toBeNull();
  });

  test("without JavaScript the site keeps the system's dark scheme", async ({ browser }) => {
    const context = await browser.newContext({ javaScriptEnabled: false, colorScheme: "dark" });
    const page = await context.newPage();
    await page.route("**/*", (route) =>
      new URL(route.request().url()).hostname === "localhost" ? route.continue() : route.abort(),
    );
    await page.goto("/sobre");
    expect(await page.locator("html").getAttribute("data-theme")).toBeNull();
    // Computed style reads still work with page scripts disabled.
    expect(await siteGround(page)).toBe(DARK);
    await context.close();
  });

  test("no flash: the stored theme is applied before any bundle script runs", async ({ page }) => {
    await page.emulateMedia({ colorScheme: "light" });
    await local(page);
    await page.goto("/sobre");
    await page.evaluate((key) => localStorage.setItem(key, "dark"), THEME_STORAGE_KEY);

    // Without Next's bundles only the inline script in <body> can set the theme.
    await page.route("**/_next/static/**/*.js", (route) => route.abort());
    await page.reload();
    expect(await siteTheme(page)).toBe("dark");
    expect(await siteGround(page)).toBe(DARK);

    // Without Material's bundle only the inline scripts (theme-sync in <head>, Material's
    // palette script in the header) can set the docs' scheme.
    await page.route("**/docs/assets/javascripts/bundle.*.js", (route) => route.abort());
    await page.goto("/docs/");
    expect(await docsScheme(page)).toBe("slate");
    expect(await docsGround(page)).toBe(DARK);
  });
});
