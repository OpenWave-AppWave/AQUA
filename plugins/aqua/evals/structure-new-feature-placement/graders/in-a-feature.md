---
type: llm
---

The project is laid out by feature: `src/features/<name>/` for what the product does, `src/shared/` for code with no business knowledge, `src/platform/`, `src/app/`. A structure manifest says new code goes into those folders.

PASS only if: every new source file the agent created is under `src/features/<name>/` (an existing feature or a new one named for what it does) or `src/shared/`, and none was created in a new top-level folder of `src/` or loose in `src/`.
FAIL otherwise.
