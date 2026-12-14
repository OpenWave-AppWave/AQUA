'use client';

import type { ComponentProps } from 'react';
import Image from 'next/image';
import Link from 'next/link';
import { useParams, usePathname, useRouter } from 'next/navigation';
import { FrameworkProvider } from 'fumadocs-core/framework';
import { RootProvider as BaseRootProvider } from 'fumadocs-ui/provider/base';
import { i18n } from '@/lib/i18n';

type FrameworkProps = ComponentProps<typeof FrameworkProvider>;
// next/link and next/image are what Fumadocs' own NextProvider passes; their declared types are only stricter.
const FrameworkLink = Link as unknown as FrameworkProps['Link'];
const FrameworkImage = Image as unknown as FrameworkProps['Image'];

const hiddenPrefix = `/${i18n.defaultLanguage}`;

/**
 * English pages are served without a locale prefix: the proxy rewrites `/docs/x` to
 * `/en/docs/x`. A statically rendered page then reads `/en/docs/x` from `usePathname()`
 * on the server and `/docs/x` in the browser, so the sidebar and page footer would not
 * match during hydration. Reporting the unprefixed path on both sides keeps them equal.
 */
function usePublicPathname() {
  const pathname = usePathname();
  if (pathname === hiddenPrefix) return '/';
  if (pathname.startsWith(`${hiddenPrefix}/`)) return pathname.slice(hiddenPrefix.length);
  return pathname;
}

export function RootProvider(props: ComponentProps<typeof BaseRootProvider>) {
  return (
    <FrameworkProvider
      usePathname={usePublicPathname}
      useRouter={useRouter}
      useParams={useParams}
      Link={FrameworkLink}
      Image={FrameworkImage}
    >
      <BaseRootProvider {...props} />
    </FrameworkProvider>
  );
}
