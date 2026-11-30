"use client";
import { ChevronDownIcon } from "lucide-react";
import Link from "next/link";
import { useId } from "react";
import { Button } from "@/components/ui/button";
import { formatE4 } from "@/explain/templates";
import { cn } from "@/lib/utils";
import { bandSwatch, MAP_COLOURS, outsideSwatch } from "@/map/palette";
import { useScheme } from "@/map/useScheme";
import { ca } from "@/strings/ca";
import ArchPlate from "./ArchPlate";
import { ForestSwatch, Hex } from "./CellHex";

// The map key as the folio's plates (AR P1-4, opp. 1): five arched plates on one baseline, one
// per band, each a window of the basemap's colour holding a cell drawn in its band colour, the
// band named under it and its fixed range in % (the manifest's band_thresholds_e4, the same for
// every week). Then the two kinds of cell that carry no band, and what the colour means.

// A small entry swatch: the cell drawn on a chip of the scheme's basemap colour.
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
  /**
   * Which part to draw: the whole key (default), or, for the map page, the plates (the scale,
   * never scrolled away: title row and plates) and the notes (the entries and the share note,
   * which scroll when the panel is capped), and the notes' toggle for low screens alone (pinned
   * beside the week's heading: the notes can fold to nothing there, the toggle must not).
   */
  part?: "all" | "plates" | "notes" | "toggle";
  /** The notes list's id, shared by both parts so the toggle controls it (default: generated). */
  notesId?: string;
}

export default function Legend({
  thresholdsE4,
  expanded = true,
  onExpandedChange,
  part = "all",
  notesId,
}: LegendProps) {
  const scheme = useScheme();
  const generatedId = useId();
  const detailsId = notesId ?? generatedId;
  const toggleable = onExpandedChange !== undefined;
  // Below md with a toggle: the notes hide until asked for; the plates and their ranges always
  // show. From md the key is always whole.
  const detail = toggleable && !expanded ? "max-md:hidden" : undefined;
  const ranges = bandRanges(thresholdsE4);
  const split = part !== "all";

  // `edge`: the title row pulls the toggle into the week column's 4 px gutter; beside the heading
  // it is compact. Either way it stays inside the column (which scrolls, never sideways).
  const toggle = (className?: string, edge = "-mr-1 px-2") =>
    toggleable && (
      <Button
        variant="link"
        size="sm"
        className={cn("h-9 text-sm side:short:h-7 low:h-7 md:hidden", edge, className)}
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
    );

  // The title row. On low screens (split key) its title steps out of sight (it still names the
  // plates' list for assistive technology) and the phone toggle moves to the notes, so the
  // plates sit right under the week's label (Task 3 review: the plates must always show).
  // So does a floating panel while "a prop meu" lists results above it, giving the results room
  // for a whole card (finish review); the plates and their ranges stay whole.
  const titleRow = (
    <div
      className={cn(
        "flex min-h-9 items-center justify-between gap-2",
        split && "low:min-h-0 float:group-data-[nearby=open]/map:min-h-0",
      )}
    >
      <p
        className={cn(
          "smallcaps font-display whitespace-nowrap text-foreground",
          split && "low:sr-only float:group-data-[nearby=open]/map:sr-only",
        )}
      >
        {ca.legend.title}
      </p>
      {toggle(split ? "low:hidden" : undefined)}
    </div>
  );

  const plates = (
    <ol aria-label={ca.legend.title} className="grid grid-cols-5 items-start gap-1.5 side:short:gap-1 md:gap-2">
      {ca.bands.map((name, band) => (
        <li key={name} className="min-w-0">
          <ArchPlate
            // Lower arches where the height is scarce: phones, short screens, the side column, a
            // floating panel under "a prop meu" results (as the side column), and
            // lowest on low phones and in the low side column, so the plates fit whole with the
            // week controls [INF: computed, measured in Chromium].
            className="h-auto low:[&>figcaption]:mt-1"
            windowClassName="bg-basemap"
            bodyClassName="px-[20%] pt-[40%] pb-[14%] max-md:px-[26%] max-md:pt-[30%] max-md:pb-[12%] short:px-[32%] short:pt-[14%] short:pb-[8%] side:px-[28%] side:pt-[18%] side:pb-[8%] low:px-[34%] low:pt-[10%] low:pb-[6%] side:low:px-[34%] side:low:pt-[10%] side:low:pb-[6%] float:group-data-[nearby=open]/map:px-[28%] float:group-data-[nearby=open]/map:pt-[18%] float:group-data-[nearby=open]/map:pb-[8%]"
            label={name}
            // Two lines kept for every name, so the ranges under "molt baix" and "molt alt" (which
            // wrap) line up with the others. Upright phones from 380 px, and low screens below md
            // (12 px names), fit every name on one line and drop it.
            labelClassName="min-h-[2lh] max-md:font-ui max-md:text-sm max-md:font-normal max-md:normal-case max-md:tracking-normal min-[380px]:sheet:min-h-0 max-md:low:min-h-0 max-md:low:text-xs!"
            sublabel={ranges[band]}
            sublabelClassName="whitespace-nowrap text-[0.9375rem] lining-nums text-foreground max-md:text-sm max-md:low:text-xs!"
          >
            {/* Band 0 as on the map: its pale fill edged by its region's outline colour. */}
            <Hex
              fill={bandSwatch(scheme, band)}
              stroke={band === 0 ? MAP_COLOURS[scheme].band0Edge : undefined}
              className="aspect-square w-full"
            />
          </ArchPlate>
        </li>
      ))}
    </ol>
  );

  const notes = (
    <>
      {/* What the colour is (shown with the details on phones) and what it is not (always), first:
          when the notes can show one line, it is this one. */}
      <p data-key-share="" className="text-sm leading-snug">
        <span className="font-display text-[1.0625rem] italic">
          <span className={detail}>{ca.legend.unit} </span>
          {ca.notProbability}
        </span>{" "}
        <Link href="/sobre" className="whitespace-nowrap text-primary underline">
          {ca.legend.more}
        </Link>
      </p>

      <ul id={detailsId} className={cn("flex flex-col gap-1 text-sm leading-snug text-foreground", detail)}>
        <li className="flex items-center gap-2.5">
          <Chip>
            <Hex fill={outsideSwatch(scheme)} stroke={MAP_COLOURS[scheme].outsideEdge} className="size-5" />
          </Chip>
          {ca.legend.outside}
        </li>
        <li className="flex items-center gap-2.5">
          <Chip>
            <Hex fill="none" stroke="var(--rule-strong)" dashed className="size-5" />
          </Chip>
          {ca.legend.noForest}
        </li>
        <li className="flex items-center gap-2.5">
          <Chip>
            <ForestSwatch band={3} className="size-5" />
          </Chip>
          {ca.legend.forest}
        </li>
      </ul>
    </>
  );

  if (part === "plates") {
    return (
      <div className="flex flex-col gap-2.5 low:gap-0 float:group-data-[nearby=open]/map:gap-0">
        {titleRow}
        {plates}
      </div>
    );
  }
  if (part === "notes") {
    return <div className="flex flex-col gap-2.5 low:gap-1.5">{notes}</div>;
  }
  if (part === "toggle") {
    return toggleable ? <span className="hidden shrink-0 low:inline-flex md:hidden">{toggle(undefined, "gap-0.5! px-1 text-[0.8125rem]! has-[>svg]:px-1! [&_svg]:size-3.5!")}</span> : null;
  }
  return (
    <div className="flex flex-col gap-2.5">
      {titleRow}
      {plates}
      {notes}
    </div>
  );
}
