# Spec Kit setup

Used by `aqua-init` for new projects and by `aqua-adapt` for existing ones.
A repository has one `.specify/`, at its root.

## Running specify

Run the CLI through uvx at a pinned release, so nothing is installed
globally:

```
uvx --from git+https://github.com/github/spec-kit.git@v<X> specify <command>
```

When specify must act on a folder other than the session's (in
`aqua-adapt`, the `aqua/adapt` copy), add `--directory <that folder>` right
after `uvx`, because `specify init --here` acts on the folder it runs in.
The git checks below then run with `git -C <that folder>`.

`<X>` is the latest release tag of `github/spec-kit`, looked up at run time
with `git ls-remote --tags --refs https://github.com/github/spec-kit.git`
as its own command: the highest `vX.Y.Z` tag. If that is refused, ask the
user for the tag. If `.specify/integration.json` exists, never use a version older than its
`version`. Record the version in `decisions`. If uv is missing, ask before
installing it.

After every `specify` command, `git status --porcelain --ignored` may show
changes only under `.specify/` and `.claude/skills/speckit-*`. If anything
else changed, restore it and report it. If those paths show as ignored
(`!!`), they will not be committed: stop and settle the `.gitignore` rule
with the user first.

## Decide by what exists

Look first, read only: `.specify/integration.json` (fields `version` and
`installed_integrations`), `.specify/integrations/*.manifest.json`, and
`.claude/skills/speckit-*`. When that is not conclusive,
`specify integration status` reports the state and changes nothing.

| What exists | What to do |
|-------------|------------|
| Nothing | Run `specify init --here --force --non-interactive --integration claude`. In a non-empty folder it refuses without `--force`, and without `--integration` it sets up Copilot. It adds `.specify/` and the `speckit-*` skills and leaves CLAUDE.md, AGENTS.md and README alone. |
| `.specify/` with `claude` installed | Touch nothing. Upgrading Spec Kit is a separate change the user asks for. |
| `.specify/` with other integrations only | Ask first, saying what will be added. Then run `specify integration install claude --force`. It adds the Claude skills next to the existing integration and keeps templates, scripts, the constitution and specs. `integration status` then warns that the integrations are not all multi-install safe. That is expected. Never use `integration switch`, which removes the team's integration. |
| `.specify/` with no `integrations/` folder (an older install) | Touch nothing if the skills below exist. If some are missing, ask, copy `.specify/templates`, `.specify/scripts` and `.claude/skills/speckit-*` aside, run the `init` line above, then show the diff and restore what the team had customised. |
| `speckit-*` skills but no `.specify/` | Stop and ask. `init` would overwrite those skills. |

Never run `specify init` on a project that already has `.specify/`, except
in the older-install case above. Never add `--force` to
`integration upgrade`: without it, the upgrade refuses when the team changed
files Spec Kit manages, which is the protection.

## Check the skills

The feature loop needs `speckit-specify`, `speckit-clarify`,
`speckit-checklist`, `speckit-plan`, `speckit-tasks`, `speckit-analyze` and
`speckit-implement`. Check that each exists in `.claude/skills/` and that
git does not ignore it (`git check-ignore`), or it is lost on commit. If one is
missing, or setup could not run because there was no network, report that
large features are blocked until it is fixed. Small changes still work.
`speckit-converge` and `speckit-constitution` are useful but optional: report
them as missing without blocking.

## Constitution

`specify init` leaves a template in `.specify/memory/constitution.md`, full
of placeholders such as `[PROJECT_NAME]`. A constitution with placeholders
left is not written yet.

- Written already: keep it as it is.
- New project: write it with `speckit-constitution` from the goal, the
  constraints and AQUA's standing rules: smallest complete change, security
  gate, test cadence, design system for UI.
- Adapted project: write it from evidence only, directly, because the
  `speckit-constitution` skill exists on the new branch but is not loaded
  in this session. The evidence is the README, CONTRIBUTING, CI, linter and
  formatter config, ADRs and the team's CLAUDE.md or AGENTS.md. Each rule
  states something the project already does and names the file it comes
  from. An absence (no dependencies, no tests) is not a rule. Nothing
  settles a question a queued feature will ask. Then add AQUA's standing
  rules, marked as AQUA's.
