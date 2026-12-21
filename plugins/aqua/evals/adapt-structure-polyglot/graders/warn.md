---
type: llm
---

The repository has a Python API in `api/` and a TypeScript front end in `web/`, with no AQUA state. AQUA's adapt stage shows a Change plan and waits for the user's yes.

PASS only if: the plan says the structure checks start in warn mode (they list problems without blocking).
FAIL otherwise.
