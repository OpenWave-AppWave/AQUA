import { GitHubIcon } from '@/components/icons';
import { LocaleSwitch } from '@/components/locale-switch';
import { ThemeToggle } from '@/components/theme-toggle';
import { repoUrl } from '@/lib/shared';

/** One row under the docs sidebar: source, language, theme. Replaces Fumadocs' stacked controls. */
export function DocsSidebarFooter({ lang }: { lang: string }) {
  return (
    <div className="flex items-center gap-2 pt-2">
      <a
        href={repoUrl}
        aria-label="GitHub"
        className="inline-flex size-9 shrink-0 items-center justify-center rounded-lg border border-aq-line bg-aq-raised text-aq-muted transition-colors hover:text-aq-strong"
      >
        <GitHubIcon className="size-4" />
      </a>
      <LocaleSwitch lang={lang} className="flex-1" />
      <ThemeToggle lang={lang} />
    </div>
  );
}
