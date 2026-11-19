"use client";
import dynamic from "next/dynamic";
import { ca } from "@/strings/ca";

// MapLibre and deck.gl need the browser (WebGL): never rendered on the server.
const MapLoader = dynamic(() => import("./MapView"), {
  ssr: false,
  loading: () => (
    <div role="status" className="flex h-full items-center justify-center text-sm">
      {ca.map.loading}
    </div>
  ),
});

export default MapLoader;
