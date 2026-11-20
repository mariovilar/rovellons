import { cn } from "@/lib/utils";

// The folio's plate: an arched-top frame (outer hairline, 3 px gap, inner sepia hairline) whose
// size is set by its container, so a row of plates shares one scale and one baseline. Under it,
// the label in small capitals and the sublabel in italic. The selected plate's outer line turns
// leaf green, the colour of the chosen object.
export default function ArchPlate({
  children,
  label,
  sublabel,
  selected = false,
  className,
}: {
  children?: React.ReactNode;
  label?: React.ReactNode;
  sublabel?: React.ReactNode;
  selected?: boolean;
  className?: string;
}) {
  return (
    <figure
      data-selected={selected ? "" : undefined}
      className={cn("group flex h-full w-full flex-col items-center", className)}
    >
      <div className="relative min-h-0 w-full flex-1">
        <div
          data-arch=""
          aria-hidden="true"
          className={cn(
            "pointer-events-none absolute inset-0 rounded-t-full border",
            selected ? "border-primary border-[1.5px]" : "border-rule-strong",
          )}
        >
          <div className="absolute inset-[3px] rounded-t-full border border-border" />
        </div>
        <div className="relative flex h-full w-full items-end justify-center px-[12%] pt-[45%] pb-[12%]">
          {children}
        </div>
      </div>
      {(label || sublabel) && (
        <figcaption className="mt-2 flex flex-col items-center text-center leading-tight">
          {label && <span className="smallcaps font-display text-foreground">{label}</span>}
          {sublabel && <span className="font-display text-sm text-muted-foreground italic">{sublabel}</span>}
        </figcaption>
      )}
    </figure>
  );
}
