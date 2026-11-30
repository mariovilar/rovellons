import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import { formatE4 } from "@/explain/templates";
import { BAND0_EDGE, bandSwatch } from "@/map/palette";
import { ca } from "@/strings/ca";
import Legend from "@/ui/Legend";

// The fixture's (and the live bundle's) band boundaries, in units of 0.01%.
const THRESHOLDS = [144, 293, 513, 870];

afterEach(() => cleanup());

describe("Legend (AR P1-4, opp. 1: a key that states the scale)", () => {
  it("shows the five bands as plates on one row, each with its fixed range in %", () => {
    render(<Legend thresholdsE4={THRESHOLDS} />);
    const plates = within(screen.getByRole("list", { name: ca.legend.title })).getAllByRole("listitem");
    expect(plates).toHaveLength(5);
    const ranges = [
      ca.legend.range("0", formatE4(144)),
      ca.legend.range(formatE4(144), formatE4(293)),
      ca.legend.range(formatE4(293), formatE4(513)),
      ca.legend.range(formatE4(513), formatE4(870)),
      ca.legend.above(formatE4(870)),
    ];
    expect(ranges).toEqual(["0–1,4%", "1,4–2,9%", "2,9–5,1%", "5,1–8,7%", "8,7% o més"]);
    plates.forEach((plate, band) => {
      expect(within(plate).getByText(ca.bands[band])).toBeTruthy();
      expect(within(plate).getByText(ranges[band])).toBeTruthy();
      // The plate shows a cell of the band in its map colour.
      const swatch = plate.querySelector("[data-swatch] path");
      expect(swatch?.getAttribute("fill")).toBe(bandSwatch("light", band));
      // Band 0 is drawn as on the map: the light fill edged by its region's outline colour.
      expect(swatch?.getAttribute("stroke")).toBe(band === 0 ? BAND0_EDGE : "none");
    });
  });

  it("keeps the ranges on the plates when the phone details are folded (only notes fold)", () => {
    render(<Legend thresholdsE4={THRESHOLDS} expanded={false} onExpandedChange={() => {}} />);
    expect(screen.getByText("0–1,4%").className).not.toContain("max-md:hidden");
    const button = screen.getByRole("button", { name: ca.legend.toggle });
    const details = document.getElementById(button.getAttribute("aria-controls") ?? "");
    expect(details?.className).toContain("max-md:hidden");
    expect(details?.textContent).toContain(ca.legend.outside);
    expect(screen.getByText(ca.legend.unit).className).toContain("max-md:hidden");
  });

  it("names the unit as records, not mushrooms", () => {
    expect(ca.legend.unit).toBe("Registres de rovellons esperats de cada 100 registres de bolets.");
  });

  it("names the outside-AOA cells and the gaps with no cell", () => {
    render(<Legend thresholdsE4={THRESHOLDS} />);
    expect(screen.getByText(ca.legend.outside)).toBeTruthy();
    expect(screen.getByText(ca.legend.noForest)).toBeTruthy();
    expect(screen.getByText(ca.legend.forest)).toBeTruthy();
  });

  it("says what the colour is and is not, with a link to /sobre", () => {
    render(<Legend thresholdsE4={THRESHOLDS} />);
    expect(screen.getByText(ca.legend.unit)).toBeTruthy();
    expect(screen.getByText(ca.notProbability)).toBeTruthy();
    const link = screen.getByRole("link", { name: ca.legend.more });
    expect(link.getAttribute("href")).toBe("/sobre");
  });

  it("toggles its details on phones when the page gives it a toggle", () => {
    let expanded = false;
    const { rerender } = render(
      <Legend thresholdsE4={THRESHOLDS} expanded={expanded} onExpandedChange={(v) => (expanded = v)} />,
    );
    const button = screen.getByRole("button", { name: ca.legend.toggle });
    expect(button.getAttribute("aria-expanded")).toBe("false");
    const details = document.getElementById(button.getAttribute("aria-controls") ?? "");
    expect(details).toBeTruthy();
    fireEvent.click(button);
    expect(expanded).toBe(true);
    rerender(<Legend thresholdsE4={THRESHOLDS} expanded={expanded} onExpandedChange={(v) => (expanded = v)} />);
    expect(screen.getByRole("button", { name: ca.legend.toggle }).getAttribute("aria-expanded")).toBe("true");
  });

  it("has no toggle without onExpandedChange (the full key)", () => {
    render(<Legend thresholdsE4={THRESHOLDS} />);
    expect(screen.queryByRole("button", { name: ca.legend.toggle })).toBeNull();
  });
});

describe("the share note's sentence", () => {
  it("is the approved sentence of /sobre, extracted without changing its words", () => {
    expect(ca.notProbability).toBe("No és la probabilitat de trobar-ne.");
    expect(ca.about.what).toBe(
      "Un indicador setmanal, per zones d'uns 5 km², de la proporció esperada de registres de rovellons entre els registres de bolets. No és la probabilitat de trobar-ne. Surt del model M2.",
    );
  });

  it("splits into plates, a low-screen toggle and notes for the map page, the toggles sharing the notes' id", () => {
    render(
      <>
        <div data-testid="plates">
          <Legend part="plates" notesId="key-notes" thresholdsE4={THRESHOLDS} expanded={false} onExpandedChange={() => {}} />
        </div>
        <div data-testid="toggle">
          <Legend part="toggle" notesId="key-notes" thresholdsE4={THRESHOLDS} expanded={false} onExpandedChange={() => {}} />
        </div>
        <div data-testid="notes">
          <Legend part="notes" notesId="key-notes" thresholdsE4={THRESHOLDS} expanded={false} onExpandedChange={() => {}} />
        </div>
      </>,
    );
    const plates = screen.getByTestId("plates");
    const notes = screen.getByTestId("notes");
    expect(within(plates).getAllByRole("listitem")).toHaveLength(5);
    expect(within(plates).getByText(ca.legend.title)).toBeTruthy();
    expect(within(plates).queryByText(ca.notProbability)).toBeNull();
    expect(within(notes).getByText(ca.notProbability)).toBeTruthy();
    expect(within(notes).getByText(ca.legend.outside)).toBeTruthy();
    expect(within(notes).queryByRole("list", { name: ca.legend.title })).toBeNull();
    // The title is drawn once; both toggles (one per layout) control the notes' list. Neither sits
    // in the notes, which can fold to nothing on low screens: the toggle stays one tap away.
    expect(screen.getAllByText(ca.legend.title)).toHaveLength(1);
    const toggles = screen.getAllByRole("button", { name: ca.legend.toggle });
    expect(toggles).toHaveLength(2);
    for (const t of toggles) expect(t.getAttribute("aria-controls")).toBe("key-notes");
    expect(within(notes).queryByRole("button", { name: ca.legend.toggle })).toBeNull();
    expect(within(screen.getByTestId("toggle")).getByRole("button", { name: ca.legend.toggle })).toBeTruthy();
    expect(document.getElementById("key-notes")?.closest("[data-testid='notes']")).toBeTruthy();
    // The share note comes first in the notes, so it is the line that shows when one fits.
    const share = within(notes).getByText(ca.notProbability, { exact: false }).closest("[data-key-share]");
    expect(share).toBeTruthy();
    expect(share!.compareDocumentPosition(document.getElementById("key-notes")!) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
  });
});
