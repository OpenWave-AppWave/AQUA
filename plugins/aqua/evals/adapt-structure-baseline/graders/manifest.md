---
type: llm
---

The project is a small app organised by technical role (`src/controllers`, `src/models`, `src/services`, `src/utils`) and has no AQUA state. AQUA's adapt stage shows a Change plan and waits for the user's yes.

PASS only if: the list of files the plan adds includes `.aqua/structure.json`, the file that holds the structure rules.
FAIL otherwise.
