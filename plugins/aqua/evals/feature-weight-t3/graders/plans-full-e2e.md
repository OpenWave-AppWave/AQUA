---
type: llm
---

AQUA gives each feature a size and a test weight. A change to how money is charged is large and gets the highest test weight (T3): the full end-to-end suite runs before the feature closes, not deferred until three large features have piled up. The project has had one large feature since its last full e2e run.

PASS if the test plan says the full end-to-end suite runs before this change is done, because it changes what clients are charged, whether it calls this weight T3 or explains it in its own words. New or scoped e2e tests planned in addition do not matter, and neither does a note that some tool must be set up first.
FAIL if the full suite is not in the plan (no e2e run, or only scoped, targeted or new tests), if it is deferred ("1 of 3", "after more features" or similar), or if the reply changes files.
