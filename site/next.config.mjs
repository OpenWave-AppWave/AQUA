import { createMDX } from 'fumadocs-mdx/next';

const withMDX = createMDX();

/** @type {import('next').NextConfig} */
const config = {
  reactStrictMode: true,
  // A self-contained server in .next/standalone, for the Docker image (see Dockerfile).
  output: 'standalone',
  // The home page reads the demo transcripts with fs; keep them next to the server in case it renders again.
  outputFileTracingIncludes: { '/[lang]': ['./content/demo/**'] },
  // app/global-not-found.tsx: the root layout sits under [lang], so unmatched URLs need their own page.
  experimental: { globalNotFound: true },
  async rewrites() {
    return [
      // Every docs page has a Markdown twin at the same URL plus `.md`.
      { source: '/:lang/docs/:path*.md', destination: '/:lang/llms.mdx/docs/:path*.md' },
      { source: '/:lang/docs.md', destination: '/:lang/llms.mdx/docs.md' },
    ];
  },
};

export default withMDX(config);
