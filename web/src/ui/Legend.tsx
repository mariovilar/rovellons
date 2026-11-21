"use client";
import { ChevronDownIcon } from "lucide-react";
import Link from "next/link";
import { useId } from "react";
import { Button } from "@/components/ui/button";
import { formatE4 } from "@/explain/templates";
import { cn } from "@/lib/utils";
import { BAND0_EDGE, OUTSIDE_EDGE, PALETTE } from "@/map/palette";
import { useScheme } from "@/map/useScheme";
import { ca } from "@/strings/ca";
import ArchPlate from "./ArchPlate";

// The map key as the folio's plates (AR P1-4, opp. 1): five arched plates on one baseline, one
// per band, each a window of the basemap's colour holding a cell drawn in its band colour, the
// band named under it and its fixed range in % (the manifest's band_thresholds_e4, the same for
// every week). Then the two kinds of cell that carry no band, and what the colour means.

// A pointy-top hexagon in a 100 x 100 box, the shape of a map cell.
const HEX = "M50 3 L90.7 26.5 V73.5 L50 97 L9.3 73.5 V26.5 Z";

function Hex({ fill, fillOpacity, stroke, dashed = false, className }: {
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

// A small entry swatch: the cell drawn on a chip of the basemap's colour (the map stays light in
// both schemes).
function Chip({ children }: { children: React.ReactNode }) {
  return (
    <span aria-hidden="true" className="inline-flex size-7 shrink-0 items-center justify-center bg-basemap ring-1 ring-border">
      {children}
    </span>
  );
}

/** Each band's fixed range in %, from the manifest's 4 boundaries (units of 0.01%). */
export function bandRanges(thresholdsE4: readonly number[]): string[] {
  return ca.bands.map((_, band) => {
    if (band === 0) return ca.legend.range("0", formatE4(thresholdsE4[0]));
    if (band === thresholdsE4.length) return ca.legend.above(formatE4(thresholdsE4[band - 1]));
    return ca.legend.range(formatE4(thresholdsE4[band - 1]), formatE4(thresholdsE4[band]));
  });
}

export interface LegendProps {
  /** manifest.band_thresholds_e4: the 4 band boundaries. */
  thresholdsE4: readonly number[];
  /** Phones: whether the notes (extra entries, unit) show; from md they always do. */
  expanded?: boolean;
  /** Given, the key draws a toggle for its details on phones. */
  onExpandedChange?: (expanded: boolean) => void;
}

export default function Legend({ thresholdsE4, expanded = true, onExpandedChange }: LegendProps) {
  const scheme = useScheme();
  const titleId = useId();
  const detailsId = useId();
  const toggleable = onExpandedChange !== undefined;
  // Below md with a toggle: the notes hide until asked for; the plates and their ranges always
  // show. From md the key is always whole.
  const detail = toggleable && !expanded ? "max-md:hidden" : undefined;
  const ranges = bandRanges(thresholdsE4);

  // Low side column (landscape phones): the plates come first, the title row under them, so the
  // plates show even when the key area is only their height (Task 2 review, fix round 4).
  return (
    <div className="flex flex-col gap-2.5 side:short:gap-1.5">
      <div className="flex min-h-9 items-center justify-between gap-2 side:short:min-h-7">
        <p id={titleId} className="smallcaps font-display whitespace-nowrap text-foreground">
          {ca.legend.title}
        </p>
        {toggleable && (
          <Button
            variant="link"
            size="sm"
            className="-mr-2 h-9 px-2 text-sm side:short:h-7 md:hidden"
            aria-label={ca.legend.toggle}
            aria-expanded={expanded}
            aria-controls={detailsId}
            onClick={() => onExpandedChange(!expanded)}
          >
            {ca.legend.toggleShort}
            <ChevronDownIcon
              data-icon="inline-end"
              className={cn("transition-transform motion-reduce:transition-none", expanded && "rotate-180")}
            />
          </Button>
        )}
      </div>

      <ol aria-labelledby={titleId} className="grid grid-cols-5 items-start gap-1.5 side:short:order-first side:short:gap-1 md:gap-2">
        {ca.bands.map((name, band) => (
          <li key={name} className="min-w-0">
            <ArchPlate
              // Side column: a lower arch (lowest, with a tighter caption, on short screens), so
              // arch, name and range fit in the key area left between the pinned rows (about 80 px
              // at 568x320, 176 px at 1024x500) [INF: computed, measured in Chromium].
              className="h-auto side:short:[&>figcaption]:mt-1"
              windowClassName="bg-basemap"
              bodyClassName="px-[20%] pt-[40%] pb-[14%] max-md:px-[26%] max-md:pt-[30%] max-md:pb-[12%] short:px-[32%] short:pt-[14%] short:pb-[8%] side:px-[28%] side:pt-[18%] side:pb-[8%] side:short:px-[34%] side:short:pt-[10%] side:short:pb-[6%]"
              label={name}
              // Two lines kept for every name, so the ranges under "molt baix" and "molt alt" (which
              // wrap) line up with the others. Upright phones from 380 px, and the low side column
              // below md (12 px names, the column never narrower than 18rem), fit every name on one
              // line and drop it.
              labelClassName="min-h-[2lh] max-md:font-ui max-md:text-sm max-md:font-normal max-md:normal-case max-md:tracking-normal min-[380px]:sheet:min-h-0 max-md:side:short:min-h-0 max-md:side:short:text-xs!"
              sublabel={ranges[band]}
              sublabelClassName="whitespace-nowrap text-[0.9375rem] lining-nums text-foreground max-md:text-sm max-md:side:short:text-xs!"
            >
              {/* Band 0 as on the map: its pale fill edged by its region's outline colour. */}
              <Hex
                fill={PALETTE[scheme][band]}
                stroke={band === 0 ? BAND0_EDGE : undefined}
                className="aspect-square w-full"
              />
            </ArchPlate>
          </li>
        ))}
      </ol>

      <ul id={detailsId} className={cn("flex flex-col gap-1 text-sm leading-snug text-foreground", detail)}>
        <li className="flex items-center gap-2.5">
          <Chip>
            <Hex fill={PALETTE.outside} stroke={OUTSIDE_EDGE} fillOpacity={0.5} className="size-5" />
          </Chip>
          {ca.legend.outside}
        </li>
        <li className="flex items-center gap-2.5">
          <Chip>
            <Hex fill="none" stroke="var(--rule-strong)" dashed className="size-5" />
          </Chip>
          {ca.legend.noForest}
        </li>
      </ul>

      {/* What the colour is (shown with the details on phones) and what it is not (always). */}
      <p className="text-sm leading-snug">
        <span className="font-display text-[1.0625rem] italic">
          <span className={detail}>{ca.legend.unit} </span>
          {ca.notProbability}
        </span>{" "}
        <Link href="/sobre" className="whitespace-nowrap text-primary underline">
          {ca.legend.more}
        </Link>
      </p>
    </div>
  );
}
