// Fetching and memoising the bundle files served under /data/.
import type { Cells, Manifest, Season, SeasonDetail } from "@/contract/types";

const EXPECTED_PUSH_TERMS = ["rain", "october", "tmax", "tmin"];

export class BundleError extends Error {
  readonly path: string;
  constructor(path: string, message: string, options?: { cause?: unknown }) {
    super(`${path}: ${message}`, options);
    this.name = "BundleError";
    this.path = path;
  }
}

const memo = new Map<string, Promise<unknown>>();

/** Test-only: forget every memoised promise. */
export function __resetBundleCache(): void {
  memo.clear();
}

function memoised<T>(path: string, load: () => Promise<T>): Promise<T> {
  const hit = memo.get(path);
  if (hit) return hit as Promise<T>;
  const p = load().catch((err: unknown) => {
    memo.delete(path);
    throw err;
  });
  memo.set(path, p);
  return p;
}

async function fetchResponse(path: string): Promise<Response> {
  let res: Response;
  try {
    res = await fetch(path);
  } catch (cause) {
    throw new BundleError(path, "network error", { cause });
  }
  if (!res.ok) throw new BundleError(path, `HTTP ${res.status}`);
  return res;
}

async function fetchJson<T>(path: string): Promise<T> {
  const res = await fetchResponse(path);
  try {
    return (await res.json()) as T;
  } catch (cause) {
    throw new BundleError(path, "invalid JSON", { cause });
  }
}

/**
 * A .json.gz file. If a host serves it with `Content-Encoding: gzip`, the browser has already
 * decompressed it: bytes that do not start with the gzip magic number (1f 8b) are read as
 * plain JSON.
 */
async function fetchGzipJson<T>(path: string): Promise<T> {
  const res = await fetchResponse(path);
  try {
    const bytes = new Uint8Array(await res.arrayBuffer());
    if (bytes.length === 0) throw new Error("empty body");
    if (bytes[0] !== 0x1f || bytes[1] !== 0x8b) {
      return JSON.parse(new TextDecoder().decode(bytes)) as T;
    }
    const source = new ReadableStream<BufferSource>({
      start(controller) {
        controller.enqueue(bytes);
        controller.close();
      },
    });
    const stream = source.pipeThrough(new DecompressionStream("gzip"));
    return JSON.parse(await new Response(stream).text()) as T;
  } catch (cause) {
    throw new BundleError(path, "cannot decompress or parse", { cause });
  }
}

export function loadManifest(): Promise<Manifest> {
  const path = "/data/manifest.json";
  return memoised(path, async () => {
    const m = await fetchJson<Manifest>(path);
    const terms = m.push_terms;
    if (
      !Array.isArray(terms) ||
      terms.length !== EXPECTED_PUSH_TERMS.length ||
      terms.some((t, i) => t !== EXPECTED_PUSH_TERMS[i])
    ) {
      throw new BundleError(path, `push_terms must be ${JSON.stringify(EXPECTED_PUSH_TERMS)}`);
    }
    return m;
  });
}

export function loadCells(): Promise<Cells> {
  const path = "/data/cells.json";
  return memoised(path, () => fetchJson<Cells>(path));
}

export function loadSeason(season: number): Promise<Season> {
  const path = `/data/seasons/${season}.json.gz`;
  return memoised(path, () => fetchGzipJson<Season>(path));
}

export function loadDetail(season: number): Promise<SeasonDetail> {
  const path = `/data/seasons/${season}.detail.json.gz`;
  return memoised(path, () => fetchGzipJson<SeasonDetail>(path));
}
