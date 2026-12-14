import { docsLlms } from '@/lib/source';
import { i18n } from '@/lib/i18n';
import { docsMarkdown } from '@/lib/llms';

export const revalidate = false;
// other paths are 404s, never cached responses
export const dynamicParams = false;

/** The public `<page>.md` URLs (see next.config.mjs): built once and safe for any cache. */
export async function GET(_req: Request, { params }: RouteContext<'/[lang]/llms.mdx/[...path]'>) {
  const { lang, path } = await params;
  return (await docsMarkdown(lang, path)) ?? new Response(null, { status: 404 });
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
