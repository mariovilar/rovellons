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
