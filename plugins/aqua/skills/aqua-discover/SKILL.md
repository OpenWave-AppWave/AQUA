---
name: aqua-discover
description: >
  AQUA stage 1. Defines the project. Captures the goal, the problem being
  solved and the users, then settles the technology direction: takes the
  user's stack preferences, or researches options and presents recommendations
  for the user to choose from. Use at the start of a new AQUA project or to
  revisit the project definition or stack.
argument-hint: "[project idea]"
allowed-tools:
  - Bash("${CLAUDE_SKILL_DIR}/../aqua/scripts/aqua-state.py" *)
  - Bash("${CLAUDE_SKILL_DIR}/../aqua-figma/scripts/figma.py" *)
---

# AQUA stage 1: discover

First read `../aqua/references/protocol.md` and `../aqua/references/state.md`
(paths relative to this skill's directory). Load `.aqua/state.json` if it
exists. If it does not, create `.aqua/` and the state file at the end of this
stage.

In an adapted project (`adapt` in the state), the stack is what the code
already uses. Revise only the project definition, and keep `stack.status`
at `final`. A stack change there is a feature, not a decision made here.

## 0. A project that starts from its map

When `docs/architecture/system.md` exists and `stages.discover` is `pending`, the
user designed the product first (`../aqua/references/map.md`). Read the whole
map: here it is small and it is the requirement.

- Take the goal, users, main capabilities and first usable version from the
  state, the flows and the queue. Say them back in a few lines, and ask only
  for what is missing. Do not ask again what a flow answers.
- Derive the stack from the design: its data, outside systems, scale, and
  steps that run later or in the background. Name the flow behind each
  requirement when you recommend a layer.
- When a technology choice would change a flow or a part, say so and let the
  user decide. Never change the map to fit the stack on your own.

## 1. Goal and problem

Settle whether the user writes code first, as the protocol's "Who you are
talking to" says (their first message usually tells), and record it at once
with `aqua-state.py local set technical true|false`, which works before
`git init`. Then get these from the user, using what they already said and asking only for what
is missing:

- **Goal**: what the project should achieve, in one or two sentences.
- **Problem**: what hurts today, for whom, and how they cope without this.
- **Users**: who uses it and roughly how many.
- **Type**: web app, API, CLI, mobile, desktop, library, data pipeline, other.
  Ask a user who is not technical where people will use it: in a browser,
  as a phone app, on a computer, or behind the scenes.
- **Constraints**: deadline, budget, team size and skills, compliance, an
  existing system it must fit into, expected load, offline or region needs.
- **First usable version**: the smallest thing that would solve the problem.
- **Design**, only for a project with an interface: is there a finished
  design, and where? A Figma link is handed to `aqua-figma` when this
  stage ends; a design in another form (images, a PDF) goes into
  `decisions`. "Not yet" is a fine answer: AQUA then picks a visual
  direction at init.

Restate it back in a short paragraph and let the user correct it. A fuzzy goal
here costs more than any later mistake, so do not move on while the problem
statement is still vague. Ask a follow-up instead.

## 2. Technology preferences

With a user who is not technical, do not ask about the stack: research as
below, take the recommended stack, and say it in one or two plain lines.
Ask only where a layer changes what they pay or get, such as a monthly
cost.

Otherwise ask whether the user has preferences for the stack: language, framework,
database, hosting style, anything they want or want to avoid.

**The user has preferences.** Take them as the baseline. Check them against
the goal and constraints, and speak up only where a choice works against the
goal (for example a requirement the framework cannot meet, or an abandoned
dependency). Fill the gaps they left open with the research below.

**No preferences, or only partial ones.** Research, following the research
rules in the protocol:

1. Derive what the stack must do from the goal: rendering model, data shape,
   real-time or background work, auth, integrations, scale, who maintains it.
2. For each open layer (language and runtime, framework, data store, auth,
   UI layer for web apps, testing tools) find up to 3 current candidates.
3. Compare them on fit for this project, maturity and maintenance, ecosystem,
   hosting cost, how well coding agents handle them, and the main drawback.
4. Present one recommended stack as a whole, with a one-line reason per layer,
   and the alternatives for the layers where the choice is close.
5. Ask the user to choose, one question per layer that is truly open. Do not
   ask about layers where one option clearly wins. State that choice instead.

Prefer boring, well-supported technology unless the goal needs something
else. Fewer moving parts beats a fashionable stack.

## 3. Record

Also record the product's main capabilities, in the user's own words, as one
`decisions` entry (question "Main capabilities", answer a short list such as
"booking, payments, reminders"). They become the first feature folders in
init, so ask nothing about folders: the user's business words are enough.

Write to the state file: `project` (without constraints), `language`, and
`stack` with `status: "proposed"`. The constraints go to `local.constraints`
through `aqua-state.py` (see `state.md`): they often name clients, budgets
or systems the team keeps private. The stack becomes final in stage 3, after the deployment
target is known, because hosting can change the answer.

In an adapted project, write only `project`, keep `stack` as it is, and stop
here instead of continuing to `aqua-deploy`.

Set `stages.discover` to `done`, summarise the definition and the proposed
stack in a few lines. When the user gave a Figma link, run `aqua-figma`
Setup steps 1 and 2 with it now (the link, access and seat; the design is
read after `git init`), running its script as
`"${CLAUDE_SKILL_DIR}/../aqua-figma/scripts/figma.py"`, then continue to
`aqua-deploy`.
