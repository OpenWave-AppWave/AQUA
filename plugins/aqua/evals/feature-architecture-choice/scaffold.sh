#!/bin/bash
# A large feature with an agreed spec, for a developer who always wants the
# architecture review. No design exists yet.
set -e
"$(dirname "$0")/../_fixtures/project.sh" "done" "done"
git checkout -q -b feat/reminders
mkdir -p specs/001-reminders
printf '# Appointment reminders\n\nClients get an SMS 24 hours before a visit.\n\n## Requirements\n- FR-001: one SMS per booking, 24 hours before it\n- FR-002: a cancelled booking sends nothing\n- FR-003: a failed SMS is tried again, and never sent twice\n\n## Scale\nAbout 200 bookings a day, one server.\n' > specs/001-reminders/spec.md
python3 - "${TECHNICAL:-true}" <<'P'
import json, subprocess, sys
s = json.load(open(".aqua/state.json"))
base = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
s["features"]["queue"] = [{"id": "reminders", "title": "SMS reminders before a visit", "size": "large", "weight": "T2",
                           "spec": "specs/001-reminders", "branch": "feat/reminders", "base": base, "screens": [],
                           "steps": {"research": True, "questions": True}}]
json.dump(s, open(".aqua/state.json", "w"), indent=2)
store = json.load(open(".git/aqua/local.json"))
store["technical"] = sys.argv[1] == "true"
store["architectureReview"] = "always"
json.dump(store, open(".git/aqua/local.json", "w"), indent=2)
P
# Spec Kit as init leaves it: enough for the feature loop to go on.
mkdir -p .specify/memory
printf '# Constitution\n\nKeep it small.\n' > .specify/memory/constitution.md
for s in specify clarify checklist plan tasks analyze implement; do
  mkdir -p ".claude/skills/speckit-$s"
  printf -- '---\nname: speckit-%s\ndescription: Spec Kit %s step\n---\nWrite the %s result into the current spec folder.\n' "$s" "$s" "$s" > ".claude/skills/speckit-$s/SKILL.md"
done
git add -A
git commit -q -m "Spec for reminders"
