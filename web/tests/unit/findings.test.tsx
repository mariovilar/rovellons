import { cleanup, render, screen, within } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import findings from "../../content/findings.ca.json";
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
    expect(screen.getByText("Confirmada")).toBeTruthy();
    expect(screen.queryByText("No concloent")).toBeNull();
  });

  it("fails loudly when a hypothesis is missing from the register", () => {
    expect(() =>
      render(<FindingsView items={[item({ group: "hypothesis", hypothesis: "H9" })]} statuses={{}} />),
    ).toThrow(/H9/);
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
