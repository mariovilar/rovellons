"use client";
import { useEffect, useState } from "react";
import { loadManifest } from "@/data/bundle";
import { ca } from "@/strings/ca";

// The GBIF DOIs come from the bundle manifest at runtime, so the page stays static. This is the
// first item of the merged credits list on /sobre (AR P3-4): the caller passes the item's marker.
type State = { kind: "loading" } | { kind: "error" } | { kind: "ready"; dois: string[] };

export default function GbifDois({ marker, className }: { marker?: React.ReactNode; className?: string }) {
  const [state, setState] = useState<State>({ kind: "loading" });

  useEffect(() => {
    let cancelled = false;
    loadManifest().then(
      (m) => {
        if (!cancelled) setState({ kind: "ready", dois: m.gbif_dois });
      },
      () => {
        if (!cancelled) setState({ kind: "error" });
      },
    );
    return () => {
      cancelled = true;
    };
  }, []);

  // The credit and its licences show at once; only the DOI list waits for the manifest.
  return (
    <li className={className}>
      {marker}
      <div className="flex min-w-0 flex-col gap-1.5">
        <p>{ca.about.gbifText}</p>
        {state.kind === "loading" && (
          <p role="status" className="text-muted-foreground italic">
            {ca.about.gbifLoading}
          </p>
        )}
        {state.kind === "error" && <p role="alert">{ca.errors.bundle}</p>}
        {state.kind === "ready" && (
          <ul aria-label={ca.about.gbifLabel} className="flex flex-col gap-1">
            {state.dois.map((doi) => (
              <li key={doi} className="break-all">
                <a
                  href={`https://doi.org/${doi}`}
                  className="text-primary underline decoration-1 underline-offset-4 hover:decoration-2"
                >
                  {`https://doi.org/${doi}`}
                </a>
              </li>
            ))}
          </ul>
        )}
      </div>
    </li>
  );
}
