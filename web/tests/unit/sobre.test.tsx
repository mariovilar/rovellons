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

// The "Què és" paragraph by its whole text (its hyphenated word sits in its own span).
const whatParagraph = () =>
  screen.getByText((_, el) => el?.tagName === "P" && el.textContent === ca.about.what);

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
      "Open-Meteo",
      "divisions administratives",
      "ICGC i el CREAF",
      "CORINE Land Cover 2018",
      "mapa de cobertes del sòl de Catalunya 2024",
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

  it("keeps every line of prose within a 65ch measure (AR P2-3)", () => {
    vi.mocked(loadManifest).mockResolvedValue(manifest);
    render(<SobrePage />);
    const main = screen.getByRole("main");
    const measure = (el: Element): number | undefined => {
      for (let e: Element | null = el; e && e !== main.parentElement; e = e.parentElement) {
        const m = /(?:^|\s)max-w-\[(\d+)ch\]/.exec(e.getAttribute("class") ?? "");
        if (m) return Number(m[1]);
      }
      return undefined;
    };
    const prose = main.querySelectorAll("p, li");
    expect(prose.length).toBeGreaterThan(5);
    for (const el of prose) {
      const ch = measure(el);
      expect(ch, el.textContent ?? "").toBeDefined();
      expect(ch).toBeLessThanOrEqual(65);
    }
  });

  it("merges the credits into one list that still holds every GBIF DOI and the plate (AR P3-4)", async () => {
    vi.mocked(loadManifest).mockResolvedValue(manifest);
    render(<SobrePage />);
    const credits = screen.getByRole("list", { name: ca.about.attributionHeading });
    const section = credits.closest("section")!;
    // One list of credits in the section: every other list is nested inside it.
    for (const list of section.querySelectorAll("ul, ol")) {
      expect(list === credits || credits.contains(list)).toBe(true);
    }
    expect(within(credits).getByText(ca.about.gbifText)).toBeTruthy();
    for (const item of ca.about.attribution) {
      expect(within(credits).getByRole("link", { name: item.text }).getAttribute("href")).toBe(item.href);
    }
    const dois = await within(credits).findByRole("list", { name: ca.about.gbifLabel });
    for (const doi of manifest.gbif_dois) {
      expect(within(dois).getByRole("link", { name: `https://doi.org/${doi}` }).getAttribute("href")).toBe(
        `https://doi.org/${doi}`,
      );
    }
    const plate = [...credits.querySelectorAll("a")].find((a) => a.getAttribute("href") === ca.about.plateCredit.href)!;
    expect(plate).toBeTruthy();
    expect(plate.textContent).toBe(
      `${ca.about.plateCredit.lead} ${ca.plate.author}, ${ca.plate.work}, ${ca.plate.plate}, ${ca.plate.as} ${ca.plate.binomial}${ca.about.plateCredit.end}`,
    );
    // Latin names in the folio's italic, the work's title in italic.
    expect(plate.querySelector(".latin")?.textContent).toBe(ca.plate.binomial);
    expect(plate.querySelector("i")?.textContent).toBe(ca.plate.work);
  });

  it("keeps hyphenated words whole at the line end (trobar-ne), the copy unchanged", () => {
    vi.mocked(loadManifest).mockResolvedValue(manifest);
    render(<SobrePage />);
    const what = whatParagraph();
    const whole = [...what.querySelectorAll(".whitespace-nowrap")].map((e) => e.textContent);
    expect(whole).toContain("trobar-ne.");
    expect(what.textContent).toBe(ca.about.what);
  });

  it("sets one ornament under the heading, as /troballes", () => {
    vi.mocked(loadManifest).mockResolvedValue(manifest);
    render(<SobrePage />);
    const h1 = screen.getByRole("heading", { level: 1 });
    const block = h1.parentElement!;
    // The heading's block holds the ornamental rule; nothing else follows it before the first row.
    expect(block.nextElementSibling?.tagName).toBe("SECTION");
  });

  it("says the value is an expected share, not a probability", () => {
    vi.mocked(loadManifest).mockResolvedValue(manifest);
    render(<SobrePage />);
    expect(whatParagraph().textContent).toContain("proporció esperada");
  });

  it("ends with a contact row: the address as a mailto link, no form", () => {
    vi.mocked(loadManifest).mockResolvedValue(manifest);
    const { container } = render(<SobrePage />);
    const row = screen.getByRole("region", { name: ca.about.contactHeading });
    const link = within(row).getByRole("link", { name: "mario@vilar.dev" });
    expect(link.getAttribute("href")).toBe("mailto:mario@vilar.dev");
    expect(container.querySelector("form")).toBeNull();
    const sections = container.querySelectorAll("section");
    expect(sections[sections.length - 1]).toBe(row);
  });
});
