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

- The plugin has no package dependencies. `env-scan.py` uses only the Python standard library and `join-repos.sh` is plain bash, so there is nothing for `npm audit` or a similar tool to check.
- The website in `site/` is not part of the plugin and is not installed with it. Its npm dependencies are checked with `npm audit` in CI, and Dependabot proposes updates.
- Tools that AQUA installs in your project at your request, through `npx`, `uvx` or a package manager, are outside both checks. AQUA names each one and its source repository before it installs it. Report a problem in such a tool to its own repository.

## What AQUA does on your machine

- AQUA is a set of Markdown instructions for Claude Code, plus two scripts used by the `aqua-adapt` stage. It collects no usage data and sends no telemetry.
- The scripts are in `plugins/aqua/skills/aqua-adapt/scripts/` and run locally:
  - `env-scan.py` reads the project's env files (`.env`, `.env.*`, `*.env`, `.envrc`), `.mcp.json`, `.npmrc`, `.yarnrc.yml` and `.pypirc`, and the environment variables of the shell it runs in. It prints key names, host names, whether git tracks each file and what kind of value each key holds, plus the command that starts each local MCP server in `.mcp.json`. It never prints values or secrets, and it makes no network calls. Run directly, this one command is pre-approved by `aqua-adapt` for the turn the skill loads in, so Claude Code does not ask then. The `uv run` fallback for machines without `python3` is not pre-approved, and Claude Code asks before it runs.
  - `join-repos.sh` runs only when you choose to join several repositories that sit in one folder. It builds the joined repository in a new folder and never modifies the originals. AQUA asks before the build and again before the swap, which moves the originals to `<folder>-before-aqua/`. It runs `git-filter-repo` through `uvx`, which downloads it when it is not cached.
- AQUA searches the web during its research stages. Content found online is input for a recommendation that you approve.
- AQUA proposes third-party skills, plugins and packages. It reads their source first, names the repository, and installs only what you approve, from the original repository. It runs GitHub Spec Kit through `uvx` at a pinned release.
- When adapting an existing project, AQUA runs the project's own checks (install, tests, lint, build) in a temporary copy of the default branch, after you approve the run plan. Keys that `env-scan.py` finds pointing at a remote host or holding a known token are blanked for those checks. Scripts that deploy, publish, release, migrate, seed or reset data are never run while adapting.
- AQUA asks for access to hosting accounts. It prefers a CLI login that you run yourself, then a gitignored env file. A key pasted into the chat is the last resort. It never writes a secret to a tracked file, a commit, the state file or a tracker issue.
- Pushing, deploying, creating tracker issues and creating billable resources need your go-ahead. A standing permission you record in `.aqua/state.json` (`git.autoPush`, `tracker.autoSync`, `deploy.autoDeploy`) counts as that go-ahead for the action it names and nothing wider.
