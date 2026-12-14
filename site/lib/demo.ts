import { readFileSync } from 'node:fs';
import path from 'node:path';

/**
 * The landing page demo video: one folder of files per language under public/demo,
 * because the captions are burned into the picture. The transcripts in content/demo
 * describe the same session as text. The home page is prerendered, so they are read
 * at build time only.
 */
export const demo = {
  duration: 'PT29S',
  uploadDate: '2026-12-14',
  base: (lang: string) => `/demo/${lang === 'pl' ? 'pl' : 'en'}`,
  transcript: (lang: string) =>
    readFileSync(path.join(process.cwd(), 'content/demo', `transcript.${lang === 'pl' ? 'pl' : 'en'}.md`), 'utf8'),
};
