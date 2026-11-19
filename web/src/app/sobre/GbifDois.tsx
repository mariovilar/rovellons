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

  if (state.kind === "loading") {
    return <p role="status">{ca.about.gbifLoading}</p>;
  }
  if (state.kind === "error") {
    return <p role="alert">{ca.errors.bundle}</p>;
  }
  return (
    <>
      <p>{ca.about.gbifText}</p>
      <ul aria-label={ca.about.gbifLabel} className="mt-1 list-disc space-y-1 pl-5">
        {state.dois.map((doi) => (
          <li key={doi} className="break-all">
            <a href={`https://doi.org/${doi}`} className="underline underline-offset-4">
              {`https://doi.org/${doi}`}
            </a>
          </li>
        ))}
      </ul>
    </>
  );
}
