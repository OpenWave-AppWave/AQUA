import { execFileSync } from 'node:child_process';
import type { MetadataRoute } from 'next';
import { source } from '@/lib/source';
import { i18n, localePath } from '@/lib/i18n';
import { siteUrl } from '@/lib/shared';

export const revalidate = false;

/**
 * The home page is written in lib/home-content.ts, so its last commit dates the page.
 * Like the docs' "Last updated", this needs the full git history: in a shallow clone
 * every file shares the deploy commit's date.
 */
function homeLastModified(fallback: Date | undefined) {
  try {
    const date = execFileSync('git', ['log', '-1', '--format=%aI', '--', 'lib/home-content.ts'], {
      encoding: 'utf8',
    }).trim();
    return date ? new Date(date) : fallback;
  } catch {
    return fallback;
  }
}

export default function sitemap(): MetadataRoute.Sitemap {
  const pages = source.getPages();
  const newestDocs = pages
    .map((page) => page.data.lastModified)
    .filter((date): date is Date => date instanceof Date)
    .sort((a, b) => b.getTime() - a.getTime())[0];
  const homeModified = homeLastModified(newestDocs);

  const home: MetadataRoute.Sitemap = i18n.languages.map((lang) => ({
    url: `${siteUrl}${localePath(lang, '/')}`,
    lastModified: homeModified,
    changeFrequency: 'monthly',
    priority: 1,
    alternates: {
      languages: Object.fromEntries([
        ...i18n.languages.map((l) => [l, `${siteUrl}${localePath(l, '/')}`]),
        ['x-default', `${siteUrl}/`],
      ]),
    },
  }));

  const docs: MetadataRoute.Sitemap = pages.map((page) => {
    const languages: Record<string, string> = {};
    for (const lang of i18n.languages) {
      const twin = source.getPage(page.slugs, lang);
      if (twin && twin.locale === lang) languages[lang] = `${siteUrl}${twin.url}`;
    }
    // Matches the page's own hreflang tags: English is the fallback for other languages.
    if (languages[i18n.defaultLanguage]) languages['x-default'] = languages[i18n.defaultLanguage];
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
