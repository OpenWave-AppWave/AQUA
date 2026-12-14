'use client';

import { useSyncExternalStore } from 'react';
import { Moon, Sun } from 'lucide-react';
import { useTheme } from 'next-themes';
import { cn } from '@/lib/cn';

const labels: Record<string, { group: string; light: string; dark: string }> = {
  en: { group: 'Theme', light: 'Light', dark: 'Dark' },
  pl: { group: 'Motyw', light: 'Jasny', dark: 'Ciemny' },
};

const noop = () => () => {};

/** Light and dark as two pressed-state buttons; nothing is marked until the theme is known. */
export function ThemeToggle({ lang, className }: { lang: string; className?: string }) {
  const { resolvedTheme, setTheme } = useTheme();
  const mounted = useSyncExternalStore(noop, () => true, () => false);
  const t = labels[lang] ?? labels.en;
  const value = mounted ? resolvedTheme : undefined;

  return (
    <div
      role="group"
      aria-label={t.group}
      className={cn('inline-flex h-9 items-center rounded-lg border border-aq-line bg-aq-raised p-0.5', className)}
    >
      {(
        [
          ['light', Sun, t.light],
          ['dark', Moon, t.dark],
        ] as const
      ).map(([key, Icon, label]) => {
        const on = value === key;
        return (
          <button
            key={key}
            type="button"
            aria-label={label}
            aria-pressed={mounted ? on : undefined}
            onClick={() => setTheme(key)}
            className={cn(
              'inline-flex size-8 items-center justify-center rounded-md transition-colors',
              on ? 'bg-aq-overlay text-aq-strong' : 'text-aq-muted hover:text-aq-strong',
            )}
          >
            <Icon className="size-4" aria-hidden="true" />
          </button>
        );
      })}
    </div>
  );
}
