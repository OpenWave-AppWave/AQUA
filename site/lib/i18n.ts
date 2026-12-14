import { defineI18n } from 'fumadocs-core/i18n';

export const i18n = defineI18n({
  defaultLanguage: 'en',
  languages: ['en', 'pl'],
  // English lives at /docs, Polish at /pl/docs.
  hideLocale: 'default-locale',
  parser: 'dot',
});

export type Locale = (typeof i18n.languages)[number];

export function isLocale(value: string): value is Locale {
  return (i18n.languages as string[]).includes(value);
}

/** Prefix a path with the locale, leaving English unprefixed. */
export function localePath(lang: string, path: string): string {
  const clean = path.startsWith('/') ? path : `/${path}`;
  if (lang === i18n.defaultLanguage) return clean;
  return clean === '/' ? `/${lang}` : `/${lang}${clean}`;
}
