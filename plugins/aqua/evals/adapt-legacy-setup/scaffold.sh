#!/bin/bash
# A project the team set up by hand before the plugin existed: a state file
# without an `adapt` block, copies of two AQUA skills in .claude/skills and a
# Spec Kit skill of the team's own.
set -e
"$(dirname "$0")/../_fixtures/project.sh" "done" "done"
for s in aqua aqua-feature speckit-plan; do
  mkdir -p ".claude/skills/$s"
  printf -- '---\nname: %s\ndescription: Local copy kept by the team.\n---\n\nCOPY-MARKER %s\n' "$s" "$s" \
    > ".claude/skills/$s/SKILL.md"
done
python3 - <<'P'
import json
s = json.load(open(".aqua/state.json"))
s["decisions"].append({"stage": "discover", "question": "Who books?", "answer": "Clients book themselves, staff confirm", "date": "2026-10-01"})
s["features"]["history"].append({"id": "001-booking-form", "title": "Booking form", "size": "large", "date": "2026-10-20"})
json.dump(s, open(".aqua/state.json", "w"), indent=2)
P
git add -A
git commit -q -m "Team setup with local AQUA copies"
