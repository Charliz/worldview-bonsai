import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  distDir: process.env.BONSAI_DEMO === "1" ? ".next-demo" : ".next",
  ...(process.env.BONSAI_PAGES === "1" && {
    output: "export",
    trailingSlash: true,
    basePath: process.env.PAGES_BASE_PATH || "",
  }),
};

export default nextConfig;
