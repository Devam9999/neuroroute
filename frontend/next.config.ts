import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  async rewrites() {
    const target = (process.env.API_URL || "http://127.0.0.1:8000").replace(
      /\/$/,
      ""
    );
    return [{ source: "/backend/:path*", destination: `${target}/:path*` }];
  },
};

export default nextConfig;
