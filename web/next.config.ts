import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  // Freesewing is ESM with JSON import attributes — run it at runtime (Node), not through the bundler.
  serverExternalPackages: ["@freesewing/core", "@freesewing/brian", "@freesewing/library", "@freesewing/core-plugins"],
  turbopack: {
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },
};

export default nextConfig;
