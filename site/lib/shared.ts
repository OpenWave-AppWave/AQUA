import { createGetUrl } from 'fumadocs-core/source';
import { i18n } from './i18n';

export const appName = 'AQUA';

/**
 * The one place the public address of the site is set.
 * Override with NEXT_PUBLIC_SITE_URL when the site is deployed.
 */
export const siteUrl = (process.env.NEXT_PUBLIC_SITE_URL ?? 'https://aqua.appwave.dev').replace(
  /\/$/,
  '',
);

export const docsRoute = '/docs';
export const docsImageRoute = '/og/docs';

export const gitConfig = {
  user: 'OpenWave-AppWave',
  repo: 'AQUA',
  branch: 'main',
};

export const repoUrl = `https://github.com/${gitConfig.user}/${gitConfig.repo}`;
export const appwaveUrl = 'https://appwave.dev';

export const installCommands = [
  `/plugin marketplace add ${gitConfig.user}/${gitConfig.repo}`,
  '/plugin install aqua@aqua',
] as const;

const getImageUrl = createGetUrl(docsImageRoute, i18n);

export function getPageImageUrl(page: { slugs: string[]; locale?: string }) {
  const segments = [...page.slugs, 'image.png'];

  return { segments, url: getImageUrl(segments, page.locale) };
}
