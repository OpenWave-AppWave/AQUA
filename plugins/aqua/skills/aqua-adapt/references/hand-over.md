# Hand over: just me, landing, summary

Steps 3 to 5 of section 6 in `aqua-adapt`. Paths in commands are relative
to the project; `run-checks.md` is next to this file.

## 3. Just me

When `adapt.who` is `me`, add `@.aqua/AQUA.md` at the end of
`CLAUDE.local.md` in the user's folder. If the file is new and AGENTS.md
exists while neither CLAUDE.md nor `.claude/CLAUDE.md` does, start it
with `@AGENTS.md`, because Claude Code stops reading AGENTS.md once a
CLAUDE.local.md exists. Unless `git check-ignore -q CLAUDE.local.md` says
git already ignores it, add it to the repository's own exclude file, so
the team's `.gitignore` stays as it is:
`echo CLAUDE.local.md >> "$(git rev-parse --git-path info/exclude)"`.
Claude Code asks before writing under `.git/`. If the user declines, the
command goes into `local.forUser` now, before the last commit.

## 4. Land it

Set `stages.adapt` to `done`, record the answers in
`decisions`, and commit. Then `git worktree remove --force` each worktree
under the temp folder (`<temp folder>/run` if it is still there, then
`<temp folder>/adapt`), `git worktree prune`, and `rm -r <temp folder>`
with its literal path. Nothing on the branch changes after this commit.
Then:

- **Merge now.** If the user's folder has the default branch checked
  out, run `git merge --ff-only --no-overwrite-ignore aqua/adapt` there,
  with the `checkEnv` prefix, because a post-merge hook may run.
  If another branch is checked out, or git refuses because of the user's
  uncommitted work, give the user
  `git switch <default branch> && git merge --ff-only --no-overwrite-ignore aqua/adapt`
  to run when ready. If the default branch moved since the run, it is
  not a fast-forward: rebase `aqua/adapt` onto it in a worktree in a new
  temp folder, made as `run-checks.md` says (it holds only AQUA's files),
  remove that worktree and folder the same way, and merge again. After the merge,
  `git branch -d aqua/adapt`.
- **Pull request.** Push the branch and open the pull request only with
  a yes. Work continues with `/aqua` after it is merged, because the
  default branch has no AQUA state until then. Once it is merged,
  `git branch -D aqua/adapt` removes the local branch.
- **Leave it.** Give the commands for the way changes land here. When
  `git.landing` is `direct`, the merge command above. When it is `pr`,
  `git push -u <remote> aqua/adapt` and a pull request; with no remote
  yet, adding one comes first. Never offer a local merge that skips the
  team's pull requests.

## 5. Summary

As its own message. One line per part, the checks with
their status and, for known failures, what fails; the keys `checkEnv`
blanks (or that none are); what was added; the structure line
(`structure-adapt.md`); the queue; `local.forUser`.
It ends with:

- **Undo**, as the exact commands for this run, naming exact paths,
  never a whole folder AQUA did not create alone. Not merged: delete the
  branch (`git branch -D aqua/adapt`). Merged: revert AQUA's commits by
  their exact hashes, `git revert --no-edit <default branch tip
  before>..<aqua/adapt tip>`, which keeps any later work. Never suggest
  `git reset --hard`. Remove the CLAUDE.local.md line and the exclude
  entry if added. After an import, as `adapt.import` says: remove `.git`
  only if AQUA ran `git init`, otherwise `git update-ref -d HEAD`;
  remove `.gitignore` only if AQUA created it. After a join, the
  original repositories are in `<folder>-before-aqua`. After a refresh,
  Undo covers only the refresh: delete the branch if it is not merged, or
  revert its commits if it is; leave out the import, join and
  CLAUDE.local.md lines.
- **Next**, once the branch is merged: `/aqua` goes on with the toolkit
  and agents stages when they are pending, then the queue. They are
  recommended and can wait: `/aqua <your change>` builds that change right away.
  Give both commands, and the link of `guide.py next`. When the survey found a Figma link or the user gave one, add
  `/aqua <that link>` to read the design. For a user who writes code, add
  `/aqua map from code` to draw the architecture and the main processes
  from the code. Nothing follows the Next line.
