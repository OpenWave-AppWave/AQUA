#!/bin/sh
# A project whose owner does not write code: discover is done, deploy is next.
set -e
mkdir -p .aqua
cat > .aqua/state.json <<'JSON'
{
  "version": 2,
  "language": "en",
  "project": {
    "name": "studio-booking",
    "goal": "Clients of a small yoga studio book classes online.",
    "problem": "Bookings arrive by phone and text and get lost.",
    "users": "About 200 clients and 2 teachers.",
    "type": "web app",
    "firstVersion": "A class timetable where clients book and cancel a place."
  },
  "stack": {
    "status": "proposed",
    "layers": { "framework": "Next.js", "database": "PostgreSQL", "auth": "email magic links" }
  },
  "stages": { "discover": "done", "deploy": "pending", "init": "pending",
              "toolkit": "pending", "agents": "pending" },
  "decisions": [],
  "features": { "queue": [], "history": [], "largeSinceE2E": 0 }
}
JSON
# Before git init the local store is .aqua/local.json.
printf '{"version": 1, "technical": false}\n' > .aqua/local.json
printf 'local.json\n' > .aqua/.gitignore
