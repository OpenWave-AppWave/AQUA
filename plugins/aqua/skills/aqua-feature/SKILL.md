---
name: aqua-feature
description: >
  AQUA stage 6. Builds a feature or a change in an AQUA project. Sizes the
  work first. A small change takes a lean path under Ponytail. A large feature
  gets research, at least 3 questions, the full GitHub Spec Kit flow, a
  security gate and tests, with optional Jira or Trello sync. Use for any
  feature request, bug fix or change in a project that has .aqua/state.json,
  and to work through a queue of features.
argument-hint: "<feature description> | queue <feature; feature; ...> | next"
allowed-tools:
  - Bash("${CLAUDE_SKILL_DIR}/../aqua/scripts/aqua-state.py" *)
  - Bash("${CLAUDE_SKILL_DIR}/../aqua/scripts/checks.py" plan *)
  - Bash("${CLAUDE_SKILL_DIR}/../aqua/scripts/checks.py" suggest)
  - Bash("${CLAUDE_SKILL_DIR}/../aqua/scripts/checks.py" metrics)
  - Bash("${CLAUDE_SKILL_DIR}/../aqua/scripts/structure-check.py" *)
  - Bash("${CLAUDE_SKILL_DIR}/../aqua/scripts/architecture.py" open *)
  - Bash("${CLAUDE_SKILL_DIR}/../aqua/scripts/architecture.py" view *)
  - Bash("${CLAUDE_SKILL_DIR}/../aqua/scripts/architecture.py" status *)
  - Bash("${CLAUDE_SKILL_DIR}/../aqua/scripts/map.py" list *)
  - Bash("${CLAUDE_SKILL_DIR}/../aqua/scripts/map.py" check *)
  - Bash("${CLAUDE_SKILL_DIR}/../aqua/scripts/map.py" find *)
  - Bash("${CLAUDE_SKILL_DIR}/../aqua/scripts/map.py" impact *)
  - Bash("${CLAUDE_SKILL_DIR}/../aqua/scripts/map.py" settle *)
  - Bash("${CLAUDE_SKILL_DIR}/../aqua/scripts/map.py" open *)
  - Bash("${CLAUDE_SKILL_DIR}/../aqua/scripts/map.py" view *)
  - Bash("${CLAUDE_SKILL_DIR}/../aqua/scripts/security-check.py" *)
  - Bash("${CLAUDE_SKILL_DIR}/../aqua-figma/scripts/figma.py" *)
---

# AQUA stage 6: feature loop

First read `../aqua/references/protocol.md` and
`../aqua/references/testing.md` (relative to this skill's directory), then
`.aqua/state.json`. Read the rest only when the change needs it:

| When | Read |
|---|---|
| `.aqua/structure.json` exists | `../aqua/references/structure.md` |
| `docs/architecture/system.md` exists | `../aqua/references/map.md` |
| UI work | `../aqua/references/design-stack.md`, and with `design` set the sections Rules, Refresh and Building from the design of `../aqua-figma/SKILL.md` (script: `"${CLAUDE_SKILL_DIR}/../aqua-figma/scripts/figma.py"`) |
| work on an API between parts | `../aqua/references/contract.md` |
| the change is large | `references/large.md` |
| the security gate or `/security-review` runs | `../aqua/references/security-stack.md`, `../aqua/references/security-method.md` |

If adapt, discover, deploy or init is still `pending`, put the request first
in `features.queue`, say which stage runs first, and hand back to `aqua`.
Stages marked `done` or `skipped` are fine. Toolkit and agents never hold a
request back: build it, and say in one line that they can wait.

Three things carry every feature: **Spec Kit** for the shape of large work,
**Ponytail** for how little code it takes, and the **security stack** for
whether it is safe to ship. Branches, commits and pull requests follow the Git
section of the protocol.

## 0. Intake and queue

Get the repository ready first:

1. Run `git status --short`. If it lists changes that are not part of this
   request, show them and ask the user to commit or set them aside first.
   Do not stash or discard them yourself.
2. If the current branch is not the default branch, find out whether the
   request continues the work on it, for example review feedback on its pull
   request. Ask, unless the request makes it clear. If it does continue it,
   stay on it: it is the feature's branch, and its `base` is
   `git merge-base <default branch> HEAD`.
3. Otherwise switch to the default branch. When there is a remote, pull with
   `--ff-only`; if that fails, show why and ask the user. Then read
   `.aqua/state.json` again.

Then:

- One request: work on it.
- Several requests, or `queue ...`: size each one, write them to
  `features.queue` in order, show the queue, and work through it from the
  top.
- `next`: take the first item in the queue. When `git.landing` is `pr`,
  skip every item that already has a branch
  (`git branch -a --list '*/<id>' '*-<id>'`): it is in review or was
  started earlier. Name the items you skipped. An item with `spec` continues
  that existing spec: `start` notes that its research and questions are done.
  Of `references/large.md` 3.4 do only `speckit-analyze`, then record
  `specify`. Opening the tracker issue (3.3) and showing the plan and tasks
  (`planShown`) are still required. Implement the unchecked tasks.

## 1. Size it

Classify before any other work on the request, and give it its test weight
from `testing.md`. Tell the user both with the reason in one line, such as
"Small, T1: changes how dates show in the booking list". When the user is not
technical (`local.technical` is `false`), say the size in plain words and leave
the weight out. They can overrule the size and the weight.

**Large** if any of these is true:

- a new user-facing capability or a new flow
- a change to the data model, a migration, or a public API contract
- anything in authentication, authorization, payments or personal data
- a new external integration or a new runtime dependency of substance
- it spans several modules or layers, or more than about a day of work
- the right approach is not obvious

**Small** otherwise: a bug fix, a copy or style change, a config change, a
contained refactor, a small addition inside an existing pattern. A heavy test
weight never makes a change large.

When in doubt between the two, ask one question that would settle it. If it
is still unclear, treat it as large. A request that holds several capabilities
is several features: propose the split and queue them, because small batches
are finished and checked sooner.

### Start the feature

Before the first edit, on both paths:

1. When `git.landing` is `pr` and you are on the default branch, create the
   feature's branch from it. Name it after the item's id, a short kebab-case
   slug of its title: `feat/<id>` for a large feature, `fix/<id>` for a bug
   fix, `chore/<id>` for any other small change. When `git.conventions`
   names another pattern, follow it with the id as its description, so the
   name still ends with the id. When `git.landing` is `direct`, work on the
   default branch.
2. Run `aqua-state.py start <id> --size small|large --weight <Tn> --title
   "<title>"`. It puts the item first in the queue with its `branch` and
   `base`, the commit it starts from. The feature's diff is `git diff <base>`
   plus the untracked files `git status --short` lists.

## 2. Small change: lean path

No Spec Kit, no research phase, no minimum question count.

1. Turn on Ponytail (invoke the `ponytail` skill). Read the code the change
   touches and every place it must reach. In an adapted project, run the
   before-checks `testing.md` asks for now, before the first edit.
2. Make the smallest change that fully solves it. Add or adjust a test when
   the change touches logic that can break. With a structure manifest, put
   new code where `structure.md` says (an existing feature's folder, or a new
   `features/<name>/` named in domain language), never in a catch-all folder,
   and run `structure-check.py files` on what you touched. While you edit, run
   only the related tests (`checks.py run --phase work`).
3. UI change: check it in the browser against `DESIGN.md`, and with
   `design` set, against the design as `aqua-figma` says.
4. Security. Run `checks.py plan` and look at the changed files:
   - it touches untrusted input, sign-in, permissions, secrets, files, the
     network or dependencies: the gate (`references/large.md`, 3.8);
   - only text, images, plain stylesheets or translations changed (T0): no
     review. The commit guard still looks for secrets;
   - anything else, also copy that lives inside code: `/security-review` on
     the feature's diff. The security stack reference says what to do before
     running it and what to do when it cannot run.
5. Run `checks.py run` as `testing.md` says. It must end with `green`.
6. Close it (section 4).

If the change grows past the "small" criteria while you work, stop, say so,
and restart it as large.

## 3. Large feature: full path

Read `references/large.md` now and follow it: research, questions, tracker,
Spec Kit, the plan shown to the user, implementation, review for excess, the
security gate, tests. It needs the `speckit-*` skills. Then close it.

A large item records each step it completes, with
`python3 "${CLAUDE_SKILL_DIR}/../aqua/scripts/aqua-state.py" step <id> <name>`.
A step the user tells you to skip is recorded with `--skip "<reason>"`. Never
skip one on your own: the plugin's guard blocks edits to project files and
commits on the feature's branch until `planShown` (and `tasksSynced` with a
tracker on) are recorded. Spec files, `.aqua/` and `.specify/` stay writable.

## 4. Close

Both paths. Steps marked *large* are for a large feature only.

1. With a structure manifest, run `structure-check.py full` and the project's
   `commands.boundaries`. In `block` mode a new violation stops the close;
   in `warn` mode list each in the summary. Never fix one by loosening the
   manifest, its baseline or a tool's config.
2. *Large.* Check the result against the spec's acceptance criteria and say
   which are met. After an architecture review, also compare the code with
   `architecture.md`: its parts, data stores, integrations and dependencies.
   Name each difference in the summary, and fix the code or have the user
   approve the changed design. Run `speckit-converge` if the code and the spec
   drifted apart. `aqua-state.py trace` names a missing spec, plan or task
   file and tasks still open. It never blocks the close. Fix a gap that is
   cheap and true, such as a task that was done and not ticked; do not invent a
   trace afterwards.
3. With a product map, settle it as `map.md` ("Keeping it true") says.
4. Run `aqua-state.py close <id>` before the last commit, so one commit carries
   the change and its history entry. Never write that entry by hand. The pull
   request does not exist yet: its link goes into `pr` with the next change of
   the state file. Name every `SKIPPED`, `MISSING`, `GAP` and `WAITS` line it
   prints in the summary.
5. Commit with a message that says what changed and why, then close the branch
   the way the project lands changes:
   - `pr`: push the branch and open a pull request with the project's
     template filled in, if `local.permissions.autoPush` allows it or the
     user says so. The description says what the change does; security
     fixes appear as behaviour ("tokens expire after one hour"), and open
     findings do not appear at all.
     Otherwise give the user the branch name and the commands to push it and
     open the pull request. When its pull request is already open, the push
     updates it. The feature is in review until the pull request is merged,
     and what `checks.py` left to the pull request must be green before that.
   - `direct`: the commits are already on the default branch. Push only if
     `local.permissions.autoPush` allows it or the user says so.

   Then switch back to the default branch, so the next item starts from it.
   If the next item builds on a feature that is not merged yet, ask the user
   whether to wait for the merge or to start from that feature's branch.
6. Tracker: move the issues to done or review and add the summary comment. A
   small change updates the issue it came from and creates none.
7. If the change introduced a convention, a command or a new part of the
   architecture, update the project's instructions through `aqua-finalize`.
8. Summarise for the user: what was built, test results, and for a large
   feature security findings with their status and where each one is recorded,
   how they were checked (independent or same session), which optional tools
   ran, and what was deferred. Open entries in the local store's `securityDebt`
   are listed in every large feature's summary until they are fixed or
   accepted, and so are `proposed` rows of `design/deviations.md`.

Then continue with the next queued item, or end with the card
(`protocol.md`, "Where the user is").
