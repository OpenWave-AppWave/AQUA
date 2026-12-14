import type { BaseLayoutProps } from 'fumadocs-ui/layouts/shared';
import { OpenWaveLogo } from '@/components/openwave-logo';
import { localePath } from './i18n';
import { repoUrl } from './shared';

const labels = {
  en: { docs: 'Docs', adapt: 'Existing projects', stages: 'Stages', home: 'AQUA home' },
  pl: { docs: 'Dokumentacja', adapt: 'Istniejące projekty', stages: 'Etapy', home: 'AQUA, strona główna' },
} as const;

export function baseOptions(lang: string): BaseLayoutProps {
  const t = labels[lang as keyof typeof labels] ?? labels.en;

  return {
    nav: {
      title: (
        <>
          <span aria-hidden="true" className="inline-flex items-center gap-3">
            <OpenWaveLogo height={17} />
            <span className="h-5 w-px bg-aq-line" />
            <span className="text-[1rem] font-semibold tracking-[-0.01em] text-aq-strong">AQUA</span>
          </span>
          <span className="sr-only">{t.home}</span>
        </>
      ),
      url: localePath(lang, '/'),
    },
    githubUrl: repoUrl,
    links: [
      { text: t.docs, url: localePath(lang, '/docs'), active: 'nested-url' },
      { text: t.stages, url: localePath(lang, '/docs/stages'), active: 'nested-url' },
      { text: t.adapt, url: localePath(lang, '/docs/existing-project') },
    ],
  };
}
