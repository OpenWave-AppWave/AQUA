import { source } from '@/lib/source';
import { notFound } from 'next/navigation';
import { renderOgImage } from '@/lib/og';

export const revalidate = false;

export async function GET(_req: Request, { params }: RouteContext<'/[lang]/og/docs/[...slug]'>) {
  const { slug, lang } = await params;
  const page = source.getPage(slug.slice(0, -1), lang);
  if (!page) notFound();

  return renderOgImage({
    title: page.data.title,
    description: page.data.description ?? '',
    section: lang === 'pl' ? 'Dokumentacja' : 'Docs',
  });
}

export function generateStaticParams() {
  return source.generateParams().map((item) => ({ ...item, slug: [...item.slug, 'image.png'] }));
}
