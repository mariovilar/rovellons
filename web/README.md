# web/

Static Next.js site (`output: 'export'`, Catalan only) that shows the weekly M2 forecast on a map. It reads only the data bundle described in [`contracts/`](../contracts/README.md). Design: [`docs/architecture.md`](../docs/architecture.md).

| Script | Does |
|---|---|
| `npm run dev` | Dev server (run `npm run copy-bundle` first so `/data/` exists) |
| `npm run build` | `copy-bundle`, then `next build` into `out/` |
| `npm run copy-bundle` | Validate `$BUNDLE_DIR` against the schemas and copy it to `public/data/` |
| `npm run gen:types` / `check:types` | Write / verify `src/contract/types.ts` from `contracts/bundle/*.schema.json` |
| `npm test` / `typecheck` / `lint` | Vitest, `tsc --noEmit`, ESLint |
| `npm run e2e` | Playwright (Chromium) against `serve out`; run `npm run build` first |

`BUNDLE_DIR` defaults to `web/fixtures/bundle`, a small synthetic bundle (all values invented). Point it at a real bundle to build with real data: `BUNDLE_DIR=/path/to/bundle npm run build`.

CI uses Node 24 (`.nvmrc`); development also works on newer Node.

## Hosting

`out/` is a plain static site, but three host settings matter:

| Setting | Why |
|---|---|
| Serve `data/seasons/*.json.gz` as bytes, **without** `Content-Encoding: gzip` | The browser decompresses them itself (`DecompressionStream`). If a host adds the header anyway, the browser decompresses first; `src/data/bundle.ts` then sees no gzip magic bytes and reads plain JSON, but it wastes the host's compression and should not be relied on. |
| Compress `*.json`, `*.js`, `*.css` and `*.html` at the host (gzip or Brotli) | `manifest.json` and `cells.json` are plain JSON files. |
| Clean URLs, or `trailingSlash` | The export writes `/sobre` as `sobre.html` (and the 404 page as `404.html`). The host must map `/sobre` to `sobre.html`, or `next.config.ts` needs `trailingSlash: true` (not set yet; a decision for the hosting plan). |
