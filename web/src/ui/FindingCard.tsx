import { Badge } from "@/components/ui/badge";
import { cn } from "@/lib/utils";
import { ca } from "@/strings/ca";

export type FindingCardData = {
  id: string;
  title: string;
  body: string;
  for_you: string;
  evidence: string;
  source: string;
};

export type EntryKind = "hypothesis" | "finding" | "conjecture";

// One entry of the folio's species-account list on /troballes, divided from the next by a rule
// (the caller draws it), never a card (AR P2-4). Its form follows what it is (AR P1-6):
// - hypothesis: the register status leads, alone, as a stamp right after the title, with the
//   hypothesis ID beside it; the evidence kind is a quiet label at the foot;
// - finding: the title, the text, the note and the foot, no stamp;
// - conjecture: an italic title led by the dashed "Conjectura" stamp (its evidence label, [INF]),
//   set in the chapter's narrower two-column form.
// "Què vol dir per a tu" is the folio's practical note: a hanging line whose label sits in the
// entry's margin from md up (hypotheses and findings), run in on phones and in conjectures.
// The source is a plain <a> to the MkDocs site (not a Next route), named "Font: <title>".
export default function FindingCard({
  item,
  kind,
  statusLabel,
  hypothesisId,
}: {
  item: FindingCardData;
  kind: EntryKind;
  statusLabel?: string;
  hypothesisId?: string;
}) {
  const evidenceLabel = (ca.findings.evidence as Record<string, string>)[item.evidence];
  if (!evidenceLabel) throw new Error(`Unknown evidence label ${item.evidence} on ${item.id}`);
  const margin = kind !== "conjecture";
  const main = margin ? "md:col-start-2" : undefined;

  return (
    <article
      id={item.id}
      data-kind={kind}
      className={cn(
        "font-text",
        margin
          ? "grid gap-y-3 py-8 text-[1.125rem] leading-[1.6] md:grid-cols-[8.5rem_minmax(0,65ch)] md:gap-x-8 md:text-lg"
          : "flex flex-col gap-3 py-7 text-[1.0625rem] leading-[1.6]",
      )}
    >
      <h3 className={cn(main, kind === "conjecture" && "italic")}>{item.title}</h3>
      {kind === "hypothesis" && statusLabel ? (
        <p className={cn(main, "flex flex-wrap items-center gap-x-3 gap-y-1")}>
          <Badge variant="status">{statusLabel}</Badge>
          {hypothesisId ? (
            <span className="smallcaps font-display text-muted-foreground tabular-nums">{hypothesisId}</span>
          ) : null}
        </p>
      ) : null}
      {kind === "conjecture" ? (
        <p>
          <Badge variant="conjecture">{evidenceLabel}</Badge>
        </p>
      ) : null}
      <p className={cn(main, "max-w-[65ch]")}>{item.body}</p>
      <p
        className={cn(
          "max-w-[65ch]",
          margin && "md:col-span-2 md:grid md:max-w-none md:grid-cols-subgrid md:items-baseline",
        )}
      >
        <strong className={cn("smallcaps font-display text-foreground", margin && "md:text-right")}>
          {ca.findings.forYou}
        </strong>{" "}
        <span>{item.for_you}</span>
      </p>
      <p className={cn(main, "flex flex-wrap items-baseline gap-x-5 gap-y-1 text-base")}>
        {kind !== "conjecture" ? <Badge variant="label">{evidenceLabel}</Badge> : null}
        <a
          href={`/docs/${item.source}`}
          aria-label={ca.findings.sourceLabel(item.title)}
          className="font-display text-primary underline decoration-1 underline-offset-4 hover:decoration-2"
        >
          {ca.findings.source}
        </a>
      </p>
    </article>
  );
}
