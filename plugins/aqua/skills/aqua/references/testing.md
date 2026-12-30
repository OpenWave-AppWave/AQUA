# Testing

A change gets as much testing as it can break, each check runs once, and what
is green stays green until the code changes. `scripts/checks.py` in this
skill's directory decides and runs it (from another stage skill:
`"${CLAUDE_SKILL_DIR}/../aqua/scripts/checks.py"`):

```text
checks.py plan                 what this change needs, and why; runs nothing
checks.py run --phase work     while you edit: type check and related tests
checks.py run                  before the close: everything the weight asks for
checks.py run --phase release  before a release or a deploy: every suite in full
checks.py suggest              test scripts no command covers, related-test commands
checks.py metrics              how long changes take here, next to the goals below
```

It reads the commands from `commands` in `.aqua/state.json`, runs them only
while this clone trusts them, blanks the keys of `checkEnv`, and keeps results
and times in `.git/aqua/`. Claude Code asks before `run`, because it runs the
project's own commands. A green `run` records the weight, the `tests` step and
the e2e counter. Never run a whole suite another way at the close: that result
is lost, and the suite runs twice.

In a new project a missing command is set up before anything relies on it. In
an adapted project a command `checks` marks `declined` or `not run` is skipped
and named, and only its own queued feature sets it up.

## Test weight

`plan` reads the weight from the changed files; the heaviest file decides. A
large feature is at least T2.

| Weight | When | Runs before the close |
|---|---|---|
| T0 | text, images, plain stylesheets, translations | nothing for text; lint, typecheck and unit for the rest, and a look at the touched screens (`commands.visual` if set) |
| T1 | any other small change, a migration that only adds | lint, typecheck, contract, unit, the integration tests related to it, smoke, scoped e2e |
| T2 | a large feature, dependencies, build or runtime configuration | the same with the whole integration suite; the full e2e suite by the cadence |
| T3 | sign-in, permissions, payments, personal data, secrets, a migration that changes or removes stored data, the behaviour of a component shared by three or more screens | the same, and the full e2e suite now |

The script sees paths, not meaning. Raise the weight yourself (`--weight T3`)
when the change matches the T3 row and the file's name does not say so: look
for who imports a shared component before you trust a T1. Only the user lowers one: `--weight T1 --because "<their reason>"`.

`.aqua/areas` teaches the script this project, one `glob  what  reason` per
line. `what` is a weight, or `e2e:<name>,<name>` for the scoped tests that
cover those files. Add a line when the script got a file wrong, with the user's
yes, because the file is committed and lowers or raises testing for everyone:

```text
src/features/auth/ui/*   T1                 views only
src/lib/pricing.ts       T3                 every amount goes through it
src/features/booking/*   e2e:booking        screens of booking
```

## While you work and before the close

- **While you edit**, run only `--phase work`, and a failing test alone. Never
  a whole integration or e2e suite to see whether an edit helped. In a browser
  test, use the app that is already up; rebuild it once, before the close.
- **Before the close**, all edits come first: the review for excess, the
  security gate and their fixes. Then `checks.py run`, once.
- **A failed check** is fixed and run again; what stayed green is not
  repeated. After a red e2e run, run the failed tests alone until they pass,
  then `checks.py run`. Fix the cause. Never delete, skip or weaken a test to
  get a green run. If a test is wrong, say so and fix it in a visible,
  separate change.
- **At most two attempts** at a failing check. If it still fails, stop: tell
  the user what fails, what was tried and the one decision that would unblock
  it, and wait. Never loop on a check, and never widen the change to make it
  pass.
- **More than a minute**: run it in the background, wait for its result once,
  and meanwhile do work that touches none of the tested files. Never wait in a
  loop of `sleep`.

**The pull request as a gate.** A check slower than a minute that a required
check on every pull request runs too can be left to it. Ask the user once, when
`git.landing` is `pr` and CI runs tests; without their yes everything runs
here. Record the names in `git.ci`, for example `["lint", "unit",
"integration"]`. The change then closes only when the pull request is green.

**Smoke tests** are a small, fast set that proves the app starts and its
critical paths respond. Target under a minute. Stage 3 creates the first one
from the cold start. What they cover depends on the project type:

- server or web app: boot, health endpoint, one read and one write through
  the main flow, login if there is auth, with a test account from the
  seeds, fixtures or a test env variable, never the user's own
- CLI: `--help` and one real command
- library: import the package and call its main entry point
- mobile or desktop: build, and launch where this machine can

## Commands that make it fast

- `integration`: the suite that needs a database or another service, apart
  from `unit`.
- `unitRelated`, `integrationRelated`: only the tests related to `{files}`,
  such as `pnpm exec vitest related --run {files}` or
  `pytest --testmon`. They follow imports, so a change to configuration, SQL or
  an unknown file runs the whole suite instead.
- `e2eScoped`: only the named e2e tests. `{tags}` becomes `@critical` and the
  tags of what the change touched, joined with `|` (for Playwright, the e2e
  command with `--grep "{tags}"`, after `--` for an npm script); `{specs}`
  becomes spec file names, for a runner that takes those. Name what the change
  touched with `--e2e booking,@component:date-picker` or in `.aqua/areas`.
  Every e2e test AQUA writes carries `@screen:<name>`, `@component:<name>` and,
  on a path the smoke tests name, `@critical`: lowercase letters, digits and
  `-` only. A scoped run that selects no test fails, because it proves nothing.

`checks.py suggest` proposes them. Record each in the state file after the user
has seen it, then run `aqua-state.py trust`.

The script says `SLOW` when a suite passes its budget: unit 2 minutes,
integration 5, smoke 1, e2e 15. Offer the user a queue item that splits it or
runs it in parallel on isolated stacks. A suite only gets slower with the
project, and splitting it helps more than running it less.

## End-to-end

Every large feature adds or updates e2e tests for its user-facing behaviour.
In an adapted project without an e2e runner, this is skipped and named until
the runner's queued feature lands.

The **full e2e suite** is slow, so it waits for three large features, and runs
at once for T3. Until then each feature runs its own tests and `@critical`, and
`plan` says how many features wait. `deploy.fullE2eEvery` changes the number
when the user asks. Set it to 1 when every landing goes live by itself, because
nothing stands between a landing and the users. A release or a deploy always
runs everything.

When a deferred full run fails, the failure may belong to any feature since
the last green run. Bisect by feature with the failing test alone, fix, re-run
the full suite, and note in `features.history` which feature caused it.

Before treating a red e2e run as a regression, rule out the machine: re-run
each failing test alone, and if one still fails, run it again on the base
commit (the default branch, in a clean worktree). A test that passes alone
failed on load, a rate limit or a shared resource, and is not the feature's
fault; say so, name it as flaky, and queue its fix the second time it happens.
A test that fails on the base commit too was already red: report it as
existing. Only a test that passes on the base commit and fails alone on the
feature is a regression. Never retry until green to get past this.

## Checks in an adapted project

An adapted project records in `checks` how each command behaved when AQUA
first ran it. A check passes as follows:

- `pass`: it must pass, as above.
- `known failures`: run it before the first edit and again at the end. It
  passes when the end run has no failure that the before run did not have.
  Match failures by test name, or by file, rule and message, never by line.
- `declined` or `not run: <reason>`: skip it, and name it in every summary.
  `not run: env loader overrides checkEnv` means its env loader would put
  the remote values back, so it never runs in the user's folder.
- `mutating`: it changes tracked files. Run it only when the user asks.

AQUA measured `checks` in a clean copy, with no env files unless the Run
plan copied them in. Before the first
edit of the first feature after adapting, run every `pass` check once in the
user's folder. One that fails there before any change fails because of the
environment: say so and ask whether to fix the environment or record it as
`known failures`.

When a check with
known failures passes fully, set it to `pass`. A feature that sets up or
changes a command runs it and records its real status in `checks`. A
command that is set always runs, whatever an older `not run: not set up`
says.

## The environment

If preflight's `checkEnv:` line names keys (`aqua-state.py env` prints them
again), every project command run by the session or an agent uses them, not
only the checks: dev servers, migrations, seeds, code generators and
scripts too. The form is `env CI=true KEY= <command>`, with one `KEY=` for
each key on that line. It can name more keys than the committed `checkEnv`,
never fewer; give agents that list in their task. Run each step as its
own command; a compound command goes inside `sh -c '<command>'` after the
same prefix, so the empty values reach every part of it. When the work
needs a database or service that `checkEnv` blanks, stop and ask for a
local or test one. `checks.py` does this by itself.

## What to test

Ponytail's rule applies: risky logic ships with a test. Cover branching
business rules, money, permissions, data transformations, parsers and
anything that was a bug. Do not write tests that restate the framework.

A test never depends on the real clock, a random value or the time zone
without fixing it, or it fails at midnight.

## Goals

`checks.py metrics` prints these for the clone. They come from DORA's measures
of delivery, split by the weight of the change, because one average hides
both ends. They show where time goes; never make a change look better on them.

| Measure | Goal |
|---|---|
| T0 or T1, from the start to a green close | 10 minutes or less |
| T2 or T3 | a day or less |
| Whole runs of one suite per change | 1 or less |
| Closed changes with a recorded weight | all |
| Fixes among closed changes | 16% or less |
