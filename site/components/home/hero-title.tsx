import type { CSSProperties } from 'react';

const NAME = 'Claude Code';

/**
 * Milliseconds before each letter of NAME appears. Uneven on purpose, like a person typing:
 * a beat after the first word, a slightly slower last letter.
 */
const GAPS = [0, 64, 52, 71, 58, 66, 118, 74, 55, 69, 83];
const START = 380;
const AT = GAPS.map((_, k) => START + GAPS.slice(0, k + 1).reduce((a, b) => a + b, 0));

/**
 * The hero heading. "Claude Code" is set in the terminal face and types itself in once. A block
 * caret waits, follows the newest letter, blinks three times at the end and leaves. CSS only, so
 * the server HTML has the full heading, and with reduced motion the words are simply there.
 */
export function HeroTitle({ id, title, className }: { id: string; title: string; className: string }) {
  const at = title.lastIndexOf(NAME);
  if (at < 0) {
    return (
      <h1 id={id} className={className}>
        {title}
      </h1>
    );
  }
  const chars = [...NAME];
  return (
    <h1 id={id} className={className}>
      {title.slice(0, at)}
      <span
        className="aq-typed whitespace-nowrap font-mono font-medium tracking-[-0.04em] [word-spacing:-0.28em]"
        style={{ '--t0': `${AT[0]}ms` } as CSSProperties}
      >
        {chars.map((ch, k) => (
          <span
            key={k}
            className="aq-typed-ch whitespace-pre"
            data-last={k === chars.length - 1 ? '' : undefined}
            style={{ '--t': `${AT[k]}ms`, '--next': `${AT[k + 1] ?? AT[k]}ms` } as CSSProperties}
          >
            {ch}
          </span>
        ))}
      </span>
      {title.slice(at + NAME.length)}
    </h1>
  );
}
