import { defineConfig, devices } from "@playwright/test";

// The static export in out/ is served by the pinned `serve`. Another local app may hold a
// common port, so the port is unusual, overridable, and never reused: a busy port fails the
// run instead of silently testing whatever is listening there.
const PORT = Number(process.env.E2E_PORT ?? 4317);

export default defineConfig({
  testDir: "tests/e2e",
  // One retry, for a test-environment artefact only: under SwiftShader (software WebGL) the
  // page's main thread now and then hangs for tens of seconds after MapLibre starts. The hang
  // was already there at 08a049f; with ~30 map loads per run, one per run is expected. It is
  // not a user bug (real browsers draw on a GPU). A retry runs in a fresh browser, which
  // clears it; the list reporter still prints "flaky", and the trace is kept for a look.
  // [INF: final code review, 2026-11-23, from the e2e call logs]
  retries: 1,
  use: { baseURL: `http://localhost:${PORT}`, trace: "retain-on-failure" },
  projects: [
    {
      name: "chromium",
      use: {
        ...devices["Desktop Chrome"],
        // Software WebGL, so MapLibre and deck.gl draw in headless Chromium without a GPU.
        launchOptions: {
          args: ["--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"],
        },
      },
    },
  ],
  webServer: {
    command: `node_modules/.bin/serve out -l ${PORT}`,
    url: `http://localhost:${PORT}`,
    reuseExistingServer: false,
  },
});
