import { notFound } from 'next/navigation';
import { isLocale, localePath } from '@/lib/i18n';
import { llmsIndex } from '@/lib/llms';
import { siteUrl } from '@/lib/shared';

// Rendered per request and marked private, so no shared cache stores it. It answers at `/` and
// `/pl`, the site's main URLs, and a CDN that ignores `Vary: Accept` would otherwise keep this
// Markdown there and hand it to browsers.
export const dynamic = 'force-dynamic';

/**
 * What `/` and `/pl` return to a client that sends `Accept: text/markdown`: the language's
 * llms.txt index. Unlike /llms.txt it answers at the home URL itself, so it is served as Markdown,
 * without `X-Robots-Tag: noindex`, and names the HTML home page as canonical.
 */
export async function GET(_req: Request, { params }: RouteContext<'/[lang]/llms.mdx/home'>) {
  const { lang } = await params;
  if (!isLocale(lang)) notFound();
  return new Response(await llmsIndex(lang), {
    headers: {
      'Content-Type': 'text/markdown; charset=utf-8',
      'Cache-Control': 'private, no-cache',
      Link: `<${siteUrl}${localePath(lang, '/')}>; rel="canonical"`,
    },
  });
}
