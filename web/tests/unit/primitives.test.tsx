import { readFileSync } from "node:fs";
import path from "node:path";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import ArchPlate from "@/ui/ArchPlate";
import BrandMark from "@/ui/BrandMark";
import { MARK, MARK_SMALL } from "@/ui/markPaths";
import FolioFrame from "@/ui/FolioFrame";
import ReadPage from "@/ui/ReadPage";

afterEach(() => cleanup());

const repo = (p: string) => readFileSync(path.resolve(__dirname, "../..", p), "utf8");
/** The `d` of every <path> in an SVG file, in order. */
const pathsOf = (svg: string) => [...svg.matchAll(/<path\b[^>]*\sd="([^"]+)"/g)].map((m) => m[1]);
/** The centre of a path's bounding box (absolute M/L/C/Q coordinates only). */
function centre(d: string): [number, number] {
  const n = [...d.matchAll(/-?\d+(?:\.\d+)?/g)].map((m) => Number(m[0]));
  const xs = n.filter((_, i) => i % 2 === 0);
  const ys = n.filter((_, i) => i % 2 === 1);
  return [(Math.min(...xs) + Math.max(...xs)) / 2, (Math.min(...ys) + Math.max(...ys)) / 2];
}

describe("BrandMark", () => {
  it("is an etching: every line a stroke, nothing filled", () => {
    const { container } = render(<BrandMark />);
    const svg = container.querySelector("svg") as SVGElement;
    expect(svg.getAttribute("aria-hidden")).toBe("true");
    expect(svg.getAttribute("fill")).toBe("none");
    const parts = [...svg.querySelectorAll("path, circle, ellipse")];
    expect(parts.length).toBe(MARK.length);
    for (const p of parts) {
      expect(p.getAttribute("fill") ?? "none").toBe("none");
      expect(p.getAttribute("stroke")).toBeTruthy();
    }
  });

  it("draws the zones in the theme's band colours, the margin and stem in the ink", () => {
    const { container } = render(<BrandMark />);
    const strokes = [...container.querySelectorAll("path")].map((p) => p.getAttribute("stroke"));
    for (let k = 0; k < 5; k++) expect(strokes).toContain(`var(--mark-zone-${k})`);
    expect(strokes.filter((s) => s === "currentColor").length).toBeGreaterThanOrEqual(3);
  });

  it("reads as a cap, not a target: the zones sink toward the hollow, not concentric", () => {
    const zones = MARK.filter((p) => p.stroke.startsWith("zone")).map((p) => centre(p.d)[1]);
    expect(zones).toHaveLength(5);
    for (let k = 1; k < zones.length; k++) expect(zones[k]).toBeGreaterThan(zones[k - 1] + 0.1);
  });

  it("names itself when given a title", () => {
    render(<BrandMark title="Rovellons" />);
    expect(screen.getByRole("img", { name: "Rovellons" })).toBeTruthy();
  });

  it("ships the same drawing as the favicon and the docs' logo and favicon", () => {
    const icon = repo("src/app/icon.svg");
    expect(pathsOf(icon)).toEqual(MARK_SMALL.map((p) => p.d));
    expect(icon).not.toMatch(/<(circle|ellipse)\b/);
    for (const m of icon.matchAll(/<path\b[^>]*>/g)) expect(m[0]).toMatch(/fill="none"/);
    expect(repo("../docs/assets/mark.svg")).toBe(icon);
    expect(pathsOf(repo("../docs/overrides/.icons/rovellons/mark.svg"))).toEqual(MARK.map((p) => p.d));
  });
});

describe("Button (shadcn, folio variants)", () => {
  it("is a 44 px button whose default is the leaf-green fill with an inset hairline frame", () => {
    const onClick = vi.fn();
    render(<Button onClick={onClick}>A prop meu</Button>);
    const b = screen.getByRole("button", { name: "A prop meu" });
    expect(b.dataset.slot).toBe("button");
    expect(b.className).toContain("bg-primary");
    expect(b.className).toContain("text-primary-foreground");
    // The engraved inset frame: a 1 px outline drawn 4 px inside the edge.
    expect(b.className).toContain("outline-1");
    expect(b.className).toContain("-outline-offset-4");
    expect(b.className).toContain("h-11");
    fireEvent.click(b);
    expect(onClick).toHaveBeenCalledTimes(1);
  });

  it("draws the outline variant as a sepia frame with an inner hairline, never filled", () => {
    render(<Button variant="outline">Tria</Button>);
    const b = screen.getByRole("button", { name: "Tria" });
    expect(b.className).toContain("border-input");
    expect(b.className).toContain("outline-border");
    expect(b.className).not.toContain("bg-primary");
  });

  it("keeps a border on every variant, for forced-colours mode", () => {
    for (const variant of ["default", "outline", "ghost", "secondary", "link"] as const) {
      cleanup();
      render(<Button variant={variant}>x</Button>);
      expect(screen.getByRole("button", { name: "x" }).className).toMatch(/(^|\s)border(\s|$)/);
    }
  });

  it("keeps a focus outline that forced-colours mode can paint (transparent, never none)", () => {
    for (const variant of ["default", "outline", "ghost", "secondary", "link", "destructive"] as const) {
      cleanup();
      render(<Button variant={variant}>x</Button>);
      const cls = screen.getByRole("button", { name: "x" }).className;
      expect(cls).not.toContain("focus-visible:outline-none");
      expect(cls).toContain("focus-visible:outline-hidden");
    }
  });
});

describe("Skeleton", () => {
  it("stops pulsing when the reader asks for reduced motion", () => {
    const { container } = render(<Skeleton />);
    const el = container.firstElementChild as HTMLElement;
    expect(el.className).toMatch(/\banimate-pulse\b/);
    expect(el.className).toMatch(/(^|\s)motion-reduce:animate-none(\s|$)/);
  });
});

describe("cn", () => {
  it("is one helper for project and generated code: @/lib/utils re-exports the cn package", async () => {
    const project = await import("@/lib/utils");
    const generated = await import("cn");
    expect(project.cn).toBe(generated.cn);
  });
});

describe("ReadPage", () => {
  it("sets its running text with pretty wrapping, so paragraphs end without a lone word", () => {
    const { container } = render(
      <ReadPage>
        <p>text</p>
      </ReadPage>,
    );
    const body = container.querySelector("p")!.parentElement!;
    expect(body.className).toMatch(/\[&_:is\(p,li,dd,figcaption\)\]:text-pretty/);
  });
});

describe("FolioFrame", () => {
  it("wraps its content in a double hairline with four corner ornaments", () => {
    const { container } = render(
      <FolioFrame>
        <p>Contingut</p>
      </FolioFrame>,
    );
    expect(screen.getByText("Contingut")).toBeTruthy();
    const ornaments = container.querySelectorAll("[data-ornament]");
    expect(ornaments).toHaveLength(4);
    for (const o of ornaments) expect(o.getAttribute("aria-hidden")).toBe("true");
  });

  it("draws the ornaments in strokes and fills of the rule only, so they sit on any surface", () => {
    const { container } = render(<FolioFrame>x</FolioFrame>);
    for (const el of container.querySelectorAll("[data-ornament] *")) {
      expect(el.getAttribute("fill") ?? "").not.toMatch(/background|card/);
    }
  });

  it("can drop the ornaments", () => {
    const { container } = render(<FolioFrame ornaments={false}>x</FolioFrame>);
    expect(container.querySelectorAll("[data-ornament]")).toHaveLength(0);
  });
});

describe("ArchPlate", () => {
  it("frames its content under an arch, with a small-caps label and an italic sublabel", () => {
    const { container } = render(
      <ArchPlate label="molt alt" sublabel="Lactarius deliciosus">
        <span>dins</span>
      </ArchPlate>,
    );
    expect(screen.getByText("dins")).toBeTruthy();
    const label = screen.getByText("molt alt");
    expect(label.className).toContain("smallcaps");
    expect(screen.getByText("Lactarius deliciosus").className).toContain("italic");
    expect(container.querySelector("[data-arch]")?.getAttribute("aria-hidden")).toBe("true");
  });

  it("marks the selected plate", () => {
    const { container, rerender } = render(<ArchPlate label="baix">x</ArchPlate>);
    const plate = container.firstElementChild as HTMLElement;
    expect(plate.dataset.selected).toBeUndefined();
    rerender(
      <ArchPlate label="baix" selected>
        x
      </ArchPlate>,
    );
    expect((container.firstElementChild as HTMLElement).dataset.selected).toBe("");
  });
});
