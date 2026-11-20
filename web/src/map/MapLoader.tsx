"use client";
import dynamic from "next/dynamic";
import { ca } from "@/strings/ca";

// MapLibre and deck.gl need the browser (WebGL): never rendered on the server. Until the code
// arrives, the basemap's paper colour with the same message slip as MapView's.
const MapLoader = dynamic(() => import("./MapView"), {
  ssr: false,
  loading: () => (
    <div className="relative h-full w-full bg-basemap">
      <div
        role="status"
        className="absolute top-28 left-1/2 w-max max-w-[90%] -translate-x-1/2 rounded-sm border border-rule-strong bg-card px-3 py-1.5 text-sm text-foreground lg:top-3"
      >
        {ca.map.loading}
      </div>
    </div>
  ),
});

export default MapLoader;
