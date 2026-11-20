// The etched cap: the cap of Lactarius deliciosus seen from above, drawn as an engraving. A
// slightly lobed, inrolled margin in ink; five concentric zones as fine lines in the band
// colours, "molt baix" outermost to "molt alt" at the centre; the central funnel; and a few
// engraver's hatches shading the lower side. Strokes only: no filled discs. The favicon
// (src/app/icon.svg) is a simplified cut of the same drawing for 16 px.
const C = 16;

/** The cap margin: a circle of radius 14.6 with seven shallow lobes. */
function marginPath(): string {
  const pts: string[] = [];
  for (let i = 0; i <= 84; i++) {
    const t = (i / 84) * 2 * Math.PI;
    const r = 14.6 + 0.32 * Math.sin(7 * t + 0.6);
    pts.push(`${(C + r * Math.cos(t)).toFixed(2)} ${(C + r * Math.sin(t)).toFixed(2)}`);
  }
  return `M${pts.join("L")}Z`;
}

/** Short radial hatches between the margin and the first zone, on the lower side. */
function hatchPath(): string {
  const out: string[] = [];
  for (let deg = 18; deg <= 162; deg += 9) {
    const t = (deg * Math.PI) / 180;
    const r0 = 12.5;
    const r1 = deg % 18 === 0 ? 13.9 : 13.4;
    out.push(
      `M${(C + r0 * Math.cos(t)).toFixed(2)} ${(C + r0 * Math.sin(t)).toFixed(2)}` +
        `L${(C + r1 * Math.cos(t)).toFixed(2)} ${(C + r1 * Math.sin(t)).toFixed(2)}`,
    );
  }
  return out.join("");
}

const MARGIN = marginPath();
const HATCH = hatchPath();
const ZONES = [11.6, 9.4, 7.3, 5.3, 3.4];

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
      className="shrink-0"
    >
      {title && <title>{title}</title>}
      <path d={HATCH} stroke="var(--rule-strong, #8d7e69)" strokeWidth={0.45} />
      <path d={MARGIN} stroke="currentColor" strokeWidth={1.05} strokeLinejoin="round" />
      <circle cx={C} cy={C} r={13.5} fill="none" stroke="var(--rule-strong, #8d7e69)" strokeWidth={0.45} />
      {ZONES.map((r, band) => (
        <circle
          key={r}
          cx={C}
          cy={C}
          r={r}
          fill="none"
          stroke={`var(--mark-zone-${band})`}
          strokeWidth={band < 2 ? 0.9 : 1}
        />
      ))}
      <circle cx={C} cy={C} r={1.3} fill="none" stroke="currentColor" strokeWidth={0.7} />
    </svg>
  );
}
