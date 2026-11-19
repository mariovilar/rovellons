"use client";
import { useEffect, useState } from "react";
import type { Manifest } from "@/contract/types";
import { loadManifest } from "@/data/bundle";
import MapLoader from "@/map/MapLoader";
import { ca } from "@/strings/ca";
import Legend from "@/ui/Legend";
import StatusBar from "@/ui/StatusBar";

type State = { kind: "loading" } | { kind: "error" } | { kind: "ready"; manifest: Manifest };

// Until the cell panel and "a prop meu" exist (Tasks 5-6): no click action, no highlight.
const NO_HIGHLIGHT: number[] = [];
const ignoreClick = () => {};

export default function Home() {
  const [state, setState] = useState<State>({ kind: "loading" });

  useEffect(() => {
    let cancelled = false;
    loadManifest().then(
      (manifest) => {
        if (!cancelled) setState({ kind: "ready", manifest });
      },
      () => {
        if (!cancelled) setState({ kind: "error" });
      },
    );
    return () => {
      cancelled = true;
    };
  }, []);

  if (state.kind === "error") {
    return (
      <main className="p-4">
        <h1 className="text-2xl font-semibold">{ca.site.name}</h1>
        <p role="alert">{ca.errors.bundle}</p>
      </main>
    );
  }

  return (
    <main className="flex h-dvh flex-col">
      <header className="px-4 pt-2">
        <h1 className="text-lg font-semibold">{ca.site.name}</h1>
        {state.kind === "ready" && <StatusBar manifest={state.manifest} />}
      </header>
      <div className="relative min-h-0 flex-1">
        {state.kind === "ready" ? (
          <MapLoader
            week={state.manifest.latest_week}
            onCellClick={ignoreClick}
            highlight={NO_HIGHLIGHT}
          />
        ) : (
          <div role="status" className="flex h-full items-center justify-center text-sm">
            {ca.map.loading}
          </div>
        )}
      </div>
      <footer className="px-4 py-2">
        <Legend />
      </footer>
    </main>
  );
}
