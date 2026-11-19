// @vitest-environment node
import { readFileSync } from "node:fs";
import path from "node:path";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import {
  BundleError,
  __resetBundleCache,
  loadCells,
  loadDetail,
  loadManifest,
  loadSeason,
} from "@/data/bundle";

const root = path.resolve(__dirname, "../../fixtures/bundle");
const file = (p: string) => readFileSync(path.join(root, p));

function okResponse(body: Buffer | string) {
  const buf = typeof body === "string" ? Buffer.from(body) : body;
  return new Response(new Uint8Array(buf), { status: 200 });
}

function serve(overrides: Record<string, () => Response> = {}) {
  return vi.fn(async (input: string | URL | Request) => {
    const url = String(input);
    if (overrides[url]) return overrides[url]();
    return okResponse(file(url.replace(/^\/data\//, "")));
  });
}

beforeEach(() => __resetBundleCache());
afterEach(() => vi.unstubAllGlobals());

describe("bundle loaders", () => {
  it("test_load_season_memoised: two calls, one fetch", async () => {
    const f = serve();
    vi.stubGlobal("fetch", f);
    const [a, b] = await Promise.all([loadSeason(2026), loadSeason(2026)]);
    const c = await loadSeason(2026);
    expect(a).toBe(b);
    expect(a).toBe(c);
    expect(a.season).toBe(2026);
    expect(f).toHaveBeenCalledTimes(1);
    expect(f.mock.calls[0][0]).toBe("/data/seasons/2026.json.gz");
  });

  it("loads details from the detail path", async () => {
    const f = serve();
    vi.stubGlobal("fetch", f);
    const d = await loadDetail(2025);
    expect(d.season).toBe(2025);
    expect(f.mock.calls[0][0]).toBe("/data/seasons/2025.detail.json.gz");
  });

  it("loads cells and manifest once each", async () => {
    const f = serve();
    vi.stubGlobal("fetch", f);
    const m1 = await loadManifest();
    const m2 = await loadManifest();
    const c1 = await loadCells();
    const c2 = await loadCells();
    expect(m1).toBe(m2);
    expect(c1).toBe(c2);
    expect(c1.h3).toHaveLength(6);
    expect(f).toHaveBeenCalledTimes(2);
  });

  it("rejects with a BundleError carrying the path on non-OK status", async () => {
    vi.stubGlobal("fetch", serve({ "/data/cells.json": () => new Response("x", { status: 404 }) }));
    const err = await loadCells().catch((e) => e);
    expect(err).toBeInstanceOf(BundleError);
    expect(err.path).toBe("/data/cells.json");
  });

  it("rejects with a BundleError on a corrupt gzip body", async () => {
    vi.stubGlobal(
      "fetch",
      serve({ "/data/seasons/2026.json.gz": () => okResponse("not gzip") }),
    );
    const err = await loadSeason(2026).catch((e) => e);
    expect(err).toBeInstanceOf(BundleError);
    expect(err.path).toBe("/data/seasons/2026.json.gz");
  });

  it("rejects with a BundleError when fetch itself fails", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => { throw new TypeError("offline"); }));
    const err = await loadManifest().catch((e) => e);
    expect(err).toBeInstanceOf(BundleError);
    expect(err.path).toBe("/data/manifest.json");
  });

  it("drops a rejected promise from the memo so a later call retries", async () => {
    let fail = true;
    const f = serve({
      "/data/seasons/2026.json.gz": () =>
        fail ? new Response("x", { status: 503 }) : okResponse(file("seasons/2026.json.gz")),
    });
    vi.stubGlobal("fetch", f);
    await expect(loadSeason(2026)).rejects.toBeInstanceOf(BundleError);
    fail = false;
    const s = await loadSeason(2026);
    expect(s.season).toBe(2026);
    expect(f).toHaveBeenCalledTimes(2);
  });

  it("rejects a manifest whose push_terms are not in the decoder's order", async () => {
    const m = JSON.parse(file("manifest.json").toString("utf8"));
    m.push_terms = ["october", "rain", "tmax", "tmin"];
    vi.stubGlobal(
      "fetch",
      serve({ "/data/manifest.json": () => okResponse(JSON.stringify(m)) }),
    );
    const err = await loadManifest().catch((e) => e);
    expect(err).toBeInstanceOf(BundleError);
    expect(err.path).toBe("/data/manifest.json");
  });
});
