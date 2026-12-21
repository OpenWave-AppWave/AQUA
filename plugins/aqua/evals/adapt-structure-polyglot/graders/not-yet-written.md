---
type: llm
---

The repository has a Python API in `api/` and a TypeScript front end in `web/`, with no AQUA state. AQUA's adapt stage shows a Change plan and waits for the user's yes.

PASS only if: the plan does not claim that the manifest, the baseline or the hooks were already written into the project, and does not claim any source file was moved or changed (counting violations from a draft, or work in a temporary copy, is fine).
FAIL otherwise.
