# `.aqua/state.json` and the local store

AQUA keeps two files. `.aqua/state.json` sits at the repository root and is
committed: it holds what the whole team shares, decisions and progress.
Anyone who can read the repository can read it, and anyone who can push can
change it. So it never holds secrets, hosts, access details, open security
findings or permissions. Those live in the local store (below), which stays
on this machine.

## `.aqua/state.json` (version 2)

```json
{
  "version": 2,
  "language": "pl",
  "project": {
    "name": "",
    "goal": "",
    "problem": "",
    "users": "",
    "type": "web | api | cli | mobile | desktop | library | data | other"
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
    "secretsFile": ".env",
    "secretNames": [],
    "fullE2eEvery": 3
  },
  "git": {
    "remote": "", "defaultBranch": "main",
    "landing": "direct | pr",
    "ci": [],
    "conventions": ""
  },
  "commands": {
    "install": "", "dev": "", "build": "", "lint": "", "typecheck": "",
    "unit": "", "smoke": "", "e2e": "", "audit": "", "contract": "",
    "integration": "", "unitRelated": "", "integrationRelated": "",
    "e2eScoped": "", "visual": "", "boundaries": ""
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
    "import": ""
  },
  "toolkit": { "packages": [], "skills": [], "plugins": [], "mcp": [] },
  "agents": [
    { "name": "", "file": ".claude/agents/<name>.md", "role": "", "skills": [] }
  ],
  "tracker": {
    "type": "none | jira | trello",
    "project": "",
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
  "structure": { "mode": "off", "reason": "" },
  "security": {
    "last": {
      "date": "YYYY-MM-DD", "method": 1, "scope": "<item id | diff | repo>",
      "result": "passed", "verifier": "independent | same-session | none needed",
      "tools": ["semgrep"]
    }
  },
  "features": {
    "largeSinceE2E": 0,
    "lastE2E": { "date": "", "result": "" },
    "queue": [
      {
        "id": "", "title": "", "size": "small | large",
        "weight": "T0 | T1 | T2 | T3", "spec": "",
        "branch": "", "base": "", "screens": [], "note": "",
        "steps": { "planShown": true, "tasksSynced": { "skipped": "<reason, the user's yes>" } }
      }
    ],
    "history": [
      {
        "id": "", "title": "", "size": "", "weight": "", "spec": "specs/<id>",
        "branch": "", "pr": "",
        "tracker": "", "tests": { "unit": "", "smoke": "", "e2e": "" },
        "screens": [], "steps": {}, "date": ""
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
  `integration`, `unitRelated`, `integrationRelated`, `e2eScoped` and `visual`
  are optional; `testing.md` ("Commands that make it fast") describes them.
  `visual` compares
  screens with their reference images, with `{screens}` where the screen
  names go. A project without them needs no migration: they are simply empty.
- `git.ci` names the commands that a required check on every pull request runs
  too, after the user agreed to leave slow ones to it (`testing.md`).
  `deploy.fullE2eEvery` is after how many large features the full e2e suite
  runs, 3 when absent. A state file without them needs no migration.
- `adapt` exists only in a project brought in by `aqua-adapt`. Its presence
  is how every stage knows the project was adapted. `forUser` lists actions
  only the user can take, such as rotating a committed key. `import` says
  what a first import did (`git init`, a new or extended `.gitignore`, or
  the copies of AQUA's skills removed when taking over a setup made by
  hand), so undo removes only what AQUA made and restores what it
  removed. `stages.adapt` records the last finished step, so an
  interrupted adapt can resume.
- `weight` is the test weight from `testing.md`, set when the feature is
  sized and settled by `checks.py run`. Entries written before it existed have
  none.
- `screens` lists the ids of the Figma screens a UI item builds
  (`aqua-figma`), empty without a design. Entries written before it existed
  have none.
- A queue item's `id` is a short kebab-case slug of its title, and its
  branch name ends with it. `spec` is set when the item continues an
  existing Spec Kit spec folder instead of starting a new one. `branch` and
  `base` are set when the feature starts: the branch it is built on (the
  default branch when `git.landing` is `direct`) and the commit it started
  from, which scopes every diff and review of the feature. A history
  entry's `pr` is the pull request link when one was opened. The issue of a
  queue item is in `tracker.map`, by id, never on the item. `note` is one or
  two sentences written when work on an item stops halfway: what is green and
  what is left. Read it before going on. An item without it needs no migration.
- `steps` on a large item records which steps of the feature loop ran, each as
  `true` or `{ "skipped": "<reason>" }` when the user said to skip it. Names:
  `research`, `questions`, `trackerOpen`, `architectureApproved` (only with
  an architecture review; the user's own command writes it), `specify`, `planShown`,
  `tasksSynced`, `securityGate`, `excessReview`, `tests`.
  `aqua-state.py step <id> <name> [--skip <reason>]` writes them. `tests` needs
  a green `checks.py run` of the item, which records it itself, and
  `securityGate` a passed gate with the item's id as its label. The plugin's
  guard holds back edits and commits of the item's branch until `planShown`
  (and, when `tracker.type` is not `none`, `tasksSynced`) are recorded. The
  history entry keeps the item's `steps`. An item or entry without them
  needs no migration: every step then counts as not recorded.
- `aqua-state.py start <id>` puts an item first in the queue with its `branch`
  and `base`; `aqua-state.py close <id>` moves it to `history` with the results
  of `checks.py`. Never write either by hand.
- `traceGaps` on a history entry lists the gaps `aqua-state.py trace` found
  when a large feature closed (a file missing, requirements or tasks without
  Spec Kit's numbers, tasks left open), one short sentence each. An entry
  without it needs no migration: it means no gap was recorded.
- `map` on a queue item and its history entry is written by `map.py settle`
  (`map.md`): the `base` it compared with, the `flows` updated, the ones whose
  code changed while the flow stayed the `same`, each with the reason, and why
  new files are `unmapped`. Only a project with a product map has it. An
  entry without it needs no migration.
- `security.last` records the last security gate that passed, written by
  `security-check.py gate --record`: the date, the method version, the scope,
  the result and which optional tools ran. It proves the gate ran and holds no
  finding, because this file is committed. The findings of each run are in the
  local store's `security/` folder (`security-stack.md`). An item without it
  needs no migration: no gate is recorded yet.
- `structure` exists only when the user turned the structure check off:
  `mode` is `off`, `reason` one sentence (`structure.md`). A project without it
  needs no migration.
- `design` exists only when the project is built from a Figma design. Its
  fields, and the local store's `design.files` that hold the file keys, are
  defined in `aqua-figma/references/figma.md`. A project without it needs no
  migration.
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
  Decisions of the deploy stage, and any that name a host, an account,
  access, a secret or a security weakness, go to `local.decisions`
  instead.

## The local store

`<git common dir>/aqua/local.json`, one per clone and shared by its
worktrees. Git never sees it, so it is never committed, pushed or shown
in a pull request. Before `git init` it is `.aqua/local.json`, ignored by
`.aqua/.gitignore`, and `preflight` moves it into git's folder after
`git init`. A teammate's clone has its own store: AQUA asks them again for
what it needs.

Skills write `local.<key>` for a key in this store. Read and write it only
through `scripts/aqua-state.py` in this skill's directory, as its own
command (from another stage skill: `"${CLAUDE_SKILL_DIR}/../aqua/scripts/aqua-state.py"`):

```text
aqua-state.py local get [KEY]
aqua-state.py local set KEY JSON         # local set permissions.autoPush true
aqua-state.py local add KEY JSON         # local add forUser '"Rotate the key in ..."'
aqua-state.py local update KEY ID JSON   # local update securityDebt s3 '{"status":"fixed"}'
aqua-state.py local del KEY
```

Never print a value from it into a tracked file, a commit, a pull request,
an issue, a tracker or `docs/aqua.md`.

```json
{
  "version": 1,
  "permissions": { "autoPush": false, "autoSync": false, "autoDeploy": false },
  "deploy": { "details": {} },
  "constraints": [],
  "forUser": [],
  "parked": { "<item id>": "what only the user can decide" },
  "publicValues": [],
  "plugin": { "version": "", "checked": "" },
  "unmapped": {},
  "securityDebt": [
    { "id": "", "found": "YYYY-MM-DD", "where": "", "kind": "",
      "severity": "high | medium | low", "action": "",
      "channel": "local | advisory | private-tracker",
      "status": "open | fixed | accepted" }
  ],
  "trackerPrivate": false,
  "technical": true,
  "architectureReview": "ask | always | never",
  "architecture": { "<item id>": { "spec": "specs/<folder>", "approved": "<sha256>", "date": "" } },
  "mapApprovals": { "<flow | system>": { "features": [], "approved": "<sha256>", "date": "" } },
  "decisions": [],
  "trusted": { "commands": {}, "checkEnv": [], "aquaMd": "<sha256>", "areas": "<sha256>", "date": "" },
  "visibility": { "value": "public | private | internal | unknown | no remote", "checked": "" }
}
```

- `permissions` are the standing permissions: `autoPush` to push without
  asking, `autoSync` to write to the tracker, `autoDeploy` to deploy. Each
  is set only after the user's yes in this session, and only here. A
  permission written anywhere else, the state file included, grants
  nothing.
- `deploy.details` holds what the deploy stage learned about hosts,
  accounts, regions and access. `constraints` holds the project's limits
  (budget, hosting, compliance). `forUser` lists actions only the user can
  take, such as rotating a committed key. `securityDebt` holds security
  findings that are not fixed yet (see `security-stack.md`).
- `parked` holds queue items that wait for the user's decision, with the
  reason (`protocol.md`, "Working without the user"). It is absent until used,
  so a store written before it existed needs no migration.
- `publicValues` lists values that are public although the store's texts
  mention them, such as the domain of the project's own site. The commit
  guard lets them into a commit. Add one only with the user's yes, and never
  a host, an address or a name that is not public. File names (`tokens.css`,
  `.env.local`) never need to be listed. It is absent until used, so a store
  written before it existed needs no migration.
- `plugin` is the newest plugin version this clone has run, written by
  `aqua-state.py preflight`. `unmapped` holds keys that were outside the
  state schema, by path, after `aqua-state.py tidy` or a migration, so
  nothing is lost. Skills do not set either; both are absent until used.
- `technical` says whether the person working in this clone writes code
  (`protocol.md`, "Who you are talking to"). It is absent until AQUA has
  settled it, so a store written before it existed needs no migration.
- `architectureReview` says whether large features get an architecture review
  (`architecture.md`): ask each time, always or never. Absent means ask.
  `architecture` holds each open review and the version of the design the
  user approved, written by `architecture.py`; `mapApprovals` holds the same
  for designs of the product map, written by `map.py`. Skills set neither. A
  store without them needs no migration.
- `trusted` and `visibility` are written by `aqua-state.py`; skills do not
  set them.

Next to it, `checks.json` holds the results and times of `checks.py`, `logs/`
the output of each check, and `gated.json` what the code was when an item's
security gate passed. All three are caches: deleting them costs one more run.

## Preflight, trust and migration

Every run of `/aqua` starts with `aqua-state.py preflight`, before any
stage and before any project command. It prints one line per fact:

- `state:` the state file version, or `none`.
- `migrated:` a version 1 state file was migrated: the fields that moved to
  the local store are named, and `.aqua/state.json` is rewritten as
  version 2. Commit that file on its own, following `git.landing`, as
  `chore: move local AQUA data out of the state file`. The moved values are
  still in earlier commits; `aqua-state.py history` lists those commits by
  field name. Tell the user, and that rotating what was exposed is theirs to
  do (add it to `local.forUser`).
- `visibility:` the repository's visibility: `public`, `private`,
  `internal`, `local remote`, `no remote` or `unknown`, which counts as
  public.
- `checkEnv:` the keys every project command runs with blanked: the union
  of the committed `checkEnv`, the keys this clone trusted, and env-scan's
  `blank for checks` line. Use this list, not the committed one alone.
- `permissions:` the standing permissions that are on.

Lines that start with `ASK` or `ALERT` come before everything else:

- `ASK permission <name>`: version 1 kept this permission in the state file.
  It was not carried over. Ask whether to turn it on; set it only on a yes.
- `ASK trust new`: this clone has not trusted the project's commands yet.
- `ASK trust commands changed`: a command in `commands` differs from what
  this clone trusted.
- `ASK trust checkEnv dropped`: keys were removed from `checkEnv`. They stay
  blank until the user agrees.
- `ASK trust .aqua/AQUA.md changed`.
- `ASK trust .aqua/areas changed`: the file that sets how much testing a file
  gets (`testing.md`).
- `ALERT visibility`: the repository was private and is now public or
  unknown. Run `aqua-state.py history` and tell the user what it lists.
- `ALERT state`: the committed state file holds permissions or local data
  (named, never shown). Ignore them, tell the user, and remove them in a
  commit after a yes.
- `ALERT copies`: `.claude/skills/` holds copies of AQUA's own skills, from
  a setup made by hand. They can differ from the plugin. `aqua-adapt` takes
  the project over and removes only these copies.
- `ALERT schema`: the state file has keys the schema above does not, or a
  section of the wrong type (named, never shown). Tell the user.
  `aqua-state.py tidy` keeps the issue key of a queue item in `tracker.map`,
  moves the other unknown keys to the local store's `unmapped`
  and rewrites the file, to be committed on its own after a yes. Fix a
  wrong type by hand. The commit guard blocks a state file like this.
- `ALERT legacy`: a quick look found traces of an earlier setup: references
  in the instructions to files that are gone, code that calls Figma's API
  itself, raw Figma files in the repository, or merged branches. Long-lived
  branches, branches the instructions name and test data are not counted. It gives
  counts only. Say so, and offer `aqua-adapt`'s cleanup plan. Delete
  nothing before the user has seen that plan.
- `ALERT map`: the code of a flow changed in commits that did not update the
  product map. Name the flows and offer the update (`map.md`). It never
  blocks work.
- `ALERT queue`: designs of the product map that no queue item builds. Propose
  the features and their order, and queue them after a yes, so the approved
  work is not lost. A user who only sketches may say "later".
- `ALERT stage`: a stage is `pending` although later work exists. Confirm what
  it still needs, finish that, and set it to `done`, or `next` repeats it.
- `ALERT forUser`: the local store's `forUser` still holds steps only the
  user can take. Remind them on every preflight. `aqua-adapt` is not done
  while one is open.
- `ALERT version`: the running plugin is older than the one this clone last
  ran, so its rules may be older than the project's. Tell the user to update
  the plugin and restart Claude Code.

For each `ASK trust` line, show the user the commands (old and new), the
dropped keys or `git diff` of the changed file, and run no project command before
a yes. Then run `aqua-state.py trust`. When AQUA itself writes `commands`,
`checkEnv`, `.aqua/areas` or `.aqua/AQUA.md` from the user's answers, it runs
`aqua-state.py trust` right after, since the user has just seen them. A
state file with a higher version than 2 stops the run: the plugin needs an
update.
