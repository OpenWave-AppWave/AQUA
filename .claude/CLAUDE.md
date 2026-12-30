# Working on AQUA

AQUA is a Claude Code plugin. The repository root holds the marketplace (`.claude-plugin/marketplace.json`). The plugin itself is in `plugins/aqua/`, with its own `.claude-plugin/plugin.json`, `skills/`, README.md and LICENSE. The website is in `site/`.

## Rules

- Never add CLAUDE.md at the repository root or in `plugins/aqua/`. Maintainer conventions live here, in `.claude/CLAUDE.md`. A CLAUDE.md in `plugins/aqua/` makes `claude plugin validate plugins/aqua --strict` fail.
- Text in `plugins/aqua/skills/` is agent behavior. A change there is `feat` or `fix`, never `docs`.
- Stage skills read shared files from `plugins/aqua/skills/aqua/references/`. Keep those references one level deep.
- Keep each SKILL.md under 500 lines and each description under 1024 characters.
- Every third-party skill named in a reference file has its source repository next to it.
- The plugin's guard hook (`plugins/aqua/hooks/hooks.json`) runs before every Bash call and file edit in every project of every user, and a second hook runs when a session starts. Keep it fast, acting only in AQUA projects, and failing open on its own errors. Plugin scripts use Python 3's standard library only and leave no `__pycache__` behind.
- README.md and README.pl.md change together.
- A new skill, eval case, PR scope or docs page is also added where the docs list it. `tests/scripts/test_docs_match.py` names what is missing.
- Tools the skills fetch at run time are pinned to exact releases: Spec Kit (`spec-kit.git@vX.Y.Z` in `references/speckit.md` and the site docs), `git-filter-repo==X.Y.Z` in `join-repos.sh`, `npx skills@X.Y.Z`. To bump one, change every occurrence in the same PR, run the step it serves end to end, and say what changed upstream. The `Pinned tools` step in `validate.yml` fails on `@latest`, an unpinned `npx`, or two different Spec Kit releases.

## Branches and pull requests

- Branch: `<type>/<issue-number>-<short-description>`, for example `fix/3-plugin-manifest-strict`.
- PR title: `<type>(<scope>): <description>`. Types: feat, fix, docs, test, ci, chore, refactor.
- Scope is optional. Scopes: router, adapt, discover, deploy, init, toolkit, agents, feature, finalize, tracker, map, dashboard, figma, protocol, plugin, evals, readme, site, deps, deps-dev. `.github/workflows/pr-title.yml` checks the title.
- Breaking change: add `!` after the type or scope.
- Merge by squash, so the PR title becomes the commit on main. Never push to main.
- Pull requests come from maintainers only. See CONTRIBUTING.md.

## Before opening a PR

Run both:

```
claude plugin validate plugins/aqua --strict
claude plugin validate . --strict
```

The first checks the plugin, the second checks the marketplace.

When a change touches `plugins/aqua/skills/`, also run the evals and quote the result in the PR's Evidence:

```
claude plugin eval plugins/aqua --scaffold --allow-tools Bash Write Edit --trust-plugin --no-publish --model claude-opus-5-5
```

Results go to `plugins/aqua/evals/results/`, which git ignores. Run them again after a new Claude model is released.

On macOS the eval sandbox blocks `/usr/bin/git` (an `xcrun` shim), so cases that need git fail for the wrong reason. Put the real binary first: `PATH="$(xcode-select -p)/usr/bin:$PATH" claude plugin eval ...`.

When a change touches a script in `plugins/aqua/skills/`, also run its tests (CI runs them in `validate.yml`):

```
python3 -B -m unittest discover -s tests/scripts
```

CI runs the same two checks on every pull request (`validate.yml`). A pull request that changes `site/` also runs `site.yml`: `npm ci`, `npm audit`, `eslint`, `npm run lint:classes`, `tsc --noEmit` and `next build`, on the Node version in `site/.nvmrc`. Run them in `site/` before you push.

## Releases

release-please opens the release PR. A pull request opened with `GITHUB_TOKEN` triggers no workflow, so `release.yml` starts `validate.yml` and `pr-title.yml` on it with `workflow_dispatch`. Users install the plugin from the release the marketplace names (`git-subdir` source with `ref` and `sha`), not from `main`. After a release, `release.yml` opens `chore(plugin): install AQUA from vX.Y.Z`; merging it is what ships the release to users. `validate.yml` fails if the pin does not name a release tag, its exact commit and a matching `plugin.json` version. Actions are pinned to full commit SHAs with the release in a comment; Dependabot updates both. AQUA follows Semantic Versioning, and while the version is below 1.0.0 a breaking change raises the minor version. Never edit the version in `plugins/aqua/.claude-plugin/plugin.json`, or the changelog, by hand.
