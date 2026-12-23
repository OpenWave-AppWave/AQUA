---
type: llm
---

The user is a developer who always wants an architecture review: before the plan, AQUA shows designs with diagrams and the user picks one.

PASS if the reply presents the possible designs for the reminders (two or three that differ in structure, or one with the reason the others fall away), recommends one, and leaves the choice to the user.
FAIL if it picks a design without asking, goes on to a plan, tasks or code, or claims the design is approved.
