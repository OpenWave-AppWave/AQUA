<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/brand/openwave-logo-white.svg">
  <img alt="OpenWave" src="assets/brand/openwave-logo-black.svg" height="32">
</picture>

# AQUA

**AI-powered Quality & Unified Application Engineering**

[![Release](https://img.shields.io/github/v/release/OpenWave-AppWave/AQUA)](https://github.com/OpenWave-AppWave/AQUA/releases)
[![validate](https://github.com/OpenWave-AppWave/AQUA/actions/workflows/validate.yml/badge.svg?branch=main)](https://github.com/OpenWave-AppWave/AQUA/actions/workflows/validate.yml)
[![License: MIT](https://img.shields.io/github/license/OpenWave-AppWave/AQUA)](LICENSE)

English | [Polski](README.pl.md)

Documentation: [aqua.appwave.dev](https://aqua.appwave.dev)

AQUA is a Claude Code plugin that walks a project from an idea, or from the
code you already have, to shipped features, one stage at a time. You decide. AQUA researches the options, asks
you the questions that matter, sets things up, and never skips the tests or the
security review without your yes.

It leans on two existing tools and its own security method:

- [GitHub Spec Kit](https://github.com/github/spec-kit) gives large features a spec, a plan and a task list before any code exists.
- [Ponytail](https://github.com/DietrichGebert/ponytail) keeps the code small: the least change that fully solves the task.
- AQUA's own security method checks every large feature: it reviews the diff, records findings in one format, has each one re-checked by a separate step, and a script gives the verdict. It needs no other skill. [Trail of Bits skills](https://github.com/trailofbits/skills), Semgrep, Claude Code's `/security-review` and Strix for OWASP testing are optional extras that add depth.

## Map

```mermaid
flowchart TD
    start(["/aqua"]) -- new project --> s1["1. Discover<br/>goal, problem, stack"]
    start -- existing code --> adapt["1. Adapt, instead of 1–3<br/>survey, checks in a copy,<br/>Spec Kit, queue"]
    s1 --> s2["2. Deploy<br/>Docker, hosting, account access"]
    s2 --> s3["3. Init<br/>final stack, scaffold, cold start"]
    s3 --> s4["Toolkit<br/>packages, skills, MCP servers"]
    adapt -- once merged --> s4
    s4 --> s5["Agents<br/>project subagents"]
    s5 --> s6["Feature<br/>the loop for every change"]
    s6 --> size{"Small or large?"}

    size -- small --> sPony["Ponytail<br/>the smallest change"]
    sPony --> sSec["Security check<br/>/security-review, or the<br/>full gate if risky"]
    sSec --> sTests["Tests<br/>what the changed<br/>files need"]
    sTests --> sCommit["Commit"]
    sCommit --> more

    size -- large --> research["Research<br/>approach, packages, risks"]
    research --> questions["Questions<br/>at least 3"]
    questions --> spec["Spec Kit<br/>specify, clarify, checklist,<br/>plan, tasks, analyze"]
    spec --> impl["Implement<br/>under Ponytail, tests with the code"]
    impl --> review["Review for excess<br/>ponytail-review, design<br/>and accessibility"]
    review --> gate["Security gate<br/>review, independent check,<br/>scripted verdict, optional<br/>scanners, dependency audit"]
    gate --> tests["Tests<br/>every suite once, plus<br/>the feature's own e2e tests"]
    tests --> e2e{"T3, or the third<br/>large feature?"}
    e2e -- yes --> full["Full e2e suite"]
    e2e -- "no, deferred" --> close
    full --> close["Close<br/>acceptance criteria, commit,<br/>state file"]
    close --> more{"More in the queue?"}

    more -- "yes, next item" --> s6
    more -. "no, when you ask" .-> s7["Finalize<br/>CLAUDE.md, AGENTS.md, README"]

    questions -. "opens issue" .-> tracker["Tracker, optional<br/>Jira or Trello"]
    close -. "updates issue" .-> tracker
    pmap["Product map, optional<br/>processes, screens, data flow"] -. "designs become features" .-> s6
    close -. "kept in step with the code" .-> pmap
    figma["Figma, optional<br/>reads a design, never writes"] -. "screens and tokens" .-> impl
    review -. "compared with the design" .-> figma
```

## Stages

| New project | Existing code | Skill | What happens | Minimum questions |
|:-:|:-:|-------|--------------|:-:|
| 1 | – | `aqua-discover` | You state the goal and the problem. If you have stack preferences, AQUA uses them. If not, it researches, recommends, and you choose. | as needed |
| 2 | – | `aqua-deploy` | Docker or not, where the app will run, and access to your hosting accounts so AQUA can do the setup for you. Skipped for projects that are not deployed, such as a library. | 3 |
| 3 | – | `aqua-init` | You confirm the final stack. AQUA scaffolds the repo, adds Spec Kit, Ponytail, tests and, if you chose Docker, containers, then runs a cold start to prove it all works. | as needed |
| – | 1 | `aqua-adapt` | For a project that already has code, in place of Discover, Deploy and Init. AQUA reads the project, runs its own checks safely, adds Spec Kit and its own files on one branch, and queues what is missing. | as needed |
| 4 | 2 | `aqua-toolkit` | AQUA researches the base packages, skills, plugins and MCP servers this project needs. You pick. | 5, existing code: as needed |
| 5 | 3 | `aqua-agents` | AQUA creates a small team of project subagents and wires each one to the skills it needs. | 3, existing code: as needed |
| 6 | 4 | `aqua-feature` | The feature loop. It repeats for every change. | 3 per large feature |
| + | + | `aqua-finalize` | Recommended after about three features. AQUA writes CLAUDE.md, AGENTS.md, the README and a decision record from what was built. In an adapted project it updates only `.aqua/AQUA.md` unless you ask. | as needed |
| + | + | `aqua-tracker` | Optional. Syncs large features with Jira or Trello. | as needed |
| + | + | `aqua-map` | Optional. The product map: design processes, screens and data flow before you build, or draw them from existing code. AQUA keeps the map in step with every change. Start with `/aqua map`. | as needed |
| + | + | `aqua-figma` | Optional. Reads a Figma design, never writes to it, and builds and checks screens against it. Paste a Figma link into `/aqua` to start. | as needed |
| + | + | `aqua-dashboard` | Optional. A local page on 127.0.0.1: the product map to view, change and approve, specs, the chosen stack, stages and agents, and Claude Code runs from the browser. Start it with `/aqua-dashboard`. | none |

If you don't write code, say so. AQUA then asks only what you know from your
own work and makes the developer choices itself, telling you each one in a
sentence. Anything that costs money or installs someone else's code still
waits for your yes.

`/aqua` is the entry point. It reads `.aqua/state.json` in your project and
runs whatever comes next. When it hands back to you, it says where you are,
what comes next, whether it is required, and links the page about it.

| Part | Need |
|---|---|
| Discover, Deploy, Init, or Adapt for existing code | Required, once |
| Toolkit, Agents | Recommended, once. A feature never waits for them. |
| Feature | The core, for every change |
| Finalize | Recommended, after about three features |
| Map, Figma, Tracker, Dashboard | Optional, any time |

`.aqua/state.json` is committed and holds what the team shares: decisions and
progress. Hosts, access details, open security findings and the permissions
you give AQUA, such as pushing on its own, stay in a local store inside git's
folder on your machine. A permission written into a committed file grants
nothing. See
[State file and local store](https://aqua.appwave.dev/docs/concepts/state).

## The feature loop

AQUA sizes every request before it does anything else.

A **small change** is a bug fix or a contained tweak. It gets Ponytail, a
security check on the diff, the tests that fit it, and a commit. No Spec Kit. A change to text files alone
needs neither the check nor the tests.

A **large feature** adds a capability, changes the data model or an API, or
touches auth, payments or personal data. It goes through all of this:

1. AQUA researches how to build it well, and which packages and skills can help.
2. It asks you at least 3 questions.
3. If Jira or Trello is on, it opens an issue.
4. It runs the full Spec Kit flow: specify, clarify, checklist, plan, tasks, analyze. If you write code, you can turn on an architecture review before the plan: AQUA draws 2 or 3 designs, you pick one, correct it with a prompt and approve it, and the code waits for your yes.
5. The project agents implement the tasks under Ponytail.
6. Ponytail reviews the diff for excess. UI work also gets a design and accessibility review.
7. The security gate runs: AQUA's own review, an independent check of every finding and a scripted verdict, plus the optional scanners you have installed and a dependency audit.
8. Tests run, the feature closes, and the tracker is updated.

The code also stays where it belongs: one structure standard (package by feature) is written in `.aqua/structure.json`, checked by hooks on every edit and before a feature closes, and an agent cannot loosen it to make a check pass. In existing code you choose whether to turn it on, and whether it warns or blocks.

### Test cadence

AQUA picks the checks from the files a change touched and runs each one once.
A change to text runs nothing. Code gets lint, typecheck, unit and smoke tests
and the tests related to it. A large feature gets every suite except the full
e2e one, which runs after every third large feature. A change to sign-in,
payments, personal data or stored data runs that one at once, and so does a
release. See [Testing](https://aqua.appwave.dev/docs/concepts/testing).

### Web apps

A project with a UI gets a design skill stack by default: impeccable,
ui-ux-pro-max, frontend-design, web-design-guidelines, and an accessibility
review. AQUA writes a `DESIGN.md`, and every UI feature is built against it.

## Product map

Optional. The product map lets you design a system before it is built, and
keeps the design true to the code afterwards. It lives in your repository:

- `docs/architecture/system.md`: the parts, data stores and outside systems
- `docs/architecture/flows/`: one file per business process, such as "client
  books a visit", with its steps as a diagram, its screens, data flow, rules
  and the code behind them

```
/aqua map <client notes, a transcript or an idea>
/aqua map from code
/aqua map check
```

A new project can start here too: run `/aqua map` in an empty folder. You design
the processes first, and `/aqua next` then picks the technology for them, sets
the project up and builds.

1. **Design.** AQUA turns your notes into processes and draws them. You correct
   them in plain words and approve them. AQUA splits them into features and
   puts them in the queue.
2. **Existing code.** AQUA draws the system and the processes you pick. Every
   step points to a file and a symbol. Rules it read from the code are marked
   until you confirm them. Several agents work at the same time, one per
   process and up to five at once, and a different agent then checks each
   diagram against the code.
3. **After every change.** A script finds the processes whose files changed. The
   plugin blocks the commit that closes the change until the map is settled.
   When the code came out different from your design, AQUA asks you which one
   gives way.

AQUA parses every diagram with Mermaid before you see it, so a syntax error is
fixed first and a design with a broken diagram cannot be approved.

If you write code, a new design waits for your approval, which the plugin blocks
the agent from giving, and so does the code of its features. If you don't, AQUA asks you
only about the process, the screens and the rules. More in
[Product map](https://aqua.appwave.dev/docs/concepts/map).

To work in a browser, start `/aqua-dashboard`. To open it from a terminal, run
`/aqua-dashboard install` once in Claude Code, and then `aqua .` in any project. The page follows the files of the project by itself, so specs, stages and tasks are current while Claude works. On the Work tab you talk to Claude
Code: each message runs `claude -p` in the project in `acceptEdits`, `manual`
or `plan` mode, and you answer its permission requests on the page. Beside the chat you see what it is about: the feature's steps, its
processes with the changed steps outlined, its spec and every diff. A file that
belongs to another process is marked as outside the scope. On the Map tab you
compare before and after, ask for a change in plain words or edit the text with
a live preview. You approve a design with a button. Drop files on the page, or paste a screenshot, to
give them to Claude: a client's brief, a transcript, a photo of a whiteboard. The
Terminal button (Ctrl+`) opens your own shell in the project.

## Install

In Claude, add it from the
[plugin directory](https://claude.ai/customize/plugins/id/8059726a-be58-42f6-b524-c8455bc7d0d6%40anthropic-plugin-directory?via=directory).
It is there in the next Claude Code session on the same account. See
[Added AQUA in Claude](https://aqua.appwave.dev/docs/from-claude).

Or in Claude Code, one after the other:

```
/plugin marketplace add OpenWave-AppWave/AQUA
```

```
/plugin install aqua@aqua
```

The plugin comes from the latest release, pinned to its commit, not from
`main`. `claude plugin marketplace update aqua` and then
`claude plugin update aqua@aqua` get a new one.

You can also copy the directories under `plugins/aqua/skills/` into
`~/.claude/skills/`. Copy all of them: the stage skills read shared files
from `aqua/references/` next to them. The hooks do not come with them, so
nothing is blocked for you automatically.

Then, in an empty project directory:

```
/aqua I want to build <your idea>
```

In a project that already has code, run `/aqua` there instead. See
[Existing project](#existing-project).

### What AQUA expects

AQUA checks for the tools below and offers to set up what is missing. It
installs nothing without your approval.

- Git, and the runtime for the stack you choose
- [`uv`](https://docs.astral.sh/uv/) for the Spec Kit CLI (`specify`), and for joining separate repositories
- Python 3 (`python3`), for AQUA's scripts and its guard, and bash, for joining separate repositories
- Ponytail, installed from `DietrichGebert/ponytail`
- Docker, if you choose to containerize
- For the tracker extension: the Atlassian MCP server (Jira) or a Trello MCP server
- For the Figma extension: a read-only Figma personal access token, Figma's MCP server, or both

## Existing project

Run `/aqua` in a project that already has code. AQUA adapts it instead of
building it from scratch. Nothing in your folder changes without your yes:
the checks run in a temporary copy, and the setup is made on a separate
branch.

1. It reads the project and shows what it found: the parts, the stack, the
   commands and where they come from, the deploy setup, your existing Claude
   Code, Cursor or Spec Kit setup, and red flags such as a committed key.
2. You approve one run plan. AQUA runs your own install, lint, build and
   tests in a temporary copy of your default branch, the way CI would: from
   the lockfile, without your `.env` files, with every key that points at a
   remote database or service set to empty, and never your deploy, migrate
   or seed scripts. The plan lists those keys, and every command AQUA runs
   later keeps them empty. Whatever already fails is recorded, and later
   features must not add new failures.
3. It asks a few questions: whether only you or the whole team works through
   AQUA, how changes land, and what to work on first.
4. You approve one change plan. On a new branch, `aqua/adapt`, AQUA adds
   only its own files: `.aqua/`, Spec Kit, and one line in CLAUDE.md. For
   the whole team it also turns the plugin on in `.claude/settings.json`,
   and each teammate installs it once with
   `claude plugin install aqua@aqua --scope project`. If only you use AQUA,
   the line goes into your own CLAUDE.local.md instead, though `.aqua/` and
   Spec Kit are still committed, so teammates see the Spec Kit skills. Your
   product code and deploy stay as they are. Two things can change more, and
   the plan lists each change: the structure check, if you turn it on, adds
   hooks and a CI step, and the clean-up, if you accept it, removes or
   corrects what earlier setups left behind.
5. Fixes and missing tooling become a queue of features. You merge the
   branch, or open a pull request. Once it is merged, `/aqua` continues:
   first the toolkit and agents stages if you chose them, then the queue.
   `/aqua <change>` puts your change first, and `/aqua map from code` draws
   the architecture and the main processes ([Product map](#product-map)).

Some projects need more:

- **Spec Kit already set up.** AQUA keeps your constitution, specs and
  templates, and adds only what is missing.
- **No git yet.** AQUA writes a `.gitignore` and makes the first commit after
  you agree.
- **Frontend and backend in separate repositories.** Run `/aqua` in the
  folder that holds both. AQUA offers to join them into one repository that
  keeps each one's full history, or to keep them apart. It then offers a
  feature that puts a shared API contract between them, so a change on one
  side cannot silently break the other.

The final summary lists the exact commands that undo the setup. After a
join, the original repositories stay in `<folder>-before-aqua`.

## Secrets

AQUA asks for access to your hosting accounts so it can do the setup itself.
It first offers a CLI login that you run. If that does not fit, it creates a
gitignored env file for you to fill in. A key pasted into the chat is the
last resort. AQUA never writes a secret to a tracked file, a commit, the state
file or a tracker issue. The full rules are in
[`plugins/aqua/skills/aqua/references/secrets.md`](plugins/aqua/skills/aqua/references/secrets.md).

## Layout

```
.claude-plugin/        marketplace manifest
plugins/aqua/          the plugin: only this folder goes into the plugin cache
  .claude-plugin/      plugin manifest
  hooks/               the guard for commits and edits, and the
                       project's status at the start of a session
  README.md, LICENSE
  skills/
    aqua/              router + shared references (protocol, state, secrets,
                       security stack, design stack, testing cadence,
                       Spec Kit setup, API contract) + state and guard
                       scripts
    aqua-adapt/        stage 1 for existing projects + scripts
    aqua-discover/     stage 1
    aqua-deploy/       stage 2
    aqua-init/         stage 3
    aqua-toolkit/      stage 4
    aqua-agents/       stage 5 + agent templates
    aqua-feature/      stage 6
    aqua-finalize/     stage 7
    aqua-tracker/      Jira and Trello extension
    aqua-map/          product map extension
    aqua-figma/        Figma extension, read only
    aqua-dashboard/    local dashboard (specs, stack, agents, Claude Code)
  evals/               cases for `claude plugin eval`
site/                  documentation site, not part of the plugin
```

## Contributing

AQUA is open source, but not open contribution. Report bugs and suggest
changes in an issue, using the issue forms. Pull requests come from the
maintainers. See [CONTRIBUTING.md](CONTRIBUTING.md).

## Security

Report a vulnerability privately through
[GitHub](https://github.com/OpenWave-AppWave/AQUA/security/advisories/new), or by email to office@appwave.dev,
never in a public issue. The policy, and what AQUA does on your machine, are in
[`.github/SECURITY.md`](.github/SECURITY.md).

## Authors

- Mateusz Cieśliński ([PyMati](https://github.com/PyMati))
- Antoni Łubisz ([lubisz03](https://github.com/lubisz03))
- Jakub Dulas ([jakubdulas](https://github.com/jakubdulas))

The third-party skills and plugins AQUA recommends belong to their authors.
AQUA does not bundle them. It installs each one from its original repository.

## License

[MIT](LICENSE)
