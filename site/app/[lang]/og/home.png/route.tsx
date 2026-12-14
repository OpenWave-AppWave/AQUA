import { renderOgImage } from '@/lib/og';
import { getHomeContent } from '@/lib/home-content';
import { i18n } from '@/lib/i18n';

export const revalidate = false;

export async function GET(_req: Request, { params }: RouteContext<'/[lang]/og/home.png'>) {
  const { lang } = await params;
  const t = getHomeContent(lang);
  return renderOgImage({
    title: t.hero.title,
    description: lang === 'pl' ? 'Otwarta wtyczka do Claude Code' : 'An open-source Claude Code plugin',
    section: '',
  });
}

export function generateStaticParams() {
  return i18n.languages.map((lang) => ({ lang }));
}
