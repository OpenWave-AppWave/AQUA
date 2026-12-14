import { notFound } from 'next/navigation';
import { i18n, isLocale } from '@/lib/i18n';
import { llmsIndex, llmsResponse } from '@/lib/llms';

export const revalidate = false;

/** The index of one language other than English, for example /pl/llms.txt. */
export async function GET(_req: Request, { params }: RouteContext<'/[lang]/llms.txt'>) {
  const { lang } = await params;
  if (!isLocale(lang)) notFound();
  return llmsResponse(await llmsIndex(lang));
}

export function generateStaticParams() {
  return i18n.languages.filter((lang) => lang !== i18n.defaultLanguage).map((lang) => ({ lang }));
}
