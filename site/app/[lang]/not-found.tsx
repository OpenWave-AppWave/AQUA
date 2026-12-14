'use client';

import { useParams } from 'next/navigation';
import { HomeLayout } from 'fumadocs-ui/layouts/home';
import { HomeContainer } from '@/components/home/home-container';
import { NotFoundView, notFoundTitle } from '@/components/not-found-view';
import { baseOptions } from '@/lib/layout.shared';

/** Shown when a page inside a language calls notFound(), for example a missing docs page. */
export default function NotFound() {
  const { lang } = useParams<{ lang: string }>();
  return (
    <HomeLayout {...baseOptions(lang)} slots={{ container: HomeContainer }}>
      {/* A not-found page inside a segment cannot export metadata, so React places this title in <head>. */}
      <title>{notFoundTitle(lang)}</title>
      <main id="content" tabIndex={-1} className="flex flex-1 flex-col bg-aq-base outline-none">
        <NotFoundView lang={lang} />
      </main>
    </HomeLayout>
  );
}
