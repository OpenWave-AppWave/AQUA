import { docsMarkdown } from '@/lib/llms';

// Rendered per request and marked private, so no shared cache stores it. proxy.ts rewrites a docs
// URL here when the client sends `Accept: text/markdown`, so the answer shares its URL with the
// HTML page, and a CDN that ignores `Vary: Accept` would otherwise hand this Markdown to browsers.
export const dynamic = 'force-dynamic';

/** The Markdown twin of a docs page, for a client that asked for Markdown at the page's own URL. */
export async function GET(_req: Request, { params }: RouteContext<'/[lang]/llms.mdx/negotiated/[...path]'>) {
  const { lang, path } = await params;
  return (await docsMarkdown(lang, path, 'private, no-cache')) ?? new Response(null, { status: 404 });
}
