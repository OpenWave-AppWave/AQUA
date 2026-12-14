'use client';

import { useEffect, useId, useState } from 'react';
import { useTheme } from 'next-themes';
import sizes from '@/lib/mermaid-sizes.json';

/** Stable key for a chart's source, used to look up its rendered size. */
export function chartKey(chart: string) {
  let h = 5381;
  for (let i = 0; i < chart.length; i++) h = ((h << 5) + h + chart.charCodeAt(i)) | 0;
  return (h >>> 0).toString(36);
}

const knownSizes: Record<string, number[] | undefined> = sizes;

/**
 * Renders a ```mermaid block in the brand's monochrome palette, following the theme.
 * Mermaid needs the browser, so until it is ready an empty card of the diagram's final
 * size (from lib/mermaid-sizes.json, see `npm run mermaid:sizes`) holds its place and
 * nothing below it moves.
 */
export function Mermaid({ chart }: { chart: string }) {
  const id = useId().replace(/:/g, '');
  const { resolvedTheme } = useTheme();
  const [svg, setSvg] = useState<string>();
  const key = chartKey(chart);
  const size = knownSizes[key];

  useEffect(() => {
    let cancelled = false;
    void (async () => {
      const { default: mermaid } = await import('mermaid');
      const dark = resolvedTheme !== 'light';
      mermaid.initialize({
        startOnLoad: false,
        securityLevel: 'strict',
        fontFamily: 'var(--font-inter), ui-sans-serif, system-ui, sans-serif',
        theme: 'base',
        // Flat boxes, like the rest of the site: the classic look has no drop shadows.
        look: 'classic',
        // Wider labels and tighter spacing keep tall flowcharts readable without a scroll marathon.
        flowchart: { wrappingWidth: 260, rankSpacing: 36, nodeSpacing: 32 },
        themeVariables: dark
          ? {
              background: '#111116',
              primaryColor: '#111116',
              primaryTextColor: '#e8eaee',
              primaryBorderColor: '#5c606b',
              lineColor: '#99a1af',
              secondaryColor: '#1a1a20',
              tertiaryColor: '#111116',
              edgeLabelBackground: '#111116',
            }
          : {
              background: '#ffffff',
              primaryColor: '#ffffff',
              primaryTextColor: '#0b0b10',
              primaryBorderColor: '#9a9ea8',
              lineColor: '#575c66',
              secondaryColor: '#e8e8ec',
              tertiaryColor: '#f4f4f6',
              edgeLabelBackground: '#ffffff',
            },
      });
      const { svg } = await mermaid.render(`m${id}`, chart.replaceAll('\\n', '\n'));
      if (!cancelled) setSvg(svg);
    })();
    return () => {
      cancelled = true;
    };
  }, [chart, id, resolvedTheme]);

  return (
    <div
      data-mermaid={key}
      className="my-6 overflow-x-auto rounded-xl border bg-fd-card p-4 [&_svg]:mx-auto [&_svg]:h-auto [&_svg]:max-w-full"
    >
      {svg ? (
        <div dangerouslySetInnerHTML={{ __html: svg }} />
      ) : (
        <div
          aria-hidden="true"
          className="mx-auto w-full"
          style={
            size
              ? { aspectRatio: `${size[0]} / ${size[1]}`, maxWidth: `${size[0]}px` }
              : { minHeight: '12rem' }
          }
        />
      )}
    </div>
  );
}
