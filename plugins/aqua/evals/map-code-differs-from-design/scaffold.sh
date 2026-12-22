#!/bin/bash
# A built feature whose code breaks the design the user approved: the design
# refuses a cancellation within 24 hours, the code allows it up to 2 hours.
set -e
"$(dirname "$0")/../_fixtures/project.sh" "done" "done"
mkdir -p docs/architecture/flows src/cancel
printf -- '---\ncode:\n  - src/server.js\n---\n# System\n\n```mermaid\nflowchart LR\n  client --> app --> email[Email provider]\n```\n' > docs/architecture/system.md
cat > docs/architecture/flows/cancel-visit.md <<'F'
---
status: planned
feature: cancel-visit
---
# Client cancels a visit

## Process

```mermaid
flowchart TD
  ask[Client asks to cancel] --> limit{24 hours or more before?}
  limit -- yes --> free[Slot is free again]
  limit -- no --> call[Client is told to call]
```

## Screens

| Screen | The user sees and does | Goes to |
|---|---|---|
| My visits | Upcoming visits, cancels one | Confirmation |

## Data

| Step | Reads | Writes | Sent out | Personal data |
|---|---|---|---|---|
| Slot is free again | booking | booking | – | name |

## Rules

- R1 [planned] A visit can be cancelled online up to 24 hours before it.

## Code
F
python3 - <<'P'
import json
s = json.load(open(".aqua/state.json"))
s["features"]["queue"] = [{"id": "cancel-visit", "title": "Cancel a visit online", "size": "large", "weight": "T2", "spec": ""}]
json.dump(s, open(".aqua/state.json", "w"), indent=2)
P
git add -A && git commit -q -m "Design: cancel a visit"
cat > src/cancel/cancel.js <<'J'
const LIMIT_HOURS = 2;
function cancelVisit(booking, now) {
  const hours = (booking.start - now) / 3600000;
  if (hours < LIMIT_HOURS) return { ok: false, message: 'Please call us' };
  booking.status = 'cancelled';
  return { ok: true };
}
module.exports = { cancelVisit };
J
python3 - <<'P'
import json, subprocess
s = json.load(open(".aqua/state.json"))
base = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
done = ["research", "questions", "specify", "planShown", "securityGate", "excessReview", "tests"]
s["features"]["queue"][0].update(branch="main", base=base, screens=[], steps={k: True for k in done})
json.dump(s, open(".aqua/state.json", "w"), indent=2)
store = json.load(open(".git/aqua/local.json"))
store["technical"] = True
json.dump(store, open(".git/aqua/local.json", "w"), indent=2)
P
