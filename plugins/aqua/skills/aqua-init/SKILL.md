---
name: aqua-init
description: >
  AQUA stage 3. Finalises the technology stack, initialises the repository
  and proves it works with a cold start. Scaffolds the project, sets up Spec Kit,
  Ponytail, tests, containers and CI according to the earlier decisions. Use
  after aqua-deploy in a new project. Existing code goes to aqua-adapt.
allowed-tools:
  - Bash("${CLAUDE_SKILL_DIR}/../aqua/scripts/aqua-state.py" *)
  - Bash("${CLAUDE_SKILL_DIR}/../aqua-figma/scripts/figma.py" *)
  - Bash("${CLAUDE_SKILL_DIR}/../aqua/scripts/checks.py" suggest)
  - Bash("${CLAUDE_SKILL_DIR}/../aqua/scripts/structure-check.py" *)
  - Bash("${CLAUDE_SKILL_DIR}/../aqua/scripts/structure-guard.py" *)
---

# AQUA stage 3: init and cold start

First read `../aqua/references/protocol.md`, `../aqua/references/testing.md`,
`../aqua/references/security-stack.md` and `../aqua/references/structure.md`
(relative to this skill's directory), then `.aqua/state.json`.

This stage creates new projects only. If the state has `adapt`, stop and
hand over to `aqua-adapt`. Code that was here before discover ran is the
router's case for `aqua-adapt`; files AQUA scaffolded are this stage's own.

## 1. Final stack decision

Show the proposed stack from stage 1 next to the deployment decisions from
stage 2. Re-check each layer against the deployment target and look up the
current stable versions. Call out anything that should change and why, then
ask the user to confirm or change the final stack: versions, package manager,
repo layout (single app or monorepo), the structure profile from `structure.md`
(one per app or package), and anything still open. With a user who is not
technical (`local.technical` is `false`), decide these yourself and say the
result in one plain line instead. Record the profile in `decisions` with its
reason. Set `stack.status` to `final`.

## 2. Initialise the repository

Work in the project directory. If it already contains files, list them and
ask before touching anything. `.aqua/` and `docs/architecture/` are AQUA's own, from
a project that started from its map: keep them, and generate the scaffold
around them.

1. `git init` with the default branch from the state file. Write `.gitignore`
   first, including every env file, before any other file exists. When
   `design` is set, run `figma.py budget seat` with `local.design.seat` if
   discover kept one, then `aqua-figma` Refresh, so the design's tokens are
   known before the theme is written. Run the script as
   `"${CLAUDE_SKILL_DIR}/../aqua-figma/scripts/figma.py"`.
2. Scaffold with the framework's own official generator at the version chosen.
   Do not hand-write what a generator produces. Keep the scaffold minimal:
   no optional extras the project has not asked for.
3. Add the baseline that every project gets:
   - formatter and linter, type checking where the language has it
   - a unit test runner with one real passing test
   - an e2e runner for web apps and APIs (for example Playwright), with the
     smoke test described below, set up so that several copies can run side
     by side (own port, database and container names), and the scoped commands
     of `testing.md` ("Commands that make it fast")
   - `.env.example` with every variable name from `deploy.secretNames`
   - secret scanning (`gitleaks` pre-commit hook or CI job)
   - a README stub with how to install, run and test
4. Apply the stage 2 decisions: `Dockerfile` (multi-stage, non-root, pinned
   base image), `.dockerignore`, `compose.yaml` with the backing services,
   health check, and the CI pipeline or platform config for the chosen target.
   If Docker was declined, write the config for the chosen path instead.
5. **Structure.** After the scaffold, and before any feature code, as
   `structure.md` says: map the generator's layout onto the profile (the
   framework's own entry zone stays as generated), create the zones as
   folders with one README line each, and one feature folder with an entry
   file for each capability recorded in discover's "Main capabilities"
   decision. With a product map, put the zones shared by all flows under
   `code:` in the front matter of `system.md`. Write `.aqua/structure.json` in `warn` mode and check it with
   `structure-check.py manifest`. Run `structure-guard.py install` and
   commit the files it writes. For the stack's boundary tool, look up its
   current release and maintenance, pin an exact version, add it, generate
   its config with `structure-check.py config <tool>`, record the command
   as `commands.boundaries`, and add the placement check and that command to
   CI. A stack with no tool in the reference gets placement rules only: say
   so in the summary. Do not ask a user who is not technical about any of it.
6. **Spec Kit.** Set it up as `../aqua/references/speckit.md` describes,
   including the constitution for a new project.
7. **Ponytail.** Check whether the `ponytail` skill is available in this
   session. If not, ask the user to install it from the original source,
   `DietrichGebert/ponytail` (`/plugin marketplace add DietrichGebert/ponytail`
   then `/plugin install ponytail@ponytail`), or copy its `AGENTS.md` into the
   project as the fallback. Do not continue to the feature loop without one
   of the two.
8. For UI projects, set up the design system as described in
   `../aqua/references/design-stack.md` once the toolkit stage has confirmed
   the design skills. Leave a `DESIGN.md` placeholder until then.
9. Fill `commands` in the state file with the exact commands for install,
   dev, build, lint, typecheck, unit, integration, smoke, e2e and, when there
   is one, boundaries. Run `checks.py suggest` and add what it names. When a
   landing deploys by itself, set `deploy.fullE2eEvery` to 1. Show the commands
   to the user,
   and run `aqua-state.py trust` (see `state.md`).

## 3. Cold start

Prove the project works from nothing, the way a new machine would see it:

1. Clean install from the lockfile.
2. Lint, typecheck, build.
3. Start the app the way it will run: `docker compose up --build` if
   containerized, otherwise the dev or start command. Wait for the health
   check or the first successful response.
4. Hit it for real: open the page or call the endpoint and check the
   response, including one round trip to the database if there is one.
5. Run the unit tests, then write the first **smoke test** from what was just
   checked by hand, and run it.
6. Prove the structure rules fire. Add a deliberate violation: a file in a
   folder the manifest does not declare and, with a boundary tool, one
   feature importing another's internals. Confirm `structure-check.py full`
   and the boundary command both fail on it, then remove it and confirm they
   pass again. Never leave it behind.
7. Stop everything and confirm it shuts down cleanly.

Show the result of each step. If any step fails, fix the cause and run the
cold start again from step 1. The stage is not done until one uninterrupted
pass succeeds.

## 4. First commit and remote

Commit the scaffold. Ask whether to create a remote and push (provider,
visibility, name). Record the answer in `git`. Ask whether AQUA may push on
its own later and record a yes as `local.permissions.autoPush`. With a
remote, record whether changes reach
the default branch directly or through pull requests (`git.landing`).
Without a remote, `git.landing` is `direct`.

After the first push, run `git remote set-head origin <default branch>` and
confirm it with `git rev-parse --verify origin/HEAD`. A repository started
with `git init` has no `origin/HEAD` until then, and `/security-review` in the
feature loop fails without it.

If the user connected a host in stage 2 and allowed it, do a first deployment
of the empty app and verify the live URL, so that deployment problems surface
before there are features.

As soon as the cold start has passed and the scaffold is committed, set
`stages.init` to `done` and commit that. Do not leave it for after a question
about the remote or a deployment. Then summarise what exists and how to run it, and
continue to `aqua-toolkit`.
