'use client';

import { useRef, useState } from 'react';
import { Check, Copy } from 'lucide-react';

export function InstallCommand({
  commands,
  label,
  copy,
  copied,
  copyFailed,
}: {
  commands: readonly string[];
  label: string;
  copy: string;
  copied: string;
  copyFailed: string;
}) {
  const [status, setStatus] = useState<'idle' | 'done' | 'failed'>('idle');
  const timer = useRef<ReturnType<typeof setTimeout>>(undefined);

  async function onCopy() {
    clearTimeout(timer.current);
    let next: 'done' | 'failed' = 'done';
    try {
      await navigator.clipboard.writeText(commands.join('\n'));
    } catch {
      // The clipboard can be blocked; the commands stay selectable as text.
      next = 'failed';
    }
    setStatus(next);
    timer.current = setTimeout(() => setStatus('idle'), next === 'failed' ? 4000 : 1800);
  }

  return (
    <figure className="w-full max-w-xl overflow-hidden rounded-2xl border border-aq-line bg-aq-raised">
      <figcaption className="flex items-center justify-between gap-4 border-b border-aq-line py-1.5 pl-4 pr-2">
        <span className="text-[0.8125rem] font-medium text-aq-muted">{label}</span>
        <button
          type="button"
          onClick={onCopy}
          aria-label={`${copy}: ${label}`}
          className="inline-flex min-h-10 items-center gap-1.5 rounded-md px-2.5 text-[0.8125rem] font-medium text-aq-strong transition-colors hover:bg-aq-overlay"
        >
          {status === 'done' ? (
            <Check className="size-3.5" aria-hidden="true" />
          ) : (
            <Copy className="size-3.5" aria-hidden="true" />
          )}
          <span aria-hidden="true">{status === 'done' ? copied : copy}</span>
        </button>
        <span role="status" className="sr-only">
          {status === 'done' ? copied : status === 'failed' ? copyFailed : ''}
        </span>
      </figcaption>
      <pre className="px-4 py-3.5 font-mono text-[0.8125rem] leading-6 text-aq-strong sm:text-[0.875rem] sm:leading-7">
        {commands.map((c) => (
          // Wraps on narrow screens with a hanging indent, so no part of a command is hidden.
          <code key={c} className="block whitespace-pre-wrap pl-[2ch] -indent-[2ch] sm:whitespace-pre">
            <span className="select-none text-aq-muted">&gt; </span>
            {c}
          </code>
        ))}
      </pre>
    </figure>
  );
}
