import { source } from '@/lib/source';
import {
  DocsBody,
  DocsDescription,
  DocsPage,
  DocsTitle,
  MarkdownCopyButton,
  ViewOptionsPopover,
} from 'fumadocs-ui/layouts/docs/page';
import { notFound } from 'next/navigation';
import { getMDXComponents } from '@/components/mdx';
import type { Metadata } from 'next';
import { createRelativeLink } from 'fumadocs-ui/mdx';
import { appName, appwaveUrl, getPageImageUrl, gitConfig, repoUrl, siteUrl } from '@/lib/shared';
import { i18n, localePath } from '@/lib/i18n';

export default async function Page(props: PageProps<'/[lang]/docs/[[...slug]]'>) {
  const { lang, slug } = await props.params;
  const page = source.getPage(slug, lang);
  if (!page) notFound();

  const { body: MDX, toc } = await page.data.load();
  const markdownUrl = `${page.url}.md`;

  return (
    <DocsPage toc={toc} full={page.data.full}>
      <script
        type="application/ld+json"
        dangerouslySetInnerHTML={{ __html: JSON.stringify(pageJsonLd(page, lang, slug ?? [])).replace(/</g, '\\u003c') }}
      />
      <DocsTitle>{page.data.title}</DocsTitle>
      <DocsDescription className="mb-0">{page.data.description}</DocsDescription>
      <div className="flex flex-row items-center gap-2 border-b pb-6">
        <MarkdownCopyButton markdownUrl={markdownUrl} />
        <ViewOptionsPopover
          markdownUrl={markdownUrl}
          githubUrl={`${repoUrl}/blob/${gitConfig.branch}/site/content/docs/${encodeURI(page.path)}`}
        />
      </div>
      <DocsBody>
        <MDX
          components={getMDXComponents({
            a: createRelativeLink(source, page),
          })}
        />
      </DocsBody>
      {page.data.lastModified && <LastUpdated date={page.data.lastModified} lang={lang} />}
    </DocsPage>
  );
}

/** Rendered on the server in the page's language, so it never differs from what hydrates. */
function LastUpdated({ date, lang }: { date: Date; lang: string }) {
  const formatted = new Intl.DateTimeFormat(lang === 'pl' ? 'pl-PL' : 'en-GB', {
    dateStyle: 'long',
    timeZone: 'UTC',
  }).format(date);
  return (
    <p className="text-sm text-fd-muted-foreground">
      {lang === 'pl' ? 'Ostatnia zmiana: ' : 'Last updated '}
      <time dateTime={date.toISOString()}>{formatted}</time>
    </p>
  );
}

type DocsPage = NonNullable<ReturnType<typeof source.getPage>>;

/**
 * The page as a TechArticle next to its breadcrumb trail. The @ids point at the software
 * and website the home page describes, so search engines read every page as part of one site.
 */
function pageJsonLd(page: DocsPage, lang: string, slug: string[]) {
  const url = new URL(page.url, siteUrl).toString();
  const breadcrumb = { ...breadcrumbJsonLd(lang, slug, page.data.title, page.url), '@id': `${url}#breadcrumb` };
  return {
    '@context': 'https://schema.org',
    '@graph': [
      breadcrumb,
      {
        '@type': 'TechArticle',
        '@id': `${url}#article`,
        headline: page.data.title,
        description: page.data.description,
        inLanguage: lang,
        url,
        image: new URL(getPageImageUrl(page).url, siteUrl).toString(),
        dateModified: page.data.lastModified?.toISOString(),
        publisher: { '@type': 'Organization', '@id': `${siteUrl}/#publisher`, name: 'AppWave', url: appwaveUrl },
        isPartOf: { '@id': `${siteUrl}/#website` },
        about: { '@id': `${siteUrl}/#software` },
        breadcrumb: { '@id': breadcrumb['@id'] },
      },
    ],
  };
}

/** Home > Docs > (section overview) > page, as a schema.org BreadcrumbList with absolute URLs. */
function breadcrumbJsonLd(lang: string, slug: string[], title: string, url: string) {
  const docsRoot = source.getPage([], lang);
  const items: { name: string; url: string }[] = [
    { name: appName, url: localePath(lang, '/') },
  ];
  if (docsRoot && slug.length > 0) items.push({ name: lang === 'pl' ? 'Dokumentacja' : 'Docs', url: docsRoot.url });
  const section = slug.length > 1 ? source.getPage([slug[0]], lang) : undefined;
  if (section) items.push({ name: section.data.title, url: section.url });
  items.push({ name: title, url });

  return {
    '@type': 'BreadcrumbList',
    itemListElement: items.map((item, i) => ({
      '@type': 'ListItem',
      position: i + 1,
      name: item.name,
      item: new URL(item.url, siteUrl).toString(),
    })),
  };
}

export async function generateStaticParams() {
  return source.generateParams();
}

export async function generateMetadata(
  props: PageProps<'/[lang]/docs/[[...slug]]'>,
): Promise<Metadata> {
  const { lang, slug } = await props.params;
  const page = source.getPage(slug, lang);
  if (!page) notFound();

  const languages: Record<string, string> = {};
  for (const locale of i18n.languages) {
    const twin = source.getPage(slug, locale);
    // A missing translation falls back to the English page; that is not a Polish alternate.
    if (twin && twin.locale === locale) languages[locale] = twin.url;
  }
  const en = source.getPage(slug, i18n.defaultLanguage);
  if (en) languages['x-default'] = en.url;

  const image = getPageImageUrl(page).url;
  const title = page.data.seoTitle ?? page.data.title;
  // The site name goes last and only once: a title that already names AQUA skips the suffix.
  const named = title.includes(appName);
  const shareTitle = named ? title : `${title} | ${appName}`;

  return {
    title: named ? { absolute: title } : title,
    description: page.data.description,
    alternates: {
      canonical: page.url,
      languages,
      // Points agents that fetch the HTML to the page's Markdown twin.
      types: { 'text/markdown': `${page.url}.md` },
    },
    openGraph: {
      type: 'article',
      siteName: appName,
      title: shareTitle,
      description: page.data.description,
      url: page.url,
      locale: lang === 'pl' ? 'pl_PL' : 'en_US',
      alternateLocale: [lang === 'pl' ? 'en_US' : 'pl_PL'],
      modifiedTime: page.data.lastModified?.toISOString(),
      images: [{ url: image, width: 1200, height: 630, alt: page.data.title }],
    },
    twitter: {
      card: 'summary_large_image',
      title: shareTitle,
      description: page.data.description,
      images: [image],
    },
  };
}
