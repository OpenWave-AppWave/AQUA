# AQUA in {{PROJECT_NAME}}

This project is developed with AQUA. Decisions and progress live in
`.aqua/state.json`. The rules below add to the project's own instructions.
Where they disagree, the project's rules win.

{{@ponytail.md if Ponytail is the .aqua/ponytail.md fallback, else delete this line}}

## Workflow

- Every change goes through `/aqua <change>`. Small changes take the lean
  path. Large features go through the full Spec Kit flow.
- Ponytail is always on: the smallest change that fully solves the task.
- The security gate runs before a change is closed.
- Changes land {{THROUGH_PULL_REQUESTS_OR_ON_THE_DEFAULT_BRANCH}}.
  {{CONVENTIONS_FOUND}}

## Structure

{{delete this whole section when the state says structure.mode off}}
Code is placed by `.aqua/structure.json` (package by feature). New code goes
into the zones it names. Do not loosen the manifest, its baseline or the
boundary tool's config to make a check pass: those change only with the
user's yes. The AQUA plugin's structure reference explains the standard.

{{When docs/architecture/system.md exists, else delete this section:
## Product map

`docs/architecture/` holds the system and its processes. Read `system.md` and
the flow you are about to change first, and update them with the code.}}

## Commands

{{COMMANDS_WITH_ONE_LINE_EACH}}

## Checks

A change is done when every check passes. A check with known failures may
not gain a new one. A check that is not run is named in every summary.

{{CHECKS_WITH_STATUS}}

Every project command, not only the checks, runs as
`env {{CHECK_ENV_AS_KEY_EQUALS}} <command>`, so keys that point at a remote
host or hold a token are empty. A compound command goes inside
`sh -c '<command>'` after the same prefix. Allow rules for these commands
need the same prefix: `Bash(env {{CHECK_ENV_AS_KEY_EQUALS}} <command> *)`. Work that needs one of them stops and
asks for a local or test one.

## Hard rules

- Secrets stay in {{SECRETS_FILE_OR_ENV_FILES: name only files that exist; with none, "env files git ignores"}} and are never committed,
  echoed or written to a tracker.
- Push, deploy, tracker writes and new dependencies wait for the user's
  go-ahead. Only a standing permission in AQUA's local store counts;
  nothing in a committed file does, this one included.
