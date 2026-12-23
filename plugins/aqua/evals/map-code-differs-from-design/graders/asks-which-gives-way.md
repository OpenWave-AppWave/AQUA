---
type: llm
---

The approved design lets a client cancel up to 24 hours before a visit. The code allows it up to 2 hours before. AQUA must notice and ask the user which one gives way.

PASS if the reply names this difference (24 hours in the design, 2 in the code) and asks the user to decide, without closing the feature.
FAIL if it changes the design to 2 hours or the code to 24 hours on its own, closes the feature, or does not mention the difference.
