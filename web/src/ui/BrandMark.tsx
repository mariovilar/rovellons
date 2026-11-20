import { PALETTE } from "@/map/palette";

// The zoned cap: the cap of Lactarius deliciosus has concentric zones, so the mark is five rings
// in the five band colours, "molt baix" outermost to "molt alt" at the centre. It is also the
// map key, the favicon (src/app/icon.svg, same drawing) and the docs logo.
const RADII = [15.5, 12.4, 9.3, 6.2, 3.1];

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
      className="shrink-0"
    >
      {title && <title>{title}</title>}
      {RADII.map((r, band) => (
        <circle
          key={r}
          cx="16"
          cy="16"
          r={r}
          fill={PALETTE.light[band]}
          // Hairline separation between zones, in the ground colour of the scheme.
          stroke="var(--color-ground, #f8faf7)"
          strokeWidth={band === 0 ? 0 : 0.7}
        />
      ))}
    </svg>
  );
}
