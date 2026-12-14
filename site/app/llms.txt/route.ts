import { i18n } from '@/lib/i18n';
import { llmsIndex, llmsResponse } from '@/lib/llms';

export const revalidate = false;

/** The English index. The Polish one is at /pl/llms.txt, so each file stays in one language. */
export async function GET() {
  return llmsResponse(await llmsIndex(i18n.defaultLanguage));
}
