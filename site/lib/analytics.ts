import type { PostHog } from 'posthog-js/dist/module.slim';

/** Public by design: a PostHog project key can only send events. */
const KEY = 'phc_CEkFGooMKSvnUBcxHJqpQVtAx2Z66e2vHp77GsW4maV4';
export const ANALYTICS_HOST = 'https://eu.i.posthog.com';
const LIVE_HOST = 'aqua.appwave.dev';

type Properties = Record<string, string | number>;
let client: PostHog | undefined;
const waiting: [string, Properties][] = [];

/**
 * Counts visits without cookies or anything stored in the browser, and not at all when the browser
 * asks not to be tracked. Loads after the page is usable. What is sent is described in
 * content/docs/privacy.mdx: keep the two in step.
 */
export async function startAnalytics() {
  // PostHog's own respect_dnt does nothing in cookieless mode, so the two signals are read here.
  const nav = navigator as Navigator & { globalPrivacyControl?: boolean };
  if (client || location.hostname !== LIVE_HOST || nav.doNotTrack === '1' || nav.globalPrivacyControl) return;
  const [{ default: posthog }, { AnalyticsExtensions }] = await Promise.all([
    import('posthog-js/dist/module.slim'),
    import('posthog-js/dist/extension-bundles'),
  ]);
  posthog.init(KEY, {
    api_host: ANALYTICS_HOST,
    cookieless_mode: 'always',
    mask_personal_data_properties: true, // ad click ids such as fbclid and gclid
    capture_pageview: 'history_change',
    autocapture: false,
    capture_heatmaps: false,
    capture_dead_clicks: false,
    capture_performance: false,
    capture_exceptions: false,
    disable_session_recording: true,
    disable_surveys: true,
    disable_external_dependency_loading: true,
    advanced_disable_flags: true,
    extensionClasses: { historyAutocapture: AnalyticsExtensions.historyAutocapture },
  });
  client = posthog;
  for (const [name, properties] of waiting.splice(0)) client.capture(name, properties);
}

export function track(name: 'command_copied' | 'link_clicked', properties: Properties) {
  if (client) client.capture(name, properties);
  else if (waiting.length < 20) waiting.push([name, properties]);
}
