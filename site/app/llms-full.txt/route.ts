import { docsLlms } from '@/lib/source';
import { i18n } from '@/lib/i18n';

export const revalidate = false;

/** Every English docs page in one file. Polish pages are at /pl/llms-full.txt. */
export async function GET() {
  return new Response(await docsLlms.full(i18n.defaultLanguage), {
    headers: { 'Content-Type': 'text/plain; charset=utf-8' },
  });
}
