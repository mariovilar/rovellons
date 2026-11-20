import { ca } from "@/strings/ca";

export type FindingCardData = {
  id: string;
  title: string;
  body: string;
  for_you: string;
  evidence: string;
  source: string;
};

const chipClass = "rounded-full border border-current/30 px-2 py-0.5 text-xs";

export default function FindingCard({
  item,
  statusLabel,
}: {
  item: FindingCardData;
  statusLabel?: string;
}) {
  const evidenceLabel = (ca.findings.evidence as Record<string, string>)[item.evidence];
  if (!evidenceLabel) throw new Error(`Unknown evidence label ${item.evidence} on ${item.id}`);
  return (
    <article className="flex flex-col gap-2 rounded border border-current/20 p-3">
      <h3 className="text-base font-semibold">{item.title}</h3>
      <div className="flex flex-wrap gap-2">
        {statusLabel ? <span className={`${chipClass} font-semibold`}>{statusLabel}</span> : null}
        <span className={chipClass}>{evidenceLabel}</span>
      </div>
      <p>{item.body}</p>
      <p className="rounded bg-current/10 p-2">
        <strong>{ca.findings.forYou}</strong> {item.for_you}
      </p>
      <p className="text-sm">
        <a
          href={`/docs/${item.source}`}
          aria-label={ca.findings.sourceLabel(item.title)}
          className="underline underline-offset-4"
        >
          {ca.findings.source}
        </a>
      </p>
    </article>
  );
}
