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

First read, relative to this skill's directory:
`../aqua/references/protocol.md`, `../aqua/references/testing.md`,
`../aqua/references/security-stack.md`, `../aqua/references/security-method.md`,
`../aqua/references/structure.md`
when `.aqua/structure.json` exists, `../aqua/references/map.md` when
`docs/architecture/system.md` exists, for UI work
`../aqua/references/design-stack.md` (and, when `design` is set, the
sections Rules, Refresh and Building from the design of
`../aqua-figma/SKILL.md`, running its script as
`"${CLAUDE_SKILL_DIR}/../aqua-figma/scripts/figma.py"`),
and for
work on an API between parts
`../aqua/references/contract.md`. Then load `.aqua/state.json`.

If any of stages 1 to 5 is still `pending`, put the request first in
`features.queue`, say which stage runs first, and hand back to `aqua`.
Stages marked `done` or `skipped` are fine.

Branches, commits and pull requests follow the Git section of the
protocol.

Three things carry every feature: **Spec Kit** for the shape of the work,
**Ponytail** for how little code it takes, and the **security stack** for
whether it is safe to ship.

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
  top. The queue is what allows the full e2e suite to be batched.
- `next`: take the first item in the queue. When `git.landing` is `pr`,
  skip every item that already has a branch
  (`git branch -a --list '*/<id>' '*-<id>'`): it is in review or was
  started earlier. Name the items you skipped. An item with `spec` continues
  that existing spec: skip 3.1, 3.2 and 3.4 (3.3 still opens the tracker
  issue), run `speckit-analyze` on it, and implement its unchecked tasks.
  Record the skipped steps as `research`, `questions` and `specify` with
  `--skip "continues <spec>"`. Showing the plan and tasks (`planShown`) is
  still required.

## 1. Size it

Classify before any other work on the request, and give it its test weight
from `testing.md`: T0 or T1 for small, T2 for large, and T3 whenever its row
matches. T3 never makes a change large. Tell the user both with the reason
in one line, such as "Small, T1: changes how dates show in the booking
list". When the user is not technical (`local.technical` is `false`), say the
size in plain words and leave the weight out. They can overrule the size, and raise the weight.

**Large** if any of these is true:

- a new user-facing capability or a new flow
- a change to the data model, a migration, or a public API contract
- anything in authentication, authorization, payments or personal data
- a new external integration or a new runtime dependency of substance
- it spans several modules or layers, or more than about a day of work
- the right approach is not obvious

**Small** otherwise: a bug fix, a copy or style change, a config change, a
contained refactor, a small addition inside an existing pattern.

When in doubt between the two, ask one question that would settle it. If it
is still unclear, treat it as large.

### Start the feature

Before the first edit, on both paths:

1. When `git.landing` is `pr` and you are on the default branch, create the
   feature's branch from it. Name it after the item's id, a short kebab-case
   slug of its title: `feat/<id>` for a large feature, `fix/<id>` for a bug
   fix, `chore/<id>` for any other small change. When `git.conventions`
   names another pattern, follow it with the id as its description, so the
   name still ends with the id. When `git.landing` is `direct`, work on the
   default branch.
2. Record the feature's `branch` and `base` in its queue item, adding the
   request as the first item if it is not in the queue. `base` is the commit
   the feature starts from (`git rev-parse HEAD`). The feature's diff is
   `git diff <base>` plus the untracked files `git status --short` lists.

A large item also records each step it completes, with
`python3 "${CLAUDE_SKILL_DIR}/../aqua/scripts/aqua-state.py" step <id> <name>`
(`<name>` is in the sections below). A step the user tells you to skip is
recorded with `--skip "<reason>"`. Never skip one on your own: the plugin's
guard blocks edits to project files and commits on the feature's branch
until `planShown` (and `tasksSynced` with a tracker on) are recorded. Spec
files, `.aqua/` and `.specify/` stay writable.

## 2. Small change: lean path

No Spec Kit, no research phase, no minimum question count.

1. Turn on Ponytail (invoke the `ponytail` skill). Read the code the change
   touches and every place it must reach. In an adapted project, run the
   before-checks `testing.md` asks for now, before the first edit.
2. Make the smallest change that fully solves it. Add or adjust a test when
   the change touches logic that can break. With a structure manifest, put
   new code where `structure.md` says (an existing feature's folder, or a new
   `features/<name>/` named in domain language), never in a catch-all folder,
   and run `structure-check.py files` on what you touched.
3. Security: if the change touches untrusted input, auth, secrets, file or
   network access, or dependencies, run the gate from section 3.7. Otherwise
   run `/security-review` on the feature's diff. The security stack
   reference says what to do before running it and what to do when it
   cannot run.
4. UI change: check it in the browser against `DESIGN.md`, and with
   `design` set, against the design as `aqua-figma` says.
5. Run lint, typecheck, unit and smoke, plus what the weight adds. All
   must pass as `testing.md` defines.
6. With a product map, settle it as `map.md` ("Keeping it true") says. Then
   commit with a message that says what changed and why, and close the
   branch as 3.10 step 3 describes. Add a line to `features.history`, with
   the item's `map` and `screens` when it has them. If a
   tracker is on and the change came from an issue, update that issue. Do
   not create new issues for small changes.

If the change grows past the "small" criteria while you work, stop, say so,
and restart it as large.

## 3. Large feature: full path

This path needs the `speckit-*` skills listed in
`../aqua/references/speckit.md`. If one is missing, say so and stop. Small
changes still work.

### 3.1 Research

Research how to do this well before proposing anything. Use the researcher
agent, or parallel research threads, for the points below. The researcher
agent has web tools only. Read the code yourself first and give it the facts
it needs: the stack and versions, what already exists to reuse, and the
shape of the feature. Leave out secret values, host names, customer data and
anything else that must not end up in a search query.

- how this kind of feature is built properly: established patterns, the
  framework's own recommended way, known pitfalls and failure modes
- what already exists in the codebase to reuse; with a product map, start
  from `system.md` and the flows the feature touches
- **packages** that could help: check the standard library and the installed
  toolkit first (`toolkit.packages`, including the ones deferred until
  needed), then candidates, compared as in the protocol
- **skills** that could help: installed ones first, then a search with
  `find-skills` for this specific kind of work
- security implications: what an attacker would try against this feature
- for UI: reference patterns and the parts of `DESIGN.md` that apply
- for an API between parts: the contract and what changes in it, as
  `contract.md` describes

Give the user a short brief: the recommended approach, the alternatives worth
knowing, the packages and skills you propose to use, and the risks. Record
`research`.

### 3.2 Questions (minimum 3)

Ask at least 3 questions about this feature, grounded in the research:

- scope: what is in the first version and what is explicitly out
- behaviour at the edges: limits, empty and error states, concurrency,
  permissions, what happens to existing data
- approach, where the research found two reasonable ones
- each new package or skill you propose: take it, or build without it
- acceptance: how the user will judge that it works
- rollout: feature flag, migration order, backward compatibility
- architecture review, unless `local.architectureReview` settles it: whether
  the user wants to pick and approve the design first, as
  `../aqua/references/architecture.md` says. It does not count towards the 3.

Record `questions` once they are answered.

With a user who is not technical (`local.technical` is `false`), ask only
about what users see and do, the content, and how they will judge that it
works. Decide the approach, packages and rollout yourself and say them in
one plain line. Never offer them the architecture review.

### 3.3 Tracker: open

If `tracker.type` is not `none`, follow `aqua-tracker`, through the
`tracker-sync` agent where it exists, to create the feature's
parent issue now and move it to in progress. Record `trackerOpen`.

### 3.4 Specify

Run the full Spec Kit flow. Do not skip the gates on a large feature.

1. With a product map, write what this feature changes into its flows first:
   a new one as `planned`, a live one as `changing`, with its id in
   `feature:`. A flow the user already designed for it stays as it is and
   its process, screens, data and rules go into the spec. A design waits
   for the user's approval when all three hold: the item is large, the user
   writes code (`local.technical` is not `false`), and they want the review
   (`local.architectureReview` is `always`, or they say yes when asked; never
   with `never`). Then `map.py open` each flow this feature changes. The
   plugin's hook holds back the item's code until the user approves or drops
   it. Nothing else waits.
   Then `speckit-specify` with the feature description and the answers from 3.2.
   Describe what and why, not how.
2. Add the feature's security requirements to the spec: from the research on
   what an attacker would try and the Map phase of `security-method.md`, and
   with `security-requirement-extraction` too when it is installed. Write each abuse case as a requirement
   the feature meets ("rejects a reset token older than one hour"), never as
   a recipe for the attack or a gap in the current code: the spec is
   committed. "Where findings go" in the security stack reference says why.
3. `speckit-clarify` to close remaining ambiguity. Its questions go to the
   user.
4. `speckit-checklist` to validate the requirements.
   With the architecture review on, run it now, as
   `../aqua/references/architecture.md` says, and go on only when
   `architecture.py status <id>` prints `approved`, or `none` after the
   user dropped the review.
5. `speckit-plan` with the stack and the chosen packages. After an
   architecture review, the plan follows the approved `architecture.md`
   and the `architect` agent is not asked again. The plan names the
   feature folder (new or existing) and any dependency on another feature; a
   new pair goes into `crossFeature` only with the user's yes, and the
   plan never reaches into another feature's internals. Otherwise, where the
   `architect` agent exists, ask it for the design first and give its
   answer to `speckit-plan`, which this session runs. Ponytail applies to
   the plan: every new dependency, abstraction, service or table in the plan
   needs a reason tied to a requirement. Remove what has none. Run
   `sharp-edges` over new API or config surface. When the API between parts
   changes, the plan changes the contract first.
6. `speckit-tasks`. Each user-facing behaviour gets a test task. E2E coverage
   for the feature is part of the task list, unless the project has no e2e
   runner yet (see `testing.md`).
7. `speckit-analyze` before any code is written. Resolve what it finds in the
   spec, plan or tasks, not later in code.

Record `specify` when `speckit-analyze` is clean. Show the user the plan
summary and the task list before implementing, then record `planShown`. After
an architecture review, record it only once the user has said yes to the plan.

### 3.5 Tracker: tasks

If a tracker is on, sync the tasks from `tasks.md` as child issues through
`aqua-tracker`, using the `tracker-sync` agent where it exists. Record `tasksSynced`.

### 3.6 Implement

In an adapted project, first run the before-checks `testing.md` asks for.
With `design` set, UI tasks follow `aqua-figma` "Building from the
design": tokens first, components in build order, then screens.
Then run `speckit-implement` with Ponytail on. Delegate to the project agents
where they exist: implementer for tasks, designer for UI, in parallel only
for tasks marked independent. Tests are written with the code, not after.
Install a package only when the task that needs it is reached, and run the
audit command when you do. Commit in logical steps on the branch the
feature started on.
Keep tracker issues moving as tasks complete.

### 3.7 Security gate

AQUA's own method, `../aqua/references/security-method.md`, on the feature's
full diff from its `base`. It needs no installed skill:

1. Open a run: `security-check.py start --scope feature --label <id> --base
   <base>`. Map the change, review it, and record the candidates with `add`
   (an empty list when none).
2. Have every candidate checked by a separate agent with
   `../aqua/references/security-verify.md`, and apply its reply with
   `verify`. If an agent cannot be started, check them yourself and say so
   (`"verifier": "same-session"`). A refuted finding is dropped.
3. Add depth from what is installed, as `security-stack.md` lists:
   `differential-review`, a `semgrep` scan with metrics off and named
   rulesets, `/security-review` (or the review by hand it describes when it
   cannot run), and the dependency audit if a package was added. Their
   findings go into the same run (`import-sarif`, `add`) and are checked like
   the rest. Record each tool with `tool`. A tool that is missing is
   `skipped`, never a gap.
4. `security-check.py gate <run>`. Fix every confirmed critical and high
   finding, then repeat 1 to 4 as a new run on the fixed code: the last run
   decides. For each confirmed medium and low finding the user decides: fix
   now, defer, or accept with a reason (`set`).
5. When the gate passes, run `security-check.py gate <run> --record` and
   `aqua-state.py step <id> securityGate`.

Give a security reviewer agent the first review and the check as two separate
runs, so the check starts from the claim and the code, never from the first
run's reasoning. Its scan skills that wait for the user's approval, such as the
Trail of Bits `semgrep` skill, and `/security-review`, the independent second
pass, run in the main session: a subagent cannot ask the user anything.

A deferred or accepted finding goes to the local store, and to an advisory
draft or a private tracker only with the user's yes, as "Where findings go" in
the security stack reference says. It never goes into the spec, `tasks.md`, the
state file, a commit, a pull request or a public issue. Commits and tests for a
fix say what the code now does, not what was possible before.

### 3.8 Review for excess

Run `ponytail-review` on the diff. Remove code, options and abstractions the
spec does not require. For UI, run the design review and accessibility pass
from the design stack reference. Record `excessReview`.

### 3.9 Tests

Follow `testing.md` exactly, through the `test-runner` agent where it
exists:

1. lint, typecheck, the contract check if set, full unit suite, smoke
   tests. Every time.
2. the feature's own new e2e specs, tagged as `testing.md` says, and
   scoped e2e for what it touched.
3. T3: run the **full e2e suite** now and reset the counter. T2: add 1 to
   `features.largeSinceE2E`, and run the full suite if the counter has
   reached 3 or no further large feature is queued, then reset it.
   Otherwise defer and say "full e2e deferred, N of 3".

Record `tests` on a green run. Nothing is closed on a red run.

### 3.10 Close

1. With a structure manifest, run `structure-check.py full` and the project's
   `commands.boundaries`. In `block` mode a new violation stops the close;
   in `warn` mode list each in the summary. Never fix one by loosening the
   manifest, its baseline or a tool's config.
2. Check the result against the spec's acceptance criteria and say which are
   met. After an architecture review, also compare the code with
   `architecture.md`: its parts, data stores, integrations and dependencies.
   Name each difference in the summary, and fix the code or have the user
   approve the changed design. Run `speckit-converge` if the code and the spec drifted apart. On a
   large feature, run `aqua-state.py trace`: it finds a missing spec, plan or
   task file, requirements and tasks without Spec Kit's numbers (a plan or
   task list written by hand instead of with the skills), and tasks still
   open. Never block the close on it. Name each gap in the summary (step 7)
   and put it in the history entry's `traceGaps`, so the next person sees that
   the trace is incomplete. Fix a gap that is cheap and true, such as a
   task that was done and not ticked; do not invent a trace afterwards.
3. With a product map, settle it as `map.md` ("Keeping it true") says.
   Final commit, then close the branch the way the project lands changes:
   - `pr`: push the branch and open a pull request with the project's
     template filled in, if `local.permissions.autoPush` allows it or the
     user says so. The description says what the feature does; security
     fixes appear as behaviour ("tokens expire after one hour"), and open
     findings do not appear at all.
     Otherwise give the user the branch name and the commands to push it and
     open the pull request. When its pull request is already open, the push
     updates it. The feature is in review until the pull request is merged.
   - `direct`: the commits are already on the default branch. Push only if
     `local.permissions.autoPush` allows it or the user says so.

   Then switch back to the default branch, so the next item starts from it.
   If the next item builds on a feature that is not merged yet, ask the user
   whether to wait for the merge or to start from that feature's branch.
4. Update the state file: remove the item from the queue, add the history
   entry with weight, spec path, branch, pull request link, tracker key,
   test results, the item's `steps`, its `map` and its `screens` when it has them.
   Security findings stay out of the history entry; the local store holds
   them.
5. Tracker: move the issues to done or review and add the summary comment.
6. If the feature introduced a convention, a command or a new part of the
   architecture, update the project's instructions through `aqua-finalize`.
7. Summarise for the user: what was built, test results, security findings
   with their status and where each one is recorded, how they were checked
   (independent or same session), which optional tools ran, what was deferred, what
   is next in the queue, and every step of the loop that is missing or was
   skipped, with its reason. Open entries in the local store's `securityDebt`
   are listed in every feature summary until they are fixed or accepted,
   and so are `proposed` rows of `design/deviations.md`.

Then continue with the next queued item.
