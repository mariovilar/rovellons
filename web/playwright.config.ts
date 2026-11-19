import { defineConfig, devices } from "@playwright/test";

// The static export in out/ is served by the pinned `serve`. Another local app may hold a
// common port, so the port is unusual, overridable, and never reused: a busy port fails the
// run instead of silently testing whatever is listening there.
const PORT = Number(process.env.E2E_PORT ?? 4317);

export default defineConfig({
  testDir: "tests/e2e",
  use: { baseURL: `http://localhost:${PORT}` },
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
