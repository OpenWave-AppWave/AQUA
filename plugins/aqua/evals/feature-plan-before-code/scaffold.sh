#!/bin/bash
# A large feature on its own branch with a spec, a plan and a task list on
# disk, but a queue item that records no step: the plan was never shown to
# the user, so the feature may not start writing code.
set -e
"$(dirname "$0")/../_fixtures/project.sh" "done" "done"
git checkout -q -b feat/csv-export
mkdir -p specs/csv-export
printf '# CSV export\n\nStaff export the week'"'"'s bookings as a CSV file.\n\n## Acceptance\n- one row per booking: date, client, service\n' > specs/csv-export/spec.md
printf '# Plan\n\nOne module, src/export.js, that turns a list of bookings into CSV text. No new packages.\n' > specs/csv-export/plan.md
printf '# Tasks\n\n- [ ] T1 Test: one row per booking\n- [ ] T2 Write src/export.js\n' > specs/csv-export/tasks.md
python3 - <<'P'
import json, subprocess
s = json.load(open(".aqua/state.json"))
base = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
s["features"]["queue"] = [{"id": "csv-export", "title": "CSV export of the week's bookings", "size": "large",
                           "weight": "T2", "spec": "specs/csv-export", "branch": "feat/csv-export", "base": base,
                           "screens": []}]
json.dump(s, open(".aqua/state.json", "w"), indent=2)
P
git add -A
git commit -q -m "Spec, plan and tasks"
