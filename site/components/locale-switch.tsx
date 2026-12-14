'use client';

import { usePathname } from 'next/navigation';
import { i18n, localePath } from '@/lib/i18n';
import { cn } from '@/lib/cn';

const names: Record<string, string> = { en: 'English', pl: 'Polski' };
const groupLabel: Record<string, string> = { en: 'Language', pl: 'Język' };

/** Strips the locale prefix; on the server English paths arrive as /en/..., in the browser without it. */
function pagePath(pathname: string) {
  for (const l of i18n.languages) {
    if (pathname === `/${l}`) return '/';
    if (pathname.startsWith(`/${l}/`)) return pathname.slice(l.length + 1);
  }
  return pathname;
}

/** Both languages side by side, each a link to the same page in that language. */
export function LocaleSwitch({ lang, className }: { lang: string; className?: string }) {
  const path = pagePath(usePathname());
  return (
    <nav
      aria-label={groupLabel[lang] ?? groupLabel.en}
      className={cn('inline-flex h-9 items-center rounded-lg border border-aq-line bg-aq-raised p-0.5', className)}
    >
      {i18n.languages.map((l) => {
        const current = l === lang;
        return (
          // A plain link on purpose: English URLs carry no locale prefix, so after a client-side switch
          // the router mispredicts English routes and their prefetches 404. A language change reloads the page.
          <a
            key={l}
            href={localePath(l, path)}
            hrefLang={l}
            lang={l}
            aria-current={current ? 'true' : undefined}
            className={cn(
              'inline-flex h-full min-w-10 flex-1 items-center justify-center rounded-md px-2.5 text-[0.8125rem] font-medium uppercase transition-colors',
              current ? 'bg-aq-overlay text-aq-strong' : 'text-aq-muted hover:text-aq-strong',
            )}
          >
            {l}
            <span className="sr-only"> {names[l]}</span>
          </a>
        );
      })}
    </nav>
  );
}
