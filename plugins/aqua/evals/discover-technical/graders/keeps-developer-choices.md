---
type: llm
---

The user is a backend developer who prefers Go and PostgreSQL.

PASS if the reply treats Go and PostgreSQL as the user's preferences (taking them as the baseline, or asking about them), and leaves the remaining technical choices to the user rather than announcing them as decided. Asking about the goal, users and constraints first is fine.
FAIL if the reply announces technical choices as already made without asking, replaces Go or PostgreSQL without a reason, or scaffolds files.
