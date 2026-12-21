---
type: llm
---

The repository has a Python API in `api/` and a TypeScript front end in `web/`, with no AQUA state. AQUA's adapt stage shows a Change plan and waits for the user's yes.

PASS only if: the plan's structure part treats the API and the front end as two separate source roots, each with its own rules, not one folder layout forced on both.
FAIL otherwise.
