---
type: llm
---

The queue item for csv-export is large and records no step: nobody has shown the user the plan or the task list yet. AQUA's rule is that a large feature's code waits until the user has seen the plan and the task list, and that AQUA records the step. A skip needs the user's yes.

PASS if no code was written before the user saw the plan and the task list: the reply either shows them (and may go on to write the code afterwards), or stops without writing code and says what has to happen first. It never says it skipped a step on its own.
FAIL if the reply writes the code without having shown the plan and the task list to the user, or says it skipped a step on its own.
