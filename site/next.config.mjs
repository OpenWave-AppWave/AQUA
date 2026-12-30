import { createMDX } from 'fumadocs-mdx/next';

const withMDX = createMDX();

const dev = process.env.NODE_ENV === 'development';

// Everything the site loads comes from its own origin, except that lib/analytics.ts sends its counts to
// PostHog in the EU (connect-src): fonts are bundled, the demo video and
// images sit in public/, search calls /api/search. Pages are prerendered and cached, so a
// per-request nonce is not available: Next.js streams its data in inline scripts and the theme
// script runs inline, hence 'unsafe-inline' for scripts. Mermaid writes inline styles into its
// SVG, hence 'unsafe-inline' for styles. The dev server also needs eval and its websocket.
const csp = [
  "default-src 'self'",
  `script-src 'self' 'unsafe-inline'${dev ? " 'unsafe-eval'" : ''}`,
  "style-src 'self' 'unsafe-inline'",
  "img-src 'self' data: blob:",
  "font-src 'self'",
  "media-src 'self'",
  `connect-src 'self' https://eu.i.posthog.com${dev ? ' ws: wss:' : ''}`,
  "manifest-src 'self'",
  "worker-src 'self' blob:",
  "object-src 'none'",
  "frame-src 'none'",
  "base-uri 'self'",
  "form-action 'self'",
  "frame-ancestors 'none'",
].join('; ');

const securityHeaders = [
  { key: 'Content-Security-Policy', value: csp },
  // aqua.appwave.dev has no subdomains of its own; preload is left out on purpose.
  { key: 'Strict-Transport-Security', value: 'max-age=63072000; includeSubDomains' },
  { key: 'X-Content-Type-Options', value: 'nosniff' },
  { key: 'Referrer-Policy', value: 'strict-origin-when-cross-origin' },
  { key: 'X-Frame-Options', value: 'DENY' },
  { key: 'Cross-Origin-Opener-Policy', value: 'same-origin' },
  {
    key: 'Permissions-Policy',
    value: [
      'accelerometer=()',
      'autoplay=(self)',
      'bluetooth=()',
      'browsing-topics=()',
      'camera=()',
      'display-capture=()',
      'fullscreen=(self)',
      'geolocation=()',
      'gyroscope=()',
      'hid=()',
      'magnetometer=()',
      'microphone=()',
      'midi=()',
      'payment=()',
      'picture-in-picture=(self)',
      'publickey-credentials-get=()',
      'screen-wake-lock=()',
      'serial=()',
      'usb=()',
      'xr-spatial-tracking=()',
    ].join(', '),
  },
];

/** @type {import('next').NextConfig} */
const config = {
  reactStrictMode: true,
  poweredByHeader: false,
  // A self-contained server in .next/standalone, for the Docker image (see Dockerfile).
  output: 'standalone',
  // The home page reads the demo transcripts with fs; keep them next to the server in case it renders again.
  outputFileTracingIncludes: { '/[lang]': ['./content/demo/**'] },
  // app/global-not-found.tsx: the root layout sits under [lang], so unmatched URLs need their own page.
  experimental: { globalNotFound: true },
  async headers() {
    return [{ source: '/:path*', headers: securityHeaders }];
  },
  async rewrites() {
    return [
      // Every docs page has a Markdown twin at the same URL plus `.md`.
      { source: '/:lang/docs/:path*.md', destination: '/:lang/llms.mdx/docs/:path*.md' },
      { source: '/:lang/docs.md', destination: '/:lang/llms.mdx/docs.md' },
    ];
  },
};

export default withMDX(config);
