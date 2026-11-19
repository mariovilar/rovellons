"use client";
import { BASEMAP_SURFACE, PALETTE } from "@/map/palette";
import { useScheme } from "@/map/useScheme";
import { ca } from "@/strings/ca";

// Each swatch sits on a chip of the basemap's colour, so it looks as the cell does on the
// map in both colour schemes (the basemap stays light in dark mode).
function Swatch({ color, opacity = 1 }: { color: string; opacity?: number }) {
  return (
    <span
      aria-hidden="true"
      className="inline-block rounded-sm p-0.5 ring-1 ring-black/15 dark:ring-white/25"
      style={{ backgroundColor: BASEMAP_SURFACE }}
    >
      <span className="block h-3 w-5 rounded-[1px]" style={{ backgroundColor: color, opacity }} />
    </span>
  );
}

export default function Legend() {
  const scheme = useScheme();
  const colors = PALETTE[scheme];
  return (
    <div className="text-xs">
      <p className="font-medium">{ca.legend.title}</p>
      <ul className="mt-1 flex flex-wrap gap-x-3 gap-y-1">
        {ca.bands.map((name, i) => (
          <li key={name} className="flex items-center gap-1">
            <Swatch color={colors[i]} />
            {name}
          </li>
        ))}
        <li className="flex items-center gap-1">
          <Swatch color={PALETTE.outside} opacity={0.5} />
          {ca.legend.outside}
        </li>
      </ul>
    </div>
  );
}
