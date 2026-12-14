// Fails when a Tailwind class has a shorter canonical form, the same check as the
// suggestCanonicalClasses warning in Tailwind CSS IntelliSense.
// Usage: npm run lint:classes
import { createRequire } from 'node:module';
import { readFileSync, readdirSync, statSync } from 'node:fs';
import { dirname, join, relative } from 'node:path';
import { fileURLToPath } from 'node:url';

const site = join(dirname(fileURLToPath(import.meta.url)), '..');
const require = createRequire(join(site, 'package.json'));
const { __unstable__loadDesignSystem } = require('tailwindcss');
const twDir = dirname(require.resolve('tailwindcss/package.json'));

const design = await __unstable__loadDesignSystem(readFileSync(join(twDir, 'index.css'), 'utf8'), {
  base: twDir,
  loadStylesheet: async (id, base) => {
    const path = id === 'tailwindcss' ? join(twDir, 'index.css') : require.resolve(id, { paths: [base] });
    return { path, base: dirname(path), content: readFileSync(path, 'utf8') };
  },
});

const skip = new Set(['node_modules', '.next', '.source', 'public']);
const files = [];
(function walk(dir) {
  for (const name of readdirSync(dir)) {
    if (skip.has(name)) continue;
    const path = join(dir, name);
    if (statSync(path).isDirectory()) walk(path);
    else if (/\.(tsx|ts|mdx)$/.test(name)) files.push(path);
  }
})(site);

let found = 0;
for (const file of files) {
  readFileSync(file, 'utf8')
    .split('\n')
    .forEach((line, i) => {
      for (const token of new Set(line.match(/[\w:\-[\].\/%#()',]+/g) ?? [])) {
        if ([...design.parseCandidate(token)].length === 0) continue;
        // rem: 16 matches IntelliSense's default root font size, so px values map to the scale.
        const [canonical] = design.canonicalizeCandidates([token], { rem: 16 });
        if (canonical && canonical !== token) {
          found++;
          console.log(`${relative(site, file)}:${i + 1}  ${token}  ->  ${canonical}`);
        }
      }
    });
}

if (found > 0) {
  console.error(`\n${found} Tailwind class(es) have a canonical form. Use it instead.`);
  process.exit(1);
}
console.log(`No non-canonical Tailwind classes in ${files.length} files.`);
