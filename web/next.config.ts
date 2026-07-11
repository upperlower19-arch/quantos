import type { NextConfig } from "next";

const apiOrigin =
  process.env.API_URL ||
  process.env.NEXT_PUBLIC_API_URL ||
  (process.env.VERCEL ? "" : "http://localhost:8000");

const nextConfig: NextConfig = {
  // Standalone is for Docker only — Vercel uses its own output
  ...(process.env.VERCEL ? {} : { output: "standalone" as const }),
  async rewrites() {
    return [
      {
        source: "/api/:path*",
        destination: `${apiOrigin}/api/:path*`,
      },
      {
        source: "/health",
        destination: `${apiOrigin}/health`,
      },
      {
        source: "/system/:path*",
        destination: `${apiOrigin}/system/:path*`,
      },
    ];
  },
};

export default nextConfig;
