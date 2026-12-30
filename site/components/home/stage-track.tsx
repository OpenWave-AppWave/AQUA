'use client';

import Link from 'next/link';
import { useId, useRef, useState, type KeyboardEvent, type ReactNode } from 'react';
import { ArrowLeft, ArrowRight, Repeat } from 'lucide-react';
import type { HomeContent } from '@/lib/home-content';
import { cn } from '@/lib/cn';

type Path = 'new' | 'existing';

/**
 * The path as AQUA itself counts it (skills/aqua/scripts/guide.py): six steps for a new project, four
 * for existing code, where Adapt stands in for Discover, Deploy and Init. Finalize follows without a
 * number: it is recommended after a few features, beside the path. Ids index the list of stages.
 */
const PATHS: Record<Path, number[]> = {
  new: [1, 2, 3, 4, 5, 6, 7],
  existing: [0, 4, 5, 6, 7],
};
const LOOP_STAGE = 6;
const LAST_STAGE = 7;
/** On neither path: Map, Figma, Tracker and Dashboard can be switched on at any point. */
const EXTRAS = [9, 8, 10, 11];
const isExtra = (n: number) => EXTRAS.includes(n);
/** Tab order: the new-project lane, Adapt as its alternative, the shared stages, then the extras. */
const DISPLAY_ORDER = [1, 2, 3, 0, 4, 5, 6, 7, ...EXTRAS];
const MOBILE_ORDER = [0, 1, 2, 3, 4, 5, 6, 7, ...EXTRAS];

/*
 * Track geometry, in the SVG's own units. Seven columns of 200; the new-project lane and the
 * shared stages sit on the upper line, Adapt on a lower lane that runs beside Discover, Deploy
 * and Init. Both lanes leave one start point and meet again at Toolkit, on smooth curves. The line
 * is dashed from Feature to Finalize, and the extras stand on their own dashed line below.
 * The SVG stretches to the width only (preserveAspectRatio none, non-scaling strokes), so the
 * y values are pixels and the HTML nodes can sit on them exactly.
 */
const VW = 1400;
const VH = 200;
const UY = 76;
const LY = 132;
const COL = (c: number) => 100 + c * 200;
const EXTRA_X = (i: number) => COL(3) + 120 + i * 160;
const X: Record<number, number> = {
  0: COL(1), 1: COL(0), 2: COL(1), 3: COL(2), 4: COL(3), 5: COL(4), 6: COL(5), 7: COL(6),
  ...Object.fromEntries(EXTRAS.map((n, i) => [n, EXTRA_X(i)])),
};
const JOIN = COL(3);
const LANE_NEW = `M 0 ${UY} L ${JOIN} ${UY}`;
const LANE_EXISTING = `M 0 ${UY} C 50 ${UY} 50 ${LY} 100 ${LY} L ${COL(2)} ${LY} C ${COL(2) + 100} ${LY} ${COL(2) + 100} ${UY} ${JOIN} ${UY}`;
const SHARED = `M ${JOIN} ${UY} L ${COL(5)} ${UY}`;
const BESIDE = `M ${COL(5)} ${UY} L ${COL(6)} ${UY}`;
const EXTRA_LINE = `M ${EXTRA_X(0)} ${LY} L ${EXTRA_X(EXTRAS.length - 1)} ${LY}`;
const pct = (x: number) => `${(x / VW) * 100}%`;


export function StageTrack({ t, intro }: { t: HomeContent['stages']; intro: ReactNode }) {
  const stages = t.list;
  const [path, setPath] = useState<Path>('new');
  const [active, setActive] = useState(1);
  const base = useId();
  const tabs = useRef<(HTMLButtonElement | null)[]>([]);
  const mobileTabs = useRef<(HTMLButtonElement | null)[]>([]);
  const radios = useRef<(HTMLButtonElement | null)[]>([]);

  const order = PATHS[path];
  const step = (n: number) => (order.includes(n) && n !== LAST_STAGE ? order.indexOf(n) + 1 : null);
  const row = isExtra(active) ? EXTRAS : order;
  const nextInRow: number | undefined = row[row.indexOf(active) + 1];
  const prevInRow: number | undefined = row[row.indexOf(active) - 1];

  /** Picking a stage on one of the two opening lanes also picks that lane's path. */
  function select(n: number) {
    if (n === 0) setPath('existing');
    else if (n <= 3) setPath('new');
    setActive(n);
  }

  function pickPath(p: Path) {
    setPath(p);
    setActive(PATHS[p][0]);
  }

  /**
   * Left and right follow the line the active tab stands on; up and down cross between the upper
   * line and the one below it (Adapt beside Discover to Init, the extras beside the rest).
   */
  function onKey(e: KeyboardEvent, list: (HTMLButtonElement | null)[]) {
    const i = row.indexOf(active);
    let next: number | null = null;
    if (e.key === 'ArrowRight') next = row[(i + 1) % row.length];
    if (e.key === 'ArrowLeft') next = row[(i - 1 + row.length) % row.length];
    if (e.key === 'ArrowDown') next = isExtra(active) ? row[(i + 1) % row.length] : active >= 1 && active <= 3 ? 0 : EXTRAS[0];
    if (e.key === 'ArrowUp') next = active === 0 ? 1 : isExtra(active) ? LOOP_STAGE : row[(i - 1 + row.length) % row.length];
    if (e.key === 'Home') next = row[0];
    if (e.key === 'End') next = row[row.length - 1];
    if (next === null) return;
    e.preventDefault();
    select(next);
    list[next]?.focus();
  }

  /** The path switch is a radio group: arrow keys move the choice, Tab leaves the group. */
  function onRadioKey(e: KeyboardEvent) {
    if (!['ArrowRight', 'ArrowLeft', 'ArrowDown', 'ArrowUp'].includes(e.key)) return;
    e.preventDefault();
    const p: Path = path === 'new' ? 'existing' : 'new';
    pickPath(p);
    radios.current[p === 'new' ? 0 : 1]?.focus();
  }

  const tabId = (n: number, m = '') => `${base}-tab${m}-${n}`;
  const panelId = (n: number) => `${base}-panel-${n}`;

  const done = (n: number) => order.includes(n) && order.indexOf(n) < order.indexOf(active);
  const need = (n: number) =>
    isExtra(n) ? t.optional : n === LAST_STAGE ? t.need.after : n === LOOP_STAGE ? t.need.core : n > 3 ? t.need.wait : t.need.required;

  const pathSwitch = (
    <div className="flex flex-col gap-2.5 lg:flex-row lg:items-center lg:justify-end lg:gap-4">
      <span id={`${base}-path`} className="shrink-0 text-[0.875rem] font-medium text-aq-muted">
        {t.pathLabel}
      </span>
      <div
        role="radiogroup"
        aria-labelledby={`${base}-path`}
        className="relative grid w-full grid-cols-2 rounded-full bg-aq-overlay p-1 lg:w-auto"
      >
        {/* One thumb slides under the chosen option. */}
        <span
          aria-hidden="true"
          className={cn(
            'absolute inset-y-1 left-1 w-[calc(50%-0.25rem)] rounded-full bg-aq-elevated shadow-[0_1px_2px_rgb(0_0_0/0.12),0_4px_12px_-6px_rgb(0_0_0/0.18)] transition-transform duration-300 ease-out-hard motion-reduce:transition-none',
            path === 'existing' && 'translate-x-full',
          )}
        />
        {(['new', 'existing'] as const).map((p, i) => (
          <button
            key={p}
            ref={(el) => {
              radios.current[i] = el;
            }}
            type="button"
            role="radio"
            aria-checked={path === p}
            tabIndex={path === p ? 0 : -1}
            onClick={() => pickPath(p)}
            onKeyDown={onRadioKey}
            className={cn(
              'relative min-h-11 rounded-full px-5 text-[0.875rem] font-medium whitespace-nowrap transition-colors',
              path === p ? 'text-aq-strong' : 'text-aq-muted hover:text-aq-strong',
            )}
          >
            {t.paths[p]}
          </button>
        ))}
      </div>
    </div>
  );

  return (
    <div>
      <div className="grid gap-8 md:grid-cols-12 md:items-end">
        <div className="min-w-0 md:col-span-7">{intro}</div>
        <div className="md:col-span-5">{pathSwitch}</div>
      </div>

      {/* Wide screens: two lanes that start together and meet at Toolkit. */}
      <div className="relative mt-14 hidden h-50 md:block">
        <svg
          aria-hidden="true"
          viewBox={`0 0 ${VW} ${VH}`}
          preserveAspectRatio="none"
          className="aq-flow-in pointer-events-none absolute inset-0 size-full overflow-visible"
          fill="none"
          strokeWidth={2}
          strokeLinecap="round"
        >
          <path d={LANE_NEW} stroke="var(--aq-line)" vectorEffect="non-scaling-stroke" />
          <path d={LANE_EXISTING} stroke="var(--aq-line)" vectorEffect="non-scaling-stroke" />
          <path d={SHARED} stroke="var(--aq-line)" vectorEffect="non-scaling-stroke" />
          <path d={BESIDE} stroke="var(--aq-strong)" strokeDasharray="4 6" vectorEffect="non-scaling-stroke" />
          <path d={EXTRA_LINE} stroke="var(--aq-line)" strokeDasharray="4 6" vectorEffect="non-scaling-stroke" />
        </svg>
        {/* The chosen route redraws from the start each time the path changes. */}
        <svg
          key={path}
          aria-hidden="true"
          viewBox={`0 0 ${VW} ${VH}`}
          preserveAspectRatio="none"
          className="aq-route pointer-events-none absolute inset-0 size-full overflow-visible"
          fill="none"
          strokeWidth={2}
          strokeLinecap="round"
        >
          <path d={path === 'new' ? LANE_NEW : LANE_EXISTING} stroke="var(--aq-strong)" vectorEffect="non-scaling-stroke" />
          <path d={SHARED} stroke="var(--aq-strong)" vectorEffect="non-scaling-stroke" />
        </svg>
        <span
          aria-hidden="true"
          className="absolute left-0 size-2 -translate-y-1/2 rounded-full bg-aq-strong"
          style={{ top: UY }}
        />
        <span
          aria-hidden="true"
          className="absolute -translate-x-1/2 text-xs whitespace-nowrap text-aq-muted"
          style={{ top: LY + 44, left: pct((EXTRA_X(0) + EXTRA_X(EXTRAS.length - 1)) / 2) }}
        >
          {t.optional}
        </span>

        <div role="tablist" aria-label={t.tablistLabel}>
          {DISPLAY_ORDER.map((n, k) => {
            const s = stages[n];
            const on = n === active;
            const inPath = order.includes(n) || isExtra(n);
            const lower = n === 0 || isExtra(n);
            const label = (
              <span className="flex flex-col items-center">
                {/* A stage without a number, or off the chosen path, keeps its lines empty, so the names stay level. */}
                {lower ? null : (
                  <span className={cn('h-4 text-xs tabular-nums transition-colors duration-300', on ? 'text-aq-strong' : 'text-aq-muted')}>
                    {step(n) ?? ''}
                  </span>
                )}
                <span
                  className={cn(
                    'inline-flex items-center gap-1 text-[0.8125rem] font-semibold tracking-[-0.01em] whitespace-nowrap transition-colors duration-300 lg:text-[0.9375rem]',
                    on && 'text-aq-strong',
                    !on && inPath && 'text-aq-body group-hover:text-aq-strong',
                    !on && !inPath && 'text-aq-muted group-hover:text-aq-body',
                  )}
                >
                  {s.name}
                  {n === LOOP_STAGE ? <Repeat className="size-3.5" role="img" aria-label={t.repeats} /> : null}
                </span>
                {isExtra(n) ? (
                  <span className="sr-only">, {t.optional}</span>
                ) : (
                  <span className="h-4 text-xs whitespace-nowrap text-aq-muted">{n === 0 ? t.replaces : inPath ? need(n) : ''}</span>
                )}
              </span>
            );
            const node = (
              <span aria-hidden="true" className="relative grid size-8 shrink-0 place-items-center">
                <span
                  className={cn(
                    'absolute inset-0 rounded-full bg-aq-strong/12 transition-transform duration-300 ease-out-hard',
                    on ? 'scale-100' : 'scale-0',
                  )}
                />
                <span
                  className={cn(
                    'relative rounded-full border-2 transition-[width,height,background-color,border-color] duration-300 ease-out-hard',
                    on && 'size-4.5 border-aq-strong bg-aq-strong',
                    !on && done(n) && 'size-3 border-aq-strong bg-aq-strong',
                    !on && !done(n) && inPath && 'size-3 border-aq-strong bg-aq-base group-hover:size-3.5',
                    !on && !inPath && 'size-3 border-aq-line bg-aq-base group-hover:border-aq-muted',
                  )}
                />
              </span>
            );
            return (
              <button
                key={n}
                ref={(el) => {
                  tabs.current[n] = el;
                }}
                id={tabId(n)}
                type="button"
                role="tab"
                aria-selected={on}
                aria-controls={panelId(n)}
                tabIndex={on ? 0 : -1}
                onClick={() => select(n)}
                onKeyDown={(e) => onKey(e, tabs.current)}
                className={cn(
                  'aq-node group absolute flex w-24 -translate-x-1/2 cursor-pointer flex-col items-center gap-1 rounded-xl px-1 text-center',
                  // Upper tabs hang from their node: the bottom edge sits 16px under the line, so the 32px node box centres on it.
                  !lower && '-translate-y-full',
                )}
                style={{ ['--i' as string]: k, left: pct(X[n]), top: lower ? LY - 16 : UY + 16 }}
              >
                {lower ? (
                  <>
                    {node}
                    {label}
                  </>
                ) : (
                  <>
                    {label}
                    {node}
                  </>
                )}
              </button>
            );
          })}
        </div>
      </div>

      {/*
        Narrow screens: a plain vertical stepper of the chosen path only. Switching path folds
        Discover, Deploy and Init into Adapt, or opens them out again.
      */}
      <p className="mt-3 text-[0.875rem] leading-relaxed text-aq-muted md:hidden">{t.pathNote[path]}</p>
      <div role="tablist" aria-label={t.tablistLabel} aria-orientation="vertical" className="mt-6 md:hidden">
        {MOBILE_ORDER.map((n) => {
          const s = stages[n];
          const on = n === active;
          const shown = order.includes(n) || isExtra(n);
          const num = step(n);
          return (
            <div
              key={n}
              inert={!shown}
              aria-hidden={shown ? undefined : true}
              className={cn(
                'grid transition-[grid-template-rows,opacity] duration-250 ease-out motion-reduce:transition-none',
                shown ? 'grid-rows-[1fr] opacity-100' : 'grid-rows-[0fr] opacity-0',
                n === EXTRAS[0] && 'mt-4',
              )}
            >
              <div className="relative min-h-0 overflow-hidden">
                {/* Each row of the path carries its piece of the line, so the line stays whole as rows fold away. */}
                {isExtra(n) ? null : (
                  <span
                    aria-hidden="true"
                    className={cn(
                      'absolute left-3.25 w-0.5 bg-aq-line',
                      n === order[0] ? 'top-6' : 'top-0',
                      n === order[0] || n === LAST_STAGE ? 'h-6' : 'h-12',
                    )}
                  />
                )}
                <button
                  ref={(el) => {
                    mobileTabs.current[n] = el;
                  }}
                  id={tabId(n, 'm')}
                  type="button"
                  role="tab"
                  aria-selected={on}
                  aria-controls={panelId(n)}
                  tabIndex={on ? 0 : -1}
                  onClick={() => select(n)}
                  onKeyDown={(e) => onKey(e, mobileTabs.current)}
                  className="relative flex h-12 w-full items-center gap-4 rounded-lg text-left"
                >
                  <span
                    aria-hidden="true"
                    className={cn(
                      'grid size-7 shrink-0 place-items-center rounded-full border text-xs font-medium tabular-nums transition-colors duration-300',
                      on && 'border-aq-strong bg-aq-strong text-aq-base',
                      !on && done(n) && 'border-aq-strong bg-aq-base text-aq-strong',
                      !on && !done(n) && 'border-aq-line bg-aq-base text-aq-muted',
                    )}
                  >
                    {num ?? '+'}
                  </span>
                  <span
                    className={cn(
                      'inline-flex items-center gap-1.5 text-base font-semibold tracking-[-0.01em] transition-colors duration-300',
                      on ? 'text-aq-strong' : 'text-aq-body',
                    )}
                  >
                    {s.name}
                    {n === LOOP_STAGE ? <Repeat className="size-4 shrink-0" role="img" aria-label={t.repeats} /> : null}
                    <span className="text-[0.8125rem] font-normal text-aq-muted">{need(n)}</span>
                  </span>
                </button>
              </div>
            </div>
          );
        })}
      </div>

      {/*
        Every panel is in the HTML; inactive ones are hidden, so crawlers and readers
        without JavaScript get all stages. They share one grid cell, so the height holds.
      */}
      <div className="mt-8 grid border-t border-aq-line pt-10 md:mt-6">
        {stages.map((stage) => {
          const n = stage.n;
          const isActive = n === active;
          const num = step(n);
          // What runs after a stage does not depend on the path picked above.
          const after = isExtra(n) ? undefined : (n === 0 ? PATHS.existing : PATHS.new).find((m) => m > n);
          const nextLine = n === LOOP_STAGE ? t.repeats : after === undefined ? null : stages[after].name;

          return (
            <div
              key={n}
              id={panelId(n)}
              role="tabpanel"
              aria-labelledby={tabId(n)}
              data-inactive={isActive ? undefined : ''}
              aria-hidden={isActive ? undefined : true}
              className="aq-panel col-start-1 row-start-1 grid content-start gap-8 md:grid-cols-12 lg:gap-10"
            >
              <div className="flex min-w-0 flex-col md:col-span-5 lg:col-span-4">
                <p className="font-mono text-[0.8125rem] text-aq-muted">{stage.skill}</p>
                <h3 className="mt-1.5 text-2xl font-semibold tracking-[-0.02em] text-aq-strong">
                  {num !== null ? `${num}. ` : ''}
                  {stage.name}
                </h3>
                {n === LOOP_STAGE ? (
                  <p className="mt-3 inline-flex w-fit items-center gap-1.5 rounded-full bg-aq-overlay px-3 py-1 text-[0.8125rem] font-medium text-aq-strong">
                    <Repeat className="size-3.5" aria-hidden="true" />
                    {t.repeats}
                  </p>
                ) : null}
                {n === LOOP_STAGE ? null : (
                  <p className="mt-3 inline-flex w-fit items-center rounded-full bg-aq-overlay px-3 py-1 text-[0.8125rem] font-medium text-aq-strong">
                    {need(n)}
                  </p>
                )}
                <p className="mt-3 max-w-[44ch] text-[1.0625rem] leading-relaxed text-aq-body">{stage.summary}</p>
                <Link
                  href={stage.href}
                  tabIndex={isActive ? undefined : -1}
                  className="mt-5 inline-block w-fit text-[0.9375rem] font-medium text-aq-strong underline decoration-aq-line decoration-2 underline-offset-[6px] transition-colors hover:decoration-aq-strong"
                >
                  {t.more}
                  <span className="sr-only">: {stage.name}</span>
                </Link>

                <div className="mt-8 flex flex-wrap items-center gap-2">
                  <StepButton
                    dir="prev"
                    label={t.previousStage}
                    name={prevInRow !== undefined ? stages[prevInRow].name : undefined}
                    tabIndex={isActive ? undefined : -1}
                    onClick={() => prevInRow !== undefined && setActive(prevInRow)}
                  />
                  <StepButton
                    dir="next"
                    label={t.nextStage}
                    name={nextInRow !== undefined ? stages[nextInRow].name : undefined}
                    tabIndex={isActive ? undefined : -1}
                    onClick={() => nextInRow !== undefined && setActive(nextInRow)}
                  />
                </div>
              </div>

              <div className="min-w-0 md:col-span-7 lg:col-span-8">
                <div className="grid gap-8 sm:grid-cols-2">
                  {stage.asks.length > 0 ? (
                    <div>
                      <h4 className="text-[0.8125rem] font-medium text-aq-muted">{t.asksLabel}</h4>
                      <ul className="mt-3 space-y-2.5">
                        {stage.asks.map((q) => (
                          <li key={q} className="text-[0.9375rem] leading-snug text-aq-strong">
                            {q}
                          </li>
                        ))}
                      </ul>
                    </div>
                  ) : null}
                  <div className={stage.asks.length > 0 ? '' : 'sm:col-span-2'}>
                    <h4 className="text-[0.8125rem] font-medium text-aq-muted">{t.givesLabel}</h4>
                    <ul className="mt-3 space-y-2.5">
                      {stage.gives.map((g) => (
                        <li key={g} className="text-[0.9375rem] leading-snug text-aq-body">
                          {g}
                        </li>
                      ))}
                    </ul>
                  </div>
                </div>
                <p className="mt-10 flex flex-wrap items-center gap-x-6 gap-y-1 font-mono text-[0.8125rem] text-aq-muted">
                  {isExtra(n) ? (
                    <span>
                      {t.turnOn} <span className="text-aq-strong">{stage.command}</span>
                    </span>
                  ) : n !== LOOP_STAGE ? (
                    <span>
                      <span aria-hidden="true" className="text-aq-pass">✓ </span>
                      .aqua/state.json <span className="text-aq-body">stages.{stage.skill.replace('aqua-', '')}: done</span>
                    </span>
                  ) : null}
                  {nextLine ? (
                    <span>
                      {t.next} <span aria-hidden="true">→</span> <span className="text-aq-strong">{nextLine}</span>
                    </span>
                  ) : n === LAST_STAGE ? (
                    <span>{t.last}</span>
                  ) : null}
                </p>
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}

function StepButton({
  dir,
  label,
  name,
  tabIndex,
  onClick,
}: {
  dir: 'prev' | 'next';
  label: string;
  name?: string;
  tabIndex?: number;
  onClick: () => void;
}) {
  const Icon = dir === 'prev' ? ArrowLeft : ArrowRight;
  return (
    <button
      type="button"
      disabled={!name}
      tabIndex={tabIndex}
      onClick={onClick}
      aria-label={name ? `${label}: ${name}` : label}
      className={cn(
        'inline-flex min-h-11 items-center gap-2 rounded-full bg-aq-tint px-4 text-[0.875rem] font-medium text-aq-strong transition-colors hover:bg-aq-overlay disabled:pointer-events-none disabled:opacity-40',
        dir === 'next' && 'flex-row-reverse',
      )}
    >
      <Icon className="size-4" aria-hidden="true" />
      <span>{name ?? label}</span>
    </button>
  );
}

