# Security Policy

## Supported versions

Only the latest release receives security fixes.

## Reporting a vulnerability

Do not open a public issue. Report it privately on GitHub: [open a private report](https://github.com/OpenWave-AppWave/AQUA/security/advisories/new). Only you and the maintainers can see it.

No GitHub account? Email office@appwave.dev instead.

Include the AQUA version, the stage or script involved, and the steps that show the problem. Remove secrets and tokens from any output you paste.

## What is in scope

Instructions in AQUA's skills, or the scripts they ship, that could lead an agent to leak a secret, run untrusted code, install something without the user's approval, or weaken a project's security.

The third-party skills, plugins and packages that AQUA recommends belong to their authors. Report a problem in one of them to its own repository.

## Dependencies

- The plugin has no package dependencies. Its scripts use only the Python 3 standard library and plain bash, so there is nothing for `npm audit` or a similar tool to check.
- The website in `site/` is not part of the plugin and is not installed with it. Its npm dependencies are checked with `npm audit` in CI, and Dependabot proposes updates.
- Tools that AQUA runs from the network run at pinned releases: GitHub Spec Kit, `git-filter-repo` and the `skills` CLI. CI fails if a skill names one without an exact version. Tools AQUA installs in your project at your request are named with their source repository before you approve them. Report a problem in such a tool to its own repository.
- Each release is pinned in the marketplace to its tag and commit, so installing or updating AQUA gets exactly the reviewed release, never unreleased work.

## What AQUA does on your machine

AQUA is a set of Markdown instructions for Claude Code, a few local scripts and two hooks. It collects no usage data and sends no telemetry.

**What AQUA keeps, and where.**

- `.aqua/state.json` is committed and shared with everyone who can read the repository. It holds decisions and progress: the stack, the commands, the feature queue and history, the names (never the values) of the environment variables a project needs.
- AQUA's local store, `.git/aqua/local.json` in your clone, is never committed. It holds what should not be shared: deploy hosts and access details, project constraints, actions only you can take, open security findings, private decisions, and your standing permissions.
- Secrets stay in gitignored env files or in the tools that own them (a CLI login, a platform's secret store).

**What needs your yes.** Pushing, deploying, writing to a tracker, creating billable resources and installing anything need your go-ahead. You can give a standing permission for pushing, tracker sync or deploying; AQUA keeps it only in the local store. A permission written in a committed file, `.aqua/state.json` included, grants nothing. On each run AQUA checks the project's commands, the keys it blanks for checks and `.aqua/AQUA.md` against what your clone last trusted, and asks before it runs anything that changed.

**The hooks.** One runs when a session starts and, in an AQUA project, says where the project stands. The other, the guard, runs before each shell command. In an AQUA project it blocks a commit that would take in a known token, an env or key file, the local store, or a value kept there, it requires Semgrep to run with `--metrics=off` and gitleaks with `--redact`, and it stops AQUA's review and test agents from committing, pushing or sending data out. It also runs before file edits, and holds back a large feature's code until its plan has been shown and, when an architecture review or a design of the product map is open for it, until you have approved the design. It blocks the agent from giving that approval itself. In a project with a product map, it blocks the commit that closes a change until the map is settled. It names the file, line and kind, never the value. Outside AQUA projects it does nothing. You can always run a blocked command yourself.

**The scripts.** All run locally:

- `aqua-state.py` reads and writes the state file and the local store, records the steps of a feature, migrates a state file from AQUA 0.1.0, and checks the repository's visibility with `gh repo view`.
- `commit-guard.py` is the guard above, and `guide.py` works out where the project stands and what comes next.
- `env-scan.py` reads the project's env files (`.env`, `.env.*`, `*.env`, `.envrc`), `.mcp.json`, `.npmrc`, `.yarnrc.yml` and `.pypirc`, and the variables of the shell it runs in. It prints key names, host names that read as host names, whether git tracks each file, what kind of value each key holds, and the program name of each local MCP server. It never prints values or secrets and makes no network calls.
- `architecture.py` and `map.py` check the architecture review and the product map, and write a page with the diagrams to `.git/aqua/architecture/`.
- `diagram-check.py` parses mermaid diagrams with the Mermaid library in Node. It downloads the library once from `cdn.jsdelivr.net`, at a pinned version, to `~/.cache/aqua/`, and refuses to run it when its hash does not match. The other two scripts call it.
- `dashboard.py` runs only when you start the dashboard. It listens on 127.0.0.1 and answers only to that host name. Your browser signs in with a one-time code from a file only your user can read and keeps an HttpOnly cookie; the address alone signs nobody in. From the page you can run Claude Code in the project, with the permission mode you pick there (`plan`, `manual` or `acceptEdits`, none of which skips permission questions; only in a folder you have already trusted in Claude Code, or in a new empty one it creates for you), edit agents and the product map, attach files (kept in `~/.cache/aqua/attached/`, removed after 30 days when you attach another), read the transcripts of the folder's Claude Code conversations from `~/.claude/projects/`, use a terminal with your own shell, and approve a design. With `--install` it adds the command `aqua` to your user account. The terminal has no limits beyond your account's, so do not share a signed-in browser. Its library, xterm.js, comes from `cdn.jsdelivr.net` at a pinned version with an integrity hash. The hook stops the agent from sending that approval, or typing into the terminal, through a web client or a script; like the rest of the hook, this guards against drift, not against someone set on getting around it.
- `checks.py` picks the project's own checks for a change, runs them and records the results. `security-check.py` keeps the findings of a security review and gives the verdict. `structure-check.py` and `structure-guard.py` check where new code goes, when you turned that on.
- `figma.py` reads your Figma file through Figma's API with your token, read-only, and only when you use the Figma extension.
- `terminal.py` opens your own shell for the dashboard's Terminal button.
- `join-repos.sh` runs only when you choose to join several repositories that sit in one folder. Its check reads each part's visibility and scans each history with gitleaks when installed. It builds the joined repository in a new folder and never modifies the originals. AQUA asks before the build and again before the swap.

**Your code and the network.**

- AQUA searches the web during its research stages. Its researcher agent gets facts about your code from the session, not the code itself, and keeps code, hosts and keys out of its queries.
- Security findings that are not fixed yet stay in the local store. They go into a GitHub security advisory draft or a tracker only when you choose and the tracker is private. Specs, commits and pull requests describe fixes as behaviour.
- A page with architecture diagrams loads the Mermaid library from `cdn.jsdelivr.net` when you open it in your browser, at a pinned version with an integrity hash. The diagrams are drawn in the browser and are not sent anywhere.
- A tool that sends your code to a third party, such as an LLM-based scanner, runs only after you agree.
- When adapting an existing project, AQUA runs the project's own checks in a temporary copy, after you approve the run plan, with keys that point at remote hosts or hold tokens blanked. Scripts that deploy, publish, release, migrate, seed or reset data are never run while adapting.

**Transcripts.** What passes through the chat is stored by Claude Code in your session transcripts, by default for 30 days (`cleanupPeriodDays`). This is why AQUA prefers a CLI login or an env file you fill in yourself to a key pasted into the chat.
