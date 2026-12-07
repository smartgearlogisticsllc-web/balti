import path from "path";
import type { NextConfig } from "next";

const backendOrigin = (
  process.env.BACKEND_INTERNAL_URL ||
  process.env.NEXT_PUBLIC_API_BASE_URL ||
  ""
).replace(/\/$/, "");

const isDockerBuild = process.env.DOCKER_BUILD === "true";
const isNetlifyBuild = process.env.NETLIFY === "true";

const nextConfig: NextConfig = {
  reactStrictMode: true,
  ...(isDockerBuild ? { output: "standalone" } : {}),
  outputFileTracingRoot: path.resolve(__dirname),
  allowedDevOrigins: ["192.168.*.*", "10.*.*.*", "172.*.*.*", "*.local"],
  async rewrites() {
    const target = backendOrigin || (!isNetlifyBuild ? "http://127.0.0.1:8000" : "");
    if (!target) {
      return [];
    }
    return [
      {
        source: "/api/v1/:path*",
        destination: `${target}/api/v1/:path*`,
      },
    ];
  },
};

export default nextConfig;
