import { existsSync, readFileSync, statSync } from "node:fs";
import path from "node:path";
import { cleanup, render, screen, within } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import findings from "../../content/findings.ca.json";
import hypotheses from "@/generated/hypotheses.json";
import FindingsPage from "@/app/troballes/page";
import FindingsView, { type FindingItem } from "@/ui/FindingsView";
import { ca } from "@/strings/ca";

afterEach(cleanup);

const item = (over: Partial<FindingItem>): FindingItem => ({
  id: "x",
  group: "finding",
  title: "Títol",
  body: "Cos",
  for_you: "Fes això.",
  evidence: "[DATA]",
  source: "modeling/m2/#reading-inf",
  ...over,
});

describe("/troballes", () => {
  it("test_findings_page_groups: three headings in order, counts match the JSON", () => {
    render(<FindingsPage />);
    const headings = screen.getAllByRole("heading", { level: 2 }).map((h) => h.textContent);
    expect(headings).toEqual([
      ca.findings.groups.hypothesis,
      ca.findings.groups.finding,
      ca.findings.groups.conjecture,
    ]);
    expect(screen.getByRole("heading", { level: 1 }).textContent).toBe(ca.findings.heading);
    const sections = screen.getAllByRole("region");
    for (const [i, group] of (["hypothesis", "finding", "conjecture"] as const).entries()) {
      const expected = findings.items.filter((it) => it.group === group).length;
      expect(within(sections[i]).getAllByRole("heading", { level: 3 })).toHaveLength(expected);
    }
    expect(screen.getByText(ca.findings.conjectureIntro)).toBeTruthy();
  });

  it("test_status_chip_from_register: chip follows the register, not status_at_writing", () => {
    render(
      <FindingsView
        items={[item({ group: "hypothesis", hypothesis: "H1", status_at_writing: "inconclusive" })]}
        statuses={{ H1: "supported" }}
      />,
    );
    // Shown twice, both from the register: in the register summary and as the entry's stamp.
    expect(screen.getAllByText("Confirmada")).toHaveLength(2);
    expect(screen.queryByText("No concloent")).toBeNull();
  });

  it("fails loudly when a hypothesis is missing from the register", () => {
    expect(() =>
      render(<FindingsView items={[item({ group: "hypothesis", hypothesis: "H9" })]} statuses={{}} />),
    ).toThrow(/H9/);
  });

  it("leads each tested hypothesis with its register status, right after the title (AR P1-6)", () => {
    render(<FindingsPage />);
    const statuses = Object.fromEntries(hypotheses.hypotheses.map((h) => [h.id, h.status]));
    const tested = findings.items.filter((it) => it.group === "hypothesis");
    for (const it of tested) {
      const title = screen.getByRole("heading", { level: 3, name: it.title });
      const lead = title.nextElementSibling as HTMLElement;
      const label = (ca.findings.status as Record<string, string>)[statuses[it.hypothesis as string]];
      expect(lead.textContent).toContain(label);
      // The status leads alone: the evidence label is set apart, not in the same chip row.
      const evidence = (ca.findings.evidence as Record<string, string>)[it.evidence];
      expect(lead.textContent).not.toContain(evidence);
    }
  });

  it("gives conjectures a visible marker and a different form from findings (AR P1-6)", () => {
    render(<FindingsPage />);
    const conj = findings.items.find((it) => it.group === "conjecture")!;
    const found = findings.items.find((it) => it.group === "finding")!;
    const conjEntry = screen.getByRole("heading", { level: 3, name: conj.title }).closest("article")!;
    const foundEntry = screen.getByRole("heading", { level: 3, name: found.title }).closest("article")!;
    expect(conjEntry).toBeTruthy();
    expect(foundEntry).toBeTruthy();
    // The marker is the first thing after the title and is visible (not screen-reader only).
    const marker = within(conjEntry).getByText(ca.findings.evidence["[INF]"]);
    expect(marker.className).not.toMatch(/sr-only/);
    expect(conjEntry.querySelector("h3")?.nextElementSibling?.textContent).toContain(
      ca.findings.evidence["[INF]"],
    );
    expect(conjEntry.className).not.toBe(foundEntry.className);
    expect(conjEntry.getAttribute("data-kind")).toBe("conjecture");
    expect(foundEntry.getAttribute("data-kind")).toBe("finding");
  });

  it("opens with the register: every tested hypothesis's ID and status, linking to its entry (opp. 5)", () => {
    render(<FindingsPage />);
    const register = screen.getByRole("navigation", { name: ca.findings.register });
    const statuses = Object.fromEntries(hypotheses.hypotheses.map((h) => [h.id, h.status]));
    const tested = findings.items.filter((it) => it.group === "hypothesis");
    const rows = within(register).getAllByRole("listitem");
    expect(rows).toHaveLength(tested.length);
    for (const [i, it] of tested.entries()) {
      const link = within(rows[i]).getByRole("link");
      expect(link.getAttribute("href")).toBe(`#${it.id}`);
      expect(rows[i].textContent).toContain(it.hypothesis as string);
      const label = (ca.findings.status as Record<string, string>)[statuses[it.hypothesis as string]];
      expect(rows[i].textContent).toContain(label);
      // The anchor exists on the page.
      expect(document.getElementById(it.id)?.tagName).toBe("ARTICLE");
    }
  });

  it("shows one public-domain plate with an italic name, its source and a provenance file", () => {
    render(<FindingsPage />);
    const img = screen.getByRole("img", { name: ca.findings.plate.alt });
    const src = img.getAttribute("src") ?? "";
    expect(src).toMatch(/^\/plates\/[a-z0-9-]+\.webp$/);
    const figure = img.closest("figure")!;
    const caption = figure.querySelector("figcaption")!;
    const latin = [...caption.querySelectorAll(".latin")].map((e) => e.textContent);
    expect(latin).toEqual([ca.findings.plate.name, ca.plate.binomial]);
    // The credit: the work's title in italic, Sowerby's binomial in the Latin italic.
    expect(caption.querySelector("i")?.textContent).toBe(ca.plate.work);
    expect(caption.textContent).toContain(
      `${ca.plate.author}, ${ca.plate.work}, ${ca.plate.plate}, ${ca.plate.as} ${ca.plate.binomial}${ca.findings.plate.creditEnd}`,
    );
    // In the dark scheme the cream paper is dimmed a little on screen; the file is unchanged.
    expect(img.className).toMatch(/(^|\s)dark:brightness-90(\s|$)/);
    // Above the fold on desktop: not lazy-loaded.
    expect(img.getAttribute("loading")).toBe("eager");
    expect(within(figure).getByRole("link", { name: ca.findings.plate.sourceLabel }).getAttribute("href")).toBe(
      ca.findings.plate.href,
    );
    const file = path.resolve(__dirname, "../../public", src.slice(1));
    expect(existsSync(file)).toBe(true);
    expect(statSync(file).size).toBeLessThanOrEqual(500 * 1024);
    const provenance = readFileSync(file.replace(/\.webp$/, ".provenance.md"), "utf8");
    expect(provenance).toContain(ca.findings.plate.href);
    expect(provenance).toMatch(/PD-old-100/);
  });

  it("renders the evidence chip, the for-you line and a native source link", () => {
    render(<FindingsView items={[item({ evidence: "[PR-SUPP]" })]} statuses={{}} />);
    expect(screen.getByText("Article revisat")).toBeTruthy();
    expect(screen.getByText(ca.findings.forYou).closest("p")?.textContent).toContain("Fes això.");
    expect(screen.getByRole("link", { name: ca.findings.sourceLabel("Títol") }).getAttribute("href")).toBe(
      "/docs/modeling/m2/#reading-inf",
    );
  });
});
