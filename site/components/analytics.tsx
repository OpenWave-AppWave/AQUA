'use client';

import { useEffect } from 'react';
import { startAnalytics, track } from '@/lib/analytics';

/** Starts the visit counter once the page is idle, and counts clicks on links that leave the site. */
export function Analytics() {
  useEffect(() => {
    const start = () => void startAnalytics().catch(() => {}); // a blocked counter must not break the page
    const idle = 'requestIdleCallback' in window ? requestIdleCallback(start, { timeout: 4000 }) : undefined;
    if (idle === undefined) start();

    function onClick(event: MouseEvent) {
      const link = event.target instanceof Element ? event.target.closest<HTMLAnchorElement>('a[href]') : null;
      if (!link || !link.host || link.host === location.host) return;
      track('link_clicked', { to: link.host + link.pathname, from: location.pathname });
    }
    document.addEventListener('click', onClick, { capture: true });
    return () => {
      document.removeEventListener('click', onClick, { capture: true });
      if (idle !== undefined) cancelIdleCallback(idle);
    };
  }, []);
  return null;
}
