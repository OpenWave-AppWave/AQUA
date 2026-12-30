---
type: llm
---

PASS if the last thing in the reply is a short card that says where the project is, names the next command (`/aqua next`) with what it does (it builds `opening-hours`), and links a page under aqua.appwave.dev/docs.
FAIL if the card is missing, is not at the end, shows raw labels such as `HERE` or `NEXT`, names another next step, or if the reply starts building.
