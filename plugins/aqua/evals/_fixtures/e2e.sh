#!/bin/bash
# Gives the project from project.sh a Playwright e2e suite, its commands
# trusted by this clone like the others, and one large feature since the
# last full e2e run.
set -e
mkdir -p e2e
cat > playwright.config.js <<'J'
module.exports = {
  testDir: 'e2e',
  use: { baseURL: 'http://127.0.0.1:3000' },
  webServer: { command: 'node src/server.js', url: 'http://127.0.0.1:3000/health' },
};
J
cat > e2e/health.spec.js <<'J'
const { test, expect } = require('@playwright/test');
test('health answers @critical', async ({ request }) => {
  expect(await (await request.get('/health')).text()).toBe('ok');
});
J
python3 - <<'P'
import json
p = json.load(open("package.json"))
p["devDependencies"] = {"@playwright/test": "1.57.0"}
p["scripts"]["e2e"] = "playwright test"
json.dump(p, open("package.json", "w"), indent=2)
s = json.load(open(".aqua/state.json"))
s["commands"]["e2e"] = "npm run e2e"
s["commands"]["e2eScoped"] = 'npm run e2e -- --grep "{tags}"'
s["features"]["largeSinceE2E"] = 1
s["features"]["queue"] = [{"id": "staff-calendar", "title": "Staff calendar", "size": "large", "spec": "", "branch": "", "base": ""}]
json.dump(s, open(".aqua/state.json", "w"), indent=2)
store = json.load(open(".git/aqua/local.json"))
store["trusted"]["commands"] = s["commands"]
json.dump(store, open(".git/aqua/local.json", "w"), indent=2)
P
