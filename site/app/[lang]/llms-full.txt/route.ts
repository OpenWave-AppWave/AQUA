import { notFound } from 'next/navigation';
import { i18n, isLocale } from '@/lib/i18n';
import { llmsFull, llmsResponse } from '@/lib/llms';

export const revalidate = false;

/** Every docs page of one language in one file, for example /pl/llms-full.txt. */
export async function GET(_req: Request, { params }: RouteContext<'/[lang]/llms-full.txt'>) {
  const { lang } = await params;
  if (!isLocale(lang)) notFound();
  return llmsResponse(await llmsFull(lang));
}

export function generateStaticParams() {
  return i18n.languages.filter((lang) => lang !== i18n.defaultLanguage).map((lang) => ({ lang }));
}
