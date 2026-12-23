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
  - Bash("${CLAUDE_SKILL_DIR}/scripts/dashboard.py")
  - Bash("${CLAUDE_SKILL_DIR}/scripts/dashboard.py" .)
---

# AQUA dashboard

Optional. AQUA works fully without it.

1. Start the server in the background (a Bash call with
   `run_in_background`), with the project folder, default the current one:
   `"${CLAUDE_SKILL_DIR}/scripts/dashboard.py" [folder] [--port N]`
   (without python3: `uv run --no-project python ...`). It opens the browser
   itself. Never pass `--no-open`: its output would sign you in, so the
   server refuses it when Claude Code starts it. A user who wants that runs it
   in their own terminal. Without `--port` it takes the first free one from
   4317.
2. Its first output line is `AQUA dashboard: <address>`. Tell the user the
   browser opened there. The address alone does not sign anyone in: the
   browser got a one-time code from a file only the user can read, and keeps a
   cookie. Never open, read or copy that file, and never sign in yourself. If
   no browser opened, the user starts the dashboard in their own terminal.
3. Tell the user in two lines what the tabs do. **Work** is the chat with Claude
   Code, and beside it the feature being built: its steps, what waits for the
   user's approval, the flows it is about with the changed steps outlined, its
   spec, every changed file with its diff and a warning when one belongs to
   another process, and the subagents at work, each with what it does. **Map** shows the system and each process, with before and
   after for a design that changes; the user changes a flow in plain words or
   edits its text. Overview (project, stack, stages, features, decisions), Specs
   and Agents hold the rest. Designs are approved with a button. Never call the
   server's API yourself: approving, answering and the terminal are the
   user's. The guard stops only the plainest such commands; it is no sandbox,
   and the rule holds whether or not it stops one. Runs from the page are
   `claude -p` in the project, with the permission mode the user picks there
   (`acceptEdits` by default; `auto` runs commands without asking and still
   asks the user's decisions; one of the other modes skips every permission
   check, and only the user picks it). `claude -p` asks
   no trust question, so a run starts only in a folder where the user already
   accepted it in Claude Code, or in a new empty folder the page creates;
   otherwise the page says what to do. "New
   session" starts a fresh one, and sending continues the session on screen,
   one turn at a time. "Sessions" lists the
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
   current folder, also after the plugin is updated; `aqua --uninstall`
   removes it. It does not work on Windows. If it prints a line to add to a
   shell's rc file, give the user that line and never run it. When the user
   asks for the dashboard and `command -v aqua` finds nothing, mention it in
   one line.
5. Stop the server when the user asks, by its task id. Stopping it stops the
   runs it started.

The page follows the project's files by itself, about every two seconds and on
every tab, whoever changes them; the header says which stage or step the
project is at, and a dot marks what changed since the user looked.

What the dashboard writes itself:

- in the project: `.claude/agents/<name>.md` (an agent the user edits, adds or
  deletes), a file of the map the user edits, their approval in AQUA's local
  store and, for a new project, its folder;
- in `~/.cache/aqua/`: attached files, the sign-in file until it is used or
  five minutes pass, and the diagram library (from jsDelivr, at a pinned
  version, checked against its hash);
- with `--install`, the command `aqua`;
- in the browser's storage: recent folders, the chosen theme, mode and model,
  and the page's sign-in key.

The terminal is the user's shell, with no limits beyond their account. The
terminal's library comes from jsDelivr at a pinned version. Everything else
changes through Claude Code runs, under the same rules and hooks as in a
terminal.
