# Project structure

Every AQUA project follows one named structural convention, written once in
`.aqua/structure.json` and checked by a script, not left to CLAUDE.md. Read
this file in every stage that writes code. Violations are fixed, never
suppressed: do not loosen the manifest, the baseline or a boundary tool's
config to make a check pass. Those files change only with the user's yes.

An existing project may turn the check off: `structure.mode: off` in the
state. Then no stage adds it, runs it or mentions it, and no upgrade brings it
back, until the user asks. New code follows the project's own conventions.

A user who does not write code is never asked about folders. Choose the
profile with the stack, record it in `decisions` with the reason, and say it
in one plain line ([protocol](protocol.md), "Who you are talking to").

## The convention

**Package by feature**, also called Screaming Architecture (Robert C.
Martin, 2011): top-level folders name business capabilities (`orders/`,
`billing/`), not technical roles (`controllers/`, `models/`). It works in any
language. **Vertical slices** (Jimmy Bogard): everything one feature needs
(handler, validation, UI, data access, tests) lives in that feature's
folder, and a shared abstraction is extracted only when duplication really
hurts. **The dependency rule** (Clean Architecture): dependencies point one
way only. **A public entry per feature** (modular monolith practice): other
code uses a feature only through its entry file.

Why not layered folders: one feature then touches every layer folder, a
single change spreads across the tree, and agents working on different
features collide in the same folders. Feature folders keep what an agent
needs small and local.

```
<source root>/
  <entry zone>/    framework entry: routing, composition root, wiring, config.
                   Thin. Its name comes from the framework.
  features/        one folder per business capability, in domain language
    <feature>/
      <entry file> the feature's public API (index.ts, __init__.py, ...)
      ...          everything the feature needs, tests next to the code
  shared/          no domain knowledge: UI kit, generic libraries, clients
  platform/        optional: cross-cutting infrastructure (db, logging, queues)
```

## Rules

| | Rule | Checked by |
|---|---|---|
| R1 | **Placement.** Every source file lives in a declared zone, and feature code in a feature folder. A new top-level folder needs an ADR (`docs/adr/NNNN-*.md`) and a manifest change. | `structure-check.py` |
| R2 | **Direction.** `entry → features → (platform, shared)`, and `platform → shared`. Never upward. | the stack's boundary tool |
| R3 | **Isolation.** A feature never imports another feature's internals. Cross-feature use goes through the other feature's entry file, and only for a pair in `crossFeature`. The default allows none. A feature folder has an entry file. | boundary tool; entry file by `structure-check.py full` |
| R4 | **Shared is dumb.** `shared/` holds no business rules and imports no feature. | boundary tool |
| R5 | **Thin entry.** The entry zone composes and routes. Business logic there is a violation. | review, the `architect` agent |
| R6 | **Colocation.** Tests, styles, fixtures and types live next to the code they belong to. A top-level `tests/` holds only e2e and cross-feature suites. | review |
| R7 | **Banned names.** No folder named `utils`, `helpers`, `misc`, `common`, `stuff` or `services` at zone level: at the top of a source root, or directly in `features/`, `shared/` or `platform/`. Inside a feature they are allowed. | `structure-check.py` |
| R8 | **Size signal.** A source file over `maxFileLines` (default 400) is a warning that the slice needs splitting, never a block. | `structure-check.py` |

## Profiles

One profile per app or package, recorded in the manifest.

| Profile | Use for | Based on |
|---|---|---|
| `feature` (default) | any app, any language | package by feature and vertical slices |
| `frontend-fsd` | SPA, Next.js, Vue, Svelte front ends | Feature-Sliced Design v2.1, pages first: `app → pages → widgets → features → entities → shared` |
| `service` | backend APIs, workers | vertical slices in a modular monolith: `modules/<module>/features/<slice>` |
| `monorepo` | several apps or packages | the profile above per package; packages depend on each other only through a package's public entry |

For `frontend-fsd` the layers go in `allowedTopLevel`, the page layer's
folders are the features, and the boundary tool carries the layer order.

## The framework's own layout wins for the entry zone

| Framework | Entry zone | Feature folder |
|---|---|---|
| Next.js App Router | `src/app/` (route files stay thin and import from features) | `src/features/` |
| Django | project package and `urls.py` | one Django app per feature |
| Rails | `config/`, thin `app/controllers` | `app/features/`, or packs (Packwerk) |
| NestJS | `src/main.ts`, `app.module.ts` | one Nest module per feature |
| Go | `cmd/<app>/` | `internal/<feature>/` |
| Spring, Kotlin | `Application.kt` and config | one package per feature |
| .NET | `Program.cs` | `Features/<Feature>/` |

## The manifest

`.aqua/structure.json`, committed. It is the single source of truth: the
checker, the project's hooks, the boundary tool's config and
`aqua-finalize` all read it. Check it with
`structure-check.py manifest`.

```json
{
  "version": 1,
  "profile": "feature",
  "mode": "warn",
  "roots": [
    {
      "path": "src",
      "entry": ["app"],
      "features": "features/*",
      "featureEntry": ["index.ts"],
      "shared": ["shared"],
      "platform": ["platform"],
      "allowedTopLevel": ["app", "features", "shared", "platform"],
      "crossFeature": [],
      "ignore": ["**/*.generated.*", "**/__generated__/**"]
    }
  ],
  "bannedZoneNames": ["utils", "helpers", "misc", "common", "stuff", "services"],
  "maxFileLines": 400,
  "boundaryTool": {
    "name": "eslint-plugin-boundaries",
    "command": "<the tool's command for the files just edited>",
    "fullCommand": "<the tool's command for the whole project>"
  },
  "baseline": ".aqua/structure-baseline.json",
  "protect": ["tests/arch/**"]
}
```

- `mode`: `warn` (default) lists violations; `block` makes the checker exit 2
  and stops a feature from closing with a new one.
- `roots`: one per source root; a polyglot project lists several, each with
  its own rules. `features` is a folder pattern relative to the root
  (`features/*`, or `modules/*/features/*`); `*` stays inside one folder and
  `**` crosses folders. `allowedTopLevel` lists the folders and the loose
  files (such as `main.ts`) allowed directly in the root. `entry`, `shared`
  and `platform` name zones and must appear in `allowedTopLevel`.
- `"path": "."` is a root at the project root, for an app whose source
  starts at the top level (Next.js with `app/` and no `src/`). Folders and
  files starting with a dot there are tooling and are not checked. Every
  other top-level source file counts: declare tool configs in `ignore` (for
  example `"*.config.*"`, `"*.d.ts"`) and folders such as `scripts` or
  `tests` in `allowedTopLevel` or `ignore`. When a second root sits inside
  it (`cms/src`), the longer path wins for its files; ignore what is left of
  that folder (`"cms/**"`). `config importlinter` needs such a root's
  `package`; for Python, prefer the package folder as the root.
- `crossFeature`: pairs `["checkout", "cart"]` that may import each other's
  entry file. A new pair needs the user's yes.
- `boundaryTool` is optional. Without it only the placement rules run, and
  the init summary says so plainly.
- `protect` lists extra files, as patterns, that only the user may change:
  an ArchUnit test, or a `pyproject.toml` that holds the import contracts.
  The boundary tool configs named below are protected without being listed.
- A root may name `package`, its dotted Python import name, when the folder
  name is not it (`path: "src/shop"`, `package: "shop"`).

## The checker

`scripts/structure-check.py`, Python 3 standard library only:

- `files PATH...` checks the given files (R1, R7, R8): the mode for hooks,
  well under a second on a large tree.
- `full` checks every source file and each feature's entry file (R3).
- `baseline` records the violations that exist now in the baseline file.
  Later runs count only violations not in it. Use it when adapting an
  existing project, or when the user asks. Never use it to hide a violation
  you just made.
- `manifest` checks the manifest itself.
- `scan` works without a manifest and reads only: where the source lives,
  how each top-level folder is named (by role or by feature), and the
  framework it recognises. `aqua-adapt` starts from it.
- `config eslint` and `config importlinter` print the boundary tool's config
  for the manifest, so the rules live in one place. Write the output to the
  tool's config file and run the tool; a change to the manifest means
  generating it again, never editing the rules by hand. The generated rules
  follow the zones top to bottom (entry, features, platform, shared): a
  zone may use itself and the plain zones below it, a feature its own folder,
  and another feature only through its entry file for a pair in
  `crossFeature`. Both outputs were run against the real tools and flag a
  deep import, a cross-feature import, `platform` using `app` and `shared`
  using a feature.

Each violation is one line: `RULE path: why. Fix: how`. Exit 0 when clean,
in `warn` mode, or without a manifest; exit 2 in `block` mode with a new
violation. R8 never counts. The script fails open: a manifest it cannot read,
or an error of its own, prints a note on stderr and exits 0, so it cannot stop
work in a project or on a machine where it is not set up.

The script never runs a command from the manifest. A committed file must not
run commands on a teammate's machine. The stages run `boundaryTool.command`
and `fullCommand` as project checks, under the trust rules of
[testing](testing.md).

In an adapted project, existing code is not reorganised. Adapt records the
current layout as the baseline, and only new violations count.

## The project's hooks

`structure-guard.py install` (`--local` for `.claude/settings.local.json`,
`--root DIR` for another folder, such as the copy adapt works in) copies `structure-guard.py` and
`structure-check.py` into `.aqua/hooks/` and adds three hooks to the
project's `.claude/settings.json`, keeping every other key. They are the
project's, not the plugin's: they work for teammates who do not have the
plugin, they are committed, and they fail open. A missing script, no
manifest or a broken manifest lets the call run. Run `install` again after
a plugin update to refresh the copies.

- **Before an edit:** blocks changes to the manifest, the baseline, the hook
  scripts and the boundary tools' configs (`eslint.config.*`, `.eslintrc*`,
  `.dependency-cruiser.*`, `.importlinter`, `tach.toml`, and the manifest's
  `protect`) unless the user allowed them. Creating one of them for the first
  time is not blocked. In `block` mode it also blocks a new file outside the
  declared zones. It blocks any Bash command that would allow edits or
  re-record the baseline.
- **After an edit:** runs the placement check on the file and returns the
  violations, so they are fixed in the same turn. It cannot undo the edit.
- **When the agent finishes:** in `block` mode, a violation outside the
  baseline stops the turn once, so it cannot loop.

The user allows a protected edit by running
`python3 .aqua/hooks/structure-guard.py allow` themselves, with `!` in front
in Claude Code. A command typed with `!` does not pass through the agent's
hooks, so the agent cannot run it for itself; the guard refuses it if it
tries. The allowance lasts 30 minutes and lives in the git directory, not in
the repository. `revoke` ends it. Re-recording an existing baseline works the
same way, with `structure-check.py baseline --force`. This guards against
drift, as the commit guard does; it is not a defence against someone who edits
files outside the agent.

## Import rules: the stack's own tool

Imports (R2, R3 isolation, R4) are checked by the tool that knows how the
language resolves them. A stack without one still gets the placement rules,
and the init summary says so. Releases below were checked on 2026-12-21;
pin an exact release before using a tool, and check its release and
maintenance again when you do.

| Ecosystem | Tool | Source | Pin |
|---|---|---|---|
| TypeScript, JavaScript | `eslint-plugin-boundaries`, in the editor and instant | https://github.com/javierbrea/eslint-plugin-boundaries | `7.4.5` |
| TypeScript, JavaScript (CI, known-violations file) | `dependency-cruiser` | https://github.com/sverweij/dependency-cruiser | `18.9.1` |
| Nx monorepos | `@nx/enforce-module-boundaries` | https://github.com/nrwl/nx | the workspace's Nx release |
| Python | `import-linter`: layers, independence and forbidden contracts | https://github.com/import-linter/import-linter | `2.18` |
| Python (module interfaces) | `tach` | https://github.com/tach-org/tach | `0.35.3` |
| Go | `internal/` packages, enforced by the compiler; `depguard` through golangci-lint | https://github.com/OpenPeeDeeP/depguard | the golangci-lint release |
| Java, Kotlin | ArchUnit, as a unit test | https://github.com/TNG/ArchUnit | its latest release when first used |
| Kotlin | Konsist, as a unit test | https://github.com/LemonAppDev/konsist | its latest release when first used |
| .NET | ArchUnitNET, as a unit test | https://github.com/TNG/ArchUnitNET | its latest release when first used |
| PHP | Deptrac | https://github.com/deptrac/deptrac | its latest release when first used |
| Ruby | Packwerk | https://github.com/Shopify/packwerk | its latest release when first used |
| Rust | crate or workspace split with `pub(crate)`, enforced by the compiler | | |
| anything else | placement rules only | | |

`aqua-init` generates the tool's config from the manifest, so the rules
live in one place.

## Decisions

- A change to `crossFeature` needs the user's yes in the session. An ADR is
  needed only for a new top-level folder.
- The rules live here, pinned and in one place. A third-party convention
  skill (a vertical-slice or Feature-Sliced Design skill) is offered by
  `aqua-toolkit` only as an optional extra, after reading its source, and
  never replaces them.
