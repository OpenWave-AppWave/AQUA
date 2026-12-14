import { docsLlms } from './source';
import { localePath, type Locale } from './i18n';
import { installCommands, repoUrl, siteUrl } from './shared';

/** The H1 and summary every llms file opens with, as https://llmstxt.org lays out. */
const summary: Record<Locale, string> = {
  en: 'AQUA is an open-source Claude Code plugin (MIT) that takes a project from an idea, or from code you already have, to shipped features, one stage at a time. Large features go through GitHub Spec Kit, a security gate and tests.',
  pl: 'AQUA to otwarta wtyczka do Claude Code (licencja MIT), która prowadzi projekt etap po etapie, od pomysłu albo istniejącego kodu do gotowych, przetestowanych funkcji. Duże funkcje przechodzą przez GitHub Spec Kit, bramkę bezpieczeństwa i testy.',
};

function llmsHeader(lang: Locale) {
  return `# AQUA\n\n> ${summary[lang]}\n`;
}

const intro: Record<Locale, { install: string; rest: string }> = {
  en: {
    install: 'Install inside Claude Code:',
    rest: `Then run \`/aqua\` in the project. Source: ${repoUrl}. Each link below points to the page's Markdown. Every English page in one file: ${siteUrl}/llms-full.txt. The Polish docs have their own index: ${siteUrl}/pl/llms.txt.`,
  },
  pl: {
    install: 'Instalacja w Claude Code:',
    rest: `Potem uruchom \`/aqua\` w projekcie. Kod źródłowy: ${repoUrl}. Każdy link poniżej prowadzi do wersji Markdown strony. Wszystkie polskie strony w jednym pliku: ${siteUrl}/pl/llms-full.txt. Indeks dokumentacji po angielsku: ${siteUrl}/llms.txt.`,
  },
};

/** Pages an agent can skip when its context is short; llmstxt.org reserves "## Optional" for them. */
const optionalPages = ['/docs/contributing'];

/**
 * The loader's index starts with its own "# Docs" heading and renders sidebar separators as
 * bold list items. The llms.txt spec only defines H2 sections, so the separators become H2s.
 */
async function sections(lang: Locale) {
  const optional: string[] = [];
  const optionalUrls = optionalPages.map((path) => `(${siteUrl}${localePath(lang, path)}.md)`);
  const body = (await docsLlms.index(lang))
    .replace(/^#[^\n]*\n+/, '')
    .replace(/^- \*\*(.+)\*\*$/gm, '## $1\n')
    .split('\n')
    .filter((line) => {
      if (!optionalUrls.some((url) => line.includes(url))) return true;
      optional.push(line);
      return false;
    })
    .join('\n')
    .trim();

  return optional.length > 0 ? `${body}\n\n## Optional\n\n${optional.join('\n')}` : body;
}

/** The llms.txt index of one language: /llms.txt for English, /pl/llms.txt for Polish. */
export async function llmsIndex(lang: Locale) {
  const t = intro[lang];
  return `${llmsHeader(lang)}
${t.install}

\`\`\`
${installCommands.join('\n')}
\`\`\`

${t.rest}

${await sections(lang)}
`;
}

/** Every docs page of one language in one file, under the same heading as the index. */
export async function llmsFull(lang: Locale) {
  return `${llmsHeader(lang)}\n${await docsLlms.full(lang)}`;
}

/**
 * These files are for agents, not search results: a search engine should send people
 * to the HTML pages, so the text files ask not to be indexed.
 */
export function llmsResponse(text: string) {
  return new Response(text, {
    headers: { 'Content-Type': 'text/plain; charset=utf-8', 'X-Robots-Tag': 'noindex' },
  });
}

/**
 * The Markdown twin of one docs page, e.g. `path` = ['docs', 'faq.md'], with a Link header that
 * names the HTML page as canonical. Undefined when no page matches.
 */
export async function docsMarkdown(lang: string, path: string[], cacheControl?: string) {
  const file =
    (await docsLlms.serve(`/${lang}/${path.join('/')}`, lang)) ??
    (await docsLlms.serve(`/${path.join('/')}`, lang));
  if (!file) return undefined;

  const htmlPath = localePath(lang, `/${path.join('/')}`.replace(/\.md$/, ''));
  const headers = new Headers(file.headers);
  headers.set('Link', `<${siteUrl}${htmlPath}>; rel="canonical"`);
  if (cacheControl) headers.set('Cache-Control', cacheControl);
  return new Response(file.body, { status: file.status, headers });
}
