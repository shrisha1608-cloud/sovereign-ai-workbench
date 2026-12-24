// Where this Next.js server reaches the FastAPI backend. The browser only ever
// calls same-origin /api/*. Rewrites are fixed at build time, so set BACKEND_URL
// when running `npm run build` (or `npm run dev`), not when running `npm start`.
const backendUrl = (process.env.BACKEND_URL || 'http://localhost:8000').replace(/\/+$/, '')

/** @type {import('next').NextConfig} */
const nextConfig = {
  reactStrictMode: true,
  experimental: {
    // Ingestion and local models can take longer than the 30 second default
    proxyTimeout: 300_000,
    // Next.js cuts larger bodies off and the request then hangs. The backend enforces the
    // real limit (MAX_UPLOAD_MB, at most 90), so this only has to stay above it.
    proxyClientMaxBodySize: '100mb',
  },
  async redirects() {
    // Pages that held only sample data were removed
    return [['/factory', '/machines'], ['/maintenance', '/machines'], ['/agents', '/workbench'],
      ['/use-cases', '/workbench'], ['/sovereignty', '/security']]
      .map(([source, destination]) => ({ source, destination, permanent: false }))
  },
  async rewrites() {
    return [
      {
        source: '/api/:path*',
        destination: `${backendUrl}/api/:path*`,
      },
    ]
  },
}

module.exports = nextConfig
