/**
 * Monochrome Shiki themes in the AppWave greys: tokens differ by luminance and style,
 * never by hue. Comments stay above 4.5:1 on the code card in both themes.
 */
type Theme = {
  name: string;
  type: 'light' | 'dark';
  colors: Record<string, string>;
  tokenColors: { scope: string[]; settings: { foreground?: string; fontStyle?: string } }[];
};

function theme(
  name: string,
  type: 'light' | 'dark',
  c: { fg: string; strong: string; body: string; muted: string },
): Theme {
  return {
    name,
    type,
    colors: { 'editor.foreground': c.fg, 'editor.background': '#00000000' },
    tokenColors: [
      { scope: ['comment', 'punctuation.definition.comment'], settings: { foreground: c.muted, fontStyle: 'italic' } },
      {
        scope: ['keyword', 'storage', 'keyword.operator.word', 'support.function.builtin', 'entity.name.function', 'support.function'],
        settings: { foreground: c.strong, fontStyle: 'bold' },
      },
      { scope: ['string', 'markup.inline.raw', 'string.quoted'], settings: { foreground: c.body } },
      { scope: ['constant', 'constant.numeric', 'constant.language', 'support.constant'], settings: { foreground: c.body } },
      { scope: ['entity.name.tag', 'support.type.property-name', 'entity.other.attribute-name'], settings: { foreground: c.strong } },
      { scope: ['variable', 'variable.other', 'variable.parameter'], settings: { foreground: c.fg } },
      { scope: ['punctuation', 'meta.brace', 'keyword.operator'], settings: { foreground: c.muted } },
      { scope: ['markup.heading', 'markup.bold'], settings: { foreground: c.strong, fontStyle: 'bold' } },
      { scope: ['markup.deleted'], settings: { foreground: c.muted, fontStyle: 'strikethrough' } },
      { scope: ['markup.inserted'], settings: { foreground: c.strong } },
    ],
  };
}

export const codeThemeDark = theme('aqua-dark', 'dark', {
  fg: '#e8eaee',
  strong: '#ffffff',
  body: '#cdd1d8',
  muted: '#99a1af',
});

export const codeThemeLight = theme('aqua-light', 'light', {
  fg: '#1d1f25',
  strong: '#0b0b10',
  body: '#33363d',
  muted: '#575c66',
});
