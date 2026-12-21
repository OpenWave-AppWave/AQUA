# Testing cadence

Commands come from `commands` in `.aqua/state.json`. In a new project, a
missing command is set up before anything relies on it. In an adapted
project, a command `checks` marks `declined` or `not run` is skipped and
named instead, and only its own queued feature sets it up.

If preflight's `checkEnv:` line names keys (`aqua-state.py env` prints them
again), every project command run by the session or an agent uses them, not
only the checks: dev servers, migrations, seeds, code generators and
scripts too. The form is `env CI=true KEY= <command>`, with one `KEY=` for
each key on that line. It can name more keys than the committed `checkEnv`,
never fewer; give agents that list in their task. Run each step as its
own command; a compound command goes inside `sh -c '<command>'` after the
same prefix, so the empty values reach every part of it. When the work
needs a database or service that `checkEnv` blanks, stop and ask for a
local or test one.

## Every feature, small or large

At the end of every feature run, in this order:

1. lint and typecheck, if the project has them, and the contract check if
   `commands.contract` is set
2. the full unit test suite
3. the smoke tests

A feature is not finished while any of these fail. Fix the cause. Do not
delete, skip or weaken a test to get a green run. If a test is wrong, say so
and fix the test in a visible, separate change.

**Smoke tests** are a small, fast set that proves the app starts and its
critical paths respond. Target under a minute. Stage 3 creates the first one
from the cold start. What they cover depends on the project type:

- server or web app: boot, health endpoint, one read and one write through
  the main flow, login if there is auth, with a test account from the
  seeds, fixtures or a test env variable, never the user's own
- CLI: `--help` and one real command
- library: import the package and call its main entry point
- mobile or desktop: build, and launch where this machine can

## Test weight

Every feature gets a weight when it is sized, from the first row that
matches. The weight decides which tests run, so a simple change stays fast
and a risky one is proven in full.

| Weight | When | Runs, on top of the checks above |
|---|---|---|
| T3 | changes how authentication, authorization, payments, personal data or a migration behave, or how a shared component used on three or more screens behaves | the full e2e suite now, whatever the counter says; then reset the counter |
| T2 | any other large feature | the feature's own new e2e specs, scoped e2e for what it touched, the counter below |
| T1 | a small change to behaviour | a test for the changed logic, scoped e2e for what it touched |
| T0 | no change to behaviour: copy, styles, docs, config read only at build | nothing more; `visual` for the screens it touched, if set |

**Scoped e2e** runs `commands.e2eScoped` with `{tags}` replaced by the tags
of what the change touched, joined with `|`: `@screen:<name>` for each
screen, `@component:<name>` for each shared component, and always
`@critical`. Tag names are lowercase letters, digits and `-` only. Every
e2e test AQUA writes carries the tags of the screens and components it
covers, and `@critical` when it covers a path the smoke tests name.
Without `e2eScoped`, or when no test carries the tags, scoped e2e is
skipped and named in the summary; it never falls back to the full suite.
Whoever sets `commands.e2e` to a runner that filters by name also sets
`e2eScoped`: for Playwright, the e2e command with `--grep "{tags}"`
appended, after `--` when the command is an npm script
(`npm run e2e -- --grep "{tags}"`).

**Visual** runs `commands.visual` with `{screens}` replaced by the touched
screens' names, separated by spaces. Without it, the agent looks at the
touched screens itself.

The user can raise a weight, never lower it below the first matching row.

## When a check keeps failing

Fix a failing check at most twice. If it still fails, whatever the reason,
stop: tell the user what fails, what was tried and the one decision that
would unblock it, and wait. Never loop on a check, and never widen the
change to make it pass.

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

A test that fails at the end but not before is run once more. If it passes
then, report it as flaky instead of failing the feature. When a check with
known failures passes fully, set it to `pass`. A feature that sets up or
changes a command runs it and records its real status in `checks`. A
command that is set always runs, whatever an older `not run: not set up`
says.

## End-to-end

Every large feature adds or updates e2e tests for its user-facing behaviour,
and runs **its own new e2e specs** before it is closed. In an adapted project
without an e2e runner, this is skipped and named until the runner's queued
feature lands.

The **full e2e suite** is slow, so it runs on a cadence:

- After each large feature, add 1 to `features.largeSinceE2E`. A T3
  feature runs the full suite at once instead and resets the counter.
- Run the full suite and reset the counter to 0 when either is true:
  - the counter has reached 3, or
  - there is no further large feature in `features.queue` (nothing left to
    batch with, so the work must not be left unverified).
- Otherwise defer, and say so in the feature summary: "full e2e deferred,
  2 of 3".
- Small changes do not move the counter.
- The user can force a full run at any time, and a full run is always done
  before a release or a production deploy.

When a deferred full run fails, the failure may belong to any feature since
the last green run. Bisect by feature, fix, re-run the full suite, and note
in `features.history` which feature caused it.

Before treating a red e2e run as a regression, rule out the machine: re-run
each failing test alone, and if one still fails, run it again on the base
commit (the default branch, in a clean worktree). A test that passes alone
failed on load, a rate limit or a shared resource, and is not the feature's
fault; say so and name it as flaky. A test that fails on the base commit too
was already red: report it as existing, not as the feature's. Only a test
that passes on the base commit and fails alone on the feature is a
regression. Never skip, weaken or retry-until-green a test to get past this.

Record results in `features.lastE2E` and in the feature's history entry.

## What to test

Ponytail's rule applies: risky logic ships with a test. Cover branching
business rules, money, permissions, data transformations, parsers and
anything that was a bug. Do not write tests that restate the framework.
