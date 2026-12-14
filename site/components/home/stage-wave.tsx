'use client';

import Link from 'next/link';
import { useId, useRef, useState, type KeyboardEvent, type ReactNode } from 'react';
import type { Stage } from '@/lib/home-content';

const W = 1200;
const H = 150;
const TOP = 42;
const BOTTOM = 108;
const STEP = 150;

function nodeX(i: number) {
  return 75 + i * STEP;
}

function nodeY(i: number) {
  return i % 2 === 0 ? TOP : BOTTOM;
}

/** A sine through every stage: crests and troughs sit exactly on the nodes. */
function wavePath(count: number) {
  let d = `M ${nodeX(-1)} ${nodeY(-1)}`;
  for (let i = 0; i <= count; i++) {
    const x0 = nodeX(i - 1);
    const x1 = nodeX(i);
    const mid = (x0 + x1) / 2;
    d += ` C ${mid} ${nodeY(i - 1)} ${mid} ${nodeY(i)} ${x1} ${nodeY(i)}`;
  }
  return d;
}

export function StageWave({
  stages,
  asksLabel,
  givesLabel,
  more,
  tablistLabel,
  intro,
}: {
  intro?: ReactNode;
  stages: Stage[];
  asksLabel: string;
  givesLabel: string;
  more: string;
  tablistLabel: string;
}) {
  const [active, setActive] = useState(1);
  const [hovered, setHovered] = useState<number | null>(null);
  const base = useId();
  const tabs = useRef<(HTMLButtonElement | null)[]>([]);
  const mobileTabs = useRef<(HTMLButtonElement | null)[]>([]);
  const panels = useRef<HTMLDivElement>(null);

  /** A click on the wave shows the panel it changed, if that panel is below the fold. */
  function choose(i: number) {
    setActive(i);
    const el = panels.current;
    if (!el || el.getBoundingClientRect().top < window.innerHeight - 160) return;
    const reduce = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    el.scrollIntoView({ block: 'nearest', behavior: reduce ? 'auto' : 'smooth' });
  }
  const d = wavePath(stages.length);

  function onKey(e: KeyboardEvent, list: (HTMLButtonElement | null)[]) {
    const last = stages.length - 1;
    let next: number | null = null;
    if (e.key === 'ArrowRight' || e.key === 'ArrowDown') next = active === last ? 0 : active + 1;
    if (e.key === 'ArrowLeft' || e.key === 'ArrowUp') next = active === 0 ? last : active - 1;
    if (e.key === 'Home') next = 0;
    if (e.key === 'End') next = last;
    if (next === null) return;
    e.preventDefault();
    setActive(next);
    list[next]?.focus();
  }

  const tabId = (i: number, m = '') => `${base}-tab${m}-${i}`;
  const panelId = (i: number) => `${base}-panel-${i}`;

  return (
    <div className="flex flex-col md:block">
      {/* Wide screens: the stages sit on the wave itself. */}
      <div className="relative hidden md:block">
        <svg
          viewBox={`0 0 ${W} ${H}`}
          className="block h-auto w-full overflow-visible"
          aria-hidden="true"
        >
          <path d={d} fill="none" stroke="var(--aq-line)" strokeWidth="2" />
          <path
            d={d}
            fill="none"
            stroke="var(--aq-wave)"
            strokeWidth="2"
            pathLength={1}
            className="aq-wave-draw"
            style={{ ['--len' as string]: 1 }}
          />
          {stages.map((s, i) => {
            const on = i === active;
            return (
              <g key={s.n} className="aq-node" style={{ ['--i' as string]: i }}>
                <circle
                  cx={nodeX(i)}
                  cy={nodeY(i)}
                  r={on ? 11 : hovered === i ? 9 : 7}
                  fill={on ? 'var(--aq-strong)' : 'var(--aq-base)'}
                  stroke="var(--aq-strong)"
                  strokeWidth="2"
                  style={{ transition: 'r 240ms var(--ease-out-hard), fill 240ms' }}
                />
              </g>
            );
          })}
        </svg>
        <div role="tablist" aria-label={tablistLabel} className="absolute inset-0">
          {stages.map((s, i) => {
            const on = i === active;
            const above = i % 2 === 0;
            return (
              <button
                key={s.n}
                ref={(el) => {
                  tabs.current[i] = el;
                }}
                id={tabId(i)}
                type="button"
                role="tab"
                aria-selected={on}
                aria-controls={panelId(i)}
                tabIndex={on ? 0 : -1}
                onClick={() => choose(i)}
                onKeyDown={(e) => onKey(e, tabs.current)}
                onMouseEnter={() => setHovered(i)}
                onMouseLeave={() => setHovered(null)}
                // The ::after area reaches down (or up) over the node, so the circle is clickable too.
                className={`group absolute flex w-28 -translate-x-1/2 flex-col items-center gap-0.5 rounded-lg px-2 py-1.5 text-center after:absolute after:left-1/2 after:h-[26px] after:w-10 after:-translate-x-1/2 ${
                  above ? '-translate-y-full after:top-full' : 'after:bottom-full'
                }`}
                style={{
                  left: `${(nodeX(i) / W) * 100}%`,
                  top: above ? `calc(${(nodeY(i) / H) * 100}% - 14px)` : `calc(${(nodeY(i) / H) * 100}% + 14px)`,
                }}
              >
                <span
                  className={`text-xs tabular-nums transition-colors ${
                    on ? 'text-aq-strong' : 'text-aq-muted group-hover:text-aq-body'
                  }`}
                >
                  {s.n}
                </span>
                <span
                  className={`text-[0.9375rem] font-semibold tracking-[-0.01em] transition-colors ${
                    on ? 'text-aq-strong' : 'text-aq-muted group-hover:text-aq-strong'
                  }`}
                >
                  {s.name}
                </span>
              </button>
            );
          })}
        </div>
      </div>

      {/* Narrow screens: the wave as a quiet line, the stages as a grid. */}
      <div className="order-2 md:hidden">
        <svg viewBox={`0 0 ${W} ${H}`} className="mb-4 block h-10 w-full" aria-hidden="true" preserveAspectRatio="none">
          <path
            d={d}
            fill="none"
            stroke="var(--aq-wave)"
            strokeWidth="3"
            pathLength={1}
            className="aq-wave-draw"
            style={{ ['--len' as string]: 1 }}
          />
        </svg>
        <div role="tablist" aria-label={tablistLabel} className="grid grid-cols-4 gap-1.5">
          {stages.map((s, i) => {
            const on = i === active;
            return (
              <button
                key={s.n}
                ref={(el) => {
                  mobileTabs.current[i] = el;
                }}
                id={tabId(i, 'm')}
                type="button"
                role="tab"
                aria-selected={on}
                aria-controls={panelId(i)}
                tabIndex={on ? 0 : -1}
                onClick={() => setActive(i)}
                onKeyDown={(e) => onKey(e, mobileTabs.current)}
                className={`flex min-h-14 flex-col items-start justify-center rounded-xl border px-2.5 py-2 text-left transition-colors ${
                  on ? 'border-aq-strong bg-aq-strong text-aq-base' : 'border-aq-line text-aq-body'
                }`}
              >
                <span className="text-[0.6875rem] tabular-nums opacity-70">{s.n}</span>
                <span className="text-[0.8125rem] font-semibold">{s.name}</span>
              </button>
            );
          })}
        </div>
      </div>

      {/*
        On phones the intro comes first and the tabs sit right above the panel they switch
        (order-*). Every panel is in the HTML; inactive ones are hidden, so crawlers and
        readers without JavaScript get all stages.
      */}
      <div className="contents md:mt-10 md:grid md:grid-cols-12 md:gap-8 md:border-t md:border-aq-line md:pt-8 lg:gap-10">
        <div className="order-1 mb-10 min-w-0 md:order-none md:col-span-5 md:mb-0 lg:col-span-4">{intro}</div>
        <div
          ref={panels}
          className="order-3 mt-6 grid min-w-0 scroll-mt-24 border-t border-aq-line pt-8 md:col-span-7 md:mt-0 md:border-0 md:pt-0 lg:col-span-8"
        >
          {stages.map((stage, i) => (
            <div
              key={stage.n}
              id={panelId(i)}
              role="tabpanel"
              aria-labelledby={tabId(i)}
              data-inactive={i === active ? undefined : ''}
              aria-hidden={i === active ? undefined : true}
              className="aq-panel col-start-1 row-start-1 grid content-start gap-8 sm:grid-cols-2"
            >
              <div className="sm:col-span-2">
                <p className="font-mono text-[0.8125rem] text-aq-muted">{stage.skill}</p>
                <h3 className="mt-1.5 text-2xl font-semibold tracking-[-0.02em] text-aq-strong">
                  {stage.n}. {stage.name}
                </h3>
                <p className="mt-2 max-w-[56ch] text-[1.0625rem] leading-relaxed text-aq-body">{stage.summary}</p>
              </div>
              {stage.asks.length > 0 ? (
                <div>
                  <h4 className="text-[0.8125rem] font-medium text-aq-muted">{asksLabel}</h4>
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
                <h4 className="text-[0.8125rem] font-medium text-aq-muted">{givesLabel}</h4>
                <ul className="mt-3 space-y-2.5">
                  {stage.gives.map((g) => (
                    <li key={g} className="text-[0.9375rem] leading-snug text-aq-body">
                      {g}
                    </li>
                  ))}
                </ul>
              </div>
              <div className="sm:col-span-2">
                <Link
                  href={stage.href}
                  className="inline-block text-[0.9375rem] font-medium text-aq-strong underline decoration-aq-line decoration-2 underline-offset-[6px] transition-colors hover:decoration-aq-strong"
                >
                  {more}
                  <span className="sr-only">: {stage.name}</span>
                </Link>
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
