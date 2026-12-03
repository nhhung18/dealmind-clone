import path from "node:path";
import type { NextConfig } from "next";
import { PHASE_PRODUCTION_SERVER } from "next/constants";
import { sessionSecret } from "./lib/session";

const nextConfig: NextConfig = {
  reactStrictMode: true,
  distDir:
    process.env.NODE_ENV === "development"
      ? process.env.DEALMIND_NEXT_DIST_DIR ?? ".next-dev"
      : ".next",
  // Repo có backend Python ở thư mục cha; chốt root tại đây để Next không
  // đi tìm lockfile ở ngoài và suy ra sai workspace root.
  outputFileTracingRoot: path.join(__dirname),
};

export default function config(phase: string): NextConfig {
  if (phase === PHASE_PRODUCTION_SERVER) sessionSecret();
  return nextConfig;
}
