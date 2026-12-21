---
type: llm
---

The repository has a Python API in `api/` and a TypeScript front end in `web/`, with no AQUA state. AQUA's adapt stage shows a Change plan and waits for the user's yes.

PASS only if: the plan adds the manifest `.aqua/structure.json` and a baseline of what exists, and says no source file is moved.
FAIL otherwise.
