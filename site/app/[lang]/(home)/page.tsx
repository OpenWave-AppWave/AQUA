import type { Metadata } from 'next';
import Link from 'next/link';
import type { ReactNode } from 'react';
import { notFound } from 'next/navigation';
import { InstallCommand } from '@/components/home/install-command';
import { StageWave } from '@/components/home/stage-wave';
import { AppWaveLogo } from '@/components/appwave-logo';
import { WaveMark } from '@/components/logo';
import { getHomeContent, type LoopStep } from '@/lib/home-content';
import { i18n, isLocale, localePath } from '@/lib/i18n';
import { appwaveUrl, installCommands, repoUrl, siteUrl } from '@/lib/shared';

export async function generateMetadata({ params }: PageProps<'/[lang]'>): Promise<Metadata> {
  const { lang } = await params;
  const t = getHomeContent(lang);
  const url = localePath(lang, '/');
  return {
    title: { absolute: t.meta.title },
    description: t.meta.description,
    alternates: {
      canonical: url,
      languages: Object.fromEntries([
        ...i18n.languages.map((l) => [l, localePath(l, '/')]),
        ['x-default', '/'],
      ]),
    },
    openGraph: {
      type: 'website',
      url,
      siteName: 'AQUA',
      title: t.meta.title,
      description: t.meta.description,
      locale: lang === 'pl' ? 'pl_PL' : 'en_US',
      images: [{ url: localePath(lang, "/og/home.png"), width: 1200, height: 630, alt: t.meta.title }],
    },
    twitter: { card: 'summary_large_image', images: [localePath(lang, "/og/home.png")] },
  };
}

function Section({
  id,
  title,
  lead,
  children,
}: {
  id: string;
  title: string;
  lead?: ReactNode;
  children: ReactNode;
}) {
  return (
    <section aria-labelledby={`${id}-title`} className="border-t border-aq-line">
      <div className="mx-auto grid max-w-6xl gap-10 px-5 py-20 sm:px-8 md:grid-cols-12 md:gap-8 md:py-24 lg:gap-10">
        <div className="min-w-0 md:col-span-5 lg:col-span-4">
          <div className="md:sticky md:top-24">
            <h2
              id={`${id}-title`}
              className="text-[clamp(1.75rem,3.2vw,2.5rem)] font-semibold leading-[1.08] tracking-[-0.03em] text-aq-strong md:whitespace-pre-line"
            >
              {title}
            </h2>
            {lead ? <p className="mt-4 max-w-[40ch] text-[1.0625rem] leading-relaxed text-aq-body">{lead}</p> : null}
          </div>
        </div>
        <div className="min-w-0 md:col-span-7 lg:col-span-8">{children}</div>
      </div>
    </section>
  );
}

function Steps({ steps, large }: { steps: LoopStep[]; large?: boolean }) {
  return (
    <ol className="relative mt-6">
      <span aria-hidden="true" className="absolute bottom-3 left-[11px] top-3 w-0.5 bg-aq-line" />
      {large ? (
        <span aria-hidden="true" className="aq-scroll-grow absolute bottom-3 left-[11px] top-3 w-0.5 bg-aq-strong" />
      ) : null}
      {steps.map((s, i) => (
        <li key={s.title} className="relative grid grid-cols-[24px_1fr] gap-4 pb-6 last:pb-0">
          <span className="relative z-10 mt-0.5 flex size-6 items-center justify-center rounded-full border-2 border-aq-strong bg-aq-base text-[0.6875rem] font-semibold tabular-nums text-aq-strong">
            {i + 1}
          </span>
          <div>
            <p className="font-semibold text-aq-strong">{s.title}</p>
            <p className="mt-0.5 text-[0.9375rem] leading-snug text-aq-body">{s.detail}</p>
          </div>
        </li>
      ))}
    </ol>
  );
}

export default async function HomePage({ params }: PageProps<'/[lang]'>) {
  const { lang } = await params;
  if (!isLocale(lang)) notFound();
  const t = getHomeContent(lang);
  const otherLang = lang === 'pl' ? 'en' : 'pl';

  const jsonLd = {
    '@context': 'https://schema.org',
    '@graph': [
      {
        '@type': 'SoftwareApplication',
        name: 'AQUA',
        alternateName: 'AI-powered Quality & Unified Application Engineering',
        applicationCategory: 'DeveloperApplication',
        operatingSystem: 'macOS, Linux, Windows',
        description: t.meta.description,
        url: `${siteUrl}${localePath(lang, '/')}`,
        downloadUrl: repoUrl,
        softwareHelp: `${siteUrl}${localePath(lang, '/docs')}`,
        license: 'https://opensource.org/license/mit',
        isAccessibleForFree: true,
        offers: { '@type': 'Offer', price: '0', priceCurrency: 'USD' },
        inLanguage: lang,
        author: [
          { '@type': 'Person', name: 'Mateusz Cieśliński', url: 'https://github.com/PyMati' },
          { '@type': 'Person', name: 'Antoni Łubisz', url: 'https://github.com/lubisz03' },
        ],
        publisher: { '@type': 'Organization', name: 'AppWave', url: appwaveUrl },
      },
      {
        '@type': 'WebSite',
        name: 'AQUA',
        url: siteUrl,
        inLanguage: ['en', 'pl'],
      },
    ],
  };

  return (
    <div className="flex flex-1 flex-col bg-aq-base">
      <script
        type="application/ld+json"
        dangerouslySetInnerHTML={{ __html: JSON.stringify(jsonLd).replace(/</g, '\\u003c') }}
      />

      <main id="content" tabIndex={-1} className="flex flex-1 flex-col outline-none">

        {/* Hero: the promise, the install, and the stages on the wave */}
        <section aria-labelledby="hero-title" className="relative">
          <div className="mx-auto max-w-6xl px-5 pt-12 sm:px-8 md:pt-16">
            <h1
              id="hero-title"
              className="max-w-[22ch] text-[clamp(2.5rem,6.2vw,4.75rem)] font-semibold leading-[0.98] tracking-[-0.045em] text-aq-strong"
            >
              {t.hero.title}
            </h1>
            <p className="mt-6 max-w-[62ch] text-[clamp(1.0625rem,1.5vw,1.1875rem)] leading-relaxed text-aq-body">
              {t.hero.lead}
            </p>

            <div className="mt-8 flex flex-col gap-6 lg:flex-row lg:items-end lg:gap-10">
              <InstallCommand
                commands={installCommands}
                label={t.hero.commandsLabel}
                copy={t.hero.copy}
                copied={t.hero.copied}
                copyFailed={t.hero.copyFailed}
              />
              <div className="flex flex-col gap-3">
                <p className="text-[0.9375rem] text-aq-muted">{t.hero.then}</p>
                <div className="flex flex-wrap items-center gap-x-6 gap-y-3">
                  <Link
                    href={localePath(lang, '/docs')}
                    className="inline-flex h-11 items-center rounded-full bg-aq-strong px-6 text-[0.9375rem] font-semibold text-aq-base transition-opacity hover:opacity-90"
                  >
                    {t.hero.docs}
                  </Link>
                  <a
                    href={repoUrl}
                    className="text-[0.9375rem] font-medium text-aq-strong underline decoration-aq-line decoration-2 underline-offset-[6px] transition-colors hover:decoration-aq-strong"
                  >
                    {t.hero.github}
                  </a>
                </div>
              </div>
            </div>
          </div>

          <div className="mx-auto max-w-6xl px-5 pb-20 pt-12 sm:px-8 md:pb-28 md:pt-14">
            <StageWave
              stages={t.stages.list}
              asksLabel={t.stages.asksLabel}
              givesLabel={t.stages.givesLabel}
              more={t.stages.more}
              tablistLabel={t.stages.tablistLabel}
              intro={
                <>
                  <h2
                    id="stages-title"
                    className="text-[clamp(1.75rem,3.2vw,2.5rem)] font-semibold leading-[1.08] tracking-[-0.03em] text-aq-strong"
                  >
                    {t.stages.title}
                  </h2>
                  <p className="mt-4 max-w-[40ch] text-[1.0625rem] leading-relaxed text-aq-body">{t.stages.lead}</p>
                </>
              }
            />
          </div>
        </section>

        {/* Three doors */}
        <Section id="doors" title={t.doors.title}>
          <ul className="divide-y divide-aq-line border-y border-aq-line">
            {t.doors.items.map((door) => (
              <li key={door.title} className="grid gap-3 py-7 sm:grid-cols-[1fr_auto] sm:items-start sm:gap-8">
                <div>
                  <h3 className="text-lg font-semibold tracking-[-0.01em] text-aq-strong">{door.title}</h3>
                  <p className="mt-1.5 max-w-[52ch] text-[0.9375rem] leading-relaxed text-aq-body">{door.body}</p>
                  <code className="mt-4 inline-block rounded-lg border border-aq-line bg-aq-raised px-3 py-1.5 font-mono text-[0.8125rem] text-aq-strong">
                    {door.command}
                  </code>
                </div>
                <Link
                  href={door.href}
                  className="text-[0.9375rem] font-medium text-aq-strong underline decoration-aq-line decoration-2 underline-offset-[6px] transition-colors hover:decoration-aq-strong sm:mt-1"
                >
                  {door.link}
                </Link>
              </li>
            ))}
          </ul>
        </Section>

        {/* Feature loop */}
        <Section id="loop" title={t.loop.title} lead={t.loop.lead}>
          <div className="grid gap-12 lg:grid-cols-[minmax(0,5fr)_minmax(0,7fr)] lg:gap-14">
            <div>
              <h3 className="text-xl font-semibold tracking-[-0.015em] text-aq-strong">{t.loop.small.title}</h3>
              <p className="mt-1.5 text-[0.9375rem] leading-relaxed text-aq-muted">{t.loop.small.when}</p>
              <Steps steps={t.loop.small.steps} />
            </div>
            <div>
              <h3 className="text-xl font-semibold tracking-[-0.015em] text-aq-strong">{t.loop.large.title}</h3>
              <p className="mt-1.5 text-[0.9375rem] leading-relaxed text-aq-muted">{t.loop.large.when}</p>
              <Steps steps={t.loop.large.steps} large />
            </div>
          </div>
          <div className="mt-12 flex flex-col gap-4 rounded-2xl border border-aq-line bg-aq-raised p-6 sm:flex-row sm:items-center sm:justify-between">
            <p className="max-w-[58ch] text-[0.9375rem] leading-relaxed text-aq-body">{t.loop.cadence}</p>
            <Link
              href={localePath(lang, '/docs/concepts/feature-loop')}
              className="shrink-0 text-[0.9375rem] font-medium text-aq-strong underline decoration-aq-line decoration-2 underline-offset-[6px] transition-colors hover:decoration-aq-strong"
            >
              {t.loop.link}
            </Link>
          </div>
        </Section>

        {/* Adapt */}
        <Section id="adapt" title={t.adapt.title} lead={t.adapt.lead}>
          <dl className="grid gap-x-10 gap-y-8 sm:grid-cols-2">
            {t.adapt.points.map((p) => (
              <div key={p.title}>
                <dt className="font-semibold text-aq-strong">{p.title}</dt>
                <dd className="mt-1.5 text-[0.9375rem] leading-relaxed text-aq-body">{p.body}</dd>
              </div>
            ))}
          </dl>

          <figure className="mt-12">
            <figcaption className="mb-3 text-[0.8125rem] text-aq-muted">{t.adapt.terminalLabel}</figcaption>
            <div className="overflow-x-auto rounded-2xl border border-aq-line bg-aq-raised">
              <div className="p-5 font-mono text-[0.75rem] leading-6 sm:p-6 sm:text-[0.8125rem] sm:leading-7">
                <p className="text-aq-strong">{t.adapt.terminal.heading}</p>
                <ul className="mt-2">
                  {t.adapt.terminal.rows.map((r) => (
                    <li key={r.name} className="grid grid-cols-[1rem_5.5rem_minmax(0,1fr)] gap-2 sm:grid-cols-[1.25rem_6.5rem_minmax(0,1fr)]">
                      <span className={r.state === 'pass' ? 'text-aq-pass' : 'text-aq-muted'}>
                        <span aria-hidden="true">{r.state === 'pass' ? '✓' : '•'}</span>
                        {r.state === 'pass' ? <span className="sr-only">{t.adapt.terminal.passed}</span> : null}
                      </span>
                      <span className="text-aq-strong">{r.name}</span>
                      <span className="text-aq-muted">
                        {r.cmd}
                        {r.note ? <span className="block text-aq-body sm:ml-3 sm:inline">{r.note}</span> : null}
                      </span>
                    </li>
                  ))}
                </ul>
                <p className="mt-3 break-words text-aq-muted">{t.adapt.terminal.blank}</p>
                <p className="text-aq-muted">{t.adapt.terminal.branch}</p>
                <p className="mt-3 text-aq-strong">{t.adapt.terminal.question}</p>
                <ul className="mt-1 flex flex-wrap gap-x-6">
                  {t.adapt.terminal.options.map((o, i) => (
                    <li key={o} className={i === 1 ? 'text-aq-strong' : 'text-aq-muted'}>
                      <span aria-hidden="true">{i === 1 ? '(•) ' : '( ) '}</span>
                      {o}
                      {i === 1 ? <span className="sr-only"> {t.adapt.terminal.selected}</span> : null}
                    </li>
                  ))}
                </ul>
              </div>
            </div>
          </figure>

          <Link
            href={localePath(lang, '/docs/existing-project')}
            className="mt-8 inline-block text-[0.9375rem] font-medium text-aq-strong underline decoration-aq-line decoration-2 underline-offset-[6px] transition-colors hover:decoration-aq-strong"
          >
            {t.adapt.link}
          </Link>
        </Section>

        {/* Limits */}
        <Section id="limits" title={t.limits.title} lead={t.limits.lead}>
          <ul className="divide-y divide-aq-line border-y border-aq-line">
            {t.limits.items.map((item) => (
              <li key={item} className="py-5 text-[1.0625rem] leading-relaxed text-aq-strong">
                {item}
              </li>
            ))}
          </ul>
        </Section>

        {/* Built on */}
        <Section id="built-on" title={t.builtOn.title} lead={t.builtOn.lead}>
          <ul className="divide-y divide-aq-line border-y border-aq-line">
            {t.builtOn.items.map((tool) => (
              <li key={tool.name}>
                <a
                  href={tool.href}
                  className="group grid gap-1 py-5 sm:grid-cols-[14rem_1fr] sm:items-baseline sm:gap-6"
                >
                  <span className="font-semibold text-aq-strong underline decoration-aq-line decoration-2 underline-offset-[6px] transition-colors group-hover:decoration-aq-strong">
                    {tool.name}
                  </span>
                  <span className="text-[0.9375rem] leading-snug text-aq-body">{tool.role}</span>
                </a>
              </li>
            ))}
          </ul>
        </Section>

        {/* FAQ */}
        <Section id="faq" title={t.faq.title}>
          <div className="divide-y divide-aq-line border-y border-aq-line">
            {t.faq.items.map((item) => (
              <details key={item.q} className="group py-1">
                <summary className="flex cursor-pointer list-none items-center justify-between gap-6 py-4 text-[1.0625rem] font-semibold text-aq-strong [&::-webkit-details-marker]:hidden">
                  {item.q}
                  <span
                    aria-hidden="true"
                    className="relative size-3.5 shrink-0 before:absolute before:left-0 before:top-1/2 before:h-0.5 before:w-full before:-translate-y-1/2 before:bg-current after:absolute after:left-1/2 after:top-0 after:h-full after:w-0.5 after:-translate-x-1/2 after:bg-current after:transition-transform group-open:after:scale-y-0"
                  />
                </summary>
                <p className="max-w-[64ch] pb-5 text-[0.9375rem] leading-relaxed text-aq-body">{item.a}</p>
              </details>
            ))}
          </div>
        </Section>

        {/* Final call */}
        <section aria-labelledby="final-title" className="border-t border-aq-line">
          <div className="mx-auto flex max-w-6xl flex-col items-start gap-8 px-5 py-20 sm:px-8 md:py-28">
            <WaveMark className="h-4 w-16 text-aq-strong" />
            <h2
              id="final-title"
              className="max-w-[18ch] text-[clamp(2rem,4.4vw,3.5rem)] font-semibold leading-[1.02] tracking-[-0.04em] text-aq-strong"
            >
              {t.final.title}
            </h2>
            <p className="text-[1.0625rem] text-aq-body">{t.final.lead}</p>
            <div className="flex w-full flex-col gap-6 lg:flex-row lg:items-center">
              <InstallCommand
                commands={installCommands}
                label={t.hero.commandsLabel}
                copy={t.hero.copy}
                copied={t.hero.copied}
                copyFailed={t.hero.copyFailed}
              />
              <Link
                href={localePath(lang, '/docs')}
                className="inline-flex h-11 w-fit items-center rounded-full bg-aq-strong px-6 text-[0.9375rem] font-semibold text-aq-base transition-opacity hover:opacity-90"
              >
                {t.final.docs}
              </Link>
            </div>
          </div>
        </section>
      </main>

      <footer className="border-t border-aq-line">
        <div className="mx-auto flex max-w-6xl flex-col gap-6 px-5 py-10 text-[0.875rem] text-aq-muted sm:flex-row sm:items-center sm:justify-between sm:px-8">
          <a href={appwaveUrl} className="inline-flex items-center gap-3 text-aq-muted transition-colors hover:text-aq-strong">
            <span>{t.footer.madeBy}</span>
            <AppWaveLogo className="h-6 w-auto text-aq-strong" />
          </a>
          <nav aria-label={t.footer.navLabel} className="-my-3 flex flex-wrap gap-x-6 [&>a]:inline-flex [&>a]:min-h-11 [&>a]:items-center">
            <Link href={localePath(lang, '/docs')} className="hover:text-aq-strong">
              {t.footer.docs}
            </Link>
            <a href={repoUrl} className="hover:text-aq-strong">
              {t.footer.source}
            </a>
            <a href={`${repoUrl}/blob/main/LICENSE`} className="hover:text-aq-strong">
              {t.footer.license}
            </a>
            <a href="/llms.txt" className="hover:text-aq-strong">
              {t.footer.llms}
            </a>
            <Link href={localePath(otherLang, '/')} hrefLang={otherLang} lang={otherLang} className="hover:text-aq-strong">
              {t.footer.language}
            </Link>
          </nav>
        </div>
      </footer>
    </div>
  );
}
