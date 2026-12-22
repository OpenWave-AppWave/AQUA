import { source } from '@/lib/source';
import { DocsLayout } from 'fumadocs-ui/layouts/docs';
import { baseOptions } from '@/lib/layout.shared';
import { DocsSidebarFooter } from '@/components/docs-sidebar-footer';

export default async function Layout({ params, children }: LayoutProps<'/[lang]/docs'>) {
  const { lang } = await params;
  const { links: _links, githubUrl: _github, ...options } = baseOptions(lang);

  return (
    <DocsLayout
      tree={source.getPageTree(lang)}
      {...options}
      // Source, language and theme sit in one row at the foot of the sidebar instead.
      slots={{ languageSelect: false }}
      themeSwitch={{ enabled: false }}
      sidebar={{ footer: <DocsSidebarFooter lang={lang} /> }}
    >
      {children}
    </DocsLayout>
  );
}
