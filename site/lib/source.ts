import { llms, loader } from 'fumadocs-core/source';
import { docsRoute, siteUrl } from './shared';
import { i18n } from './i18n';
import { defineDocs } from 'fumadocs-mdx/macro';
import { metaSchema, pageSchema } from 'fumadocs-core/source/schema';
import { lucideIconsPlugin } from 'fumadocs-core/source/lucide-icons';

const docs = defineDocs({
  dir: 'content/docs',
  docs: {
    // seoTitle: a longer, search-friendly <title> for pages whose sidebar title is one word.
    schema: pageSchema.extend({ seoTitle: pageSchema.shape.title.optional() }),
    // Shown as "Last updated" under each page; needs the full git history.
    lastModified: true,
  },
  meta: {
    schema: metaSchema,
  },
});

export const source = loader({
  baseUrl: docsRoute,
  i18n,
  source: docs.toFumadocsSource(),
  plugins: [lucideIconsPlugin()],
});

/**
 * Markdown for agents: drop Fumadocs' heading-anchor suffixes (`## Title [#id]`) and
 * turn root-relative docs links into absolute links to each page's Markdown twin.
 */
function forAgents(markdown: string) {
  return markdown
    .replace(/^(#{1,6} .*?) \[#[^\]\n]+\]$/gm, '$1')
    .replace(/\]\((\/(?:pl\/)?docs[^)#\s]*)(?:#[^)\s]*)?\)/g, (_m, path: string) => `](${siteUrl}${path}.md)`)
    .replace(/href="(\/(?:pl\/)?docs[^"#]*)(?:#[^"]*)?"/g, (_m, path: string) => `href="${siteUrl}${path}.md"`);
}

export const docsLlms = llms(source, {
  // llms.txt links straight to each page's Markdown twin, with an absolute URL.
  renderUrl: (item) => `${siteUrl}${item.url}.md`,
  renderPage: async (page) =>
    forAgents(`# ${page.data.title} (${siteUrl}${page.url})

${page.data.description ? `> ${page.data.description}\n\n` : ''}${await page.data.getText('processed')}`),
});
