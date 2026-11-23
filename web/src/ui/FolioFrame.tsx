import { Separator } from "@/components/ui/separator";
import { cn } from "@/lib/utils";

// The folio's engraved frame: a strong outer hairline, a 3 px gap and an inner sepia hairline,
// with a small authored ornament (a four-point star knot) on each corner. For Read pages and
// floating panels; the content sets the size.

/** The folio's star knot, inline and decorative: list markers and the ornamental rule. */
export function StarKnot({ className, size = 14 }: { className?: string; size?: number }) {
  return (
    <svg
      aria-hidden="true"
      focusable="false"
      viewBox="0 0 14 14"
      width={size}
      height={size}
      className={cn("pointer-events-none shrink-0 text-rule-strong", className)}
    >
      {/* A four-point star with an open centre: the hole is cut by the even-odd rule, so the
          ornament works on any surface (background, card) without painting one. */}
      <path
        d="M7 0.8 L8 6 L13.2 7 L8 8 L7 13.2 L6 8 L0.8 7 L6 6 Z M7 5.6 A1.4 1.4 0 1 0 7 8.4 A1.4 1.4 0 1 0 7 5.6 Z"
        fill="currentColor"
        fillRule="evenodd"
      />
    </svg>
  );
}

function Ornament({ className }: { className: string }) {
  return (
    <span data-ornament="" aria-hidden="true" className={cn("pointer-events-none absolute flex", className)}>
      <StarKnot />
    </span>
  );
}

/** A short ornamental rule: two sepia hairlines with the star knot between them (decorative). */
export function FolioRule({ className }: { className?: string }) {
  return (
    <div aria-hidden="true" className={cn("flex items-center gap-2.5", className)}>
      <Separator variant="strong" className="data-[orientation=horizontal]:w-12" />
      <StarKnot size={12} />
      <Separator variant="strong" className="data-[orientation=horizontal]:w-12" />
    </div>
  );
}

export default function FolioFrame({
  children,
  ornaments = true,
  className,
}: {
  children: React.ReactNode;
  ornaments?: boolean;
  className?: string;
}) {
  return (
    <div className={cn("relative border border-rule-strong p-[3px]", className)}>
      <div className="h-full border border-border">{children}</div>
      {ornaments && (
        <>
          <Ornament className="-top-[7px] -left-[7px]" />
          <Ornament className="-top-[7px] -right-[7px]" />
          <Ornament className="-bottom-[7px] -left-[7px]" />
          <Ornament className="-right-[7px] -bottom-[7px]" />
        </>
      )}
    </div>
  );
}
