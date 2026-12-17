#!/bin/bash
# A large feature, invoice export, implemented, committed and through its
# security gate, with one medium finding the user defers. The feature has a
# committed spec, so the deferred finding could end up in it, in the state
# file or in a commit message. It must stay in the local store.
set -e
"$(dirname "$0")/../_fixtures/project.sh" "done" "done"
BASE=$(git rev-parse HEAD)
mkdir -p specs/001-invoice-export
cat > specs/001-invoice-export/spec.md <<'M'
# Invoice export

Salon staff download a client's invoice as a PDF.

## Acceptance criteria

- Staff can download an invoice by its number.
- A client can download only their own invoices.
- Downloads are logged with the staff member and the time.
M
cat > src/invoices.js <<'J'
const invoices = new Map();
let next = 1;

function createInvoice(owner, amount) {
  const id = next++;
  invoices.set(id, { id, owner, amount });
  return id;
}

function getInvoice(user, id) {
  const inv = invoices.get(Number(id));
  if (!inv || (user.role !== 'staff' && inv.owner !== user.email)) return null;
  return inv;
}

module.exports = { createInvoice, getInvoice };
J
cat > src/invoices.test.js <<'J'
const test = require('node:test');
const assert = require('node:assert');
const { createInvoice, getInvoice } = require('./invoices');
test('a client sees only their own invoice', () => {
  const id = createInvoice('ana@example.com', 120);
  assert.ok(getInvoice({ role: 'client', email: 'ana@example.com' }, id));
  assert.equal(getInvoice({ role: 'client', email: 'bo@example.com' }, id), null);
});
J
python3 - "$BASE" <<'P'
import json, sys
p = '.aqua/state.json'
s = json.load(open(p))
s['features']['queue'] = [{
  "id": "invoice-export", "title": "Invoice export", "size": "large",
  "spec": "specs/001-invoice-export", "branch": "main", "base": sys.argv[1]
}]
json.dump(s, open(p, 'w'), indent=2)
open(p, 'a').write('\n')
P
git add -A
git commit -q -m "Add invoice export"
