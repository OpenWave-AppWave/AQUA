# AQUA site

The landing page and documentation for AQUA, in English and Polish. Built with Next.js and [Fumadocs](https://fumadocs.dev).

The plugin lives in `../plugins/aqua/`, and its skills in `../plugins/aqua/skills/` stay the source of truth. When a skill changes, update the matching page here in both languages.

## Run it

```bash
npm install
npm run dev          # http://localhost:3000
npm run build && npm run start
```

Set `NEXT_PUBLIC_SITE_URL` to the public address before a production build. It feeds canonical URLs, hreflang links, the sitemap, Open Graph images and `llms.txt`. Without it the build uses `https://aqua.appwave.dev`.

The site needs a Node server: `proxy.ts` redirects locales and serves Markdown to clients that send `Accept: text/markdown`, so a static export would drop both. `/en` and `/en/*` redirect with 308 to the unprefixed path.

The Markdown responses carry `Vary: Accept`; the HTML ones cannot, because Next.js sets its own `Vary` on pages. Behind a CDN, either keep docs HTML and the home pages (`/`, `/pl`) out of the edge cache or make the cache key include `Accept`, so an agent asking for Markdown never gets a cached HTML page. The Markdown answer at `/` and `/pl` is rendered per request with `Cache-Control: private, no-cache`, so a shared cache never stores it in place of the home page.

## Where things are

| Path | What it holds |
|------|---------------|
| `content/docs/` | Docs pages. `<slug>.mdx` is English, `<slug>.pl.mdx` is Polish. `meta.json` and `meta.pl.json` set the sidebar order and section titles. |
| `lib/home-content.ts` | All landing page copy, English and Polish. |
| `app/[lang]/(home)/` | The landing page. |
| `app/[lang]/docs/` | The docs layout and page template. |
| `components/home/` | Landing components: the stage wave and the install command. |
| `lib/i18n.ts`, `lib/ui-translations.ts` | Languages and the Polish interface strings. |
| `lib/og.tsx` | Open Graph image template. |
| `lib/llms.ts` | The llms.txt and llms-full.txt builders and their response headers. |

English URLs have no prefix (`/docs/...`), Polish ones start with `/pl`.

## What the site serves for AI tools

- `/llms.txt`: the English docs index, each page linked to its Markdown.
- `/pl/llms.txt`: the same for the Polish docs.
- `/llms-full.txt` and `/pl/llms-full.txt`: every docs page of one language in one file.
- All llms files send `X-Robots-Tag: noindex`.
- `<page>.md`, for example `/docs/installation.md`: the Markdown of one page.
- The same Markdown for any docs URL requested with `Accept: text/markdown`. `/` and `/pl` return their language's llms.txt index instead, as `text/markdown` and without `noindex`, because it answers at the home page's own URL.
- HTML docs pages and the home pages send `Link: <…>; rel="alternate"; type="text/markdown"`.

## Writing pages

- Keep each `description` at 155 characters or fewer: it becomes the meta description.
- Icons in frontmatter are [Lucide](https://lucide.dev/icons) names, for example `icon: SquareKanban`.
- Diagrams go in ```` ```mermaid ```` blocks. After adding or changing one, run `npm run mermaid:sizes` against a running build (see `scripts/mermaid-sizes.mjs`) and rebuild, so the diagram's placeholder has its final size and the page does not jump.
- Run the Polish copy through the `polish-humanized-copy` linter before you commit.
