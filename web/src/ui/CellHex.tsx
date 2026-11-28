import { bandSwatch, MAP_COLOURS, outsideSwatch } from "@/map/palette";
import { useScheme } from "@/map/useScheme";

// A pointy-top hexagon in a 100 x 100 box, the shape of a map cell, for the key and the panels.
const HEX = "M50 3 L90.7 26.5 V73.5 L50 97 L9.3 73.5 V26.5 Z";

export function Hex({ fill, fillOpacity, stroke, dashed = false, className }: {
  fill: string;
  fillOpacity?: number;
  stroke?: string;
  dashed?: boolean;
  className?: string;
}) {
  return (
    <svg data-swatch="" viewBox="0 0 100 100" aria-hidden="true" focusable="false" className={className}>
      <path
        d={HEX}
        fill={fill}
        fillOpacity={fillOpacity}
        stroke={stroke ?? "none"}
        strokeWidth={stroke ? 1.25 : undefined}
        strokeDasharray={dashed ? "5 3" : undefined}
        vectorEffect="non-scaling-stroke"
      />
    </svg>
  );
}

/** A cell as the scheme's map draws it, blended on that basemap's colour whatever the panel's
 * background: its band colour (band 0 edged), or the outside-area fill. */
export function CellSwatch({ band, outside = false, className }: { band: number; outside?: boolean; className?: string }) {
  const scheme = useScheme();
  const m = MAP_COLOURS[scheme];
  if (outside) return <Hex fill={outsideSwatch(scheme)} stroke={m.outsideEdge} className={className} />;
  return (
    <Hex fill={bandSwatch(scheme, band)} stroke={band === 0 ? m.band0Edge : undefined} className={className} />
  );
}
