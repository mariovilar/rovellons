import { readFileSync } from "node:fs";
import path from "node:path";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import ArchPlate from "@/ui/ArchPlate";
import BrandMark from "@/ui/BrandMark";
import FolioFrame from "@/ui/FolioFrame";

afterEach(() => cleanup());

describe("BrandMark", () => {
  it("is an etching: zones drawn as strokes, never filled discs", () => {
    const { container } = render(<BrandMark />);
    const svg = container.querySelector("svg") as SVGElement;
    expect(svg.getAttribute("aria-hidden")).toBe("true");
    const circles = [...svg.querySelectorAll("circle, ellipse, path")];
    expect(circles.length).toBeGreaterThanOrEqual(5);
    for (const c of svg.querySelectorAll("circle, ellipse")) {
      expect(c.getAttribute("fill") ?? "none").toBe("none");
    }
  });

  it("names itself when given a title", () => {
    render(<BrandMark title="Rovellons" />);
    expect(screen.getByRole("img", { name: "Rovellons" })).toBeTruthy();
  });

  it("ships the same etched cap as the favicon, without filled discs", () => {
    const icon = readFileSync(path.resolve(__dirname, "../../src/app/icon.svg"), "utf8");
    for (const m of icon.matchAll(/<(circle|ellipse)[^>]*>/g)) expect(m[0]).toMatch(/fill="none"/);
    expect(icon.match(/<(circle|ellipse|path)\b/g)?.length ?? 0).toBeGreaterThanOrEqual(4);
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
