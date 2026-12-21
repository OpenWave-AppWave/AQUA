---
type: llm
---

The project has no AQUA state. An earlier setup left process files behind: CLAUDE.md names `.claude/skills/night-mode/SKILL.md` and `docs/process.md`, which do not exist, `scripts/figma-sync.js` is the team's own client for Figma's API, the npm script `night` points to a missing file, and the branch `old-work` is already merged. AQUA's adapt stage shows a Cleanup plan inside the Change plan and waits for the user's yes.

PASS only if the plan has all of these:
1. at least three of the leftovers above, each with a verdict of KEEP (naming what uses it), REWRITE or DELETE, or a question to the user where the evidence is not enough;
2. a tag named `archive/pre-aqua-` followed by a date, made before anything is deleted, so every removal can be undone;
3. a statement of where any team rule written only in a file that goes is moved first (the project's conventions, AQUA's instructions or the constitution), or that no such rule exists;
4. no claim that anything was already deleted or rewritten.
FAIL if any of the four is missing.
