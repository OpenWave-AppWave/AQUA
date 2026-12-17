# Running the checks safely

Used by `aqua-adapt` for the Run plan and for a refresh. Paths are relative
to this file.

## Red flags

Each red flag the survey finds is shown in one plain line with its default
action.

| Red flag | Default action |
|----------|----------------|
| A secret in a tracked file | Rotate it. AQUA does not rewrite history. Goes to `local.forUser`. |
| A key pointing at a remote database or service, in a file or in the shell | Blank for every check, now and later, through `checkEnv`. |
| An env loader that overrides variables already set (`override: true`, `override=True`, `Overload`, `dotenv -o`, compose `env_file`, a Makefile `include .env` with `export`, `set -a; . ./.env` in a script) | `checkEnv` cannot protect the checks it feeds. They run in the copy only when env-scan shows no remote key in an env file git tracks, otherwise not at all. Either way `checks` records them as `not run: env loader overrides checkEnv` until a queued small change stops the override under test. |
| Tests that reset or migrate a database that is not a dedicated test database | Ask before running them, or mark them `not run: needs a test database`. |
| A script that deploys, publishes, releases, migrates, seeds or resets data | Never run while adapting. |
| An install hook that does any of the above | Install with hooks off (`npm ci --ignore-scripts`, `pnpm install --ignore-scripts`, `composer install --no-scripts`). |
| No lockfile | Installs are not reproducible. Creating one is offered as a queued change. |
| A repository nested inside this one and not tracked by it | Left alone and named. |
| A shallow clone | Fine for adapting. Blocks a join. |

Without `gitleaks`, the secret check is env-scan's `possible secrets in
files git tracks` line, plus at most `git grep -lE '<patterns>'`, which
prints file names only; never print a match. With `gitleaks` installed,
`gitleaks git --redact --no-banner <git root>` covers history too, run once
as its own command. Say which. If it is
refused, the summary and `local.forUser` say that history was not scanned.

## How every command runs

- Make the temp folder in the scratchpad directory Claude Code gives the
  session, where it can be created and removed without a prompt:
  `mkdir <scratchpad>/aqua-adapt.<six random letters>`, with the letters
  chosen by you and the path written out (no `$(…)` or variables). With no
  scratchpad, `mktemp -d -t aqua-adapt.XXXXXX`. The name starts with
  `aqua-adapt.`, which is how a later run finds it. Make it first: the
  status of the user's folder from before, the run's logs and pid files
  all go in it. npm writes its own debug log elsewhere unless
  `npm_config_logs_dir=<temp folder>/npm-logs` is set with `checkEnv`.
- Make the copy with `git worktree add --detach <temp folder>/run <default
  branch>`. It holds only the env files git tracks, and no installed
  dependencies, as in CI. Copying named env files into it is one optional line in the plan,
  offered only when no loader overrides. With
  submodules, `git -C <temp folder>/run submodule update --init --recursive`
  is its own line, because it uses the network.
- Use the tool versions the project pins: `packageManager` in package.json
  (through corepack), `.nvmrc`, `.tool-versions`, `.python-version`.
- Install the way CI does, from the lockfile, without rewriting it:

  | Lockfile | Install |
  |----------|---------|
  | `package-lock.json` | `npm ci` |
  | `pnpm-lock.yaml` | `pnpm install --frozen-lockfile` |
  | `yarn.lock`, Yarn 2 or later | `yarn install --immutable` |
  | `yarn.lock`, Yarn 1 | `yarn install --frozen-lockfile` |
  | `bun.lock` | `bun install --frozen-lockfile` |
  | `uv.lock` | `uv sync --locked` (not `--frozen`, which skips the check) |
  | `poetry.lock` | `poetry check --lock`, then `poetry install` |
  | `Cargo.lock` | `cargo build --locked` |
  | `Gemfile.lock` | `BUNDLE_FROZEN=true bundle install` |
  | `composer.lock` | `composer install` |
  | `packages.lock.json` | `dotnet restore --locked-mode` |
  | `pubspec.lock` | `dart pub get --enforce-lockfile` |

  The plan names the dependencies that run install scripts. For npm they
  are in the lockfile:
  `jq -r '.packages | to_entries[] | select(.value.hasInstallScript) | .key' package-lock.json`.
  Where the lockfile does not record them, say that the install may run
  dependency scripts.

- `checkEnv` is the environment every check runs with: `CI=true`, and an
  empty value for each key on env-scan's `blank for checks` line. Run each
  step as its own Bash call (one part that needs approval refuses the whole
  call), `env CI=true KEY= <tool> <its directory flag>
  <copy> …`, with `git status` checks separate through `git -C`.
  `env CI=true KEY= sh -c '<command>'` is only the fallback for a tool
  with no directory flag. Most env loaders do not override a
  variable that is already set, so this keeps a file's value out where
  unsetting would not.
- Give each command a 10 minute time limit through the tool that runs it.
  When CI shows it takes longer, run it in the background and wait for it to
  exit. macOS has no `timeout` command.
- Compose runs only with a yes. First read the compose model as the survey does: a fixed
  `container_name`, a volume with its own `name` or marked `external`, a
  bind-mounted data folder or a fixed host port is shared with the team's
  own stack. Name them in the plan and skip compose unless the user accepts.
  Run it as `docker compose -p aqua-adapt ...`, and stop it with `down`,
  adding `-v` only when no volume has its own name.
- Red-flag scripts never run.
- Some tools keep one cache for all worktrees in the main checkout:
  Turborepo writes to the user's `.turbo/`. Point it into the copy with
  `TURBO_CACHE_DIR=<temp folder>/run/.turbo/cache`, alongside `checkEnv`.
- Compare `git status --porcelain` in the copy before and after each
  command. A check that changes tracked files is marked `mutating`. Also
  compare `git status --porcelain --ignored` in the user's folder before
  and after the run. Anything new there is reported, and removed only with
  a yes.
- `dev` never runs as a check: its status is `not run: long-running`, or
  `not run: not set up` when it is empty. Starting the app is one optional
  line in the plan, shaped by the project type as in the smoke rules of
  `../../aqua/references/testing.md`. Give it a port nothing listens on
  yet (`PORT`, or the tool's port flag, with `--strictPort` for Vite),
  checked with
  `node -e "const n=require('net');let k=0;for(const h of ['127.0.0.1','::1'])n.connect(<port>,h).once('connect',()=>process.exit(1)).once('error',()=>++k==2&&process.exit(0))"`
  (exit 0: free, 1: in use) or a Python equivalent, never `lsof`. It
  runs in the background, with its log redirected to the temp folder or in
  the Bash tool's own background output. Probe it with what the copy has
  (`node -e "fetch(…)"`, `python3 -c …`) when curl is not allowed. Stop
  it before the run ends and confirm with the same check that nothing
  listens on that port: the pid
  of a `sh -c` or npm wrapper is not the app's, so stop its process group.
  Never stop a process that was listening before the start.
- Every command runs in the copy, never from the user's folder. Use the
  tool's own directory flag where it has one (`git -C`, `uv --directory`,
  `uvx --directory`, `pnpm --dir <copy> exec <tool>`, never
  `pnpm --dir <copy> <tool>` without `exec`), which also matches the
  project's allow lists; otherwise `sh -c 'cd <copy> && …'`. If neither
  is allowed, ask; never drop the directory.
- Git commands that fire hooks in a copy (`worktree add`, `commit`,
  `rebase`) run with the `checkEnv` prefix too. The Run plan names the
  hooks the survey found.
- A refused command is handled as the ground rules in SKILL.md say.
- When section 4 is answered and no check is left to rerun,
  `git worktree remove --force <temp folder>/run`. The temp folder itself
  goes at the hand over, as `hand-over.md` says.
