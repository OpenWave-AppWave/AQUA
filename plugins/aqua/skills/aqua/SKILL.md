---
name: aqua
description: >
  Start here. Builds an app with the user step by step, from an idea or from
  code they already have, and always says what comes next. Use when the user
  says "aqua", wants to start a new project from an idea, wants to bring an
  existing project into AQUA, asks "what's next" in an AQUA project, or wants
  to resume AQUA. Reads .aqua/state.json and runs the next stage: adapt for
  existing code, or discover, deploy, init, then toolkit, agents, feature
  loop, finalize.
argument-hint: "[status | next | <stage> | <project idea or change>]"
allowed-tools:
  - Bash("${CLAUDE_SKILL_DIR}/scripts/aqua-state.py" *)
  - Bash("${CLAUDE_SKILL_DIR}/scripts/guide.py" *)
---

# AQUA

AQUA takes a project from an idea to shipped, tested, reviewed features. It is
a set of stage skills that share one state file, `.aqua/state.json`, in the
project being built. This skill only routes. The work lives in the stage skills.

Before anything else, read `references/protocol.md` in this skill's directory.
It defines how AQUA asks questions, researches, handles secrets and reports.
`references/state.md` defines the state file and the local store.

Then run `"${CLAUDE_SKILL_DIR}/scripts/aqua-state.py" preflight` as its own
command (without python3:
`uv run --no-project python "${CLAUDE_SKILL_DIR}/scripts/aqua-state.py" preflight`)
and settle its `ASK` and `ALERT` lines with the user before routing, as
`state.md` describes. With `status`, only report them. `ALERT copies` means
the project was set up by hand from copies of AQUA's skills: route to
`aqua-adapt`, which takes it over, whatever the state file says. For
`ALERT legacy`, `ALERT map`, `ALERT queue`, `ALERT stage`, `ALERT forUser`, `ALERT schema` and `ALERT version`, tell the
user in a line or two what each means and what you suggest, as `state.md`
describes, then carry on with their request.

## Where it runs

AQUA works on a folder of the user, in Claude Code. If you have no way to run
commands at all, or this is a chat whose only files are its own temporary
sandbox, do not set up a project there: it would be lost. Say in a sentence that
AQUA builds in Claude Code, then give the way on: open the Code tab of the Claude
desktop app (or `claude` in a terminal) on the same account, choose a folder, type
`/aqua:aqua`. The page is https://aqua.appwave.dev/docs/from-claude. Offer to
settle the idea here with the questions of `aqua-discover`, and end with one line
to paste there, `/aqua:aqua <everything agreed, in a sentence or two>`. In any
doubt, take it for a normal session and go on.

## Stages

| # | Skill | What it does | Minimum questions |
|---|-------|--------------|-------------------|
| 1* | `aqua-adapt` | For existing code, in place of stages 1 to 3: survey, a safe run of the project's own checks, Spec Kit and Ponytail, a queue of what is missing. | as needed |
| 1 | `aqua-discover` | Goal, problem, users. Stack preferences, or research and recommendations. | as needed |
| 2 | `aqua-deploy` | Containerize or not, hosting target, access to hosting accounts. Optional by project type. | 3 |
| 3 | `aqua-init` | Final stack decision, scaffold the repo, Spec Kit and Ponytail, cold start. | as needed |
| 4 | `aqua-toolkit` | Research base packages and skills that make this project easier. | 5 |
| 5 | `aqua-agents` | Create the project's subagents, each wired to the chosen skills. | 3 |
| 6 | `aqua-feature` | The feature loop. Small change: lean path. Large change: research, questions, full Spec Kit, security gate, tests. | 3 per large feature |
| 7 | `aqua-finalize` | Write CLAUDE.md, AGENTS.md and project docs from what was actually built. | as needed |
| + | `aqua-tracker` | Optional Jira or Trello sync. Can be switched on at any point. | as needed |
| + | `aqua-map` | Optional: the product map. Design processes, screens and data flow before building, or draw them from the code, and keep them true to it. | as needed |
| + | `aqua-figma` | Optional: read a Figma design, never write to it, and build and check screens against it. Can be switched on at any point. | as needed |
| + | `aqua-dashboard` | Optional: a local page with the specs, stack, stages and agents, and Claude Code runs from the browser. | none |

Stages 1 to 5 run once, in order. Toolkit and agents are recommended, not
required: they make the features after them better, and can be done later.
Rows with `+` are optional parts beside the path. Stage 6 repeats for every feature. Stage 7
runs after the first features land and again whenever conventions change.
An existing project runs `aqua-adapt` in place of stages 1 to 3, so its path
is 1 Adapt, 2 Toolkit, 3 Agents, 4 Feature (`*` above). Its toolkit and
agents stages ask only as many questions as needed. To the user, number steps
along their own path as `guide.py` does: "of 6" for a new project, "of 4" for
an existing one, with finalize beside it. State keys are stage names.

## Routing

1. Look for `.aqua/state.json` in the current folder, then in each folder
   above it up to the git root. With the argument `discard`, whatever the
   state: if the branch `aqua/adapt` exists, discard it; otherwise say
   there is nothing to discard. Discarding first clears what a run left,
   as `aqua-adapt` section 0 does (every worktree under an `aqua-adapt.`
   temp folder, `git worktree prune`, and the folder when it is in this
   session's scratchpad; any other worktree on the branch is the user's:
   ask), then `git branch -D aqua/adapt`. `discard` is never work.
   The argument `dashboard` needs no state: run `aqua-dashboard` with the rest
   of the argument and nothing else, here and in the steps below.
2. **No state file.** Greet first: run
   `"${CLAUDE_SKILL_DIR}/scripts/guide.py" next`, and when it prints `INTRO`
   lines, the message with your first question opens with them, as
   `protocol.md` ("Where the user is") describes, whichever stage writes it.
   Text between tool calls does not count: the user may never see it.
   - If the branch `aqua/adapt` exists, AQUA's setup is waiting there. If
     its state says `stages.adapt` is `done`, it waits for review: with
     `status`, print that state as below, then offer to merge it (or point
     to its pull request) or to discard it. Otherwise resume it with
     `aqua-adapt` and say in one line that `/aqua discard` drops it
     instead.
   - If the folder holds code (source files or a package manifest, here or
     one folder down), run `aqua-adapt`. Pass along an argument only if it
     describes work or is a figma.com link; `adapt`, `next` and stage
     names are not. With
     `status`, only say that AQUA is not set up here and that `/aqua`
     adapts the project.
   - With the argument `map` in a folder without code, run `aqua-map` with
     the rest of the argument: the project starts from its map, and discover
     comes after it.
   - Otherwise start `aqua-discover`, passing along any idea given in the
     arguments.
3. **State file exists.** If `stages.adapt` is set and not `done`, continue
   `aqua-adapt`. Otherwise pick by argument:
   - `status`: print each stage with its status as stored, the feature
     queue (with `git.landing` `pr`, an item that already has a branch is
     in review), the count of large features since the last full e2e run,
     tracker status, and with `design` set, the design's version and date and
     deviations by status (from `aqua-figma`'s status), and with
     `structure.mode` off, the line "structure: off (your choice)". Also print `local.forUser`, every
     item of `local.parked` with what it needs from the user, every open item of
     `local.securityDebt` by id, severity and where (never in a file), the
     standing permissions that are on, and in an adapted project every check in `checks` that is not `pass`. End with the card.
   - a stage name: run that stage skill, even if it was done before (re-running
     a stage revises its decisions, it does not wipe later stages).
   - `next` or no argument: run `guide.py next` and do what its **Next** line
     names: a pending stage, the change in progress, or the first item in the
     queue. When the line is only recommended and no stage is pending, or the
     queue is empty, show the card and let the user choose. With an empty queue
     and `ALERT queue` from preflight, settle that with the user first: the
     designs are the next work.
   - a figma.com link, or `figma`: run `aqua-figma` with it.
   - `map`, or a request to map a process or draw the architecture: run
     `aqua-map` with the rest of the argument.
   - anything else: a feature request. If adapt, discover, deploy or init is
     `pending`, put the request first in `features.queue`, say which stage
     runs first, and run it. Otherwise hand it to `aqua-feature`. Toolkit and
     agents never hold a request back: say in one line that they can wait.
4. After a stage finishes, update the state file, give a two or three line
   summary of what was decided, and continue into the next stage in the same
   turn unless that stage needs input the user has not given yet. The
   exception is `aqua-adapt`: its own summary ends the turn. Whatever ends the
   turn, the card is its last part.

Do not skip a stage silently. A stage that does not apply (for example stage 2
for a library) is marked `skipped` with a one-line reason.

## Rules that hold in every stage

- The user decides. Research produces recommendations with reasons, and the
  user picks. Never lock in a technology, package, host or agent on your own.
  A user who is not technical (`local.technical` is `false`) leaves
  developer choices to AQUA: apply the recommendation and say it, as
  `references/protocol.md` ("Who you are talking to") describes.
- Meet the minimum question counts above with real decisions, never filler.
- Ponytail governs all code: the smallest change that fully solves the task.
- Security is part of the work, not a later phase. See
  `references/security-stack.md`.
- Web apps get the design skills in `references/design-stack.md` by default.
- Tests follow `references/testing.md`: `checks.py` reads from the diff what a
  change needs, and runs each check once.
- Never write a secret to a tracked file, a commit, a tracker or the chat.
