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
function forAgents(markdown: string, locale?: string) {
  return plainMarkdown(
    markdown
      .replace(/^(#{1,6} .*?) \[#[^\]\n]+\]$/gm, '$1')
      .replace(/\]\((\/(?:pl\/)?docs[^)#\s]*)(?:#[^)\s]*)?\)/g, (_m, path: string) => `](${siteUrl}${path}.md)`)
      .replace(/href="(\/(?:pl\/)?docs[^"#]*)(?:#[^"]*)?"/g, (_m, path: string) => `href="${siteUrl}${path}.md"`),
    locale,
  );
}

/** Callout labels in the page's own language, so Polish Markdown does not say "Warning". */
const calloutLabels: Record<string, { warning: string; note: string }> = {
  en: { warning: 'Warning', note: 'Note' },
  pl: { warning: 'Ostrzeżenie', note: 'Uwaga' },
};
const warningTypes = new Set(['warn', 'warning', 'error']);

function attr(tag: string, name: string) {
  return new RegExp(`\\b${name}="([^"]*)"`).exec(tag)?.[1];
}

/**
 * Agents read raw Markdown, where JSX tags are noise and hide structure, so the MDX
 * components the docs use become their plain Markdown equivalents: an accordion title
 * becomes a heading, a callout a blockquote, a card a link, a file tree a text block.
 * Works line by line and leaves fenced code alone, since code samples may hold `<X>`.
 */
function plainMarkdown(markdown: string, locale?: string) {
  const labels = calloutLabels[locale ?? 'en'] ?? calloutLabels.en;
  const out: string[] = [];
  let fence: string | undefined;
  let callout: { label: string; started: boolean } | undefined;
  let card: { title: string; href?: string; body: string[] } | undefined;
  let treeDepth: number | undefined;
  let inCards = false;

  const push = (line: string) => {
    if (!callout) return out.push(line);
    if (callout.started || line.trim() === '') return out.push(line ? `> ${line}` : '>');
    // The label leads the first line, so the warning is read before what it warns about.
    callout.started = true;
    out.push(`> **${callout.label}:** ${line}`);
  };

  for (const line of markdown.split('\n')) {
    const fenceMark = /^\s*(`{3,}|~{3,})/.exec(line)?.[1];
    if (fence) {
      if (fenceMark?.startsWith(fence)) fence = undefined;
      push(line);
      continue;
    }
    if (fenceMark) {
      fence = fenceMark;
      push(line);
      continue;
    }

    const tag = line.trim();

    if (treeDepth !== undefined) {
      if (tag === '</Files>') {
        treeDepth = undefined;
        out.push('```');
      } else if (tag === '</Folder>') {
        treeDepth--;
      } else if (tag.startsWith('<Folder') || tag.startsWith('<File')) {
        const name = attr(tag, 'name') ?? '';
        const folder = tag.startsWith('<Folder');
        out.push(`${'  '.repeat(treeDepth)}${name}${folder ? '/' : ''}`);
        if (folder && !tag.endsWith('/>')) treeDepth++;
      }
      continue;
    }

    if (card) {
      if (tag === '</Card>') {
        const link = card.href ? `[${card.title}](${card.href})` : card.title;
        const body = card.body.join(' ').trim();
        out.push(body ? `- ${link}: ${body}` : `- ${link}`);
        card = undefined;
      } else if (tag) {
        card.body.push(tag);
      }
      continue;
    }

    // Cards become one tight list, so the blank lines between them go.
    if (inCards && tag === '') continue;

    if (tag === '<Files>') {
      treeDepth = 0;
      out.push('```text');
    } else if (/^<Card\b/.test(tag)) {
      const title = attr(tag, 'title') ?? '';
      const href = attr(tag, 'href');
      if (tag.endsWith('/>')) out.push(href ? `- [${title}](${href})` : `- ${title}`);
      else card = { title, href, body: [] };
    } else if (/^<Callout\b/.test(tag)) {
      const label = warningTypes.has(attr(tag, 'type') ?? '') ? labels.warning : labels.note;
      const title = attr(tag, 'title');
      callout = { label, started: Boolean(title) };
      if (title) out.push(`> **${label}: ${title}**`, '>');
    } else if (tag === '</Callout>') {
      callout = undefined;
    } else if (/^<Accordion\b/.test(tag)) {
      out.push(`### ${attr(tag, 'title') ?? ''}`, '');
    } else if (/^<Tab\b/.test(tag)) {
      out.push(`**${attr(tag, 'value') ?? ''}**`, '');
    } else if (/^<\/?Cards\b/.test(tag)) {
      inCards = !tag.startsWith('</');
      if (!inCards) out.push('');
    } else if (/^<\/?(Accordions|Accordion|Steps|Step|Tabs|Tab)\b[^>]*>$/.test(tag)) {
      // Wrapper tags carry no content of their own.
    } else {
      push(line);
    }
  }

  // Dropped tags leave runs of blank lines behind.
  return out.join('\n').replace(/\n{3,}/g, '\n\n');
}

export const docsLlms = llms(source, {
  // llms.txt links straight to each page's Markdown twin, with an absolute URL.
  renderUrl: (item) => `${siteUrl}${item.url}.md`,
  renderPage: async (page) =>
    forAgents(`# ${page.data.title} (${siteUrl}${page.url})

${page.data.description ? `> ${page.data.description}\n\n` : ''}${await page.data.getText('processed')}`,
      page.locale,
    ),
});
