import { bandSwatch, FOREST_TINT_OPACITY, MAP_COLOURS, onBasemap, outsideSwatch } from "@/map/palette";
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

// Two patches of forest inside a hexagon, in the key's 100 x 100 box.
const FOREST_PATCHES =
  "M24 34 C34 24 48 30 46 42 C44 52 30 56 24 48 Z M54 58 C62 50 76 54 74 66 C72 78 58 80 52 72 C48 66 50 62 54 58 Z";

/** A zoomed-in cell as the map draws it (ADR-0026): the hexagon a faint tint of its band, the
 * conifer forest inside it in the band colour. */
export function ForestSwatch({ band, className }: { band: number; className?: string }) {
  const scheme = useScheme();
  const m = MAP_COLOURS[scheme];
  return (
    <svg data-swatch="forest" viewBox="0 0 100 100" aria-hidden="true" focusable="false" className={className}>
      <path d={HEX} fill={onBasemap(m.ramp[band], FOREST_TINT_OPACITY, m.surface)} />
      <path d={FOREST_PATCHES} fill={bandSwatch(scheme, band)} />
    </svg>
  );
}
