# Structure in an adapted project

An adapted project gets the structure rules without moving a line of its
code. Adapt records where things are today as a baseline, and only new
violations count. Read `../../aqua/references/structure.md` first: it holds
the standard, the profiles and the manifest.

## 1. Survey (read only)

Run `structure-check.py scan`. It prints the folders that hold source, how
their children are named (by role such as `controllers/` and `models/`, or by
feature), and the framework it recognises with that framework's entry zone.
Add what only a person sees: a monorepo's packages, a framework whose
routing needs files in fixed places, generated code. Never list contents.

## The user decides first

Enforcing the standard is the user's choice, asked as its own question before
anything is added. Skip the question when the state already holds
`structure.mode: off` (never add it, never ask again) or
`.aqua/structure.json` exists (keep what is there).

"This project already has a layout of its own. Should AQUA check where new
code goes?"

- **off**: no manifest, no baseline, no hooks. New code follows the project's
  own conventions.
- **warn**: violations are listed, nothing is blocked.
- **block**: a new violation stops the work until it is fixed.

Recommend `off` when the layout is established: the project's instruction
files tell agents to follow it, or the counted draft (below) would put more
than 50 files into the baseline. Say the number. Otherwise recommend `warn`.
The question is asked with the Change plan, not before it: write the plan in
full for the recommended answer, as settled, so its files are listed and its
mode stated without "if". Above it, one line says which other answers the user
can give before the yes. When they give one, rewrite the plan.

On `off`: record `structure: {"mode": "off", "reason": "<why>"}` in the state
of the `aqua/adapt` copy, add a decision, and skip sections 2 and 3. The
plan's Structure heading and the summary's Structure line say "off, your
choice".

## Turning it off later

A project that already has the manifest and hooks is switched off by one
command, which only the user runs (in Claude Code, started with `!`):
`python3 "<this plugin>/skills/aqua/scripts/structure-guard.py" off`, with
the path written out. Use the plugin's script, not the copy in `.aqua/hooks/`,
which may be older. It removes the three hooks, `.aqua/hooks/`, the manifest
and the baseline, and records `off`. Then remove the Structure section of
`.aqua/AQUA.md` and any CI step that runs the check, and show the diff. To
turn it on again, only when the user asks, remove `structure` from the state
and run sections 1 to 3.

## Choosing the profile

Choose the profile: `feature` for most apps, `frontend-fsd` for a front end
that already uses Feature-Sliced Design layers, `service` for a backend with
modules, `monorepo` for several parts, one root each. A polyglot project
gets one root per part, each with its own rules.

To count what a proposal would flag without writing anything into the
project, save the draft manifest in the temporary folder and run
`structure-check.py --manifest <draft> full`. Its violation lines are the
baseline to be; say "counted, nothing written".

## 2. Propose, inside the Change plan

Under its own "Structure" heading (never folded into the list of added
files; each of the points below is stated, even when the answer is "none"), in plain words (not folder lists for a user who
does not write code): the convention, said as "package by feature, one folder
per thing the product does", the profile, the roots, the zones the new code
goes into (with several roots, one line for each root with its own zones,
entry file and rules), how many existing files do not match, and these three promises: no
source file moves, the checks start in `warn` mode, which lists violations and
blocks nothing (`block` only when the user picked it), the manifest and its baseline change only with the user's
yes. Say that the framework's own layout wins for
the entry zone.

The plan adds, and lists each as an added or modified file:

- `.aqua/structure.json`, written from `structure.md`. An app whose source
  starts at the top of the project takes the root `"."`. `allowedTopLevel`
  names the zones the project is moving towards, not the folders it has, so
  existing role folders show up as violations in the baseline. Leave
  `crossFeature` empty.
- `.aqua/structure-baseline.json`, from `structure-check.py baseline`.
- `.aqua/hooks/` and the three hooks, from `structure-guard.py install`.
  For the whole team they go to `.claude/settings.json`; for just me,
  `install --local` writes `.claude/settings.local.json`, which git ignores.
  The stage's own settings merge in step 5 comes first, so the file is
  merged, never overwritten.
- A CI step, only when the project has CI: `python3 .aqua/hooks/structure-check.py full`.
  It fails the build only in `block` mode. It is listed as a modified file
  with the step's text.

A boundary tool is optional here and has its own question, because it adds a
development dependency and a config file: "Add `<tool>`, pinned, to also
check imports? Existing violations are ignored until they are fixed." On a no,
or when the stack has none, placement rules alone apply and the summary says
so. On a yes, the dependency and its config follow the same rules as any
other addition to the project: `structure-check.py config <tool>` writes the
config, `commands.boundaries` records the command, and `aqua-state.py trust`
runs after the user has seen it.

## 3. Set up (in the `aqua/adapt` copy)

After the one yes, with `--root <copy>` on each script:

1. Write the manifest and run `structure-check.py manifest`. It must print
   `manifest: ok`.
2. `structure-check.py baseline`. Record the count it prints.
3. `structure-guard.py install` (or `--local`).
4. Prove it in the copy: a throwaway file in an undeclared top-level folder
   must be reported by `structure-check.py files`; remove it, and run `full`
   to see that only the baselined violations remain. Never leave the file.
5. Add a decision: the profile, the roots and why.

If anything fails, leave the structure step out, say so in the summary, and
put what is left in `local.forUser`. The rest of adapt is not held back.

## 4. Hand over

The summary has one Structure line: the profile, the mode, how many
existing files are in the baseline, and one sentence on what happens to new
code ("new features go in `src/features/<name>/`"). The Undo line removes
`.aqua/structure.json`, the baseline, `.aqua/hooks/` and AQUA's hooks from
the settings file. When the baseline is empty, say the project already
follows the standard.

## Later

The baseline shrinks as people touch old code. When the user asks for the
list, `structure-check.py full` shows what is left. Moving a feature into
the standard layout is a normal queue item, never part of adapt.
