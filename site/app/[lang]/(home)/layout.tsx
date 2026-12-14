import { HomeLayout } from 'fumadocs-ui/layouts/home';
import { HomeContainer } from '@/components/home/home-container';
import { baseOptions } from '@/lib/layout.shared';

export default async function Layout({ params, children }: LayoutProps<'/[lang]'>) {
  const { lang } = await params;
  return (
    <HomeLayout {...baseOptions(lang)} slots={{ container: HomeContainer }}>
      {children}
    </HomeLayout>
  );
}
