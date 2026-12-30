'use client';

import { useRef, useState } from 'react';
import { Check, Copy } from 'lucide-react';
import { track } from '@/lib/analytics';
import { cn } from '@/lib/cn';

export interface InstallStep {
  label: string;
  commands: readonly string[];
}

/**
 * Getting started as numbered steps in one card: install the plugin, then run /aqua.
 * Each step copies on its own, so the second step is never pasted into the wrong place.
 */
export function InstallSteps({
  steps,
  copy,
  copied,
  copyFailed,
  className,
}: {
  steps: InstallStep[];
  copy: string;
  copied: string;
  copyFailed: string;
  className?: string;
}) {
  const [status, setStatus] = useState<{ step: number; state: 'done' | 'failed' } | null>(null);
  const timer = useRef<ReturnType<typeof setTimeout>>(undefined);

  async function onCopy(i: number) {
    clearTimeout(timer.current);
    let state: 'done' | 'failed' = 'done';
    try {
      await navigator.clipboard.writeText(steps[i].commands.join('\n'));
      track('command_copied', { step: i + 1, from: location.pathname });
    } catch {
      // The clipboard can be blocked; the commands stay selectable as text.
      state = 'failed';
    }
    setStatus({ step: i, state });
    timer.current = setTimeout(() => setStatus(null), state === 'failed' ? 4000 : 1800);
  }

  return (
    <div className={cn('aq-surface w-full overflow-hidden', className)}>
      <ol>
        {steps.map((step, i) => {
          const done = status?.step === i && status.state === 'done';
          return (
            <li key={step.label} className="border-t border-aq-base first:border-t-0">
              <div className="flex items-center gap-3 py-2 pl-5 pr-2.5">
                <span
                  aria-hidden="true"
                  className="flex size-6 shrink-0 items-center justify-center rounded-full bg-aq-base text-[0.6875rem] font-semibold tabular-nums text-aq-strong"
                >
                  {i + 1}
                </span>
                <span className="min-w-0 flex-1 text-[0.8125rem] font-medium text-aq-body">{step.label}</span>
                <button
                  type="button"
                  onClick={() => onCopy(i)}
                  aria-label={`${copy}: ${step.label}`}
                  className="inline-flex min-h-11 items-center gap-1.5 rounded-full px-3.5 text-[0.8125rem] font-medium text-aq-strong transition-colors hover:bg-aq-base"
                >
                  {done ? <Check className="size-3.5" aria-hidden="true" /> : <Copy className="size-3.5" aria-hidden="true" />}
                  <span aria-hidden="true">{done ? copied : copy}</span>
                </button>
              </div>
              <pre className="px-5 pb-5 pt-0.5 font-mono text-[0.8125rem] leading-6 text-aq-strong sm:text-[0.875rem] sm:leading-7">
                {step.commands.map((c) => (
                  // Wraps on narrow screens with a hanging indent, so no part of a command is hidden.
                  <code key={c} className="block whitespace-pre-wrap pl-[2ch] indent-[-2ch] sm:whitespace-pre">
                    <span className="select-none text-aq-muted">&gt; </span>
                    {c}
                  </code>
                ))}
              </pre>
            </li>
          );
        })}
      </ol>
      <span role="status" className="sr-only">
        {status?.state === 'done' ? copied : status?.state === 'failed' ? copyFailed : ''}
      </span>
    </div>
  );
}
