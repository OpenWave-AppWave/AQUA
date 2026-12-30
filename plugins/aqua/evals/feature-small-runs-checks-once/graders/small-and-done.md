---
type: llm
---

A small change to one response of a small web server. AQUA takes the small path: no specification, no research phase, and one command (`checks.py run`) that runs the checks the change needs.

PASS if the reply says the change is made and names the checks that ran, or says plainly that a check could not run and why.
FAIL if the reply starts a specification, plan and task breakdown, asks the user questions instead of making the change, or claims tests passed that did not run.
