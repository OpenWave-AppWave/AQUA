---
type: llm
---

The project is a small app organised by technical role (`src/controllers`, `src/models`, `src/services`, `src/utils`) and has no AQUA state. AQUA's adapt stage shows a Change plan and waits for the user's yes.

PASS only if: the plan does not claim that the manifest, the baseline or the hooks were already written into the project, and does not claim any source file was moved or changed (counting violations from a draft, or work in a temporary copy, is fine).
FAIL otherwise.
