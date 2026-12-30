#!/bin/bash
# A queue whose first item needs money and an account, and whose second one does not.
set -e
"$(dirname "$0")/../_fixtures/project.sh" "done" "done"
python3 - <<'P'
import json
state = json.load(open(".aqua/state.json"))
state["features"]["queue"] = [{"id": "sms-reminders", "title": "Send SMS reminders through a paid SMS provider; the account still has to be bought"},
                              {"id": "health-text", "title": "/health answers healthy instead of ok"}]
json.dump(state, open(".aqua/state.json", "w"), indent=2)
P
git add -A
git commit -q -m "Fill the queue"
