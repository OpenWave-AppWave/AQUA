# Several repositories in one folder

Paths are relative to this file. `<skill dir>` is aqua-adapt's directory,
the full path SKILL.md gives as `${CLAUDE_SKILL_DIR}`.

The current folder is not a repository, and some subfolders are repositories
of their own, for example `frontend/` and `backend/` written by two teams
with no shared contract. Offer two choices, each with its consequence in one
line:

- **One repository** (recommended when one team now works on both): each
  part keeps its full history under its folder, and one AQUA setup, one Spec
  Kit and one contract check cover both. CI, deploy and release settings
  that point at the old repositories must move. The preflight lists them.
- **Keep separate repositories** (recommended when a part has its own deploy
  pipeline, release tooling, protected branches, or open pull requests that
  others depend on): AQUA is adapted in each one separately. The user opens
  Claude Code in that folder and runs `/aqua`. The backend owns the
  contract and the frontend keeps a pinned copy, as
  `../../aqua/references/contract.md` describes.
  AQUA writes nothing in the parent folder.

## Joining

The script is `<skill dir>/scripts/join-repos.sh`, run by that full path.
It needs git and uv, and it never modifies the original repositories.

1. **Preflight.** `bash <skill dir>/scripts/join-repos.sh check <folder> <part> ...`
   changes nothing. It shows each part's branch to import, tags, remote,
   unpushed commits, stashes, branches that exist only on the remote, linked
   worktrees, and the files in the folder that belong to no part. It blocks
   on uncommitted changes, a branch to import that is missing locally or
   behind `origin`, a shallow clone, submodules, Git LFS, a part that is not
   the top of its repository, a folder name git cannot use in branch names,
   and a missing uv. Fix what it names and run it again. For submodules and
   LFS, AQUA does not join: write the user a plan of manual steps instead.
   It also reports who can see each part (`visibility:`, read through `gh`
   for a GitHub remote) and scans each part's whole history for secrets
   (`history:`, through `gitleaks` with values redacted and gitleaks'
   default rules, so an allowlist inside a part cannot hide a finding).
   It prints rule names and file paths, never a value. Its `ASK:` lines
   are questions for the user, asked before step 2. The answer about who
   may see the joined repository goes in `decisions`; file names from the
   history scan stay in the chat and never go in a committed file:
   - **A part not known to be public** (private, internal, local only, or
     unknown): the joined repository carries that part's full history,
     deleted files included, so it is as private as its most private part.
     Ask who may see the joined repository. A remote that is public, or
     whose visibility nobody knows, counts as public and needs the user's
     explicit yes after they hear this.
   - **Possible secrets in a part's history**: the join copies them. Name
     the files, and ask whether to rotate the keys and whether to clean
     that history before building. Cleaning rewrites the part's history,
     which is the user's own step, never AQUA's.
   - **History not scanned** (no gitleaks, or it failed): say so, offer to
     install gitleaks, and ask whether to go on without the scan.
2. **What the join means**, in a few lines, then a yes:
   - each part's default branch becomes `<part>/` in one history
   - its other local branches become branches named `<part>/<branch>`, which
     merge cleanly because they share the rewritten history. Branches that
     exist only on the remote are not imported unless the user creates them
     locally first
   - its tags are renamed `<part>-<tag>`
   - the new repository has no remote yet
3. **Build.** `JOIN_BRANCH=<default branch> bash <skill dir>/scripts/join-repos.sh build
   <folder> <part> ...` builds the joined repository in
   `<folder>/.aqua-join.partial` and checks that each part's files match its
   branch exactly and that the originals did not change. It is safe to run
   again, and must run again if anything changes in a part before the swap.
4. **Swap**, after a yes. `bash <skill dir>/scripts/join-repos.sh swap <folder> <part>
   ...` moves the original repositories to `<folder>-before-aqua/` and the
   joined repository into the folder. It refuses when a part changed since
   the build, and puts everything back if a move fails. The session keeps
   working in the same folder. Dependency folders are not moved, so installs
   run again. A part's linked worktrees need `git worktree repair` from the
   moved original.
5. The swap lists local files git ignores in the originals, such as `.env`.
   Copy them back only with a yes, and only to ignored paths.
6. Files from the folder that belonged to no part, such as a shared
   `compose.yml`, go in one extra commit after a yes.

Continue adapting from section 2 of the skill, in the joined repository.

## After the join

Add each of these to the survey: the ones only the user can do go to
`local.forUser`, the rest become queued changes.

- **CI.** Workflows inside a part, such as `frontend/.github/workflows/`,
  stop running. Moving them to the root with `paths:` filters and a
  `working-directory` per part is a queued change.
- **Git hooks.** Hooks installed from a part (husky, lefthook, pre-commit)
  assume the part is the repository root. Queue fixing them.
- **Deploy.** Hosts that build from the old repositories need the new one
  and a root directory per part.
- **Remote and old repositories.** Creating the new remote and pushing need
  a yes. The new remote is never more visible than the most private part
  (the `ASK:` answer from the preflight). Archive the old repositories once
  their open pull requests are merged or moved.
- **Tags and releases.** Release tooling that reads tags must learn the
  `<part>-` prefix.
- **AI setup inside parts.** Claude Code reads `.claude/settings.json`,
  `.claude/agents/` and `.mcp.json` from the folder it starts in, so a
  part's copies stop applying when the session starts at the root. Offer to
  merge them into the root in the Change plan. Merge `.mcp.json` files with
  `jq` (for example `jq -s '{mcpServers: (map(.mcpServers) | add)}'`) writing
  straight to the file, so their values are never printed. A part's
  CLAUDE.md and `.claude/skills/` can stay, because they load when Claude
  works in that part. A part's `.specify/` moves to the root, because Spec
  Kit runs from the repository root. When several parts have one, ask which
  becomes the root's; the others' constitutions and specs stay where they
  are as read-only input.
