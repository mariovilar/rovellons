"use client";
import { useEffect, useState } from "react";
import { loadManifest } from "@/data/bundle";
import { ca } from "@/strings/ca";

// The GBIF DOIs come from the bundle manifest at runtime, so the page stays static.
type State = { kind: "loading" } | { kind: "error" } | { kind: "ready"; dois: string[] };

export default function GbifDois() {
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
    <>
      <p>{ca.about.gbifText}</p>
      {state.kind === "loading" && <p role="status">{ca.about.gbifLoading}</p>}
      {state.kind === "error" && <p role="alert">{ca.errors.bundle}</p>}
      {state.kind === "ready" && (
        <ul aria-label={ca.about.gbifLabel} className="mt-1 list-disc space-y-1 pl-5">
          {state.dois.map((doi) => (
            <li key={doi} className="break-all">
              <a href={`https://doi.org/${doi}`} className="underline underline-offset-4">
                {`https://doi.org/${doi}`}
              </a>
            </li>
          ))}
        </ul>
      )}
    </>
  );
}
