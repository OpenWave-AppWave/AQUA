import { docsLlms } from '@/lib/source';
import { installCommands, repoUrl, siteUrl } from '@/lib/shared';

export const revalidate = false;

/**
 * Drop the loader's own "# Docs" heading (this file has its own) and turn the sidebar
 * separators, which the loader renders as bold list items, into subheadings.
 */
function body(index: string) {
  return index
    .replace(/^#[^\n]*\n+/, '')
    .replace(/^- \*\*(.+)\*\*$/gm, '### $1')
    .trim();
}

export async function GET() {
  const [en, pl] = await Promise.all([docsLlms.index('en'), docsLlms.index('pl')]);

  const text = `# AQUA

> AQUA is an open-source Claude Code plugin (MIT) that takes a project from an idea, or from code you already have, to shipped features, one stage at a time. Large features go through GitHub Spec Kit, a security gate and tests.

Install inside Claude Code:

\`\`\`
${installCommands.join('\n')}
\`\`\`

Then run \`/aqua\` in the project. Source: ${repoUrl}. Each link below points to the page's Markdown. Every English page in one file: ${siteUrl}/llms-full.txt. Every Polish page in one file: ${siteUrl}/pl/llms-full.txt.

## Documentation (English)

${body(en)}

## Dokumentacja (polski)

${body(pl)}
`;

  return new Response(text, { headers: { 'Content-Type': 'text/plain; charset=utf-8' } });
}
