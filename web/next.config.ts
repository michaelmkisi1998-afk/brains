import { join } from 'node:path';
import type { NextConfig } from 'next';

const api = process.env.BRAINS_API_URL ?? 'http://127.0.0.1:8010';

const config: NextConfig = {
  poweredByHeader: false,
  agentRules: false, // Our own rules live in docs/.
  experimental: { agentUpgrade: false },
  // Only for the live image: the server with just the packages that it uses.
  output: process.env.BRAINS_STANDALONE ? 'standalone' : undefined,
  outputFileTracingRoot: join(import.meta.dirname, '..'),
  turbopack: { root: join(import.meta.dirname, '..') },
  rewrites: async () => [{ source: '/api/:path*', destination: `${api}/api/:path*` }],
  headers: async () => [
    {
      source: '/:path*',
      headers: [
        { key: 'X-Content-Type-Options', value: 'nosniff' },
        // Links in emails carry secrets, so no address is ever passed to another site.
        { key: 'Referrer-Policy', value: 'no-referrer' },
        { key: 'Permissions-Policy', value: 'camera=(), microphone=(), geolocation=()' },
      ],
    },
    {
      // The world downloads once and is kept. Its file names change when a picture does.
      source: '/world/:path*',
      headers: [{ key: 'Cache-Control', value: 'public, max-age=31536000, immutable' }],
    },
  ],
};

export default config;
