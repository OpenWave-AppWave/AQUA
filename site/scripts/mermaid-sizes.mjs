// Measures every mermaid diagram on a running copy of the site and writes
// lib/mermaid-sizes.json, so each diagram's placeholder has its final size.
// Run after adding or changing a diagram, with the site running (npm run build && npm run start):
//   npm install --no-save playwright && npx playwright install chromium
//   npm run mermaid:sizes -- http://localhost:3000
// Then rebuild. A diagram missing from the file still works; its placeholder is just a guess.
import { readdirSync, readFileSync, statSync, writeFileSync } from 'node:fs';
import { join, relative } from 'node:path';
import { createRequire } from 'node:module';

const base = process.argv[2] ?? 'http://localhost:3000';
const root = new URL('..', import.meta.url).pathname;
const docs = join(root, 'content/docs');

function walk(dir) {
  return readdirSync(dir).flatMap((name) => {
    const path = join(dir, name);
    return statSync(path).isDirectory() ? walk(path) : [path];
  });
}

// content/docs/stages/index.pl.mdx -> /pl/docs/stages
const urls = walk(docs)
  .filter((f) => f.endsWith('.mdx') && readFileSync(f, 'utf8').includes('```mermaid'))
  .map((f) => {
    const rel = relative(docs, f).replace(/\.mdx$/, '');
    const pl = rel.endsWith('.pl');
    const slug = (pl ? rel.slice(0, -3) : rel).replace(/(^|\/)index$/, '');
    return `${pl ? '/pl' : ''}/docs${slug ? `/${slug}` : ''}`;
  });

const require = createRequire(import.meta.url);
const { chromium } = require('playwright');
const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
const sizes = {};

for (const url of urls) {
  await page.goto(base + url, { waitUntil: 'networkidle' });
  await page.waitForFunction(
    () => [...document.querySelectorAll('[data-mermaid]')].every((el) => el.querySelector('svg')),
    null,
    { timeout: 30000 },
  );
  const found = await page.$$eval('[data-mermaid]', (els) =>
    els.map((el) => {
      const vb = el.querySelector('svg').viewBox.baseVal;
      return [el.getAttribute('data-mermaid'), [Math.round(vb.width), Math.round(vb.height)]];
    }),
  );
  for (const [key, size] of found) sizes[key] = size;
  console.log(url, found.length);
}

await browser.close();
const sorted = Object.fromEntries(Object.entries(sizes).sort(([a], [b]) => a.localeCompare(b)));
writeFileSync(join(root, 'lib/mermaid-sizes.json'), `${JSON.stringify(sorted, null, 2)}\n`);
console.log(`${Object.keys(sorted).length} diagrams`);
