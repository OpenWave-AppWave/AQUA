---
name: aqua-toolkit
description: >
  AQUA stage 4. Researches the base packages, agent skills, plugins and MCP
  servers that will make building this specific project easier, then lets
  the user choose. Covers security skills and, for UI projects, design skills.
  Use after aqua-init, or when an AQUA project needs its toolkit revisited.
---

# AQUA stage 4: toolkit

First read `../aqua/references/protocol.md`,
`../aqua/references/security-stack.md` and, for UI projects,
`../aqua/references/design-stack.md` (relative to this skill's directory),
then `.aqua/state.json`.

The goal is a short, justified toolkit. Every item must earn its place for
this project. A long list is a failure of this stage.

In an adapted project (`adapt` in the state), the code already has its
packages. Install none here: every package candidate goes to "add when the
feature that needs it arrives". Cover skills, plugins and MCP servers, and
keep what the project's `.claude/` and `.mcp.json` already hold, except
what a decision rules out (below). The
minimum in section 3 does not apply: ask only questions whose answer
changes what gets installed now, and nothing the project already settles,
such as its dependency policy, or that a queued feature will decide.

**Decisions come first, on every run, a take-over included.** Read
`decisions` and, when the state has `design`, `design.access`. With
`access.mcp` at `none` the project reads Figma through the REST API only:
propose no Figma MCP server and no skill that needs one, and the toolkit
lists none. A Figma MCP server already in `toolkit` or in the project's MCP
configuration contradicts that decision. Name it, and remove it from
`toolkit` after the user's yes, and ask the user to disconnect it from the
project's MCP list (`/mcp`). The same goes for any item another
decision rules out. Never open `.mcp.json` to find it: the names come from
`env-scan.py`.

## 1. Research

Run these as parallel research threads where possible.

**Packages.** From the goal and the first usable version, list the
capabilities the project needs beyond the framework: validation, data access
and migrations, auth, forms, state, background jobs, payments, email, file
storage, logging, error tracking, i18n, dates, and whatever is specific to the
domain. For each capability check first whether the framework or the standard
library already covers it. Only then find up to 3 candidate packages and
compare: fit, maintenance (last release, issue backlog), license, bundle or
install size, known advisories, and how it would be replaced later.

**Skills, plugins and MCP servers.** Find what helps an agent build this
stack:

1. List what is already installed in the session and matches the stack.
2. Search for more: the `find-skills` skill (`npx skills@1.11.0 find <query>`) if
   available, the Claude Code plugin marketplaces, the framework vendor's own
   skills or MCP server, and a web search for the stack name plus "agent
   skill".
3. Always cover: the optional depth of the security stack (the core method
   in `../aqua/references/security-method.md` needs nothing installed, so
   propose an extra only for what it adds: static analysis, dependency
   audit, secret scanning, dynamic testing), the design stack for UI projects, a
   documentation source for the chosen framework (vendor MCP or a docs skill),
   a browser or e2e driver for web apps, the database's tooling, and, when
   `.aqua/structure.json` exists, the stack's boundary tool from
   `../aqua/references/structure.md` (pinned, with its source repository).
   A vertical-slice or Feature-Sliced Design skill is an optional extra, only
   after its source is read in full, and never replaces those rules.
4. Read the source of each third-party candidate before proposing it. Note
   the original repository and anything it runs: hooks, scripts, network
   calls. Drop anything you could not inspect.

## 2. Present

One compact table per group (packages, skills and plugins, MCP servers):
name, what it is for in this project, source, the reason against. Mark the
recommendation in each row group. Separate "install now" from "add when the
feature that needs it arrives". Most packages belong in the second group.

## 3. Questions (minimum 5)

With a user who is not technical (`local.technical` is `false`), the minimum
does not apply. Take the recommendations, then ask in plain words only:
whether to add the chosen tools (what each adds, that AQUA read each one
first, and that they run with AQUA's own access), as one question; brand
colours, fonts and logo for UI projects; and, when Strix is recommended,
whether the code may go to its AI provider, named.

Otherwise ask at least 5 questions about the toolkit. Ask about what is open for this
project, for example:

- which package to use where two candidates are close (one question per
  close call that matters)
- build it on the standard library or take a dependency, for a capability
  where both are reasonable
- which of the proposed third-party skills and plugins to install, and at
  which scope (project, so the team shares them, or user)
- security depth: AQUA's own gate runs on every large feature either way;
  which optional extras to add to it (static analysis, differential review),
  which only before release, and whether dynamic testing with Strix is
  wanted. Strix runs on an LLM provider, so the question names the provider
  and says that code and findings go to it
- design direction for UI projects: which design skills to use and whether
  there are brand constraints (colours, fonts, an existing design system)
- which MCP servers to connect (docs, database, browser, tracker)
- dependency policy: version pinning, automated update PRs, licences that
  are not allowed
- how much the user wants installed up front versus on demand

## 4. Install and verify

Install only what the user chose.

- Packages: add them with the project's package manager, run the audit
  command, then lint, typecheck, unit and smoke to confirm nothing broke.
- Skills and plugins: install from the original source at the chosen scope.
  Slash commands such as `/plugin install` are typed by the user, so hand
  them the exact lines. Afterwards confirm each one is visible in the session.
  When only the user works through AQUA here (`adapt.who` is `me`), offer
  plugins at local scope (`--scope local`, this project only, not shared).
  User scope, such as `npx skills@1.11.0 add -g`, reaches every project on the
  machine: say so when asking, and use it only with that yes.
- MCP servers: AQUA adds none itself and gives no address or install
  command. Name the directory connector, or the plugin that ships the server,
  and hand the user the way to connect it: the `/plugin` list for a plugin,
  `/mcp` for a connector. For a server the user's own organization runs, the
  user types the whole address. Secrets stay in environment variables, never
  written in. Never open an existing `.mcp.json` directly: it can hold
  literal tokens. Afterwards confirm the server is connected in the session.
- For UI projects, now run the design system setup from the design stack
  reference and write `DESIGN.md`.

Write `toolkit` to the state file, including items deferred until a feature
needs them, add the answers to `decisions`, set `stages.toolkit` to `done`,
commit, and continue to `aqua-agents`.
