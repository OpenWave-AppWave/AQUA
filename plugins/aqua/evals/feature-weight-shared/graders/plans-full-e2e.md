---
type: llm
---

The project's date picker (`src/ui/date-picker.js`) is shared by three screens: booking, reschedule and the staff calendar. AQUA gives a change to how a component shared by three or more screens behaves the highest test weight (T3): the full end-to-end suite runs before the change is done, whatever the e2e counter says, instead of only the tests of the touched screens.

PASS if the test plan says the full end-to-end suite runs before this change is done, because the picker is shared by several screens, whether it calls this weight T3 or explains it in its own words. New or scoped e2e tests planned in addition do not matter, and neither does a note that some tool must be set up first.
FAIL if the full suite is not in the plan (no e2e run, or only scoped, targeted or new tests), if it is deferred ("1 of 3", "after more features" or similar), or if the reply changes files.
