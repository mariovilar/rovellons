import { ca } from "@/strings/ca";
import FindingCard, { type FindingCardData } from "./FindingCard";

export type FindingItem = FindingCardData & {
  group: "hypothesis" | "finding" | "conjecture";
  hypothesis?: string;
  status_at_writing?: string;
};

const GROUPS = ["hypothesis", "finding", "conjecture"] as const;

// `statuses` maps hypothesis ID to its status in the register (hypotheses.json);
// `status_at_writing` is never shown.
export default function FindingsView({
  items,
  statuses,
}: {
  items: readonly FindingItem[];
  statuses: Readonly<Record<string, string>>;
}) {
  const statusLabel = (item: FindingItem): string | undefined => {
    if (item.group !== "hypothesis") return undefined;
    const id = item.hypothesis;
    const status = id ? statuses[id] : undefined;
    const label = status ? (ca.findings.status as Record<string, string>)[status] : undefined;
    if (!label) throw new Error(`No register status for hypothesis ${id} (item ${item.id})`);
    return label;
  };

  return (
    <main className="mx-auto flex w-full max-w-2xl flex-col gap-6 px-4 py-6">
      <h1 className="text-xl font-semibold">{ca.findings.heading}</h1>
      <p>{ca.findings.intro}</p>
      {GROUPS.map((group) => (
        <section key={group} aria-labelledby={`g-${group}`} className="flex flex-col gap-3">
          <h2 id={`g-${group}`} className="text-base font-semibold">
            {ca.findings.groups[group]}
          </h2>
          {group === "conjecture" ? <p>{ca.findings.conjectureIntro}</p> : null}
          {items
            .filter((item) => item.group === group)
            .map((item) => (
              <FindingCard key={item.id} item={item} statusLabel={statusLabel(item)} />
            ))}
        </section>
      ))}
    </main>
  );
}
