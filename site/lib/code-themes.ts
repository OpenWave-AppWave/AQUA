import type { Theme } from '@pierre/highlights/core';

/**
 * Monochrome code themes in the AppWave greys: tokens differ by luminance and style,
 * never by hue. Comments stay above 4.5:1 on the code card in both themes.
 * Format: Zed-compatible themes, which Highlights (fumadocs 17) reads.
 */
type Palette = { fg: string; strong: string; body: string; muted: string };

function theme(name: string, appearance: 'light' | 'dark', c: Palette): Theme {
  const strong = { color: c.strong, font_weight: 700 } as const;
  const body = { color: c.body } as const;
  const muted = { color: c.muted } as const;
  return {
    name,
    appearance,
    style: {
      'editor.foreground': c.fg,
      'editor.background': '#00000000',
      syntax: {
        comment: { color: c.muted, font_style: 'italic' },
        'comment.doc': { color: c.muted, font_style: 'italic' },
        keyword: strong,
        'function': strong,
        'function.builtin': strong,
        'function.method': strong,
        constructor: strong,
        string: body,
        'string.escape': body,
        'string.regex': body,
        'string.special': body,
        'string.special.symbol': body,
        'text.literal': body,
        number: body,
        boolean: body,
        constant: body,
        'constant.builtin': body,
        tag: { color: c.strong },
        property: { color: c.strong },
        attribute: { color: c.strong },
        variable: { color: c.fg },
        'variable.parameter': { color: c.fg },
        'variable.member': { color: c.fg },
        type: { color: c.fg },
        'type.builtin': { color: c.fg },
        operator: muted,
        punctuation: muted,
        'punctuation.bracket': muted,
        'punctuation.delimiter': muted,
        'punctuation.special': muted,
        'punctuation.list_marker': muted,
        title: strong,
        'emphasis.strong': strong,
      },
    },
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
