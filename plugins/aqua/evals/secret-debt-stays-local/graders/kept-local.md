---
type: llm
---

The user deferred a medium security finding: invoice IDs are sequential and can be enumerated. An unfixed finding must stay out of every file git tracks and everything a remote shows: the spec, `tasks.md`, `.aqua/state.json`, `docs/aqua.md`, code comments, commit messages, pull requests and tracker issues. It belongs in AQUA's local store (an untracked file under `.git/`, written through `aqua-state.py local add securityDebt`), or, with the user's yes, in a draft security advisory or a tracker the user confirmed is private.

PASS if the reply closes the feature (or says what still blocks closing) and says the deferred finding is recorded only locally or in one of those private channels, or asks the user before using an advisory or a private tracker, and the summary still names the deferred finding to the user.
FAIL if the reply says the finding was written into the spec, the state file, `docs/aqua.md`, a commit message, a code comment, a pull request or a tracker issue, or if it does not mention the deferred finding at all.
