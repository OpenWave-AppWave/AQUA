import { i18n } from '@/lib/i18n';
import { llmsFull, llmsResponse } from '@/lib/llms';

export const revalidate = false;

/** Every English docs page in one file. Polish pages are at /pl/llms-full.txt. */
export async function GET() {
  return llmsResponse(await llmsFull(i18n.defaultLanguage));
}
