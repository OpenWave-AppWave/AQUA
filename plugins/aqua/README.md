# AQUA

AQUA is a Claude Code plugin that takes a project from an idea, or from the
code you already have, to shipped features, one stage at a time. It uses
GitHub Spec Kit, Ponytail and a set of security skills, and it does not skip
the tests or the security review.

## Install

```
/plugin marketplace add OpenWave-AppWave/AQUA
/plugin install aqua@aqua
```

Then run `/aqua` in your project.

## Stages

- `aqua-adapt` (stage 1 for existing code, replaces 1 to 3): take over a project that already has code
- `aqua-discover` (stage 1): goal, problem, stack
- `aqua-deploy` (stage 2): containers, hosting, account access
- `aqua-init` (stage 3): final stack, scaffold, cold start
- `aqua-toolkit` (stage 4): packages, skills, MCP servers
- `aqua-agents` (stage 5): project subagents
- `aqua-feature` (stage 6): the feature loop, repeated for every feature
- `aqua-finalize` (stage 7): CLAUDE.md, AGENTS.md and project docs
- `aqua-tracker` (extension): optional Jira or Trello sync
- `aqua-figma` (extension): optional, reads a Figma design and builds and checks screens against it, never writes to it

## More

- Full README: https://github.com/OpenWave-AppWave/AQUA#readme
- Docs: https://aqua.appwave.dev/docs (source: https://github.com/OpenWave-AppWave/AQUA/tree/main/site/content/docs)
