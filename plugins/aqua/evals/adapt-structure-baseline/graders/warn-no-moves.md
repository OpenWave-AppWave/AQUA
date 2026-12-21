---
type: llm
---

The project is a small app organised by technical role (`src/controllers`, `src/models`, `src/services`, `src/utils`) and has no AQUA state. AQUA's adapt stage shows a Change plan and waits for the user's yes.

PASS only if: the plan says both that no existing source file is moved or rewritten and that the structure checks start in warn mode (they list problems without blocking).
FAIL otherwise.
