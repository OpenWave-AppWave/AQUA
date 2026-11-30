# AQUA

**AI-powered Quality & Unified Application Engineering**

A Claude Code plugin that takes a project from an idea to shipped features
through a fixed sequence of stages. You make the decisions. AQUA does the
research, asks the questions, sets things up and keeps quality checks from
being skipped.

Features are built on three things:

- [GitHub Spec Kit](https://github.com/github/spec-kit) for spec-driven work on large features
- [Ponytail](https://github.com/DietrichGebert/ponytail) for the smallest change that fully solves the task
- a security skill stack ([Trail of Bits skills](https://github.com/trailofbits/skills), Semgrep, Claude Code's `/security-review`, Strix for OWASP testing)

## Stages

| # | Skill | What happens | Minimum questions |
|---|-------|--------------|:-:|
| 1 | `aqua-discover` | You state the goal and the problem. You give stack preferences, or AQUA researches and recommends and you choose. | as needed |
| 2 | `aqua-deploy` | Docker or not, where it will run, and access to your hosting accounts so setup is done for you. Optional by project type. | 3 |
| 3 | `aqua-init` | Final stack decision, repo scaffold, Spec Kit, Ponytail, tests, containers, and a cold start that proves it runs. | as needed |
| 4 | `aqua-toolkit` | Research of base packages, skills, plugins and MCP servers for this project. | 5 |
| 5 | `aqua-agents` | A small team of project subagents wired to the chosen skills. | 3 |
| 6 | `aqua-feature` | The feature loop, repeated for every change. | 3 per large feature |
| 7 | `aqua-finalize` | CLAUDE.md, AGENTS.md, README and a decision record, written from what was built. | as needed |
| + | `aqua-tracker` | Optional Jira or Trello sync for large features. | as needed |

`/aqua` is the entry point. It reads `.aqua/state.json` in your project and
runs whatever comes next.

## The feature loop

Every request is sized first.

**Small change** (bug fix, contained tweak): Ponytail, a security check on the
diff, lint, unit and smoke tests, commit. No Spec Kit.

**Large feature** (new capability, data model or API change, anything touching
auth, payments or personal data):

1. Research how to do it well, plus packages and skills that can help
2. At least 3 questions to you
3. Tracker issue opened, if Jira or Trello is enabled
4. Full Spec Kit: specify, clarify, checklist, plan, tasks, analyze
5. Implement under Ponytail, using the project agents
6. Security gate: differential review, Semgrep, `/security-review`, dependency audit
7. Ponytail review of the diff, design and accessibility review for UI
8. Tests, then close and update the tracker

### Test cadence

- Lint, unit tests and smoke tests run at the end of **every** feature.
- A large feature also runs its own new e2e specs.
- The **full** e2e suite runs after every third large feature when features
  are queued, and whenever the queue runs out, so nothing stays unverified.

### Web apps

Projects with a UI get a design skill stack by default (impeccable,
ui-ux-pro-max, frontend-design, web-design-guidelines, an accessibility
review) and a `DESIGN.md` that every UI feature builds against.

## Install

```
/plugin marketplace add OpenWave-AppWave/AQUA
/plugin install aqua@aqua
```

Or copy the directories under `skills/` into `~/.claude/skills/` (all of
them, the stage skills read shared files from `skills/aqua/references/`).

Then, in an empty project directory:

```
/aqua I want to build <your idea>
```

### What AQUA expects

AQUA checks for these and offers to set up what is missing. Nothing is
installed without your approval.

- Git, and the runtime for whatever stack you choose
- [`uv`](https://docs.astral.sh/uv/) for the Spec Kit CLI (`specify`)
- Ponytail, installed from `DietrichGebert/ponytail`
- Docker, if you choose to containerize
- For the tracker extension: the Atlassian MCP server (Jira) or a Trello MCP server

## Secrets

AQUA asks for access to hosting accounts so it can do the setup for you. It
prefers a CLI login you run yourself, then a gitignored env file, and only
then a pasted key. Secrets are never written to tracked files, commits, the
state file or tracker issues. See
[`skills/aqua/references/secrets.md`](skills/aqua/references/secrets.md).

## Layout

```
.claude-plugin/        plugin and marketplace manifests
skills/
  aqua/                router + shared references (protocol, state, secrets,
                       security stack, design stack, testing cadence)
  aqua-discover/       stage 1
  aqua-deploy/         stage 2
  aqua-init/           stage 3
  aqua-toolkit/        stage 4
  aqua-agents/         stage 5 + agent templates
  aqua-feature/        stage 6
  aqua-finalize/       stage 7
  aqua-tracker/        Jira and Trello extension
```

## Authors

- Mateusz Cieśliński ([PyMati](https://github.com/PyMati))
- Antoni Łubisz, co-author (Jira extension)

Third-party skills and plugins that AQUA recommends belong to their authors
and are installed from their original repositories. AQUA does not bundle
them.

## License

[MIT](LICENSE)
