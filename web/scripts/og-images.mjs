// Share images (og:image, 1200 × 630 JPEG): the autumn-forest painting (og/forest-autumn.jpg,
// provenance beside it) with a page's title and subtitle set in the site's own type, drawn by
// Chromium (Playwright) so the fonts are the real self-hosted faces.
//   - the site's pages: copy from src/strings/ca.ts, output public/og/<page>.jpg (src/app/share.ts);
//   - the docs: copy from mkdocs.yml (extra.share, site_description), output docs/<extra.share.image>
//     (docs/overrides/partials/share.html).
// All outputs are committed.
//
//   node scripts/og-images.mjs            # all images
//   node scripts/og-images.mjs --html     # also keep the HTML next to each image, to inspect
import { mkdir, readFile, rm, writeFile } from "node:fs/promises";
import path from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";
import { chromium } from "@playwright/test";
import { ca } from "../src/strings/ca.ts";

const web = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const root = path.resolve(web, "..");
const W = 1200;
const H = 630;

// The first sentence of a paragraph (the /sobre "Què és" text runs on past it).
const firstSentence = (text) => text.slice(0, text.indexOf(". ") + 1) || text;

// The few mkdocs.yml values the docs image needs: top-level site_description and the scalars of
// extra.share (mkdocs.yml has !ENV tags a plain YAML parser rejects, so read them by line).
async function docsCopy() {
  const yml = await readFile(path.join(root, "mkdocs.yml"), "utf8");
  const description = /^site_description: (.+)$/m.exec(yml)?.[1];
  const block = /^extra:\n  share:\n((?: {4}\S.*\n)+)/m.exec(yml)?.[1] ?? "";
  const share = Object.fromEntries([...block.matchAll(/^ {4}(\w+): (.+)$/gm)].map((m) => [m[1], m[2]]));
  if (!description || !share.heading || !share.image) throw new Error("mkdocs.yml: site_description or extra.share missing");
  return { description, share };
}

async function targets() {
  const docs = await docsCopy();
  return [
    { name: "home", lang: "ca", out: "web/public/og/home.jpg", kicker: null, title: ca.site.name, subtitle: ca.site.description, size: "hero" },
    { name: "sobre", lang: "ca", out: "web/public/og/sobre.jpg", kicker: ca.site.name, title: ca.about.heading, subtitle: firstSentence(ca.about.what), size: "page" },
    { name: "troballes", lang: "ca", out: "web/public/og/troballes.jpg", kicker: ca.site.name, title: ca.findings.heading, subtitle: ca.findings.intro, size: "page" },
    { name: "docs", lang: "en", out: `docs/${docs.share.image}`, kicker: ca.site.name, title: docs.share.heading, subtitle: docs.description, size: "page", foot: `${ca.site.host}/docs` },
  ];
}

const font = (file) => pathToFileURL(path.join(web, "src/fonts", file)).href;
// Escaped for HTML; a number stays on the line of its unit ("5 km²"); the genus and section names
// in italic, as Latin names are everywhere on the site.
const esc = (s) =>
  s
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/(\d) (?=\p{L})/gu, "$1 ")
    .replace(/\b(Lactarius|Deliciosi)\b/g, "<em>$1</em>");

async function html({ lang, kicker, title, subtitle, size, foot = ca.site.host }) {
  const mark = await readFile(path.join(root, "docs/assets/mark.svg"), "utf8");
  const bg = pathToFileURL(path.join(web, "og/forest-autumn.jpg")).href;
  return `<!doctype html><html lang="${lang}"><head><meta charset="utf-8"><style>
@font-face { font-family: "EB Garamond"; src: url(${font("eb-garamond-latin.woff2")}) format("woff2"); font-weight: 400 800; }
@font-face { font-family: "EB Garamond"; src: url(${font("eb-garamond-latin-ext.woff2")}) format("woff2"); font-weight: 400 800; unicode-range: U+0100-024F, U+1E00-1EFF; }
@font-face { font-family: "EB Garamond"; src: url(${font("eb-garamond-italic-latin.woff2")}) format("woff2"); font-weight: 400 800; font-style: italic; }
@font-face { font-family: "Atkinson Hyperlegible Next"; src: url(${font("atkinson-hyperlegible-next-latin.woff2")}) format("woff2"); font-weight: 200 800; }
* { margin: 0; box-sizing: border-box; }
html, body { width: ${W}px; height: ${H}px; }
body {
  position: relative; overflow: hidden; color: #ece4d2;
  background: #201811 url(${bg}) center / cover no-repeat;
  font-family: "EB Garamond", serif; font-kerning: normal;
}
/* Night ground (DESIGN.md night-ground #201811) over the calm left of the painting, fading out
   before the mushrooms; a low band under the footer line. */
.scrim { position: absolute; inset: 0;
  background:
    linear-gradient(90deg, rgb(32 24 17 / 0.86) 0%, rgb(32 24 17 / 0.72) 34%, rgb(32 24 17 / 0.28) 54%, rgb(32 24 17 / 0) 66%),
    linear-gradient(0deg, rgb(32 24 17 / 0.45) 0%, rgb(32 24 17 / 0) 22%); }
.copy { position: absolute; left: 72px; top: 0; bottom: 104px; width: 560px;
  display: flex; flex-direction: column; justify-content: center; gap: 22px; }
.kicker { font-variant-caps: all-small-caps; letter-spacing: 0.14em; font-size: 30px; font-weight: 500;
  color: #e1c5a4; display: flex; align-items: center; gap: 14px; }
.kicker::after { content: ""; flex: 0 0 64px; height: 1px; background: #8d7e69; }
h1 { font-weight: 500; line-height: 1.04; letter-spacing: -0.005em; text-wrap: balance;
  font-size: ${size === "hero" ? 128 : 76}px; text-shadow: 0 1px 18px rgb(32 24 17 / 0.5); }
p { font-size: ${size === "hero" ? 38 : 32}px; line-height: 1.25; color: #ece4d2; opacity: 0.92;
  text-wrap: pretty; max-width: ${size === "hero" ? 520 : 540}px; text-shadow: 0 1px 12px rgb(32 24 17 / 0.6); }
.foot { position: absolute; left: 72px; bottom: 52px; display: flex; align-items: center; gap: 14px;
  font-family: "Atkinson Hyperlegible Next", sans-serif; font-size: 24px; letter-spacing: 0.01em; color: #ece4d2; }
.foot svg { width: 44px; height: 44px; }
</style></head><body>
<div class="scrim"></div>
<div class="copy">
  ${kicker ? `<div class="kicker">${esc(kicker)}</div>` : ""}
  <h1>${esc(title)}</h1>
  <p>${esc(subtitle)}</p>
</div>
<div class="foot">${mark}<span>${esc(foot)}</span></div>
</body></html>`;
}

async function main() {
  const keepHtml = process.argv.includes("--html");
  const browser = await chromium.launch();
  try {
    const page = await browser.newPage({ viewport: { width: W, height: H }, deviceScaleFactor: 1 });
    for (const target of await targets()) {
      const out = path.join(root, target.out);
      await mkdir(path.dirname(out), { recursive: true });
      // Written to disk so the file:// fonts and painting load from a file:// page; kept outside
      // docs/ (which MkDocs would publish) and outside public/.
      const file = path.join(web, "og", `${target.name}.html`);
      await writeFile(file, await html(target));
      await page.goto(pathToFileURL(file).href);
      await page.evaluate(() => document.fonts.ready);
      const missing = await page.evaluate(() =>
        ["EB Garamond", "Atkinson Hyperlegible Next"].filter((f) => !document.fonts.check(`32px "${f}"`)),
      );
      if (missing.length) throw new Error(`fonts not loaded: ${missing.join(", ")}`);
      await page.screenshot({ path: out, type: "jpeg", quality: 86 });
      if (!keepHtml) await rm(file);
      console.log(target.out);
    }
  } finally {
    await browser.close();
  }
}

if (import.meta.url === pathToFileURL(process.argv[1]).href) await main();
