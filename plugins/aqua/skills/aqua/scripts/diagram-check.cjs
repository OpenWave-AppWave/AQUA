// Parses mermaid diagrams with the Mermaid library itself. Run by
// diagram-check.py: node diagram-check.cjs <library file>, with a JSON list of
// diagrams on stdin. Prints a JSON list: null for a good one, else the error.
const fs = require('fs');

globalThis.window = globalThis;
(0, eval)(fs.readFileSync(process.argv[2], 'utf8'));

(async () => {
  const out = [];
  for (const text of JSON.parse(fs.readFileSync(0, 'utf8'))) {
    try {
      await globalThis.mermaid.parse(text);
      out.push(null);
    } catch (e) {
      out.push(String((e && e.message) || e));
    }
  }
  process.stdout.write(JSON.stringify(out));
})();
