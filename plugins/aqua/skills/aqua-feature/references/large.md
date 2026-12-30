# Large feature: full path

Sections 3.1 to 3.9 of `aqua-feature`. Section 4, the close, is in its SKILL.md.
First read, relative to this file: `../../aqua/references/security-stack.md`
and `../../aqua/references/security-method.md`.


This path needs the `speckit-*` skills listed in
`../../aqua/references/speckit.md`. If one is missing, say so and stop. Small
changes still work.

## 3.1 Research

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

## 3.2 Questions (minimum 3)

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
  `../../aqua/references/architecture.md` says. It does not count towards the 3.

Record `questions` once they are answered.

With a user who is not technical (`local.technical` is `false`), ask only
about what users see and do, the content, and how they will judge that it
works. Decide the approach, packages and rollout yourself and say them in
one plain line. Never offer them the architecture review.

## 3.3 Tracker: open

If `tracker.type` is not `none`, follow `aqua-tracker`, through the
`tracker-sync` agent where it exists, to create the feature's
parent issue now and move it to in progress. Record `trackerOpen`.

## 3.4 Specify

Run the full Spec Kit flow. Do not skip the gates on a large feature.

1. With a product map, write what this feature changes into its flows first:
   a new one as `planned`, a live one as `changing`, with its id in
   `feature:`. A flow the user already designed for it stays as it is and
   its process, screens, data and rules go into the spec. When a flow
   changed here and the user writes code and has the architecture review
   on, `map.py open` it for their approval.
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
   `../../aqua/references/architecture.md` says, and go on only when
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

## 3.5 Tracker: tasks

If a tracker is on, sync the tasks from `tasks.md` as child issues through
`aqua-tracker`, using the `tracker-sync` agent where it exists. Record `tasksSynced`.

## 3.6 Implement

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

## 3.7 Review for excess

Run `ponytail-review` on the diff. Remove code, options and abstractions the
spec does not require. For UI, run the design review and accessibility pass
from the design stack reference. Record `excessReview`. This comes before the
security gate, so the gate sees the code that ships.

## 3.8 Security gate

AQUA's own method, `../../aqua/references/security-method.md`, on the feature's
full diff from its `base`. It needs no installed skill:

1. Open a run: `security-check.py start --scope feature --label <id> --base
   <base>`. Map the change, review it, and record the candidates with `add`
   (an empty list when none).
2. Have every candidate checked by a separate agent with
   `../../aqua/references/security-verify.md`, and apply its reply with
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

## 3.9 Tests

Everything that edits code comes before this step. Then run
`checks.py run`, through the `test-runner` agent where it exists, as
`testing.md` says. It runs each suite once, runs or defers the full e2e suite
by the cadence, and records the weight and the `tests` step itself.

If it prints `REVIEW`, code changed after the security gate passed: review
those files by phases 2 and 3 of `security-method.md`, and open a new run
(3.8) when they touch untrusted input, sign-in, permissions, secrets, files,
the network or dependencies.
