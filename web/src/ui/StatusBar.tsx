import type { Manifest } from "@/contract/types";
import { formatDate } from "@/lib/dates";
import { cn } from "@/lib/utils";
import { ca } from "@/strings/ca";

// Secondary to the week heading (AR P2-10): when the forecast was made and how far the weather
// data reach, in small muted type at the foot of the week panel. On phones the data line can
// fold away with the key's notes (`compact`); on short screens (landscape phones) it always
// does, to leave the key room, as it does while "a prop meu" lists results over a floating panel.
export default function StatusBar({ manifest, compact = false }: { manifest: Manifest; compact?: boolean }) {
  const { generated_at, data_through } = manifest;
  return (
    <p className="flex shrink-0 flex-wrap gap-x-3 text-[0.8125rem] leading-snug text-muted-foreground lining-nums tabular-nums">
      <span>{ca.status.updated(formatDate(generated_at))}</span>
      <span className={cn("short:hidden float:group-data-[nearby=open]/map:hidden", compact && "max-md:hidden")}>
        {ca.status.dataThrough(
          formatDate(data_through.xema),
          formatDate(data_through.era5land),
          data_through.temperature_fill ? formatDate(data_through.temperature_fill) : null,
        )}
      </span>
    </p>
  );
}
