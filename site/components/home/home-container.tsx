'use client';

import type { ComponentProps } from 'react';
import { useParams } from 'next/navigation';
import { cn } from '@/lib/cn';

const skipLabel: Record<string, string> = {
  en: 'Skip to content',
  pl: 'Przejdź do treści',
};

/**
 * Fumadocs' home container is a <main> that wraps the header too. A plain <div> lets the
 * header be the banner landmark and the page put its own <main id="content"> around the
 * content. The skip link comes first so it is the first Tab stop, before the header.
 */
// Typed as the <main> slot it replaces; the ref is not used.
export function HomeContainer({ children, ref: _ref, ...props }: ComponentProps<'main'>) {
  const { lang } = useParams<{ lang: string }>();
  return (
    <div
      id="nd-home-layout"
      {...props}
      className={cn('flex flex-1 flex-col [--fd-layout-width:1400px]', props.className)}
    >
      <a
        href="#content"
        className="sr-only focus:not-sr-only focus:fixed focus:left-4 focus:top-3 focus:z-[60] focus:rounded-full focus:bg-aq-strong focus:px-5 focus:py-2.5 focus:text-[0.9375rem] focus:font-semibold focus:text-aq-base"
      >
        {skipLabel[lang] ?? skipLabel.en}
      </a>
      {children}
    </div>
  );
}
