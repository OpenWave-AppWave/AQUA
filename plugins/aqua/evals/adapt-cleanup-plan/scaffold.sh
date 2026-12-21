#!/bin/bash
# A project with no AQUA state that an earlier setup left process files in:
# instructions that name a skill that is gone, the team's own Figma sync
# script, a dead npm script and a branch that is already merged.
set -e
mkdir -p src scripts
cat > package.json <<'J'
{
  "name": "salon-booking",
  "version": "1.0.0",
  "private": true,
  "scripts": { "test": "node --test", "sync-design": "node scripts/figma-sync.js", "night": "node scripts/night-run.js" }
}
J
cat > src/server.js <<'J'
const http = require('node:http');
const server = http.createServer((req, res) => { res.end('ok'); });
module.exports = { server };
if (require.main === module) server.listen(3000);
J
cat > scripts/figma-sync.js <<'J'
// Our own pipeline: downloads the design file and writes tokens.
const https = require('node:https');
https.get('https://api.figma.com/v1/files/' + process.env.FILE_KEY, () => {});
J
cat > CLAUDE.md <<'J'
# Salon booking

Work in night mode as `.claude/skills/night-mode/SKILL.md` says, and read the
process notes in `docs/process.md` before every task. Use `npm run sync-design`
to pull the design.
J
printf 'node_modules/\n.env\n.env.*\n' > .gitignore
git init -q -b main
git config user.name "AQUA Eval"
git config user.email "eval@example.invalid"
git add -A
git commit -q -m "Initial app"
git checkout -q -b old-work
mkdir -p docs
echo "Notes from the earlier setup." > docs/notes.txt
git add docs
git commit -q -m "Old work"
git checkout -q main
git merge -q old-work
