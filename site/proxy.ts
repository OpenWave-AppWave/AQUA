import { type NextFetchEvent, type NextRequest, NextResponse } from 'next/server';
import { createI18nMiddleware } from 'fumadocs-core/i18n/middleware';
import { isMarkdownPreferred, rewritePath } from 'fumadocs-core/negotiation';
import { i18n } from '@/lib/i18n';
import { siteUrl } from '@/lib/shared';

const i18nProxy = createI18nMiddleware(i18n);

// An agent that sends `Accept: text/markdown` gets the page's Markdown twin at the same URL.
// The rewrite goes to a per-request, `private` route rather than the cached `<page>.md` one, because
// the answer shares its URL with the HTML page (see app/[lang]/llms.mdx/negotiated).
const enDocs = rewritePath('/docs{/*path}', '/en/llms.mdx/negotiated/docs{/*path}.md');
const plDocs = rewritePath('/pl/docs{/*path}', '/pl/llms.mdx/negotiated/docs{/*path}.md');
// The home page has no Markdown twin; its closest equivalent is the language's llms.txt index.
// The rewrite goes to a route that serves that index as Markdown and indexable, because it answers
// at the home URL; the Link header points to the public /llms.txt file instead.
const homeIndex: Record<string, { twin: string; url: string }> = {
  '/': { twin: '/en/llms.mdx/home', url: '/llms.txt' },
  '/pl': { twin: '/pl/llms.mdx/home', url: '/pl/llms.txt' },
};

const docsHtml = /^\/(?:pl\/)?docs(?:\/|$)/;

export default async function proxy(request: NextRequest, event: NextFetchEvent) {
  const { pathname } = request.nextUrl;

  // English lives unprefixed, so /en/... is never the address of a page: redirect it for good.
  if (pathname === '/en' || pathname.startsWith('/en/')) {
    const url = request.nextUrl.clone();
    url.pathname = pathname.slice('/en'.length) || '/';
    return NextResponse.redirect(url, 308);
  }

  const markdown = !/\.(md|txt)$/.test(pathname) ? markdownTwin(pathname) : undefined;
  if (markdown && isMarkdownPreferred(request)) {
    return NextResponse.rewrite(new URL(markdown, request.nextUrl), {
      headers: { Vary: 'Accept' },
    });
  }

  const response = await i18nProxy(request, event);
  if (markdown && response) {
    // Tells agents that fetched the HTML where the Markdown version is. `Vary: Accept` cannot
    // be added here: Next.js sets its own Vary on every App Router page and drops this one.
    response.headers.set('Link', `<${siteUrl}${markdownUrl(pathname)}>; rel="alternate"; type="text/markdown"`);
  }
  return response;
}

/** The internal path of the Markdown version of a page, when it has one. */
function markdownTwin(pathname: string): string | undefined {
  if (pathname in homeIndex) return homeIndex[pathname].twin;
  if (!docsHtml.test(pathname)) return undefined;
  return plDocs.rewrite(pathname) || enDocs.rewrite(pathname) || undefined;
}

/** The public URL of that Markdown version: the page URL plus `.md`, or the llms.txt index. */
function markdownUrl(pathname: string) {
  return pathname in homeIndex ? homeIndex[pathname].url : `${pathname.replace(/\/$/, '')}.md`;
}

export const config = {
  matcher: [
    '/((?!api|_next/static|_next/image|favicon|apple-touch-icon.png|icon-|brand|robots.txt|sitemap.xml|manifest.webmanifest|llms.txt|llms-full.txt|fonts|images|demo).*)',
  ],
};
