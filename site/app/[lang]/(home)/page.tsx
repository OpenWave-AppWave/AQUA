import type { Metadata } from 'next';
import Link from 'next/link';
import type { ReactNode } from 'react';
import { notFound } from 'next/navigation';
import { ArrowRight, Heart, Repeat } from 'lucide-react';
import { DemoVideo } from '@/components/home/demo-video';
import { HeroTitle } from '@/components/home/hero-title';
import { InstallSteps } from '@/components/home/install-command';
import { RunOnView, StageTrack } from '@/components/home/stage-track';
import { AppWaveLogo } from '@/components/appwave-logo';
import { GitHubIcon } from '@/components/icons';
import { LocaleSwitch } from '@/components/locale-switch';
import { OpenWaveLogo } from '@/components/openwave-logo';
import { demo } from '@/lib/demo';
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
  stacked,
  band,
  children,
}: {
  id: string;
  title: string;
  lead?: ReactNode;
  /** Title and lead share one row; the content gets the full width below them. */
  stacked?: boolean;
  /** Sits on the elevated band, so the section change shows without a rule. */
  band?: boolean;
  children: ReactNode;
}) {
  const heading = (
    <h2
      id={`${id}-title`}
      className="text-[clamp(1.75rem,3.2vw,2.5rem)] font-semibold leading-[1.08] tracking-[-0.03em] text-aq-strong md:whitespace-pre-line"
    >
      {title}
    </h2>
  );
  return (
    <section aria-labelledby={`${id}-title`} className={band ? 'aq-band' : undefined}>
      <div className="mx-auto max-w-6xl px-5 sm:px-8">
        {stacked ? (
          <div className="py-16 md:py-24">
            <div className="grid gap-4 md:grid-cols-12 md:items-end md:gap-8 lg:gap-10">
              <div className="min-w-0 md:col-span-5 lg:col-span-4">{heading}</div>
              {lead ? (
                <p className="max-w-[60ch] text-[1.125rem] leading-relaxed text-aq-body md:col-span-7 lg:col-span-8">{lead}</p>
              ) : null}
            </div>
            <div className="mt-10 md:mt-12">{children}</div>
          </div>
        ) : (
          <div className="grid gap-10 py-16 md:grid-cols-12 md:gap-8 md:py-24 lg:gap-10">
            <div className="min-w-0 md:col-span-5 lg:col-span-4">
              <div className="md:sticky md:top-24">
                {heading}
                {lead ? <p className="mt-4 max-w-[40ch] text-[1.125rem] leading-relaxed text-aq-body">{lead}</p> : null}
              </div>
            </div>
            <div className="min-w-0 md:col-span-7 lg:col-span-8">{children}</div>
          </div>
        )}
      </div>
    </section>
  );
}

const primaryButton =
  'inline-flex h-11 items-center justify-center rounded-full bg-aq-strong px-6 text-[0.9375rem] font-semibold text-aq-base transition-opacity hover:opacity-90';
const secondaryButton =
  'inline-flex h-11 items-center justify-center gap-2 rounded-full bg-aq-overlay px-5 text-[0.9375rem] font-semibold text-aq-strong transition-colors hover:bg-aq-elevated';
const footerLink = 'inline-flex min-h-10 items-center text-aq-body transition-colors hover:text-aq-strong';

/**
 * One path of the feature loop as a rail, in the stage track's language: a thin line and open
 * dots. On wide screens the rails run across a shared seven-step grid, so the short path looks
 * short; on narrow screens they turn vertical.
 */
function Rail({ steps, duration }: { steps: LoopStep[]; duration: number }) {
  return (
    <ol
      className="relative grid gap-y-6 lg:grid-cols-7 lg:gap-x-6"
      style={{ ['--rail-dur' as string]: `${duration}s`, ['--rail-segs' as string]: steps.length - 1 }}
    >
      {/* A light runs the rail once when it comes into view; wide screens only. */}
      <span aria-hidden="true" className="aq-rail-track pointer-events-none absolute hidden lg:block">
        <span className="aq-rail-dot" />
      </span>
      {steps.map((s, i) => (
        <li key={s.title} className="relative pl-8 lg:pl-0 lg:pt-8" style={{ ['--i' as string]: i }}>
          {i < steps.length - 1 ? (
            <span
              aria-hidden="true"
              className="absolute -bottom-6 left-1.25 top-5 w-0.5 rounded-full bg-aq-strong/25 lg:-right-5 lg:bottom-auto lg:left-4 lg:top-1.25 lg:h-0.5 lg:w-auto"
            />
          ) : null}
          <span aria-hidden="true" className="aq-rail-node absolute left-0 top-1.5 size-3 rounded-full border-2 border-aq-strong bg-aq-base lg:top-0" />
          <p className="text-xs tabular-nums text-aq-muted">{i + 1}</p>
          <p className="text-[1.0625rem] font-semibold tracking-[-0.01em] text-aq-strong">{s.title}</p>
          <p className="mt-1 max-w-[48ch] text-[0.875rem] leading-relaxed text-aq-muted">{s.detail}</p>
        </li>
      ))}
    </ol>
  );
}

export default async function HomePage({ params }: PageProps<'/[lang]'>) {
  const { lang } = await params;
  if (!isLocale(lang)) notFound();
  const t = getHomeContent(lang);
  const installSteps = [
    { label: t.hero.commandsLabel, commands: installCommands },
    { label: t.hero.start, commands: ['/aqua'] },
  ];

  const transcript = demo.transcript(lang);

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
        '@type': 'VideoObject',
        name: t.hero.demo.name,
        description: t.hero.demo.caption,
        thumbnailUrl: `${siteUrl}${demo.base(lang)}/aqua-demo-poster.webp`,
        contentUrl: `${siteUrl}${demo.base(lang)}/aqua-demo-1080p.mp4`,
        uploadDate: demo.uploadDate,
        duration: demo.duration,
        inLanguage: lang,
        transcript,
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

        {/* Hero: the promise, the install, and the stages */}
        <section aria-labelledby="hero-title" className="relative isolate">
          <div aria-hidden="true" className="aq-hero-glow pointer-events-none absolute inset-x-0 top-0 -z-10 h-160" />
          <div className="mx-auto max-w-6xl px-5 pt-12 sm:px-8 md:pt-16">
            <HeroTitle
              id="hero-title"
              title={t.hero.title}
              className="max-w-[22ch] text-[clamp(2.5rem,6.2vw,4.75rem)] font-semibold leading-[0.98] tracking-[-0.045em] text-aq-strong"
            />
            <div className="mt-8 grid gap-10 lg:grid-cols-2 lg:items-start lg:gap-14">
              <div>
                <p className="max-w-[56ch] text-[clamp(1.0625rem,1.5vw,1.1875rem)] leading-relaxed text-aq-body">
                  {t.hero.lead}
                </p>
                <div className="mt-8 flex flex-wrap items-center gap-3">
                  <Link href={localePath(lang, '/docs')} className={primaryButton}>
                    {t.hero.docs}
                  </Link>
                  <a href={repoUrl} className={secondaryButton}>
                    <GitHubIcon className="size-4" />
                    {t.hero.github}
                  </a>
                </div>
              </div>
              <InstallSteps steps={installSteps} copy={t.hero.copy} copied={t.hero.copied} copyFailed={t.hero.copyFailed} />
            </div>
            <div className="mt-14 md:mt-16">
              <DemoVideo
                base={demo.base(lang)}
                caption={t.hero.demo.caption}
                transcriptLabel={t.hero.demo.transcript}
                transcript={transcript}
                play={t.hero.demo.play}
                pause={t.hero.demo.pause}
              />
            </div>
          </div>
        </section>

        {/* Stages, on the elevated band */}
        <section aria-labelledby="stages-title" className="aq-band mt-16 md:mt-24">
          <div className="mx-auto max-w-6xl px-5 py-16 sm:px-8 md:py-24">
            <StageTrack
              t={t.stages}
              intro={
                <>
                  <h2
                    id="stages-title"
                    className="text-[clamp(1.75rem,3.2vw,2.5rem)] font-semibold leading-[1.08] tracking-[-0.03em] text-aq-strong"
                  >
                    {t.stages.title}
                  </h2>
                  <p className="mt-4 max-w-[52ch] text-[1.125rem] leading-relaxed text-aq-body">{t.stages.lead}</p>
                </>
              }
            />
          </div>
        </section>

        {/* Three doors */}
        <Section id="doors" title={t.doors.title} stacked>
          <ul className="border-b border-aq-line">
            {t.doors.items.map((door) => (
              <li key={door.title} className="border-t border-aq-line">
                <Link
                  href={door.href}
                  className="group grid gap-x-10 gap-y-3 py-8 md:grid-cols-[minmax(0,1fr)_auto] md:items-center md:py-10"
                >
                  <span className="min-w-0">
                    <span className="block text-[clamp(1.5rem,2.6vw,2rem)] font-semibold leading-tight tracking-tight text-aq-body transition-colors duration-200 group-hover:text-aq-strong">
                      {door.title}
                    </span>
                    <span className="mt-2 block max-w-[60ch] text-[1rem] leading-relaxed text-aq-muted transition-colors duration-200 group-hover:text-aq-body">
                      {door.body}
                    </span>
                  </span>
                  <span className="flex items-center justify-between gap-6 md:justify-end">
                    <span className="font-mono text-[0.875rem] text-aq-body">
                      <span aria-hidden="true" className="select-none text-aq-muted">&gt; </span>
                      {door.command}
                    </span>
                    <span className="inline-flex items-center gap-2 text-[0.875rem] font-medium text-aq-muted transition-colors duration-200 group-hover:text-aq-strong">
                      {door.link}
                      <ArrowRight
                        className="size-4 transition-transform duration-300 ease-out-hard group-hover:translate-x-1 motion-reduce:transition-none"
                        aria-hidden="true"
                      />
                    </span>
                  </span>
                </Link>
              </li>
            ))}
          </ul>
        </Section>

        {/* Feature loop */}
        <Section id="loop" title={t.loop.title} lead={t.loop.lead} stacked>
          <RunOnView className="space-y-16">
            {[t.loop.small, t.loop.large].map((p, k) => (
              <div key={p.title}>
                <div className="flex flex-col gap-x-4 gap-y-1 sm:flex-row sm:items-baseline">
                  <h3 className="text-xl font-semibold tracking-[-0.015em] text-aq-strong">{p.title}</h3>
                  <p className="text-[0.9375rem] leading-relaxed text-aq-muted">{p.when}</p>
                </div>
                <div className="mt-8">
                  <Rail steps={p.steps} duration={k === 0 ? 0.9 : 2.6} />
                </div>
              </div>
            ))}
          </RunOnView>
          <div className="mt-12 grid lg:grid-cols-7 lg:gap-x-6">
            <div className="flex gap-3 lg:col-span-3 lg:col-start-5">
              <Repeat className="mt-1 size-4 shrink-0 text-aq-muted" aria-hidden="true" />
              <div>
                <p className="max-w-[56ch] text-[0.9375rem] leading-relaxed text-aq-body">{t.loop.cadence}</p>
                <Link
                  href={localePath(lang, '/docs/concepts/feature-loop')}
                  className="mt-2 inline-flex min-h-11 items-center text-[0.9375rem] font-medium text-aq-strong underline decoration-aq-line decoration-2 underline-offset-[6px] transition-colors hover:decoration-aq-strong"
                >
                  {t.loop.link}
                </Link>
              </div>
            </div>
          </div>
        </Section>

        {/* Adapt */}
        <Section id="adapt" title={t.adapt.title} lead={t.adapt.lead} band>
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
            <div className="aq-surface overflow-x-auto">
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
                <p className="mt-3 wrap-break-word text-aq-muted">{t.adapt.terminal.blank}</p>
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
        <section aria-labelledby="final-title">
          <div className="mx-auto max-w-6xl px-5 pb-20 pt-8 sm:px-8 md:pb-28">
            <div className="relative isolate">
              <div aria-hidden="true" className="aq-final-glow pointer-events-none absolute inset-x-0 -bottom-16 top-1/3 -z-10" />
              <div className="mx-auto flex max-w-2xl flex-col items-center text-center">
                <h2
                  id="final-title"
                  className="max-w-[16ch] text-[clamp(2.25rem,5.4vw,4.25rem)] font-semibold leading-none tracking-[-0.045em] text-aq-strong"
                >
                  {t.final.title}
                </h2>
                <p className="mt-5 text-[1.125rem] text-aq-body">{t.final.lead}</p>
                <InstallSteps
                  steps={installSteps}
                  copy={t.hero.copy}
                  copied={t.hero.copied}
                  copyFailed={t.hero.copyFailed}
                  className="mt-10 text-left"
                />
                <div className="mt-8 flex flex-wrap justify-center gap-3">
                  <Link href={localePath(lang, '/docs')} className={primaryButton}>
                    {t.final.docs}
                  </Link>
                  <a href={repoUrl} className={secondaryButton}>
                    <GitHubIcon className="size-4" />
                    {t.final.github}
                  </a>
                </div>
              </div>
            </div>
          </div>
        </section>
      </main>

      <footer className="border-t border-aq-line text-[0.9375rem]">
        <div className="mx-auto grid max-w-6xl gap-12 px-5 py-14 sm:px-8 md:grid-cols-12 md:gap-8">
          <div className="md:col-span-6">
            <Link href={localePath(lang, '/')} className="inline-flex min-h-10 items-center gap-3">
              <OpenWaveLogo height={17} />
              <span aria-hidden="true" className="h-5 w-px bg-aq-line" />
              <span className="font-semibold tracking-[-0.01em] text-aq-strong">AQUA</span>
            </Link>
            <p className="mt-3 max-w-[36ch] text-aq-muted">{t.footer.tagline}</p>
            <LocaleSwitch lang={lang} className="mt-6" />
          </div>
          <nav aria-label={t.footer.navLabel} className="grid grid-cols-2 gap-8 md:col-span-6">
            <div>
              <h2 className="text-[0.8125rem] font-medium text-aq-muted">{t.footer.docsTitle}</h2>
              <ul className="mt-3">
                <li>
                  <Link href={localePath(lang, '/docs')} className={footerLink}>
                    {t.footer.docs}
                  </Link>
                </li>
                <li>
                  <Link href={localePath(lang, '/docs/stages')} className={footerLink}>
                    {t.footer.stages}
                  </Link>
                </li>
                <li>
                  <Link href={localePath(lang, '/docs/existing-project')} className={footerLink}>
                    {t.footer.existing}
                  </Link>
                </li>
              </ul>
            </div>
            <div>
              <h2 className="text-[0.8125rem] font-medium text-aq-muted">{t.footer.projectTitle}</h2>
              <ul className="mt-3">
                <li>
                  <a href={repoUrl} className={footerLink}>
                    {t.footer.source}
                  </a>
                </li>
                <li>
                  <a href={`${repoUrl}/blob/main/LICENSE`} className={footerLink}>
                    {t.footer.license}
                  </a>
                </li>
                <li>
                  <a href="/llms.txt" className={footerLink}>
                    {t.footer.llms}
                  </a>
                </li>
              </ul>
            </div>
          </nav>
        </div>
        <div className="border-t border-aq-line">
          <div className="mx-auto flex max-w-6xl justify-center px-5 py-5 sm:px-8">
            <a
              href={appwaveUrl}
              className="group inline-flex min-h-10 items-center gap-2.5 text-[0.8125rem] text-aq-muted transition-colors hover:text-aq-strong"
            >
              <span>
                {t.footer.madeWith}{' '}
                <Heart className="inline size-3.5 -translate-y-px fill-current" role="img" aria-label={t.footer.love} />{' '}
                {t.footer.by}
              </span>
              <AppWaveLogo className="h-4 w-auto text-[#0c0c0c] opacity-80 transition-opacity group-hover:opacity-100 dark:text-white" />
            </a>
          </div>
        </div>
      </footer>
    </div>
  );
}
