---
name: aqua-dashboard
description: >
  AQUA optional extension. Starts a local dashboard on 127.0.0.1 for an AQUA
  project: the product map, to look at, change and approve, the Spec Kit specs
  rendered, the chosen tech stack and its
  rationale, stages, feature queue and decisions, and the project's agents
  (view, edit, add, delete, run a task with one). It runs Claude Code in the
  project from the browser and streams the output, and can create a new
  project with /aqua. Use when the user asks for the AQUA dashboard, a UI, a
  preview of the map, specs or stack, or to control agents from a browser.
argument-hint: "[project folder] [--port N] | install"
allowed-tools:
  - Bash("${CLAUDE_SKILL_DIR}/scripts/dashboard.py" *)
---

# AQUA dashboard

Optional. AQUA works fully without it.

1. Start the server in the background (a Bash call with
   `run_in_background`), with the project folder, default the current one:
   `"${CLAUDE_SKILL_DIR}/scripts/dashboard.py" [folder] [--port N]`
   (without python3: `uv run --no-project python ...`). It opens the browser
   itself; add `--no-open` when the user only wants the link.
2. Read its first output line, `AQUA dashboard: <url>`, and give the user
   that URL. The URL carries a token, and every call without it is refused.
   Never write it to a file, a commit or a tracker. Without
   `--port` it takes the first free one from 4317.
3. Tell the user in two lines what the tabs do. **Work** is the chat with Claude
   Code, and beside it the feature being built: its steps, what waits for the
   user's approval, the flows it is about with the changed steps outlined, its
   spec, every changed file with its diff and a warning when one belongs to
   another process, and the subagents at work, each with what it does. **Map** shows the system and each process, with before and
   after for a design that changes; the user changes a flow in plain words or
   edits its text. Overview (project, stack, stages, features, decisions), Specs
   and Agents hold the rest. Designs are approved with a button. Never call the
   server's API yourself: approving is the user's, and the guard refuses it. Runs from the
   page are `claude -p` in the project, with the permission mode the user
   picks there (`acceptEdits` by default; `auto` runs commands without asking and
   still asks the user's decisions), "New session" starts a fresh one, and
   sending continues the session on screen. "Sessions" lists the
   folder's Claude Code conversations, each once, those started here included (from `~/.claude/projects/`); opening one
   shows it, and the next message continues it. A chat still running elsewhere
   (the terminal, VS Code) is marked live and followed as it grows. "Adapt" (beside Open, or on a folder without
   `.aqua/state.json`) runs `/aqua adapt` there, bringing existing code into
   AQUA. Permission requests and AQUA's questions of a run started
   from the page appear in it with buttons (allow or deny, the answer
   options), so a project can be built from the page. A chat running in VS Code
   or the terminal shows its questions, but the user answers them there.
   Files dropped on the page, pasted or picked go with the next message, on
   Work and on Map. A copy is kept in `~/.cache/aqua/attached/` for 30 days,
   never in the project.
   "Terminal" (Ctrl+`) opens the user's own shell in the project under any tab,
   on macOS and Linux. It is theirs: never type into it through the server.
4. With the argument `install`, run only
   `"${CLAUDE_SKILL_DIR}/scripts/dashboard.py" --install` and pass on what it
   prints. It makes the command `aqua`, so `aqua .` in a terminal opens the
   current folder, also after the plugin is updated. When the user asks for
   the dashboard and `command -v aqua` finds nothing, mention it in one line.
5. Stop the server when the user asks, by its task id. Stopping it stops the
   runs it started.

The page follows the project's files by itself, about every two seconds and on
every tab, whoever changes them; the header says which stage or step the
project is at, and a dot marks what changed since the user looked. It keeps
nothing of its own, apart from the list of recent folders in the browser. It writes only
`.claude/agents/<name>.md` (an agent the user edits, adds or deletes), a
file of the map the user edits, their approval in the local store and,
for a new project, creates its folder. The library that draws the diagrams
comes from this machine's copy, or from jsDelivr at a pinned version. Everything else changes through
Claude Code runs, under the same rules and hooks as in the terminal.
