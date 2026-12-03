# web/

Static Next.js site (`output: 'export'`, Catalan only) that shows the weekly M2 forecast on a map. It reads only the data bundle described in [`contracts/`](../contracts/README.md). Design: [`docs/architecture.md`](../docs/architecture.md).

| Script | Does |
|---|---|
| `npm run dev` | Dev server (run `npm run copy-bundle` first so `/data/` exists) |
| `npm run build` | `copy-bundle`, then `next build` into `out/` |
| `npm run build:docs` | Build the MkDocs site from `../docs/` into `out/docs/` (strict; run after `build`, which wipes `out/`; needs `uv`) |
| `npm run build:site` | `build`, `build:docs`, then `scripts/web/check_findings.py` on the findings against `out/docs` |
| `npm run og` | Redraw the share images (1200 × 630) from `og/forest-autumn.jpg`: `public/og/*.jpg` from the copy in `src/strings/ca.ts`, and the docs' `docs/assets/og.jpg` from `mkdocs.yml` (`extra.share`); Chromium via Playwright, so the site's own fonts |
| `npm run copy-bundle` | Validate `$BUNDLE_DIR` against the schemas and copy it to `public/data/` |
| `npm run gen:types` / `check:types` | Write / verify `src/contract/types.ts` from `contracts/bundle/*.schema.json` |
| `npm test` / `typecheck` / `lint` | Vitest, `tsc --noEmit`, ESLint |
| `npm run e2e` | Playwright (Chromium) against `serve out`; needs `out/` built from the fixture (below) |

`BUNDLE_DIR` defaults to `web/fixtures/bundle`, a small synthetic bundle (all values invented).

| Goal | Commands |
|---|---|
| End-to-end test | `npm run build` (no `BUNDLE_DIR`, so the fixture), then `npm run e2e`. The test expects the fixture's cells and weeks, so it fails on an `out/` built from a real bundle. |
| Look at the site with real data | `BUNDLE_DIR=/path/to/bundle npm run build`, then `node_modules/.bin/serve out -l 4318` and open `http://localhost:4318`. |

`public/data/` and `out/` are build output (git-ignored): never commit them.

## Node

- **Target:** Node 24 (`.nvmrc`; `@types/node` is pinned to 24.x to match). No CI workflow exists yet; it comes with the hosting plan (plan 4).
- **Minimum:** Node 24.15 on the 24 line. jsdom 31.0.1 declares `engines.node` `^22.22.2 || ^24.15.0 || >=26.0.0` and vitest 5.1.1 `^22.12.0 || ^24.0.0 || >=26.0.0`; Next 16.4.6 needs `>=20.9.0`.
- **Observed:** the site was developed and tested on Node 26.13.0; that newer Node works is an observation from this machine, not something CI checks.

## Hosting

`out/` is a plain static site, but these host settings matter:

| Setting | Why |
|---|---|
| Serve `data/seasons/*.json.gz` as bytes, **without** `Content-Encoding: gzip` | The browser decompresses them itself (`DecompressionStream`). If a host adds the header anyway, the browser decompresses first; `src/data/bundle.ts` then sees no gzip magic bytes and reads plain JSON, but it wastes the host's compression and should not be relied on. |
| Compress `*.json`, `*.js`, `*.css` and `*.html` at the host (gzip or Brotli) | `manifest.json` and `cells.json` are plain JSON files. |
| `/docs/` | Directory-URL static site (`/docs/<page>/index.html`); needs no rewrite. Set `SITE_URL` when building to give MkDocs its `site_url`. The host must preserve trailing slashes under `/docs/` (MkDocs asset links are relative, so `/docs/x/` becoming `/docs/x` breaks them). |
| Clean URLs | The export writes `/sobre` as `sobre.html` (and the 404 page as `404.html`). Decision (owner, 2026-11-24): `public/vercel.json` sets `"cleanUrls": true`, so it ships in `out/` and the CLI deploy of `out/` serves `/sobre` from `sobre.html` (and redirects `/sobre.html` to `/sobre`). `trailingSlash` stays unset in both `next.config.ts` and `vercel.json`: Vercel then serves paths with and without a trailing slash without redirecting, which keeps `/docs/<page>/` intact; a bare `/docs` is redirected (308) to `/docs/` so the relative assets resolve. `404.html` at the root of `out/` is Vercel's not-found page. The local `serve` used by the e2e tests reads `serve.json`, not `vercel.json`. |
