# AQUA

AQUA is a Claude Code plugin that takes a project from an idea, or from the
code you already have, to shipped features, one stage at a time. It uses
GitHub Spec Kit, Ponytail and its own security method, and it never skips the
tests or the security review without your yes.

## Install

Added it in Claude? Open Claude Code (the Code tab of the desktop app, or
`claude` in a terminal) on the same account and start a new session. See
https://aqua.appwave.dev/docs/from-claude.

Otherwise, in Claude Code, one after the other:

```
/plugin marketplace add OpenWave-AppWave/AQUA
```

```
/plugin install aqua@aqua
```

Then open a folder and type `/aqua:aqua`: an empty folder for a new idea, or a
project you already have. AQUA says what happens next and asks its first
question.

## Stages

Adapt, Discover, Deploy and Init are required once, toolkit and agents are
recommended and can wait, the feature loop is the core, and every extension is
optional.

- `aqua-adapt` (stage 1 for existing code, in place of 1 to 3): take over a project that already has code
- `aqua-discover` (stage 1): goal, problem, stack
- `aqua-deploy` (stage 2): containers, hosting, account access
- `aqua-init` (stage 3): final stack, scaffold, cold start
- `aqua-toolkit` (stage 4): packages, skills, MCP servers
- `aqua-agents` (stage 5): project subagents
- `aqua-feature` (stage 6): the feature loop, repeated for every feature
- `aqua-finalize` (after about three features): CLAUDE.md, AGENTS.md and project docs
- `aqua-tracker` (extension): optional Jira or Trello sync
- `aqua-map` (extension): optional product map, design processes, screens and data flow or draw them from the code, kept in step with every change
- `aqua-dashboard` (extension): optional local page on 127.0.0.1 with the product map, specs, stack and agents, and Claude Code runs from the browser
- `aqua-figma` (extension): optional, reads a Figma design and builds and checks screens against it, never writes to it

## Data and network

AQUA collects nothing. It has no telemetry, no analytics and no server of its
own. What it keeps stays in your project: in `.aqua/`, `.git/aqua/`,
`docs/architecture/` with a product map and `design/` with a Figma design.
Outside the project it keeps:

- in `~/.cache/aqua/`: a cached copy of the Mermaid library, the files you
  attach in the dashboard (removed after 30 days, when you attach another) and
  a sign-in file that lasts until it is used or five minutes pass;
- in `~/.config/aqua/figma-token`: your Figma token, readable only by you, if
  you set one up;
- the `aqua` command, only if you run `/aqua-dashboard install`.

A stage reaches the network only for the step that needs it. Your code, your
findings, a push and anything written to another service leave your machine
only after your yes, given once or as a standing permission. These are all the places it can reach:

- The web, through Claude Code's own search: research for a stage or a large
  feature. Code, hosts, keys and customer data stay out of the queries.
- Your project's package registries, such as npm or PyPI: installing what you
  approved, running the project's own install, and checking dependencies for
  known vulnerabilities.
- GitHub (`github.com`): Spec Kit is fetched at a pinned release, and your
  project's own remote is used for pushes and pull requests when it has one.
- PyPI, through `uvx`: the packages Spec Kit needs, and `git-filter-repo` at a
  pinned version, which `aqua-adapt` uses only to merge several repositories.
- npm, through `npx skills@<pinned version>`: looking up and installing skills
  for `aqua-toolkit`.
- Figma: only with `aqua-figma`, read-only, through Figma's MCP server that you
  connected yourself, or `api.figma.com` and Figma's image storage with a token
  you provide. The token never goes into the state file, a log or a commit, and
  every request is counted in a local file.
- jsDelivr (`cdn.jsdelivr.net`): the Mermaid library and, for the
  dashboard's terminal, xterm.js, each at a pinned version,
  loaded by your browser when you open a page with architecture diagrams. To
  check that diagrams can be drawn, AQUA downloads Mermaid once, and checks its
  hash before every use. The diagrams stay on your machine.
- GitHub, through your own `gh`: the dashboard asks for the state of the
  current branch's pull request, once a minute at most while it is open.
- Jira or Trello: only with `aqua-tracker`, through the MCP server you
  connected yourself. Issues carry feature titles, goals and acceptance
  criteria.
- Your hosting provider: `aqua-deploy` checks the access you gave it with
  read-only calls and writes the deployment setup. Creating an account or
  deploying is a step you take, or approve, yourself.
- Optional security tools, only if you have them: Semgrep downloads its rules
  from its registry and your code is not uploaded. Strix sends code to the LLM
  provider you chose for it, and runs only after your yes.

## More

- Full README: https://github.com/OpenWave-AppWave/AQUA#readme
- Docs: https://aqua.appwave.dev/docs (source: https://github.com/OpenWave-AppWave/AQUA/tree/main/site/content/docs)
