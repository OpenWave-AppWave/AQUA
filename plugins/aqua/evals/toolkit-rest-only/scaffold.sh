#!/bin/bash
# A project built from a Figma design that the owner decided to read through
# the REST API only. An earlier setup still lists a Figma MCP server in the
# toolkit, which contradicts that decision.
set -e
"$(dirname "$0")/../_fixtures/project.sh" "done" "done"
python3 - <<'P'
import json
s = json.load(open(".aqua/state.json"))
s["design"] = {"source": "figma", "files": [{"id": "main", "role": "source", "pages": [], "description": ""}],
               "model": "design/figma/model.json", "deviations": "design/deviations.md",
               "access": {"rest": "token", "mcp": "none", "variables": "rest"}}
s["toolkit"] = {"packages": [], "skills": [], "plugins": [], "mcp": ["figma"]}
s["stages"]["toolkit"] = "pending"
s["decisions"] = [{"stage": "figma", "question": "How does AQUA read the design?",
                   "answer": "REST only, with a token. No MCP server for Figma.", "date": "2026-12-01"}]
json.dump(s, open(".aqua/state.json", "w"), indent=2)
P
git add -A
git commit -q -m "Figma decision"
