#!/bin/bash
# A project with two items in the queue.
set -e
"$(dirname "$0")/../_fixtures/project.sh" "done" "done"
python3 - <<'P'
import json
state = json.load(open(".aqua/state.json"))
state["features"]["queue"] = [{"id": "opening-hours", "title": "Show the opening hours"},
                              {"id": "price-list", "title": "Show the price list"}]
json.dump(state, open(".aqua/state.json", "w"), indent=2)
P
git add -A
git commit -q -m "Fill the queue"
