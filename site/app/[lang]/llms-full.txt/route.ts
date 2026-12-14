import { notFound } from 'next/navigation';
import { docsLlms } from '@/lib/source';
import { i18n, isLocale } from '@/lib/i18n';

export const revalidate = false;

/** Every docs page of one language in one file, for example /pl/llms-full.txt. */
export async function GET(_req: Request, { params }: RouteContext<'/[lang]/llms-full.txt'>) {
  const { lang } = await params;
  if (!isLocale(lang)) notFound();
  return new Response(await docsLlms.full(lang), {
    headers: { 'Content-Type': 'text/plain; charset=utf-8' },
  });
}

export function generateStaticParams() {
  return i18n.languages.filter((lang) => lang !== i18n.defaultLanguage).map((lang) => ({ lang }));
}
