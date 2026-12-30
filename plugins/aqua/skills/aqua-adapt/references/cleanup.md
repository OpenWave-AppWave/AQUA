# Cleanup plan

A project that was run by earlier setups (a night work mode, skills copied
by hand, its own Figma pipeline) works, but does not look as if AQUA had
built it. The rule "files AQUA did not create keep their content" is right
for product code and wrong for process files, which would stay behind with
nothing responsible for them. This step is that responsibility. It runs for
every adapt, after the questions and before the Change plan, and its result
is part of the Change plan: one yes covers both.

## Inventory

Start with `aqua-state.py legacy`. It lists, by path and name, never by
content, what a quick look finds. Complete it with `git grep`, so each
item carries the places that refer to it:

1. **Dangling references.** Files, skills and sections that the project's
   instructions (CLAUDE.md, AGENTS.md, README, `docs/`, CI files, npm
   scripts) refer to and that no longer exist.
2. **Tools the plugin already provides.** The project's own Figma or tracker
   client, request logs, its own smoke script, copies of plugin skills. A
   Figma pipeline moves to `aqua-figma` as that skill's "Migrating an
   existing pipeline" says; the plan names the move.
3. **Raw data the plugin keeps locally.** A Figma file tree committed to the
   repository. The plugin keeps raw dumps in `.git/aqua/figma`.
4. **Old work-mode markers** in comments and instructions. Ask the user
   which words mark them, name the words in the plan, and search for each.
   Pass them to `aqua-state.py legacy --marker <word>`.
5. **Dead entries.** npm scripts that point to a missing file, `.gitignore`
   and `tsconfig` entries for paths that are gone.
6. **Branches.** Merged or patch-equivalent ones (`git branch --merged`,
   `git cherry`). Never the production, integration or release branch, nor one
   the team's instructions or `git.conventions` name. Only local branches are
   listed for deletion; a remote branch is named for the user to remove.

## Decide each item

For each item, one of:

- **KEEP**, with what uses it ("the product imports it from
  `src/billing.ts`"). A tool the product itself runs is not a leftover.
- **REWRITE**, when the item is mostly right and refers to something that is
  gone. Say what the line becomes.
- **DELETE**, when nothing uses it.

Ask the user where the evidence is not enough. Never guess that something is
dead.

## Keep the team's rules

A practice written only in a file the plan deletes or rewrites moves first,
into `git.conventions`, `.aqua/AQUA.md` or the constitution, and the plan
names where. Nothing a team relies on disappears with its source.

## Run it

Only after the Change plan is approved. Work on `aqua/adapt`:

1. Tag the default branch tip `archive/pre-aqua-<date>` (a local tag) before
   the first deletion. History stays in git and tags, so every removal can
   be undone from it. Record the tag and each cleanup in `adapt.import`, as
   `adapt.import` already records what a first import did.
2. Move the team's rules, then rewrite, then delete. Commit these as their
   own commit, apart from AQUA's files, so the user can review the cleanup
   alone.
3. Delete only local branches, only those the plan lists, with
   `git branch -d` (merged) or after the user's yes for each patch-equivalent
   one.

## The eight checks

`stages.adapt` becomes `done` only when all hold, run in the `aqua/adapt`
copy:

1. The instructions describe only the AQUA process, with no reference to a
   missing file, skill or section (`aqua-state.py legacy` lists none).
2. Everything the plugin does exists once: no own API client, no copy of a
   skill, no raw data the plugin keeps locally.
3. Preflight prints no `ALERT schema` and no `ALERT state`: hosts, secrets and
   open findings live only in the local store.
4. Process documents are not written by hand. `docs/aqua.md`, when it exists,
   is the one `aqua-finalize` generates from the state, and
   `aqua-state.py docs-check` finds no reference to a section it lacks.
5. No old work-mode marker is left in the code (`--marker` finds none).
6. Branches are the production, integration and work-in-progress ones only.
7. Every team rule of the old setup is recorded before its source is gone.
8. What the state lists in `toolkit`, `agents` and MCP agrees with its
   decisions. The toolkit and agents stages check it again.

A check that cannot pass yet because the user said to keep an item stays in
the summary, with the reason, and `stages.adapt` stays `set up` until the
user decides. `local.forUser` holds the steps only the user can take, and while it
holds one, preflight keeps printing `ALERT forUser`.
