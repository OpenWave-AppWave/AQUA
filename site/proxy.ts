import { type NextFetchEvent, type NextRequest, NextResponse } from 'next/server';
import { createI18nMiddleware } from 'fumadocs-core/i18n/middleware';
import { isMarkdownPreferred, rewritePath } from 'fumadocs-core/negotiation';
import { i18n } from '@/lib/i18n';

const i18nProxy = createI18nMiddleware(i18n);

// An agent that sends `Accept: text/markdown` gets the page's Markdown twin at the same URL.
const enDocs = rewritePath('/docs{/*path}', '/en/llms.mdx/docs{/*path}.md');
const plDocs = rewritePath('/pl/docs{/*path}', '/pl/llms.mdx/docs{/*path}.md');

export default function proxy(request: NextRequest, event: NextFetchEvent) {
  const { pathname } = request.nextUrl;

  if (isMarkdownPreferred(request) && !/\.(md|txt)$/.test(pathname)) {
    const target = plDocs.rewrite(pathname) || enDocs.rewrite(pathname);
    if (target) {
      return NextResponse.rewrite(new URL(target, request.nextUrl), {
        headers: { Vary: 'Accept' },
      });
    }
  }

  return i18nProxy(request, event);
}

export const config = {
  matcher: [
    '/((?!api|_next/static|_next/image|favicon|apple-touch-icon.png|icon-|brand|robots.txt|sitemap.xml|manifest.webmanifest|llms.txt|llms-full.txt|fonts|images|demo).*)',
  ],
};
