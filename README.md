# AQUA

**AI-powered Quality & Unified Application Engineering**

English | [Polski](README.pl.md)

AQUA is a Claude Code plugin that walks a project from an idea to shipped
features, one stage at a time. You decide. AQUA researches the options, asks
you the questions that matter, sets things up, and refuses to skip the tests
and the security review.

It leans on three existing tools instead of reinventing them:

- [GitHub Spec Kit](https://github.com/github/spec-kit) gives large features a spec, a plan and a task list before any code exists.
- [Ponytail](https://github.com/DietrichGebert/ponytail) keeps the code small: the least change that fully solves the task.
- A set of security skills checks every feature: [Trail of Bits skills](https://github.com/trailofbits/skills), Semgrep, Claude Code's `/security-review`, and Strix for OWASP testing.

## Map

```mermaid
flowchart TD
    start(["/aqua"]) --> s1["1. aqua-discover<br/>goal, problem, stack"]
    s1 --> s2["2. aqua-deploy<br/>Docker, hosting, account access"]
    s2 --> s3["3. aqua-init<br/>final stack, scaffold, cold start"]
    s3 --> s4["4. aqua-toolkit<br/>packages, skills, MCP servers"]
    s4 --> s5["5. aqua-agents<br/>project subagents"]
    s5 --> size{"6. aqua-feature<br/>small or large?"}

    size -- small --> lean["Ponytail<br/>security check on the diff"]
    lean --> testsS["Lint, unit, smoke"]
    testsS --> next

    size -- large --> research["Research<br/>at least 3 questions"]
    research --> spec["Spec Kit<br/>specify, clarify, checklist,<br/>plan, tasks, analyze"]
    spec --> impl["Implement under Ponytail"]
    impl --> gate["Security gate<br/>differential review, Semgrep,<br/>/security-review"]
    gate --> review["Ponytail review<br/>design and accessibility review"]
    review --> testsL["Lint, unit, smoke<br/>the feature's own e2e specs"]
    testsL --> e2e{"Third large feature,<br/>or queue empty?"}
    e2e -- yes --> full["Full e2e suite"]
    e2e -- no --> next
    full --> next{"More in the queue?"}

    next -- yes --> size
    next -- no --> s7["7. aqua-finalize<br/>CLAUDE.md, AGENTS.md, README"]

    research -. "opens issue" .-> tracker["aqua-tracker, optional<br/>Jira or Trello"]
    testsL -. "updates status" .-> tracker
```

## Stages

| # | Skill | What happens | Minimum questions |
|---|-------|--------------|:-:|
| 1 | `aqua-discover` | You state the goal and the problem. If you have stack preferences, AQUA uses them. If not, it researches, recommends, and you choose. | as needed |
| 2 | `aqua-deploy` | Docker or not, where the app will run, and access to your hosting accounts so AQUA can do the setup for you. Skipped for projects that are not deployed, such as a library. | 3 |
| 3 | `aqua-init` | You confirm the final stack. AQUA scaffolds the repo, adds Spec Kit, Ponytail, tests and containers, then runs a cold start to prove it all works. | as needed |
| 4 | `aqua-toolkit` | AQUA researches the base packages, skills, plugins and MCP servers this project needs. You pick. | 5 |
| 5 | `aqua-agents` | AQUA creates a small team of project subagents and wires each one to the skills it needs. | 3 |
| 6 | `aqua-feature` | The feature loop. It repeats for every change. | 3 per large feature |
| 7 | `aqua-finalize` | AQUA writes CLAUDE.md, AGENTS.md, the README and a decision record from what was built. | as needed |
| + | `aqua-tracker` | Optional. Syncs large features with Jira or Trello. | as needed |

`/aqua` is the entry point. It reads `.aqua/state.json` in your project and
runs whatever comes next.

## The feature loop

AQUA sizes every request before it does anything else.

A **small change** is a bug fix or a contained tweak. It gets Ponytail, a
security check on the diff, lint, unit and smoke tests, and a commit. No
Spec Kit.

A **large feature** adds a capability, changes the data model or an API, or
touches auth, payments or personal data. It goes through all of this:

1. AQUA researches how to build it well, and which packages and skills can help.
2. It asks you at least 3 questions.
3. If Jira or Trello is on, it opens an issue.
4. It runs the full Spec Kit flow: specify, clarify, checklist, plan, tasks, analyze.
5. The project agents implement the tasks under Ponytail.
6. The security gate runs: differential review, Semgrep, `/security-review`, and a dependency audit.
7. Ponytail reviews the diff for excess. UI work also gets a design and accessibility review.
8. Tests run, the feature closes, and the tracker is updated.

### Test cadence

Lint, unit tests and smoke tests run at the end of every feature, small or
large. A large feature also runs the e2e specs it added.

The full e2e suite is slow, so AQUA batches it. With features queued, it runs
after every third large feature. It also runs when the queue empties, so no
feature is left unverified.

### Web apps

A project with a UI gets a design skill stack by default: impeccable,
ui-ux-pro-max, frontend-design, web-design-guidelines, and an accessibility
review. AQUA writes a `DESIGN.md`, and every UI feature is built against it.

## Install

```
/plugin marketplace add OpenWave-AppWave/AQUA
/plugin install aqua@aqua
```

You can also copy the directories under `skills/` into `~/.claude/skills/`.
Copy all of them: the stage skills read shared files from
`skills/aqua/references/`.

Then, in an empty project directory:

```
/aqua I want to build <your idea>
```

### What AQUA expects

AQUA checks for the tools below and offers to set up what is missing. It
installs nothing without your approval.

- Git, and the runtime for the stack you choose
- [`uv`](https://docs.astral.sh/uv/) for the Spec Kit CLI (`specify`)
- Ponytail, installed from `DietrichGebert/ponytail`
- Docker, if you choose to containerize
- For the tracker extension: the Atlassian MCP server (Jira) or a Trello MCP server

## Secrets

AQUA asks for access to your hosting accounts so it can do the setup itself.
It first offers a CLI login that you run. If that does not fit, it creates a
gitignored env file for you to fill in. A key pasted into the chat is the
last resort. AQUA never writes a secret to a tracked file, a commit, the state
file or a tracker issue. The full rules are in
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
- Antoni Łubisz ([lubisz03](https://github.com/lubisz03)), co-author (Jira extension)

The third-party skills and plugins AQUA recommends belong to their authors.
AQUA does not bundle them. It installs each one from its original repository.

## License

[MIT](LICENSE)
