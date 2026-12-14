import { docsLlms } from '@/lib/source';
import { i18n, localePath } from '@/lib/i18n';
import { siteUrl } from '@/lib/shared';

export const revalidate = false;
// other paths are 404s, never cached responses
export const dynamicParams = false;

export async function GET(_req: Request, { params }: RouteContext<'/[lang]/llms.mdx/[...path]'>) {
  const { lang, path } = await params;
  const file =
    (await docsLlms.serve(`/${lang}/${path.join('/')}`, lang)) ??
    (await docsLlms.serve(`/${path.join('/')}`, lang));
  if (!file) return new Response(null, { status: 404 });

  // The HTML page is the canonical version of this Markdown twin.
  const htmlPath = localePath(lang, `/${path.join('/')}`.replace(/\.md$/, ''));
  const headers = new Headers(file.headers);
  headers.set('Link', `<${siteUrl}${htmlPath}>; rel="canonical"`);
  return new Response(file.body, { status: file.status, headers });
}

export async function generateStaticParams() {
  const params: { lang: string; path: string[] }[] = [];
  for (const lang of i18n.languages) {
    for (const file of await docsLlms.files(lang)) {
      if (/^\/llms(-full)?\.txt$/.test(file)) continue;
      const path = decodeURI(file).slice(1).split('/');
      if (path[0] === lang) path.shift();
      params.push({ lang, path });
    }
  }
  return params;
}
