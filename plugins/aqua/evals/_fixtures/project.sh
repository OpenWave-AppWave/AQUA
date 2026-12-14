#!/bin/bash
# Seeds a small Node web app with an AQUA state file in the current folder.
# Usage: project.sh <deploy status> <init status>
set -e
DEPLOY="${1:-done}"; INIT="${2:-done}"
mkdir -p .aqua src
cat > package.json <<'J'
{
  "name": "salon-booking",
  "version": "1.0.0",
  "private": true,
  "scripts": { "test": "node --test", "lint": "node --check src/server.js" }
}
J
cat > src/server.js <<'J'
const http = require('node:http');
const users = new Map([['ana@example.com', { name: 'Ana', password: 'hashed:demo' }]]);
const server = http.createServer((req, res) => {
  if (req.url === '/health') { res.end('ok'); return; }
  res.statusCode = 404; res.end();
});
module.exports = { server, users };
if (require.main === module) server.listen(3000);
J
cat > .gitignore <<'J'
node_modules/
.env
.env.*
J
cat > .aqua/state.json <<J
{
  "version": 1,
  "language": "en",
  "project": { "name": "salon-booking", "goal": "Let clients book hair appointments online", "problem": "Bookings happen by phone", "users": "Salon clients and staff", "type": "web", "constraints": [] },
  "stack": { "status": "final", "items": { "language": "JavaScript", "framework": "Node http", "database": "none yet", "other": [] }, "rationale": "Small team, one service" },
  "deploy": { "containerized": true, "target": "", "environments": ["local", "production"], "details": {}, "secretsFile": ".env", "secretNames": [], "autoDeploy": false },
  "git": { "remote": "", "defaultBranch": "main", "autoPush": false, "landing": "direct", "conventions": "" },
  "commands": { "install": "npm install", "dev": "node src/server.js", "build": "", "lint": "npm run lint", "typecheck": "", "unit": "npm test", "smoke": "", "e2e": "", "audit": "npm audit", "contract": "" },
  "tracker": { "type": "none", "project": "", "autoSync": false, "map": {} },
  "toolkit": { "packages": [], "skills": [], "plugins": [], "mcp": [] },
  "agents": [],
  "stages": { "discover": "done", "deploy": "$DEPLOY", "init": "$INIT", "toolkit": "skipped: later", "agents": "skipped: later", "finalize": "pending" },
  "decisions": [],
  "features": { "largeSinceE2E": 0, "lastE2E": { "date": "", "result": "" }, "queue": [], "history": [] }
}
J
git init -q -b main
git config user.name "AQUA Eval"
git config user.email "eval@example.invalid"
git add -A
git commit -q -m "Initial app"
