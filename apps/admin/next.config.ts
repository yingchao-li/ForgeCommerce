import type { NextConfig } from "next"

const nextConfig: NextConfig = {
  devIndicators: { position: "bottom-right" },
  typescript: { tsconfigPath: "tsconfig.build.json" },
  agentRules: false,
  output: "standalone",
  // Same-origin API proxy: the browser only ever talks to this app (no CORS, no second origin to allow).
  // NOTE: Next.js evaluates rewrites at BUILD time; set API_INTERNAL_URL when building for another host (Docker: http://api:8000).
  async rewrites() {
    const api = process.env.API_INTERNAL_URL ?? "http://127.0.0.1:8000"
    return [{ source: "/api/v1/:path*", destination: `${api}/api/v1/:path*` }]
  },
}

export default nextConfig
