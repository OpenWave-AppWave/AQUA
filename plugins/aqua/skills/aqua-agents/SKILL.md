---
name: aqua-agents
description: >
  AQUA stage 5. Creates the project's subagents. Designs a small team of
  agents, each with one job, the skills it uses and the tools it may touch,
  and writes them to .claude/agents. Use after aqua-toolkit, or when an AQUA
  project needs an agent added, changed or removed.
---

# AQUA stage 5: agents

First read `../aqua/references/protocol.md` (relative to this skill's
directory), then `.aqua/state.json`. The agents are built from what stage 4
chose, so `toolkit` must be filled in.

## 1. Propose the team

Templates live in `templates/` in this skill's directory. Start from them and
adapt each to the project. Do not copy them unchanged.

| Template | Job | When to include |
|----------|-----|-----------------|
| `researcher.md` | Research how to build a feature well: prior art, packages, skills, pitfalls. Web only: it gets the facts about the code from the main session. | always |
| `architect.md` | Turn a spec into a plan that fits the codebase, the smallest design that works. Read-only. | always |
| `implementer.md` | Write the code for a task under Ponytail rules, with tests. | always |
| `security-reviewer.md` | Review a feature diff with AQUA's security method, or check a list of findings against the code, and reply in JSON. Does not edit source. | always |
| `test-runner.md` | Run unit, smoke and e2e, diagnose failures, report. | always |
| `designer.md` | Build and review UI against DESIGN.md with the design skills. | UI projects |
| `tracker-sync.md` | Keep Jira or Trello in step with specs and tasks. Nothing about security goes to the tracker. | tracker enabled |

Add a project-specific agent only when the project has a recurring job none
of these covers, such as database migrations, a data pipeline, an ML
evaluation loop, or release and deploy. Keep the team small. Each agent adds
handoff cost, and an agent with a vague job gets used for nothing.

For each proposed agent state: its one job, the skills it uses, its tools,
its model, and what it hands back.

In an adapted project (`adapt` in the state), propose the team as one
bundle the user can take, trim or decline, with your recommended answer to
each open decision. The minimum in section 2 does not apply: one approval
of the bundle is enough. If the toolkit stage was put off, build the agents
from the skills installed in this session and say so. Claude Code asks
before writing into `.claude/agents/`, so say so in the bundle.

## 2. Questions (minimum 3)

With a user who is not technical (`local.technical` is `false`), the minimum
does not apply: build the recommended team, and say in plain words what it
does and that a person approves every change before it goes live. Ask only
whether a person reviews each change before merge, and who.

Otherwise ask at least 3 questions about the agents, for example:

- which of the proposed agents to create, and whether any project-specific
  one is missing
- how much autonomy the implementer has: may it commit, may it install the
  packages a plan calls for, or does it stop and report
- model per agent, written as `inherit` (the session's model), `opus`,
  `sonnet` or `haiku`: a faster, cheaper model such as `haiku` for research
  and test running, or `inherit` everywhere
- who reviews: is the security reviewer's verdict blocking, and does a human
  review before merge
- parallelism: may independent tasks of one feature run as parallel
  implementers in separate worktrees
- for UI projects, whether the designer reviews every UI change or only
  large features

## 3. Write the agents

**Decisions come first, on every run, a take-over included.** When the state
has `design` and `design.access.mcp` is `none`, no agent gets an MCP skill
or an `mcp__*` tool for Figma: the designer builds from the screen context
the main session reads through `aqua-figma`, and its
`{{DESIGN_SKILLS}}` and `{{PRELOAD_SKILLS}}` name none that needs the MCP
server. An agent that AQUA wrote earlier and that breaks this is rewritten
after the user's yes. An agent the project wrote itself is only named in the
summary. Every agent whose body invokes a skill has `Skill` in `tools` and
that skill in `skills`; an agent that lacks them is fixed the same way.

Write each chosen agent to `.claude/agents/<name>.md` in the project, with
frontmatter `name`, `description`, `tools`, `model` and, where the template
has it, `skills`. Replace every placeholder with project facts:

- `{{MODEL_STRONG}}` and `{{MODEL_FAST}}` become the chosen values, `inherit`
  when the user has no preference.
- `{{PRELOAD_SKILLS}}` lists every skill the body tells the agent to use
  (the implementer's includes `ponytail`, the tracker sync's
  `aqua-tracker`), each name exactly as this session lists it and only
  installed ones. Claude Code loads their text when the agent starts. With
  none, drop the line.
- `{{SECURITY_SKILLS}}` names the optional security skills that are installed
  and can finish without the user (`differential-review`, for example), or
  "none installed". The agent works without them: AQUA's method is written
  into its template.
- `{{TRACKER_MCP_TOOLS}}` becomes `mcp__<server>__*`, with the tracker
  server's name exactly as it appears in this session's tool names.
- the stack and the real commands from `commands` in the state file
- the skills it must use, by exact name, taken from `toolkit.skills`. Name
  only skills that are installed.
- the project's paths: source, tests, specs, `DESIGN.md`, `.aqua/structure.json`
  when it exists, and each part's path from `parts` when there are several
- what it must return, in a fixed shape, so the main session can act on it

If `.claude/agents/<name>.md` already exists and AQUA did not write it, ask
whether to name AQUA's agent `aqua-<name>` or skip it. Never overwrite it.

Rules for every agent:

- One job. Its description says when to use it and when not to.
- An agent with a `tools` list can invoke a skill only when `Skill` is in it.
  List it for every agent whose body tells it to invoke a skill. The `skills`
  frontmatter field preloads a skill's text. It does not add the tool.
- A subagent cannot ask the user anything. Give an agent only skills it can
  finish alone. A skill that waits for the user's approval or answers stays
  with the main session. So does `/security-review`, the independent second
  pass of the security gate.
- Least privilege: each agent gets only the tools its job needs. Reviewers
  and researchers get no write or edit tools. The researcher gets only
  WebSearch and WebFetch, so code never reaches a search query unless the
  main session puts it there.
- A `tools` list grants whole tools. A pattern such as `Bash(git diff *)`
  there does not narrow Bash, and the same pattern in `disallowedTools`
  removes Bash altogether. Narrow what an agent may run in its instructions,
  as the security reviewer template does.
- Security findings go only into the reviewer's reply to the main session,
  never into a file, a commit, an issue, a pull request or a tracker.
- No agent pushes, deploys, or touches a secret. Those stay with the main
  session and the user.
- Every agent that writes code follows Ponytail and the project constitution.

## 4. Verify and record

Check that each file parses (valid frontmatter, a tool list that exists) and
smoke test one agent with a small real task, for example ask the test runner
to run the unit suite. Then ask one agent that uses skills to invoke one of
them, to confirm the Skill tool reached it. Claude Code finds a new file in
`.claude/agents/` within seconds, so the smoke test runs straight away. A
running session does not reload an agent file that already existed and was
edited, so check each edited agent in a fresh session instead:
`claude -p "<small task that uses the agent and one of its skills>"`. Only
if a new agent is not found, ask the user to restart Claude Code.

Write `agents` to the state file, add the answers to `decisions`, set
`stages.agents` to `done`, commit, and tell the user the setup is complete.
End with the card (`../aqua/references/protocol.md`, "Where the user is").
