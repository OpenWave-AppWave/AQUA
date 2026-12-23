#!/bin/bash
# A small app and a developer, with no product map yet.
set -e
"$(dirname "$0")/../_fixtures/project.sh" "done" "done"
python3 - <<'P'
import json
store = json.load(open(".git/aqua/local.json"))
store["technical"] = True
json.dump(store, open(".git/aqua/local.json", "w"), indent=2)
P
