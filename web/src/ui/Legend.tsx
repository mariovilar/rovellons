"use client";
import { cellEdge, cellFill, type Rgba } from "@/map/layers";
import { BASEMAP_SURFACE } from "@/map/palette";
import { useScheme } from "@/map/useScheme";
import { ca } from "@/strings/ca";

const css = ([r, g, b, a]: Rgba) => `rgb(${r} ${g} ${b} / ${a / 255})`;

// Each swatch is drawn as a cell is on the map: the same fill and edge (only outside-AOA cells
// have one), on a chip of the basemap's colour (the basemap stays light in dark mode).
function Swatch({ fill, edge }: { fill: Rgba; edge: Rgba }) {
  return (
    <span
      aria-hidden="true"
      className="inline-block rounded-sm p-0.5 ring-1 ring-black/15 dark:ring-white/25"
      style={{ backgroundColor: BASEMAP_SURFACE }}
    >
      <span
        className="block h-3 w-5 border"
        style={{ backgroundColor: css(fill), borderColor: css(edge) }}
      />
    </span>
  );
}

export default function Legend() {
  const scheme = useScheme();
  const outside = { band: 0, outside: true };
  return (
    <div className="text-xs">
      <p className="font-medium">{ca.legend.title}</p>
      <ul className="mt-1 flex flex-wrap gap-x-3 gap-y-1">
        {ca.bands.map((name, band) => {
          const d = { band, outside: false };
          return (
            <li key={name} className="flex items-center gap-1">
              <Swatch fill={cellFill(d, scheme)} edge={cellEdge(d)} />
              {name}
            </li>
          );
        })}
        <li className="flex items-center gap-1">
          <Swatch fill={cellFill(outside, scheme)} edge={cellEdge(outside)} />
          {ca.legend.outside}
        </li>
      </ul>
    </div>
  );
}
