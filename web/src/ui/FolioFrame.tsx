import { cn } from "@/lib/utils";

// The folio's engraved frame: a strong outer hairline, a 3 px gap and an inner sepia hairline,
// with a small authored ornament (a four-point star knot) on each corner. For Read pages and
// floating panels; the content sets the size.
function Ornament({ className }: { className: string }) {
  return (
    <svg
      data-ornament=""
      aria-hidden="true"
      focusable="false"
      viewBox="0 0 14 14"
      width="14"
      height="14"
      className={cn("pointer-events-none absolute text-rule-strong", className)}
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
