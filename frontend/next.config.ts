import type { NextConfig } from "next";

const nextConfig: NextConfig = process.env.GEOMIND_STATIC === "1"
  ? { output: "export", trailingSlash: true }
  : {};

export default nextConfig;
