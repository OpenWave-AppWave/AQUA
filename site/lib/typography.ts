/**
 * Polish typesetting: a one-letter word (a, i, o, u, w, z) never ends a line. Binding it
 * to the next word with a non-breaking space moves it to the next line instead.
 */
const shortWord = /(?<=^|[\s(„])([aiouwzAIOUWZ]) /g;

export function bindShortWords(text: string): string {
  return text.replace(shortWord, '$1 ');
}

/** Applies bindShortWords to every string in a copy object, except code and URLs. */
export function bindShortWordsDeep<T>(value: T, skip: ReadonlySet<string> = new Set()): T {
  if (typeof value === 'string') return bindShortWords(value) as T;
  if (Array.isArray(value)) return value.map((v) => bindShortWordsDeep(v, skip)) as T;
  if (value && typeof value === 'object') {
    return Object.fromEntries(
      Object.entries(value).map(([k, v]) => [k, skip.has(k) ? v : bindShortWordsDeep(v, skip)]),
    ) as T;
  }
  return value;
}

type MdNode = { type: string; value?: string; children?: MdNode[] };

/** Remark plugin: binds one-letter words in the prose of Polish pages (*.pl.mdx) only. */
export function remarkPolishShortWords() {
  return (tree: MdNode, file: { path?: string; history?: string[] }) => {
    const path = file.path ?? file.history?.at(-1) ?? '';
    if (!path.endsWith('.pl.mdx')) return;
    const walk = (node: MdNode) => {
      if (node.type === 'text' && node.value) node.value = bindShortWords(node.value);
      node.children?.forEach(walk);
    };
    walk(tree);
  };
}
