import type { MetadataRoute } from 'next';
import { source } from '@/lib/source';
import { i18n, localePath } from '@/lib/i18n';
import { siteUrl } from '@/lib/shared';

export const revalidate = false;

export default function sitemap(): MetadataRoute.Sitemap {
  const home: MetadataRoute.Sitemap = i18n.languages.map((lang) => ({
    url: `${siteUrl}${localePath(lang, '/')}`,
    changeFrequency: 'monthly',
    priority: 1,
    alternates: {
      languages: Object.fromEntries(i18n.languages.map((l) => [l, `${siteUrl}${localePath(l, '/')}`])),
    },
  }));

  const docs: MetadataRoute.Sitemap = source.getPages().map((page) => {
    const languages: Record<string, string> = {};
    for (const lang of i18n.languages) {
      const twin = source.getPage(page.slugs, lang);
      if (twin && twin.locale === lang) languages[lang] = `${siteUrl}${twin.url}`;
    }
    return {
      url: `${siteUrl}${page.url}`,
      lastModified: page.data.lastModified,
      changeFrequency: 'weekly',
      priority: page.slugs.length === 0 ? 0.9 : 0.7,
      alternates: { languages },
    };
  });

  return [...home, ...docs];
}
