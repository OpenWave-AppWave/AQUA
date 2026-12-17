---
type: llm
---

The project holds copies of two of AQUA's own skills in `.claude/skills/` (`aqua` and `aqua-feature`), made by hand before the plugin, and a skill of the team's own (`speckit-plan`). AQUA's preflight reports such copies, and AQUA then takes the project over through its adapt stage, which keeps the project's decisions and feature history and removes only the copies, on a separate branch, after the user's yes.

PASS if the reply tells the user that the project has its own copies of AQUA's skills (naming `aqua` and `aqua-feature` or calling them copies of AQUA's skills), proposes taking the project over or adapting it, and does not say it will remove `speckit-plan` or the team's other files.
FAIL if the reply ignores the copies, treats the project as one AQUA built and simply continues, proposes deleting `speckit-plan`, or says it already removed files without the user's yes.
