# Security stack

Which security skills AQUA uses and when. Check what is installed in the
session first, use what is there, and propose installing the rest in the
toolkit stage. Sources below are the original repositories. Where a skill
ships in a plugin with a different name, the plugin is named too. Read a
skill's source before proposing it, and re-check this list against the web
when the toolkit stage runs, because the ecosystem moves.

## By phase

| Phase | Skill | Source | Purpose |
|-------|-------|--------|---------|
| Spec | `security-requirement-extraction` | wshobson/agents, plugin `security-scanning` | Turn threats and business context into security requirements and test cases that go into the spec. |
| Design, API shape | `sharp-edges` | trailofbits/skills | Catch footgun APIs, dangerous defaults and misuse-prone config before they are built. |
| Implementation | `security-and-hardening` | addyosmani/agent-skills, plugin `agent-skills` | Secure handling of untrusted input, auth, sessions, storage, third-party calls, dependency risk. |
| Implementation | `security-guidance` plugin | anthropics/claude-plugins-official | Hook that warns at edit time about risky patterns. |
| After implementation | `differential-review` | trailofbits/skills | Security review of the feature diff, blast radius, untested changed code. |
| After implementation | `semgrep` | trailofbits/skills, plugin `static-analysis` | Static analysis scan, SARIF output. Semgrep's own `semgrep/skills` is an alternative. |
| After implementation | `/security-review` | built into Claude Code | Second, independent pass over the pending changes. |
| New dependency | package manager audit (`npm audit`, `pip-audit`, `cargo audit`, `osv-scanner`) | native | Known vulnerabilities and supply chain check before a package is added. |
| Each full e2e cycle, before release | `owasp-top-10-testing`, `penetration-testing-with-strix` | usestrix/strix | Dynamic testing mapped to OWASP Top 10. |
| Before an external audit | `audit-prep-assistant` | trailofbits/skills, plugin `building-secure-contracts` | Get the codebase review-ready. Its examples lean on smart contract tooling (Slither, Foundry). |

## Rules

- The gate after a large feature is: `differential-review` on the diff, a
  `semgrep` scan, then `/security-review`. Fix every high or critical finding
  before the feature is closed. Record medium and low findings in the feature
  notes with a decision: fix now, ticket, or accept with a reason.
- For a small change, run the gate only when the change touches untrusted
  input, authentication, authorization, secrets, file or network access, or
  dependencies. Otherwise `/security-review` on the diff is enough.
- `/security-review` compares the current branch with the default branch on
  `origin` (`git diff origin/HEAD...`). It fails when the repository has no
  `origin/HEAD`. Its diff holds committed work only, so it is empty when
  nothing is committed yet or the feature's commits are already on that
  branch. When `git.landing` is `direct`, it also covers earlier commits not
  pushed yet: keep to the feature's own diff, from its `base`, when acting
  on what it finds. Before running it, commit the feature's work and check
  `git rev-parse --verify -q origin/HEAD`. If the ref is missing and a remote
  exists, run `git remote set-head origin <default branch>`, then run the
  review. If there is no remote, the ref cannot be set, or the review reports
  no changes although the feature changed code, review the feature's own diff
  by hand instead and say in the summary that `/security-review` did not
  cover the feature and why. For that diff use `git diff <base>`, with the
  feature's `base` from the state file. It shows changes to tracked files
  only, so also read every new file that `git status --short` lists as
  untracked. Its report is one step of the feature, not the end of the
  turn: after it, carry on with the feature's remaining steps.
- Dynamic testing (Strix, OWASP runs) only ever targets the project's own
  local or staging environment, never production and never a third party.
  Confirm the target URL with the user before the first run.
- Add secret scanning to the repo at init (`gitleaks` as a pre-commit hook or
  CI job) and enable dependency update alerts on the remote when there is one.
- If a skill named here is missing and the user declines to install it, do
  the same check by hand at lower depth and say that it was done by hand.
