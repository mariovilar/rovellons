import path from "node:path";
import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  output: "export",
  images: { unoptimized: true },
  // The repository root, so next/font/local can read the self-hosted fonts in docs/assets/fonts/
  // (one copy shared with the MkDocs docs) from outside web/.
  turbopack: { root: path.join(__dirname, "..") },
};

export default nextConfig;
