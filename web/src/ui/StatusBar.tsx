import type { Manifest } from "@/contract/types";
import { formatDate } from "@/lib/dates";
import { ca } from "@/strings/ca";

export default function StatusBar({ manifest }: { manifest: Manifest }) {
  const { generated_at, data_through } = manifest;
  return (
    <p className="flex flex-wrap gap-x-3 text-xs text-neutral-600 dark:text-neutral-300">
      <span>{ca.status.updated(formatDate(generated_at))}</span>
      <span>
        {ca.status.dataThrough(formatDate(data_through.xema), formatDate(data_through.era5land))}
      </span>
    </p>
  );
}
