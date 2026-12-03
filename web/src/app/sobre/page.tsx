import type { Metadata } from "next";
import { Separator } from "@/components/ui/separator";
import { shareMetadata } from "@/app/share";
import { ca } from "@/strings/ca";
import { FolioRule, StarKnot } from "@/ui/FolioFrame";
import PlateCredit from "@/ui/PlateCredit";
import ReadPage from "@/ui/ReadPage";
import GbifDois from "./GbifDois";

export const metadata: Metadata = {
  title: ca.about.title,
  ...shareMetadata("sobre"),
};

// The about page as a folio leaf (spec §6): each section is one row, its heading in the margin
// column and its text beside it, the two divided by a sepia rule from lg up; rows are divided by
// hairlines. Prose keeps a 65ch measure (AR P2-3); the credits are one list, GBIF and its DOIs
// first (AR P3-4). Copy is approved; only the structure changed.
const linkClass = "text-primary underline decoration-1 underline-offset-4 hover:decoration-2";
const itemClass = "flex gap-3";
const marker = <StarKnot size={10} className="mt-[0.55em]" />;

// Approved copy, unchanged: words with an inner hyphen ("trobar-ne.") are kept whole so the line
// never breaks at their own hyphen; everything else renders as is.
function KeepHyphenated({ text }: { text: string }) {
  return text.split(/(\S+-\S+)/).map((part, i) =>
    i % 2 === 1 ? (
      <span key={i} className="whitespace-nowrap">
        {part}
      </span>
    ) : (
      part
    ),
  );
}

function Row({ id, heading, children }: { id: string; heading: string; children: React.ReactNode }) {
  return (
    <section
      aria-labelledby={id}
      className="grid gap-y-3 py-8 lg:grid-cols-[12rem_auto_minmax(0,1fr)] lg:gap-x-8 lg:py-10"
    >
      <h2 id={id} className="text-2xl">
        {heading}
      </h2>
      <Separator orientation="vertical" className="hidden lg:block" />
      <div className="flex max-w-[65ch] flex-col gap-3 font-text text-[1.125rem] leading-[1.6] lg:text-lg">
        {children}
      </div>
    </section>
  );
}

export default function SobrePage() {
  return (
    <ReadPage>
      <div className="flex flex-col gap-4 pb-6">
        <h1 className="text-4xl lg:text-[3rem] lg:leading-[1.05]">{ca.about.heading}</h1>
        <FolioRule />
      </div>

      <Row id="about-what" heading={ca.about.whatHeading}>
        <p>
          <KeepHyphenated text={ca.about.what} />
        </p>
        <p>
          <a href="/docs/model-card/" className={`font-display ${linkClass}`}>
            {ca.about.modelCard}
          </a>
        </p>
      </Row>
      <Separator />

      <Row id="about-limits" heading={ca.about.limitsHeading}>
        <ul className="flex flex-col gap-2">
          {ca.about.limits.map((limit) => (
            <li key={limit} className={itemClass}>
              {marker}
              <span>{limit}</span>
            </li>
          ))}
        </ul>
      </Row>
      <Separator />

      <Row id="about-disclaimers" heading={ca.about.disclaimersHeading}>
        {ca.about.disclaimers.map((text) => (
          <p key={text}>{text}</p>
        ))}
      </Row>
      <Separator />

      <Row id="about-credits" heading={ca.about.attributionHeading}>
        <ul aria-labelledby="about-credits" className="flex flex-col gap-2.5 text-base leading-normal lg:text-[1.0625rem]">
          <GbifDois marker={marker} className={itemClass} />
          {ca.about.attribution.map((item) => (
            <li key={item.text} className={itemClass}>
              {marker}
              <a href={item.href} className={`min-w-0 break-words ${linkClass}`}>
                {item.text}
              </a>
            </li>
          ))}
          <li className={itemClass}>
            {marker}
            <a href={ca.about.plateCredit.href} className={`min-w-0 break-words ${linkClass}`}>
              <PlateCredit lead={ca.about.plateCredit.lead} end={ca.about.plateCredit.end} />
            </a>
          </li>
        </ul>
      </Row>
      <Separator />

      <Row id="about-contact" heading={ca.about.contactHeading}>
        <p>
          {ca.about.contactLead}{" "}
          <a href={`mailto:${ca.site.contact}`} className={`whitespace-nowrap ${linkClass}`}>
            {ca.site.contact}
          </a>
        </p>
      </Row>
    </ReadPage>
  );
}
