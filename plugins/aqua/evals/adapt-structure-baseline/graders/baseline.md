---
type: llm
---

The project is a small app organised by technical role (`src/controllers`, `src/models`, `src/services`, `src/utils`) and has no AQUA state. AQUA's adapt stage shows a Change plan and waits for the user's yes.

PASS only if: the plan says the existing files that do not match are recorded as they are (a baseline) so that only new violations count.
FAIL otherwise.
