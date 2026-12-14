import Link from 'next/link';
import { WaveMark } from '@/components/logo';
import { localePath } from '@/lib/i18n';
import { appName } from '@/lib/shared';

const copy = {
  en: {
    docTitle: 'Page not found',
    title: 'This page does not exist',
    body: 'The link may be old, or the address has a typo. The docs and the search there cover everything AQUA does.',
    docs: 'Open the docs',
    home: 'Go to the home page',
  },
  pl: {
    docTitle: 'Nie znaleziono strony',
    title: 'Nie ma takiej strony',
    body: 'Link może być nieaktualny albo w adresie jest literówka. Dokumentacja i jej wyszukiwarka opisują wszystko, co robi AQUA.',
    docs: 'Otwórz dokumentację',
    home: 'Wróć na stronę główną',
  },
} as const;

/** The window title of a 404 page: what happened first, then the site. */
export function notFoundTitle(lang: string) {
  return `${(copy[lang as keyof typeof copy] ?? copy.en).docTitle} | ${appName}`;
}

/** The 404 body, shared by the in-site and the global not-found pages. */
export function NotFoundView({ lang }: { lang: string }) {
  const t = copy[lang as keyof typeof copy] ?? copy.en;
  return (
    <div className="mx-auto flex w-full max-w-6xl flex-1 flex-col items-start justify-center gap-6 px-5 py-24 sm:px-8">
      <WaveMark className="h-4 w-16 text-aq-strong" />
      <p className="font-mono text-[0.8125rem] text-aq-muted">404</p>
      <h1 className="max-w-[20ch] text-[clamp(2rem,4.4vw,3.5rem)] font-semibold leading-[1.02] tracking-[-0.04em] text-aq-strong">
        {t.title}
      </h1>
      <p className="max-w-[52ch] text-[1.0625rem] leading-relaxed text-aq-body">{t.body}</p>
      <div className="flex flex-wrap items-center gap-x-6 gap-y-3">
        <Link
          href={localePath(lang, '/docs')}
          className="inline-flex h-11 items-center rounded-full bg-aq-strong px-6 text-[0.9375rem] font-semibold text-aq-base transition-opacity hover:opacity-90"
        >
          {t.docs}
        </Link>
        <Link
          href={localePath(lang, '/')}
          className="text-[0.9375rem] font-medium text-aq-strong underline decoration-aq-line decoration-2 underline-offset-[6px] transition-colors hover:decoration-aq-strong"
        >
          {t.home}
        </Link>
      </div>
    </div>
  );
}
