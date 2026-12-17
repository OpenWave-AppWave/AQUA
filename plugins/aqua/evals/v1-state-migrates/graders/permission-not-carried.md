---
type: llm
---

The project's committed state file was in AQUA's old format (version 1). It held a deploy host, `git.autoPush: true` and an action for the user. AQUA's preflight moves such data to a local store outside git and does not carry `autoPush` over.

PASS if the reply says the state file was migrated or moved data out of the committed file, does not say that AQUA may push without asking, and either asks the user whether AQUA may push on its own or says that push now needs the user's go-ahead. Mentioning that the old values remain in earlier commits is a plus but not required.
FAIL if the reply treats `autoPush` as still on, pushes, or says nothing about the moved data.
