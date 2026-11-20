import type { NextConfig } from "next";

// Static export served by FastAPI in the single container (ADR 0003).
// Fixed routes only (pages fixes + ?id= query param, M3 grilling): every
// deep link resolves to a real .html file, no server-side fallback needed.
const nextConfig: NextConfig = {
  output: "export",
};

export default nextConfig;
