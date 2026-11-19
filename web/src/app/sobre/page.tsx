import type { Metadata } from "next";
import { ca } from "@/strings/ca";
import GbifDois from "./GbifDois";

export const metadata: Metadata = {
  title: ca.about.title,
};

const sectionClass = "flex flex-col gap-2";
const headingClass = "text-base font-semibold";

export default function SobrePage() {
  return (
    <main className="mx-auto flex w-full max-w-2xl flex-col gap-6 px-4 py-6">
      <h1 className="text-xl font-semibold">{ca.about.heading}</h1>

      <section className={sectionClass}>
        <h2 className={headingClass}>{ca.about.whatHeading}</h2>
        <p>{ca.about.what}</p>
        <p>
          <a href="/docs/model-card/" className="underline underline-offset-4">
            {ca.about.modelCard}
          </a>
        </p>
      </section>

      <section className={sectionClass}>
        <h2 className={headingClass}>{ca.about.limitsHeading}</h2>
        <ul className="list-disc space-y-1 pl-5">
          {ca.about.limits.map((limit) => (
            <li key={limit}>{limit}</li>
          ))}
        </ul>
      </section>

      <section className={sectionClass}>
        <h2 className={headingClass}>{ca.about.disclaimersHeading}</h2>
        {ca.about.disclaimers.map((text) => (
          <p key={text}>{text}</p>
        ))}
      </section>

      <section className={sectionClass}>
        <h2 className={headingClass}>{ca.about.attributionHeading}</h2>
        <GbifDois />
        <ul className="list-disc space-y-1 pl-5">
          {ca.about.attribution.map((item) => (
            <li key={item.text} className="break-words">
              <a href={item.href} className="underline underline-offset-4">
                {item.text}
              </a>
            </li>
          ))}
        </ul>
      </section>
    </main>
  );
}
