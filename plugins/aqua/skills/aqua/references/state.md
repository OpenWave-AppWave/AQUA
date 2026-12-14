# `.aqua/state.json`

One file per project, at the repository root, committed to git. It holds
decisions and progress. It never holds secrets, only the names of the
environment variables that carry them.

```json
{
  "version": 1,
  "language": "pl",
  "project": {
    "name": "",
    "goal": "",
    "problem": "",
    "users": "",
    "type": "web | api | cli | mobile | desktop | library | data | other",
    "constraints": []
  },
  "stack": {
    "status": "proposed | final",
    "items": { "language": "", "framework": "", "database": "", "other": [] },
    "rationale": ""
  },
  "deploy": {
    "containerized": true,
    "target": "",
    "environments": ["local", "production"],
    "details": {},
    "secretsFile": ".env",
    "secretNames": [],
    "autoDeploy": false
  },
  "git": {
    "remote": "", "defaultBranch": "main", "autoPush": false,
    "landing": "direct | pr",
    "conventions": ""
  },
  "commands": {
    "install": "", "dev": "", "build": "", "lint": "", "typecheck": "",
    "unit": "", "smoke": "", "e2e": "", "audit": "", "contract": ""
  },
  "parts": [ { "path": "", "role": "web | api | worker | shared | infra" } ],
  "checks": {
    "<command name>": "pass | known failures | not run: <reason> | declined | mutating"
  },
  "checkEnv": { "CI": "true", "<KEY>": "" },
  "contract": { "kind": "", "file": "", "baseUrlVar": "", "source": "" },
  "adapt": {
    "date": "YYYY-MM-DD",
    "branch": "aqua/adapt",
    "who": "me | team",
    "import": "",
    "forUser": []
  },
  "toolkit": { "packages": [], "skills": [], "plugins": [], "mcp": [] },
  "agents": [
    { "name": "", "file": ".claude/agents/<name>.md", "role": "", "skills": [] }
  ],
  "tracker": {
    "type": "none | jira | trello",
    "project": "",
    "autoSync": false,
    "map": {}
  },
  "stages": {
    "adapt": "ran | set up | done",
    "discover": "pending | done | skipped",
    "deploy": "pending",
    "init": "pending",
    "toolkit": "pending",
    "agents": "pending",
    "finalize": "pending"
  },
  "decisions": [
    { "stage": "", "question": "", "answer": "", "date": "YYYY-MM-DD" }
  ],
  "features": {
    "largeSinceE2E": 0,
    "lastE2E": { "date": "", "result": "" },
    "queue": [
      {
        "id": "", "title": "", "size": "small | large", "spec": "",
        "branch": "", "base": ""
      }
    ],
    "history": [
      {
        "id": "", "title": "", "size": "", "spec": "specs/<id>",
        "branch": "", "pr": "",
        "tracker": "", "tests": { "unit": "", "smoke": "", "e2e": "" },
        "date": ""
      }
    ]
  }
}
```

Notes:

- `stages.<name>` may also carry a reason when skipped, as
  `"skipped: library, nothing to deploy"`. An adapted project has
  `init: "skipped: adapted"`, and toolkit and agents may be
  `"skipped: later"` until the user runs them.
- `commands` is the single source for how to run things. `aqua-init` or
  `aqua-adapt` fills it, every later stage and every agent reads it. Each is one command
  that ends by itself, except `dev`. For several parts it uses the
  project's own runner (a workspace tool, a Makefile target), never a list
  joined with `&`. A command left empty does not exist in the project.
- `adapt` exists only in a project brought in by `aqua-adapt`. Its presence
  is how every stage knows the project was adapted. `forUser` lists actions
  only the user can take, such as rotating a committed key. `import` says
  what a first import did (`git init`, a new or extended `.gitignore`), so
  undo removes only what AQUA made. `stages.adapt` records the last finished
  step, so an interrupted adapt can resume.
- A queue item's `id` is a short kebab-case slug of its title, and its
  branch name ends with it. `spec` is set when the item continues an
  existing Spec Kit spec folder instead of starting a new one. `branch` and
  `base` are set when the feature starts: the branch it is built on (the
  default branch when `git.landing` is `direct`) and the commit it started
  from, which scopes every diff and review of the feature. A history
  entry's `pr` is the pull request link when one was opened.
- `checks` exists in adapted projects. Its keys are the names in `commands`
  and nothing else. It records how each command behaved when AQUA first ran
  it, and `not run: not set up` for a command the project does not have.
  `testing.md` says what each status means for a feature.
- `checkEnv` exists in adapted projects: the environment every project
  command runs with, as `env CI=true KEY= <command>` (see `testing.md`). It blanks the
  keys on env-scan's `blank for checks` line: keys that point at a remote
  host or hold a known token. `testing.md` says when it applies.
- `git.remote` is the remote's name, such as `origin`, never its URL, which
  can hold a token.
- `git.landing` says whether changes reach the default branch directly or
  through pull requests. A project without a remote lands directly.
  `git.conventions` notes the commit style, sign-off, changesets and PR
  template the project already uses.
- `parts` is set only when the project has several parts, for example a
  frontend and a backend. `contract` describes the API between them, or,
  with `source`, where the frontend's pinned copy of another repository's
  contract comes from. See `contract.md`.
- `tracker.map` links feature ids and task ids to tracker issue keys so a
  re-run updates issues instead of duplicating them.
- Keep `decisions` append-only. When a decision is revised, add a new entry.
