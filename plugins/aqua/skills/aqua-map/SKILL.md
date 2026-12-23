---
name: aqua-map
description: >
  AQUA optional extension. Designs and keeps the product map: the system, each
  business process with its steps, screens, data flow and rules, as diagrams
  in docs/architecture. Turns client notes, a transcript or an idea into flows
  the user corrects in plain words, then queues them as features. Also draws
  the map from existing code. Use when the user wants to map a process, design
  the architecture, screens or data flow before building, draw the
  architecture of a project, or check that the map is still true.
argument-hint: "[notes or a process to map] | from code | check | <flow name>"
allowed-tools:
  - Bash("${CLAUDE_SKILL_DIR}/../aqua/scripts/map.py" list *)
  - Bash("${CLAUDE_SKILL_DIR}/../aqua/scripts/map.py" check *)
  - Bash("${CLAUDE_SKILL_DIR}/../aqua/scripts/map.py" find *)
  - Bash("${CLAUDE_SKILL_DIR}/../aqua/scripts/map.py" impact *)
  - Bash("${CLAUDE_SKILL_DIR}/../aqua/scripts/map.py" settle *)
  - Bash("${CLAUDE_SKILL_DIR}/../aqua/scripts/map.py" behind *)
  - Bash("${CLAUDE_SKILL_DIR}/../aqua/scripts/map.py" unbuilt *)
  - Bash("${CLAUDE_SKILL_DIR}/../aqua/scripts/map.py" open *)
  - Bash("${CLAUDE_SKILL_DIR}/../aqua/scripts/map.py" view *)
  - Bash("${CLAUDE_SKILL_DIR}/../aqua/scripts/aqua-state.py" *)
---

# AQUA product map

First read `../aqua/references/protocol.md` and `../aqua/references/map.md`
(relative to this skill's directory), then `.aqua/state.json`. Commits follow
the protocol's Git section. Settle whether the user writes code first, as the
protocol says.

Pick by argument: `check` runs Check. `from code`, or no argument in a project
with code and no map, runs From the code. Anything else is Design.

## Starting a project from the map

For a folder with no code and no state file: the user designs first, and the
technology follows. Do this before Design, then go on with it:

1. When the source does not say, ask what the project should achieve and who
   uses it, in one call. Ask nothing about technology, hosting or structure.
2. Write `.aqua/state.json` as `../aqua/references/state.md` says, with `version`,
   `language`, `project` (`name`, `goal`, `problem`, `users`, and `type` when it
   is clear) and `stages` with discover, deploy, init, toolkit, agents and
   finalize `pending`. Leave out what is not known yet.
3. In Design, `system.md` names the parts by what they do ("booking app",
   "customer database", "payment provider"), never by a framework or product
   the user did not name. There is no `code:` yet.
4. Before `git init` there is nothing to commit: leave that to init, which
   commits the map with the scaffold. `view` works without git; `--base` does not.
5. The features wait in the queue. End by saying that `/aqua next` settles the
   technology for this design, sets the project up and then builds the queue.

## Design

The user brings a process: client notes, a transcript, an idea, or a change to
a flow that exists.

1. **Read** the map, if there is one. Then list the processes you found in what
   the user gave, one line each, marked new or a change to `<flow>`, and let
   them correct the list. What the source does not say is a question, never a
   guess.
2. **Ask** what decides the shape, by the protocol's rules: who starts it, what
   can go wrong, which data is personal, who may see it and how they
   sign in, what already exists outside, what is
   out of the first version. With a user who is not technical, ask only about
   the process, the screens and the rules.
   Signing in is a flow of its own when the product holds anyone's data: when
   other flows speak of "the signed-in user" and none says how they got in, say so.
3. **Draw.** Write each flow as `map.md` says: `planned` for a new one,
   `changing` for one that is live. Update `system.md` when a part, store or
   outside system is new, or write it first. When the parts can reasonably
   be arranged in more than one way, show two or three as
   `../aqua/references/architecture.md` says, for a user who writes code. Here
   they go to `docs/architecture/alternatives.md`, and the choice into
   `system.md`. Tag
   rules the user stated `[planned]`, and your own proposals `[unsure]` until
   they agree.
4. **Show.** `map.py check`, and fix every diagram it says cannot be drawn. Then
   `map.py view <names>` and open the page in the
   user's browser (`open`, `xdg-open` or `start`), or give its path. When it
   notes that the dashboard is open, open nothing: the user sees the map there. Use
   `--base HEAD` for a change to a flow, so before and after stand side by
   side.
5. **Correct.** Apply each change the user asks for in plain words, say what it
   changed and what follows from it in other flows, and show it again.
6. **Queue.** Never skip this: a design that no feature names is never built.
   When they are happy, propose how the flows split into features, in
   order, each one usable when it lands. After a yes, add them to
   `features.queue` with id, title and size, and put the ids in `feature:` of
   the flows they build.
7. **Approve.** A design waits for the user's approval when all three hold:
   the queue item that builds it is large, the user of this clone writes code
   (`local.technical` is not `false`), and they want the review
   (`local.architectureReview` is `always`, or they say yes when asked; never
   with `never`). Then open it, `map.py open <id> <names>` for each such item:
   the plugin's hook holds back that item's code on its branch until the user
   approves or drops it. Nothing else waits. Give them the full command to run,
   `! python3 <path>/map.py approve <names>`, and say they can `drop` it
   instead. In the dashboard they click Approve on each flow, so give no
   command. Do not give the approval command before step 6 is done.
8. `map.py unbuilt` must print nothing, unless the user said to leave a flow for
   later. Commit the map and the state file (not before `git init`), and say that
   `/aqua next` builds the first item.

Write no product code here.

## From the code

For a project that exists. An adapted project runs this after `aqua/adapt` has
landed, as its own change.

1. **System.** Read the manifests, entry points, routes, data model, jobs and
   outside clients. Write `system.md`.
2. **List the flows** with the entry point each starts from. Show the list and
   ask which to draw in detail now: recommend the three to five that matter
   most to the business or change most often. The rest get drawn when a
   feature touches them. Name them in `system.md` under "Not drawn yet".
3. **Draw** each chosen one by following the code from its entry point to its
   last effect, failures included. Every step gets its place in Code. Rules
   found in code and tests are `[from code]`; what you could not follow is
   `[unsure]`. Status is `live`.

   With two or more flows, draw them in parallel: one agent per flow, at most
   five at a time, the next one starting when one finishes. Tell the user how
   many run. Give each agent the format from `map.md`, `system.md`, its flow's
   name and entry point, and the names of the other flows, so it stops where
   another flow begins. It writes only its own
   `docs/architecture/flows/<name>.md`: never `system.md`, another flow, the
   state file or code, and it never commits. Before it finishes it runs
   `map.py check <name>` and fixes what is wrong with its own file, so every
   diagram draws. It returns the shared code it met,
   what it could not follow, and any part or outside system `system.md` lacks.
   If agents cannot start, draw the flows one after another.
   Then join the results yourself: update `system.md`, give a step that two
   flows describe to one of them, use one name for the same part or data
   everywhere, and move shared code to `code:` of the system.
4. **Check** with `map.py check`, then have each flow read against the code by
   an agent that did not draw it, in parallel in the same way, with one task:
   find a step, data write or rule that is wrong or missing. It reports and
   edits nothing. Fix what it finds. If no agent can start, do a second pass
   yourself and say so.
5. **Show** the page. List the `[unsure]` items and the `[from code]` rules that
   look like bugs, and ask about those only. The user's yes makes a rule
   `[confirmed]`. A bug goes to the queue, not into the map as a rule.
6. Commit it, following `git.landing`.

## Check

1. `map.py check` and `map.py behind`. A flow it finds outside `flows/` moves
   there. A diagram that cannot be drawn gets its
   syntax fixed, as `map.md` ("Diagrams that draw") says, and its steps stay
   as they were.
2. For each flow named by `behind`, read those commits and compare. Propose
   the update; where the code left a design the user approved, ask which one
   gives way.
3. Fix broken pointers by finding where the code moved. A pointer whose code is
   gone means the flow changed.
