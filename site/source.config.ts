import { defineConfig } from 'fumadocs-mdx/config';
import { remarkMdxMermaid } from 'fumadocs-core/mdx-plugins';
import { codeThemeDark, codeThemeLight } from './lib/code-themes';
import { remarkPolishShortWords } from './lib/typography';

export default defineConfig({
  mdxOptions: {
    remarkPlugins: [remarkMdxMermaid, remarkPolishShortWords],
    // Monochrome, like the rest of the site; see lib/code-themes.ts.
    rehypeCodeOptions: {
      themes: { light: codeThemeLight, dark: codeThemeDark },
    },
  },
});
