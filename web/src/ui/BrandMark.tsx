import { MARK, type MarkStroke } from "./markPaths";

// The etched cap: Lactarius deliciosus seen from above and in front, drawn as an engraving (the
// geometry and its reasons are in markPaths.ts). The margin, its rolled-under edge and the stem in
// the ink (currentColor); the hatches in the sepia rule; the five zones in the theme's band
// colours (--mark-zone-0..4, "molt baix" outermost to "molt alt" at the hollow). Strokes only.
// The favicon (src/app/icon.svg) is the 16 px cut of the same drawing.
const STROKE: Record<MarkStroke, string> = {
  ink: "currentColor",
  hatch: "var(--rule-strong, #8d7e69)",
  zone0: "var(--mark-zone-0)",
  zone1: "var(--mark-zone-1)",
  zone2: "var(--mark-zone-2)",
  zone3: "var(--mark-zone-3)",
  zone4: "var(--mark-zone-4)",
};

export default function BrandMark({ size = 28, title }: { size?: number; title?: string }) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 32 32"
      role={title ? "img" : undefined}
      aria-hidden={title ? undefined : true}
      aria-label={title}
      focusable="false"
      fill="none"
      strokeLinecap="round"
      strokeLinejoin="round"
      className="shrink-0"
    >
      {title && <title>{title}</title>}
      {MARK.map((p, i) => (
        <path key={i} d={p.d} stroke={STROKE[p.stroke]} strokeWidth={p.width} />
      ))}
    </svg>
  );
}
