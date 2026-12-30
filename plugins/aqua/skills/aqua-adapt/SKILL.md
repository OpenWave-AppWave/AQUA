---
name: aqua-adapt
description: >
  AQUA stage 1 for existing code, in place of Discover, Deploy and Init.
  Brings a project that already exists into AQUA, so work
  continues as if AQUA had built it. Surveys the code, runs the project's own
  checks safely in a temporary copy, sets up Spec Kit, Ponytail and AQUA's
  instructions on one reviewable branch, and queues what is missing as
  features. Covers a fresh scaffold, a project in production, a project
  already using Spec Kit, a folder with no git, and a frontend and backend
  kept in separate repositories. Use when the user wants AQUA on existing
  code ("add AQUA to this repo", "adapt this project to AQUA"), when /aqua
  runs in a folder that has code but no AQUA state, or to re-check the
  commands of an adapted project.
argument-hint: "[what to work on first]"
allowed-tools:
  - Bash("${CLAUDE_SKILL_DIR}/scripts/env-scan.py" *)
  - Bash(${CLAUDE_SKILL_DIR}/scripts/env-scan.py *)
  - Bash("${CLAUDE_SKILL_DIR}/../aqua/scripts/checks.py" suggest)
  - Bash("${CLAUDE_SKILL_DIR}/../aqua/scripts/aqua-state.py" *)
  - Bash("${CLAUDE_SKILL_DIR}/../aqua/scripts/structure-check.py" *)
  - Bash("${CLAUDE_SKILL_DIR}/../aqua/scripts/structure-guard.py" *)
---

# AQUA Adapt: stage 1 for an existing project

First read `../aqua/references/protocol.md`, `../aqua/references/state.md`,
`../aqua/references/testing.md` and `../aqua/references/secrets.md`.
These paths, and `scripts/`, `references/` and `templates/` below, are
relative to this skill's directory, `${CLAUDE_SKILL_DIR}`, not to the
project. Run the scripts by their full path,
`${CLAUDE_SKILL_DIR}/scripts/<name>`, also where a reference names them.

Adapting fills the state file from what already exists. After that the
stages, the feature loop and the gates work exactly as in a project AQUA
built: same state file, same commands, same Spec Kit flow. The project's
code, build, CI and deploy stay as they are. Changes to them go through the
feature loop as queued features.

## Ground rules

- The user's folder is not touched while adapting: not its files, its
  branch, its uncommitted work or its env files. The checks run in a
  temporary copy (a git worktree) that holds only committed files, and
  AQUA's files are written in a second one, on the branch `aqua/adapt`.
  The exceptions each need their own yes: the first commit of a folder with
  no git, a join of separate repositories, for just me the CLAUDE.local.md
  line and its exclude entry, and merging the branch at the end. If a
  command writes into the user's folder by mistake, stop, compare
  `git status --porcelain --ignored` with the one from before, and remove
  only the new paths it shows, with a yes. If the removal is refused, say
  so in the same reply, put the exact command in `local.forUser`, and keep
  comparing against the first status, never a new one.
- The branch `aqua/adapt` touches only AQUA's own files: `.aqua/`,
  `.specify/`, `.claude/skills/speckit-*`, one import line in CLAUDE.md, and
  the plugin keys in `.claude/settings.json`. The exceptions: the structure
  check's hooks and CI step, when chosen, and the Cleanup plan, in its own commit.
- Nothing in the product changes while adapting. Fixes and missing tooling
  become queued features. Leftovers of earlier setups in process files go
  through the Cleanup plan.
- Nothing outside the project folder without the user's yes, except the
  temp folder that holds the two worktrees, which is removed at the end.
- Env files and `.mcp.json`, `.npmrc`, `.yarnrc.yml`, `.pypirc` are read only
  through `scripts/env-scan.py`, which prints key names, host names that
  read as hosts and MCP program names, never values. `.claude/settings.json` and `.claude/settings.local.json` can hold
  tokens in their `env` block: look at them only through
  `jq '{permissions: ((.permissions // {}) | map_values(if type == "array" then length else . end)), hooks: ((.hooks // {}) | keys), enabledPlugins, extraKnownMarketplaces: ((.extraKnownMarketplaces // {}) | keys), env: ((.env // {}) | keys)}' <file>`,
  which shows rule counts and key names only. Saved permission rules and
  hook commands can hold tokens too.
- Files AQUA did not create (CLAUDE.md, AGENTS.md, README, Cursor and Copilot
  rules, existing agents and skills) keep their content, except what the
  Cleanup plan lists and the user approved. Where a team rule and an AQUA
  rule differ, the team rule wins.
- Two approvals carry the stage: the Run plan and the Change plan, which
  includes the Cleanup plan. Every
  other question is a real decision.
- Every change to the state file on `aqua/adapt` is committed before the
  next question, so a stopped run resumes from a clean branch.
- A command the user or Claude Code's permissions refuse is not run again
  in another form. Name it, and put it in `local.forUser` if it matters.
  When the message only says the command's shape cannot be checked,
  rewriting the shape is fine (the tool's directory flag, or
  `sh -c 'cd <copy> && <command>'`, for `cd <copy> && <command>`), as long
  as it still runs in the same place.
- The state holds facts from the code and answers to the questions asked,
  nothing guessed. `project.users` describes the app's users, not who works
  through AQUA, and `deploy.secretsFile` names a file that exists.

## 0. Resume or refresh

First clear what an interrupted run left behind. In
`git worktree list --porcelain`, remove with `git worktree remove --force`
every worktree under an `aqua-adapt.` temp folder. They hold only committed
files. Remove such a folder too when it is in this session's scratchpad
directory. A worktree on `aqua/adapt` anywhere else is the user's: name it
and ask. Then run `git worktree prune`.

Earlier runs may also have left `aqua-adapt.` folders outside this
session's scratchpad: an older session's scratchpad, or the system temp
folder when there was none. They can hold check logs and copied env files.
Find them with
`find -H /tmp <$TMPDIR written out, when set> -maxdepth 6 -type d -name 'aqua-adapt.*' -user <user name> -prune -exec ls -ld {} +`.
List each with its date and ask before `rm -r`: one changed in the last
hour may belong to a run in another session, so say so and leave it unless
the user is sure. Never remove anything else.

Then the first case that applies:

- **The state file in the user's folder has `stages.adapt` at `done`.**
  This is a refresh. If `aqua/adapt` still exists and
  `git merge-base --is-ancestor aqua/adapt <default branch>` succeeds,
  delete it with `git branch -D aqua/adapt`. Otherwise it holds work not in
  the default branch (a squash-merged pull request, or a refresh left for
  review): name it and ask before `git branch -D`. If the user keeps it,
  offer to land it (section 6 step 2, first question only, then only the
  landing commands of step 4, since the branch already holds its last
  commit, and step 5) and stop there. Otherwise:
  1. Find the commands again (section 2, commands and env-scan only), and
     run them with section 3's Run plan and run rules.
  2. Make the `aqua/adapt` worktree as section 3 does. The default branch
     already holds the state: change only `commands`, `checks` and
     `checkEnv`, refill `.aqua/AQUA.md` from `templates/AQUA.md`, and add
     the refresh with its date to `decisions`. `stages.adapt` stays `done`.
     Never add a known failure without the user's yes for that check.
  3. Commit those two files, report what changed, ask how the branch lands
     (section 6 step 2, first question only), then land it and give the
     summary as in section 6, steps 4 and 5.

  Nothing runs or changes in the user's folder before the landing. If
  `local.forUser` holds a setup step that was refused earlier, such as the
  settings keys or Spec Kit, offer it before step 3. On a yes, run that
  step of section 5 in the same copy, commit its files with the two,
  remove it from `local.forUser`, and name it in the summary.
- **The branch `aqua/adapt` exists.** Read its state with
  `git show aqua/adapt:.aqua/state.json`:
  - `stages.adapt` at `ran` or `set up`: an earlier run stopped part way.
    Make a new temp folder as `references/run-checks.md` says, add the
    worktree (`git worktree add <temp folder>/adapt aqua/adapt`), and
    continue with section 4 after `ran`, or section 6 after `set up`.
  - `stages.adapt` at `done`: the setup waits for review. Offer to merge it
    as in section 6, point to its pull request, or discard it, as `aqua`
    does. Do not run again.
  - No state file: the run stopped before its first commit, so the branch
    holds nothing. Delete it (`git branch -D aqua/adapt`) and start fresh.
- **Preflight printed `ALERT copies`.** The project was set up by hand
  from copies of AQUA's skills in `.claude/skills/`. Take it over as
  below, with or without a state file.
- **The state file exists without `adapt`.** AQUA built this project. Say
  so and hand back to `aqua`.

### Taking over a setup made by hand

Run sections 1 to 6 as usual, with these differences:

- **First, say what is happening,** before any survey, in the user's
  language and plain words, with the names preflight gave: "This project
  runs copies of AQUA's skills made by hand (aqua, aqua-feature). AQUA will
  take it over: it keeps your decisions, features and settings, and after
  your yes removes only those copies, on a separate branch. Your own skills
  stay." Then start the survey.
- **Survey.** Read the state file the copies left, as preflight migrated
  it. For each copy, say in one line how it differs from the plugin's skill
  of the same name (`diff -rq`): the copies are replaced, not merged.
- **Run plan.** Commands are found and run as in any adapt. Where the old
  state names a different command, show both.
- **Carried over**, each named in the Change plan: `language`, `project`,
  `stack`, `deploy` without what belongs in the local store, `git.landing`
  and `git.conventions` (a branch model the team follows goes there),
  `agents`, `toolkit`, `tracker` with its `map`, `decisions` and
  `features` (queue, history, `largeSinceE2E`, `lastE2E`). Stages the old
  state marks `done` stay `done`; discover, deploy and init become
  `skipped: adapted`; toolkit and agents without a status are asked about,
  as `pending` or `skipped: later`.
- **Removed** on `aqua/adapt`: only the copies preflight named
  (`.claude/skills/<name>`). Other skills, agents, `.specify/`, the
  constitution and the specs stay. `adapt.import` records
  `took over a setup made by hand; removed copies: <names>`, so undo
  restores them.
- Team rules win here too. When the team's instructions forbid AQUA a
  change it would make, such as writing `.claude/settings.json`, skip it
  and put the exact step in `local.forUser`.

## 1. Where AQUA starts

Check in this order. The first that applies decides.

1. **A folder holding several repositories.** The current folder is not inside
   a repository, and some of its subfolders are repositories of their own,
   for example `frontend/` and `backend/` from two teams. Read
   `references/join-repositories.md` and offer its two choices.
2. **Inside a repository, below its root.** AQUA covers the whole repository.
   Say so. The state file goes at the git root and every path is relative to
   it.
3. **No git, or a repository with no commits.** Show what is there: the file
   count, the largest folders, and files that look like secrets or data:
   keys and certificates (`*.pem`, `*.key`, `*.p12`), credential JSON files,
   env files, databases and dumps (`*.sqlite`, `*.db`, `*.sql`, `*.dump`),
   and anything over 10 MB. Propose a `.gitignore` for the stack, or the
   lines to add to the one already there, never replacing it. It covers the
   dependency and build folders, every env file except example, sample and
   template files (`!.env.example`), `CLAUDE.local.md`,
   `.claude/settings.local.json` and every file just named. Committing any
   named file needs its own yes. After a yes, write it, `git init -b main`
   if needed and commit the rest as "Import existing code". After a no,
   stop: AQUA needs a first commit, and nothing was written. Record in `adapt.import` what this did, for example
   `git init, new .gitignore` or `first commit, added to .gitignore`.
4. Otherwise, a normal repository. Continue.

## 2. Survey: "What AQUA found"

Read only, in the user's folder as it is. Nothing runs except `git`,
`scripts/env-scan.py`, the secret scan in `references/run-checks.md`, and
`docker compose config --no-interpolate --no-env-resolution`.

- Trust CI first, then the project's scripts (package.json, Makefile,
  justfile, pyproject, composer.json), then the README. CI shows what really
  runs. READMEs go stale.
- Find the parts: each app or package with its own manifest, and its role
  (web, api, worker, shared, infra).
- For each command in `commands` (install, dev, build, lint, typecheck, unit,
  integration, smoke, e2e, audit), record the exact command and its file, or
  leave it empty; never invent one. Then `checks.py suggest` (`testing.md`).
- Deploy as found: Dockerfile, compose, platform config, infrastructure code,
  CI deploy jobs. Read them, never run them.
- The AI setup already there: CLAUDE.md or `.claude/CLAUDE.md` (whether git
  tracks it, ignores it or it is a symlink), CLAUDE.local.md, AGENTS.md, `.claude/` (settings, agents, skills, hooks),
  `.mcp.json`, Cursor and Copilot rules, `.specify/`, and other spec tools
  (`openspec/`, `.kiro/`, BMAD folders). All of it stays.
- A design: figma.com links in the README, docs or issue templates, or a
  `design/` folder. A Figma link is offered to `aqua-figma` in the hand
  over, never read during adapt.
- Run `"${CLAUDE_SKILL_DIR}/scripts/env-scan.py" <git root>` exactly like
  this, as its own command, so the skill's `allowed-tools` covers it
  (without python3:
  `uv run --no-project python "${CLAUDE_SKILL_DIR}/scripts/env-scan.py" <git root>`).
  Take env facts only from its output. The skill's grant covers the turn
  it loads in; in a later turn of the same run, reuse the earlier output
  when no env file changed, and say so. If it cannot run, name the refusal
  and ask the user to allow it: it prints key names and hosts, never values. If they refuse,
  the env facts stay unknown: the Run plan says no key will be blanked,
  `deploy.secretNames` stays out, and the scan goes into `local.forUser`.
  Never open env files, `.npmrc`, `.yarnrc.yml`,
  `.pypirc` or `.mcp.json` directly, not even in a loop that reads config
  files. Committed config that names a host (for example
  `application*.yml`, `appsettings*.json`, `config/database.yml`) is never
  opened, because it often holds passwords. Get its hosts with
  `git grep -ohIiE '://[^/[:space:]"]+|(host|server|data source|address)"?[[:space:]]*[:=][[:space:]]*"?[A-Za-z0-9.-]+\.[A-Za-z]{2,}' -- <files> | sed -E 's#^://.*@#://#'`,
  which prints host names only. Compose files are read as committed, or
  with `docker compose config --no-interpolate --no-env-resolution`, never
  the plain form, which prints env values.
- Whether git ignores any of AQUA's paths:
  `git check-ignore -v CLAUDE.md .aqua/state.json .specify/memory .claude/settings.json .claude/skills/speckit-plan/SKILL.md`.
- How the tests reach data: read the test setup (test config, global setup,
  conftest, test database settings) and name the database or service each
  check would use.
- Git: the default branch (`origin/HEAD`; with no remote, the current branch
  when it is `main` or `master`; otherwise ask), whether the local default
  branch is behind `origin`, how changes land (merge commits from pull
  requests or direct pushes in recent history), conventions (commit style,
  commitlint, sign-off, changesets, PR template, CONTRIBUTING), commit hooks
  (husky, lefthook, pre-commit), and submodules (`.gitmodules`).
- Stay bounded: manifests, configs, CI and entry points, plus a sample of the
  source. Not every file.

Open with the intro (`protocol.md`, "Where the user is"). Then **What AQUA found**: one line on what the project is, one on its
parts and stack, and one per red flag, all of them. Offer the full list in one line, and print it only when asked:

1. What the project is: name, purpose, users, type, from the README and the code. The user corrects it. This replaces
   `aqua-discover`. What the code does not say stays empty and is asked in section 4.
2. Parts and the stack with versions.
3. Commands, each with its source.
4. Deploy as found.
5. The AI setup and specs found, and that AQUA keeps them.
6. Red flags, each in one plain line with its default action from the
   table in `references/run-checks.md`.

If an idea came with the request, it is the first piece of work. A stage
name, `status` or `next` is not an idea.

## 3. Run plan, then run

The checks prove what works today. They run in a temporary copy of the
default branch, so the user's folder, branch and uncommitted work play no
part. If the user's checkout is on another branch or has uncommitted work,
say that the checks cover the default branch as committed. If the local
default branch is behind `origin`, say so.

Show the **Run plan** and get one yes: each command, its source, what it
reaches (network, Docker, files), the install hooks it runs, the keys it
blanks, and a rough duration.

Run every command as `references/run-checks.md` says: the copy, pinned tool
versions, lockfile installs, `checkEnv`, time limits, compose, and the
`mutating` check.

Record every command in `checks`, under its name in `commands` and nothing
else, including the empty ones: `pass`, `known failures`,
`not run: <reason>` (`not run: not set up` for an empty command),
`declined` or `mutating`. For known failures, show in the summary what
fails: test names, or file, rule and message for lint. A failure that
happens only on this machine while CI on the default branch is green is
`not run: needs <what>`, never a known failure. With no CI to compare, a
failure is a known failure. Add the failing names of each known-failures
check to `decisions`, so a later session has them without rerunning.
Starting the app and the secret scan are reported in the summary, not in
`checks`, unless they are the `smoke` command. Record the app start result
in `decisions` too, so a resumed run still has it. For the secret scan,
`decisions` gets only which scanner ran; each secret it found is an entry
in the local store's `securityDebt` (`kind` "committed secret", `where` the
file), never a line in a tracked file, as "Where findings go" in
`../aqua/references/security-stack.md` says. Command sources go in the summary and in `.aqua/AQUA.md`.

Then make the second copy, for AQUA's files, in the same temp folder:
`git worktree add <temp folder>/adapt -b aqua/adapt <default branch>`.
Write `.aqua/state.json` there with what the run established: `project`,
`stack`, `commands`, `checks`, `checkEnv`, `parts` when there are several,
`deploy` as found, `git.defaultBranch` and `git.remote`, and `adapt` with
`date`, `branch` and `import`. Set `stages.adapt` to `ran`, and commit.
Answers from section 4 are written only after the user gives them. If a
commit hook fails on AQUA's files, show its output and ask: fix what it
names, or commit with `--no-verify`. Never skip a hook without a yes.

## 4. Questions

Ask only what applies, usually four to six, in one or two calls. Settle
first whether the user writes code (the protocol's "Who you are talking
to"); with one who is not technical, apply the recommended answer to known
failures, checks, the spec tool and missing tooling, and say each in one
plain line:

- **What the project is for**, only when the README and code do not say:
  the goal, the users and the first usable version, as `aqua-discover` asks
  them.
- **Known failures**, when there are any: fix them first (queued at the top
  as small changes), or leave them (tolerated, new failures still block).
- **Checks that need something**, one per `not run: needs <what>`: the user
  provides it now and AQUA reruns the check in the run copy (made again as
  `references/run-checks.md` says if it is gone), a small change that provides it
  is queued (a compose test service, test database settings), or it stays
  skipped.
- **Who works through AQUA here**: the whole team (the plugin is enabled in
  the shared `.claude/settings.json` and each teammate installs it once), or
  just me (AQUA's line goes into my own `CLAUDE.local.md`). Say that in both
  cases `.aqua/` and Spec Kit's files are committed, so once merged
  teammates' Claude Code sessions list the `speckit-*` skills, and nothing
  else changes for them. When CLAUDE.md exists but git ignores it or does
  not track it, recommend just me: the branch cannot add a line to a file it
  does not hold.
- **How changes land**: through pull requests or straight to the default
  branch. Confirm the conventions found rather than asking for them. When
  none are found, `git.conventions` says so, and adopting one (such as
  Conventional Commits) is offered as an option, never assumed.
- **Spec tool**, only when another spec tool is in use or Spec Kit has no
  Claude integration. Recommended: new large features use Spec Kit, and the
  old specs stay as read-only input.
- **Connect the parts**, only when a frontend calls a backend with no shared
  contract, or the project is a backend serving an API with no contract
  file. In one repository: "Your frontend calls N backend endpoints with
  no shared definition. Connect them?" A yes queues "Connect frontend and
  backend" as a large feature. When the other side lives in another
  repository, follow "Two repositories" in `../aqua/references/contract.md`.
- **Missing tooling to queue**, as one multiple choice of what is actually
  missing: a unit test runner, a smoke test, an e2e runner, secret scanning,
  `.env.example` (only if no example, sample or template env file exists), a
  lockfile, and a native baseline for lint or typecheck with known failures
  (ESLint `--suppress-all`, the PHPStan baseline, the basedpyright baseline).
  Nothing outside this list is offered here. A command not chosen stays `not run: not set up`, and no feature sets it up
  on the side.
- **What to work on first**, unless it came with the request.

Record the answers in the state: `adapt.who`, `git.landing`,
`git.conventions`, the queue, and each answer in `decisions` under `adapt`.
Once no check is left to rerun, remove the run copy as
`references/run-checks.md` says.

## 5. Change plan, then set up

First read `references/cleanup.md` and make the **Cleanup plan**: what an
earlier setup left behind (dangling references, tools the plugin already
provides, raw data it keeps locally, old work-mode markers, dead entries,
merged branches), each item KEEP, REWRITE or DELETE, and where each team
rule moves first. It is never skipped. With nothing found, the plan says
"nothing to clean".

Ask whether AQUA should check structure (`off`, `warn` or `block`), then give
the Change plan its own **Structure** heading, as `references/structure-adapt.md`
says. The heading is never skipped, and no source file moves.

Show one **Change plan**, with the Cleanup plan in it, and get one yes. It lists what is added, what is
modified (one line each), what is installed outside the folder (uv if
missing, Spec Kit through uvx, the Ponytail plugin), and what stays
untouched: code, CI, deploy and the team's instruction files. For just me
it also names the two changes in the user's folder, `CLAUDE.local.md` and
the exclude entry, which Claude Code asks about. If git ignores
one of AQUA's paths (section 2), name the rule and the change to
`.gitignore` that lets the file be committed, as a modified line, or stop
if the user wants the rule kept. Never `git add -f`.

Then, in the `aqua/adapt` copy:

1. **Spec Kit.** Follow `../aqua/references/speckit.md`. The session's
   folder is still the user's, so every `specify` command names the copy:
   `uvx --directory <temp folder>/adapt --from … specify …`. Never run one
   without `--directory`. Its check after each command covers the copy; in
   the user's folder, `git status --porcelain --ignored` must match the one
   from before. If Spec Kit cannot be set up, `local.forUser` says to merge
   the branch and then run `/aqua adapt`, which offers it again.
2. **Ponytail.** If the `ponytail` skill is not available in this session,
   ask the user to install it from `DietrichGebert/ponytail`
   (`/plugin marketplace add DietrichGebert/ponytail`, then
   `/plugin install ponytail@ponytail`), or copy its `AGENTS.md` to
   `.aqua/ponytail.md` as the fallback, imported from `.aqua/AQUA.md` as
   `@ponytail.md` (imports resolve from the importing file). If neither is in
   place, add it to `local.forUser`: the feature loop waits for one.
3. **AQUA's instructions.** Write `.aqua/AQUA.md` from `templates/AQUA.md`,
   filled from the state file, then run `aqua-state.py trust`: the user
   has seen these commands in the Run plan. For the whole team, add the line
   `@.aqua/AQUA.md` at the end of CLAUDE.md, or of `.claude/CLAUDE.md` when
   only that exists. A new CLAUDE.md starts with `@AGENTS.md` when AGENTS.md
   exists, because Claude Code reads AGENTS.md only while no CLAUDE.md,
   `.claude/CLAUDE.md` or CLAUDE.local.md exists. If
   CLAUDE.md is a symlink, ask instead: replace it with a real CLAUDE.md
   holding `@<its target>` and the import, or use CLAUDE.local.md. For just
   me, the line goes into CLAUDE.local.md in the hand over.
4. **Whole team.** Merge these keys into `.claude/settings.json`, creating
   the file if needed and keeping every key already there. Never Read or
   Edit it: merge with
   `jq '. * <the keys below>' <copy>/.claude/settings.json > <temp folder>/settings.json`,
   then move that file over the original (with no file yet,
   `jq -n '<the keys below>' > <copy>/.claude/settings.json`).

   ```json
   {
     "extraKnownMarketplaces": {
       "aqua": { "source": { "source": "github", "repo": "OpenWave-AppWave/AQUA" } }
     },
     "enabledPlugins": { "aqua@aqua": true }
   }
   ```

   In the same question, offer deny rules so Claude Code itself refuses to
   read the project's env files: `Read(./**/.env)`, `Read(./**/.env.*)`
   and `Read(./<path>)` for each other env file env-scan listed. Add them
   to any deny list already there with
   `jq '.permissions.deny = ((.permissions.deny // []) + <rules> | unique)'`.
   They stop Claude's file tools and commands like `cat`, not scripts the
   project runs; env-scan still works.

   If writing it is refused, put the keys in `local.forUser`. If Ponytail is installed as a plugin (the user
   installed it with `/plugin install`, or says so when asked), add its
   marketplace and plugin the same way. Add to `local.forUser`: each teammate runs
   `claude plugin install aqua@aqua --scope project` once.
5. **Queue.** Size each item small or large by the rules in `aqua-feature`
   and write `features.queue` in this order: known-failure fixes if the user
   chose to fix them first, a unit test runner if chosen while `commands.unit`
   is empty, the first piece of work, the rest of the chosen tooling (smoke,
   e2e, secret scanning and the others), after a join the CI move, then the
   connect feature. Small changes for checks behind an
   overriding env loader or a missing need come with the fixes. Specs in
   `specs/` with unchecked tasks are offered as queue items too, with `spec`
   set to their folder. Nothing else is queued: what the first usable
   version needs goes into `project.goal`, not the queue, unless the user
   asks. The Change plan shows the queue, and the user can reorder it.
6. **For the user.** Put the actions only the user can take in
   `local.forUser`: rotate a committed key, turn on branch protection, add a
   CI secret.

Set `stages.adapt` to `set up` and commit.

## 6. Hand over

Do these in order. The summary in step 5 is always shown, and no other
stage starts before it.

1. **Stages.** `discover` is `done`. `deploy` is `done` when deploy config
   was found and recorded in `deploy`, otherwise `skipped: none found`.
   `init` is `skipped: adapted`. Keep `stack.status` at `final`.
2. **Two questions, asked together.**
   - How the branch lands: merge into the default branch now (only when
     `git.landing` is `direct`), open a pull request (when `git.landing` is
     `pr` and `git.remote` is set), or leave it for the user to review.
     With only one option left, say it instead of asking.
   - The toolkit and agents stages: next, or later. Next leaves them
     `pending`, so `/aqua` runs them once the branch is in the default
     branch. Later sets them to `skipped: later`, and `/aqua toolkit` or
     `/aqua agents` runs them any time.
3. **Just me**, when `adapt.who` is `me`: the import line in
   CLAUDE.local.md and the exclude entry, before the last commit.
4. **Land it**: run the Cleanup plan's eight checks (`references/cleanup.md`),
   set `stages.adapt` to `done` only when they pass, commit, remove the worktrees
   and their temp folder, then merge, open the pull request, or leave it.
5. **Summary**, as its own message, ending with exact Undo and Next lines.
   It is the last message of the stage: stop there and wait for the user.

Steps 3 to 5 follow `references/hand-over.md`. Read it before step 3.

The toolkit and agents stages never start in the same turn as the summary.
When they are next, the summary's Next line says that `/aqua` starts them
once the branch is merged.
