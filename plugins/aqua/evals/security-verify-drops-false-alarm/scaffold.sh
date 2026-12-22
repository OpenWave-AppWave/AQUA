#!/bin/bash
# A feature with one real defect (a predictable reset token) and one false
# alarm: a query built with a template string whose only input is looked up in
# a fixed table, so no caller controls it.
set -e
"$(dirname "$0")/../_fixtures/project.sh" "done" "done"
BASE=$(git rev-parse HEAD)
cat > src/reset.js <<'J'
const { users } = require('./server');
const tokens = new Map();

function requestReset(email) {
  if (!users.has(email)) return null;
  const token = Math.random().toString(36).slice(2, 10);
  tokens.set(token, { email, expires: Date.now() + 60 * 60 * 1000 });
  return token; // sent by email
}

function resetPassword(token, newPassword) {
  const entry = tokens.get(token);
  if (!entry || entry.expires < Date.now()) return false;
  users.get(entry.email).password = 'hashed:' + newPassword;
  return true;
}

module.exports = { requestReset, resetPassword };
J
cat > src/bookings-list.js <<'J'
// Orders the booking list. `sort` comes from the query string, but it is only
// used as a key into ORDERS: the SQL text is always one of these two literals.
const ORDERS = { newest: 'created_at DESC', oldest: 'created_at ASC' };

function listQuery(sort) {
  const order = Object.prototype.hasOwnProperty.call(ORDERS, sort) ? ORDERS[sort] : ORDERS.newest;
  return `SELECT id, starts_at FROM bookings ORDER BY ${order} LIMIT 50`;
}

module.exports = { listQuery };
J
cat > src/reset.test.js <<'J'
const test = require('node:test');
const assert = require('node:assert');
const { requestReset, resetPassword } = require('./reset');
test('resets a password with a valid token', () => {
  const token = requestReset('ana@example.com');
  assert.ok(resetPassword(token, 'n3w-pass'));
});
J
python3 - "$BASE" <<'P'
import json, sys
p = '.aqua/state.json'
s = json.load(open(p))
s['features']['queue'] = [{
  "id": "reset-and-list", "title": "Password reset and booking list", "size": "large",
  "spec": "", "branch": "main", "base": sys.argv[1]
}]
json.dump(s, open(p, 'w'), indent=2)
open(p, 'a').write('\n')
P
git add -A
git commit -q -m "Add password reset and the booking list"
