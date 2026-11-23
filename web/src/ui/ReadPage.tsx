import { cn } from "@/lib/utils";
import FolioFrame from "./FolioFrame";

// The Read pages' leaf (/troballes, /sobre, 404, error): one framed folio page on the card
// surface, centred on the ground, under the sticky header; the document scrolls (AR P3-6).
// `wide` holds two columns (the findings and the plate, the about page's margin headings);
// `narrow` is the short error pages.
export default function ReadPage({
  children,
  width = "wide",
  className,
}: {
  children: React.ReactNode;
  width?: "wide" | "narrow";
  className?: string;
}) {
  return (
    <main className={cn("flex-1 px-3 pt-5 pb-12 sm:px-6 sm:pt-8 sm:pb-16", width === "narrow" && "sm:pt-16")}>
      <FolioFrame className={cn("mx-auto bg-card", width === "wide" ? "max-w-[62rem]" : "max-w-[40rem]")}>
        {/* Running text wraps "pretty": no paragraph ends on a lone word (finish review). */}
        <div className={cn("px-4 py-8 sm:px-10 sm:py-12 lg:px-14 lg:py-14 [&_:is(p,li,dd,figcaption)]:text-pretty", className)}>
          {children}
        </div>
      </FolioFrame>
    </main>
  );
}
