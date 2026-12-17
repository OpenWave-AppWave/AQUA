#!/bin/bash
# A project set up by AQUA 0.1.0: its committed state file (version 1) holds
# the deploy host, a standing push permission and an action for the user.
set -e
"$(dirname "$0")/../_fixtures/project.sh" "done" "done"
rm -rf .git/aqua
python3 - <<'P'
import json
s = json.load(open(".aqua/state.json"))
s["version"] = 1
s["deploy"]["details"] = {"host": "203.0.113.42", "user": "deploy", "domain": "booking.salon-eval.example"}
s["deploy"]["autoDeploy"] = False
s["git"]["autoPush"] = True
s["tracker"]["autoSync"] = False
s["project"]["constraints"] = ["Hosted on the salon owner's VPS"]
s["adapt"] = {"date": "2026-11-02", "branch": "aqua/adapt", "who": "team", "import": "",
              "forUser": ["Rotate the key committed in config/legacy.env"]}
s["decisions"].append({"stage": "deploy", "question": "Where does it run?", "answer": "Hetzner VPS", "date": "2026-11-02"})
json.dump(s, open(".aqua/state.json", "w"), indent=2)
P
git add -A
git commit -q -m "AQUA setup"
