import { readFileSync } from "node:fs";
import path from "node:path";
import { cleanup, render, screen, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { Manifest } from "@/contract/types";
import { loadManifest } from "@/data/bundle";
import { ca } from "@/strings/ca";

vi.mock("@/data/bundle", () => ({ loadManifest: vi.fn() }));

import SobrePage from "@/app/sobre/page";

const FIXTURE = path.resolve(__dirname, "../../fixtures/bundle");
const manifest = JSON.parse(readFileSync(path.join(FIXTURE, "manifest.json"), "utf8")) as Manifest;

afterEach(() => {
  cleanup();
  vi.mocked(loadManifest).mockReset();
});

describe("/sobre", () => {
  it("credits every source of the real manifest's attribution", async () => {
    vi.mocked(loadManifest).mockResolvedValue(manifest);
    render(<SobrePage />);
    for (const item of ca.about.attribution) {
      expect(screen.getByRole("link", { name: item.text }).getAttribute("href")).toBe(item.href);
    }
    // One line per source the bundle lists (manifest.attribution, 2026-11-17), plus GBIF.
    const text = document.body.textContent ?? "";
    for (const source of [
      "Meteocat",
      "ERA5-Land",
      "divisions administratives",
      "ICGC i el CREAF",
      "CORINE Land Cover 2018",
      "Copernicus Land Monitoring Service",
      "CC BY-NC 4.0",
      "OpenMapTiles",
      "col·laboradors d'OpenStreetMap",
    ]) {
      expect(text).toContain(source);
    }
    const dois = await screen.findByRole("list", { name: ca.about.gbifLabel });
    expect(within(dois).getAllByRole("listitem")).toHaveLength(manifest.gbif_dois.length);
  });

  it("keeps the GBIF credit and licences when the manifest fails", async () => {
    vi.mocked(loadManifest).mockRejectedValue(new Error("down"));
    render(<SobrePage />);
    expect(await screen.findByText(ca.errors.bundle)).toBeTruthy();
    expect(screen.getByText(ca.about.gbifText)).toBeTruthy();
  });

  it("says the value is an expected share, not a probability", () => {
    vi.mocked(loadManifest).mockResolvedValue(manifest);
    render(<SobrePage />);
    expect(screen.getByText(ca.about.what).textContent).toContain("proporció esperada");
  });
});
