import Image from "next/image";
import { Fragment } from "react";
import { Badge } from "@/components/ui/badge";
import { Separator } from "@/components/ui/separator";
import { ca } from "@/strings/ca";
import FindingCard, { type FindingCardData } from "./FindingCard";
import FolioFrame, { FolioRule } from "./FolioFrame";
import PlateCredit from "./PlateCredit";
import ReadPage from "./ReadPage";

export type FindingItem = FindingCardData & {
  group: "hypothesis" | "finding" | "conjecture";
  hypothesis?: string;
  status_at_writing?: string;
};

const GROUPS = ["hypothesis", "finding", "conjecture"] as const;

// The one historical plate (spec §5 Imagery): James Sowerby's plate 202 (1797), public domain;
// source, licence and our changes in public/plates/<name>.provenance.md beside the file.
const PLATE = { src: "/plates/sowerby-1797-t202-lactarius-deliciosus.webp", width: 766, height: 1100 };

// The findings as a botanical folio (spec §6): a framed page, the plate, the register summary,
// then the three groups as chapters with their own forms (AR P1-6, P2-4, opp. 5).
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
  const tested = items.filter((item) => item.group === "hypothesis");

  return (
    <ReadPage>
      <header className="grid gap-x-12 gap-y-8 sm:grid-cols-[minmax(0,1fr)_12rem] lg:grid-cols-[minmax(0,1fr)_17rem]">
        <div className="flex max-w-[65ch] flex-col gap-4 sm:col-start-1 sm:row-start-1">
          <h1 className="text-4xl lg:text-[3rem] lg:leading-[1.05]">{ca.findings.heading}</h1>
          <FolioRule />
          <p className="font-text text-xl text-muted-foreground italic">{ca.findings.intro}</p>
        </div>

        {tested.length > 0 && (
          <nav aria-labelledby="register-label" className="flex max-w-[65ch] flex-col sm:col-start-1 sm:row-start-2">
            <p id="register-label" className="pb-2 font-display text-[0.8125rem] font-medium tracking-[0.12em] text-muted-foreground uppercase">
              {ca.findings.register}
            </p>
            <Separator variant="strong" />
            <ol className="flex flex-col">
              {tested.map((item) => (
                <li
                  key={item.id}
                  className="grid gap-x-4 gap-y-1.5 border-b border-border py-2.5 sm:grid-cols-[minmax(0,1fr)_auto] sm:items-baseline"
                >
                  <a
                    href={`#${item.id}`}
                    className="group flex min-w-0 items-baseline gap-3 font-text text-[1.0625rem] leading-snug text-primary"
                  >
                    <span className="w-9 shrink-0 font-display tabular-nums">{item.hypothesis}</span>
                    <span className="underline decoration-transparent underline-offset-4 group-hover:decoration-current">
                      {item.title}
                    </span>
                  </a>
                  <span className="ml-12 sm:ml-0">
                    <Badge variant="status">{statusLabel(item)}</Badge>
                  </span>
                </li>
              ))}
            </ol>
          </nav>
        )}

        <figure className="mx-auto w-full max-w-[15rem] sm:col-start-2 sm:row-span-2 sm:row-start-1 sm:max-w-none">
          <FolioFrame ornaments={false} className="bg-background">
            <div className="p-2">
              <Image
                src={PLATE.src}
                width={PLATE.width}
                height={PLATE.height}
                alt={ca.findings.plate.alt}
                sizes="(min-width: 64rem) 17rem, (min-width: 40rem) 12rem, 15rem"
                unoptimized
                loading="eager"
                // The folio at night: the cream paper dimmed a little on screen (display only).
                className="block h-auto w-full dark:brightness-90"
              />
            </div>
          </FolioFrame>
          <figcaption className="mt-3 flex flex-col items-center gap-1 text-center leading-snug">
            <span className="latin text-xl">{ca.findings.plate.name}</span>
            <span className="font-text text-sm text-muted-foreground">
              <PlateCredit end={ca.findings.plate.creditEnd} />
            </span>
            <a
              href={ca.findings.plate.href}
              className="font-display text-sm text-primary underline decoration-1 underline-offset-4 hover:decoration-2"
            >
              {ca.findings.plate.sourceLabel}
            </a>
          </figcaption>
        </figure>
      </header>

      {GROUPS.map((group) => {
        const entries = items.filter((item) => item.group === group);
        const conjecture = group === "conjecture";
        return (
          <section key={group} aria-labelledby={`g-${group}`} className="mt-16 sm:mt-20">
            <h2 id={`g-${group}`} className="pb-3">
              {ca.findings.groups[group]}
            </h2>
            {/* The chapter's engraved double rule: the strong sepia line, a 3 px gap, a hairline. */}
            <Separator variant="strong" />
            <Separator className="mt-[3px]" />
            {conjecture ? (
              <>
                <p className="max-w-[65ch] pt-5 font-text text-lg text-muted-foreground italic">
                  {ca.findings.conjectureIntro}
                </p>
                <div className="grid lg:grid-cols-2 lg:gap-x-12">
                  {entries.map((item) => (
                    <div key={item.id} className="flex flex-col pt-5">
                      <Separator variant="dashed" />
                      <FindingCard item={item} kind="conjecture" />
                    </div>
                  ))}
                </div>
              </>
            ) : (
              entries.map((item, i) => (
                <Fragment key={item.id}>
                  {i > 0 && <Separator />}
                  <FindingCard
                    item={item}
                    kind={group}
                    statusLabel={statusLabel(item)}
                    hypothesisId={group === "hypothesis" ? item.hypothesis : undefined}
                  />
                </Fragment>
              ))
            )}
          </section>
        );
      })}
    </ReadPage>
  );
}
