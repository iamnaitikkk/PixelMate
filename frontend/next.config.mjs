/** @type {import('next').NextConfig} */
const nextConfig = {
  // Produces a plain HTML/CSS/JS bundle in `out/` instead of requiring a
  // Node.js server — this is what lets the frontend deploy as a Render
  // "Static Site" (or any static host) rather than needing its own
  // always-on Node process. Safe here because every page is already a
  // Client Component that fetches data from the Flask API at runtime;
  // nothing in this app relies on server-side rendering or API routes.
  output: "export",

  // next/image's built-in optimizer needs a running Node server to resize
  // images on demand, which a static export doesn't have. This app
  // doesn't use next/image for anything dynamic, so disabling the
  // optimizer just means images are served as-is (no behavior change).
  images: {
    unoptimized: true,
  },
};

export default nextConfig;
