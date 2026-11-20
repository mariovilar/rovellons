import { cn } from "@/lib/utils";

// The folio's plate: an arched-top frame (outer hairline, 3 px gap, inner sepia hairline) whose
// size is set by its container, so a row of plates shares one scale and one baseline. Under it,
// the label in small capitals and the sublabel in italic. The selected plate's outer line turns
// leaf green, the colour of the chosen object. The window (inside the inner hairline) can take
// its own surface, e.g. the basemap's colour for the map key, and the caption its own type.
export default function ArchPlate({
  children,
  label,
  sublabel,
  selected = false,
  className,
  windowClassName,
  bodyClassName,
  labelClassName,
  sublabelClassName,
}: {
  children?: React.ReactNode;
  label?: React.ReactNode;
  sublabel?: React.ReactNode;
  selected?: boolean;
  className?: string;
  /** Classes of the window inside the inner hairline (its surface). */
  windowClassName?: string;
  /** Classes of the box that places the children (padding, alignment). */
  bodyClassName?: string;
  labelClassName?: string;
  sublabelClassName?: string;
}) {
  return (
    <figure
      data-selected={selected ? "" : undefined}
      className={cn("flex h-full w-full flex-col items-center", className)}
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
          <div className={cn("absolute inset-[3px] rounded-t-full border border-border", windowClassName)} />
        </div>
        <div
          className={cn(
            "relative flex h-full w-full items-end justify-center px-[12%] pt-[45%] pb-[12%]",
            bodyClassName,
          )}
        >
          {children}
        </div>
      </div>
      {(label || sublabel) && (
        <figcaption className="mt-2 flex flex-col items-center text-center leading-tight">
          {label && (
            <span className={cn("smallcaps font-display text-foreground", labelClassName)}>{label}</span>
          )}
          {sublabel && (
            <span className={cn("font-display text-sm text-muted-foreground italic", sublabelClassName)}>
              {sublabel}
            </span>
          )}
        </figcaption>
      )}
    </figure>
  );
}
