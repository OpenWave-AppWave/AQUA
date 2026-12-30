# Security stack

How AQUA keeps a project safe. The core is AQUA's own method
(`security-method.md`), which works with nothing else installed: it reads the
change, records findings in one format in a findings file, has every finding
checked by a separate step (`security-verify.md`), and a script decides the
verdict. The skills and scanners below are optional extras. They add depth
and are never a precondition: with none of them installed, the gate still
runs in full.

Check what is installed in the session first, use what is there, and propose
the rest in the toolkit stage. Sources below are the original repositories.
Where a skill ships in a plugin with a different name, the plugin is named
too. Read a skill's source before proposing it, and re-check this list
against the web when the toolkit stage runs, because the ecosystem moves.

## The gate

On the feature's full diff, from its `base`:

1. The core method, phases 1 to 7 of `security-method.md`: scope, map,
   review, record, independent check, decide, report. Run `security-check.py
   gate <run>`: it exits 0 only when the verdict is PASSED.
2. Optional depth, for whatever is installed (table below). Each tool's
   findings go into the same run as candidates (`import-sarif` for a SARIF
   file, `add` for the rest), so they are checked like any other finding.
   Record each with `security-check.py tool <run> <name> ran|skipped|declined|failed`.
3. `/security-review`, Claude Code's built-in review, as an independent second
   pass when it can run (see the rule on it below). Its findings go into the
   run the same way.
4. The dependency audit (`commands.audit`, or the package manager's own), if a
   package was added.

The same method serves the toolkit stage, which recommends the optional
extras, and the finalize stage, which describes the gate in the project's docs.

## Optional depth

| Phase | Skill | Source | Purpose |
|-------|-------|--------|---------|
| Spec | `security-requirement-extraction` | wshobson/agents, plugin `security-scanning` | Turn threats and business context into security requirements and test cases that go into the spec. |
| Design, API shape | `sharp-edges` | trailofbits/skills | Catch footgun APIs, dangerous defaults and misuse-prone config before they are built. |
| Implementation | `security-and-hardening` | addyosmani/agent-skills, plugin `agent-skills` | Secure handling of untrusted input, auth, sessions, storage, third-party calls, dependency risk. |
| Implementation | `security-guidance` plugin | anthropics/claude-plugins-official | Hook that warns at edit time about risky patterns. |
| After implementation | `differential-review` | trailofbits/skills | A second security review of the feature diff, blast radius, untested changed code. |
| After implementation | `semgrep` | trailofbits/skills, plugin `static-analysis` | Static analysis scan, SARIF output. Semgrep's own `semgrep/skills` is an alternative. |
| After implementation | `/security-review` | built into Claude Code | Second, independent pass over the pending changes. |
| New dependency | package manager audit (`npm audit`, `pip-audit`, `cargo audit`, `osv-scanner`) | native | Known vulnerabilities and supply chain check before a package is added. |
| Each full e2e cycle, before release, only with the user's yes | `owasp-top-10-testing`, `penetration-testing-with-strix` | usestrix/strix | Dynamic testing mapped to OWASP Top 10. Strix runs on an LLM provider the user configures, so code and findings leave the machine. |
| Before an external audit | `audit-prep-assistant` | trailofbits/skills, plugin `building-secure-contracts` | Get the codebase review-ready. Its examples lean on smart contract tooling (Slither, Foundry). |

The shape of the core method follows
[cloudflare/security-audit-skill](https://github.com/cloudflare/security-audit-skill)
(MIT), described in `security-method.md`.

## Rules

- Fix every confirmed critical and high finding before the feature is closed,
  and run the gate again on the fixed code, as `security-method.md` says. For
  each confirmed medium and low finding the user decides: fix now, defer, or
  accept with a reason. Where an unfixed finding is written down is set by
  "Where findings go" below. A finding the check refuted is dropped and not
  reported as one; the summary only counts it.
- A skill from the table that is missing is not a gap: the core method covers
  the same ground at the depth it has. If the user would like more depth,
  offer the skill in the toolkit stage, and say what it adds.
- Run Semgrep with `--metrics=off`, or with `SEMGREP_SEND_METRICS=off` in the
  environment when a skill builds the command. `--config auto` refuses to run
  without metrics, so name the rulesets instead: `p/default`, plus the
  language and framework packs that fit the stack (for example
  `p/javascript`, `p/python`, `p/owasp-top-ten`). They are downloaded from
  the Semgrep registry; the code is not uploaded.
- A tool that sends the project's code, a diff or findings to a third-party
  service runs only after the user's explicit yes for that tool, asked
  before its first run in the project and recorded in `decisions` with the
  service it uses. Strix is one: it runs on an LLM provider. The question
  names the provider and what leaves the machine. Without the yes, do the
  same check by hand at lower depth and say so.
- A change to nothing but text, images, plain stylesheets or translations (T0)
  gets no security review; the commit guard still looks for secrets.
- For any other small change, run the gate only when the change touches untrusted
  input, authentication, authorization, secrets, file or network access, or
  dependencies. Otherwise `/security-review` on the diff is enough, or, where
  it cannot run, phases 1 to 3 of the method by hand with no run recorded.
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
  by hand instead, with the core method, and say in the summary that
  `/security-review` did not cover the feature and why. For that diff use `git diff <base>`, with the
  feature's `base` from the state file. It shows changes to tracked files
  only, so also read every new file that `git status --short` lists as
  untracked. Its report is one step of the feature, not the end of the
  turn: after it, carry on with the feature's remaining steps.
- Dynamic testing (Strix, OWASP runs) only ever targets the project's own
  local or staging environment, never production and never a third party.
  Confirm the target URL with the user before the first run.
- Smoke and dynamic tests that log in use a test account: one from the
  project's seeds or fixtures, or credentials from a test env variable the
  user filled in. Never ask for or use the user's own account. When no test
  account exists, add one to the seeds as part of the smoke test.
- Add secret scanning to the repo at init (`gitleaks` as a pre-commit hook or
  CI job) and enable dependency update alerts on the remote when there is one.

## Where findings go

A security finding that is not fixed yet tells anyone who reads it how to
attack the project. The repository, its pull requests and its issues may be
public now or later, and copies of them outlive the fix. So:

- **Unfixed findings stay out of everything git tracks or a remote shows.**
  Not in the spec, `tasks.md`, the plan, `.aqua/state.json`, `docs/aqua.md`,
  CLAUDE.md or AGENTS.md, a code comment, a test name, a commit message, a
  branch name, a pull request or a tracker issue or comment.
- **They go to the local store**, which git never sees (see "Local store" in
  `state.md`). Record each one with
  `python3 "${CLAUDE_SKILL_DIR}/../aqua/scripts/aqua-state.py" local add securityDebt '<json>'`,
  where the object has `id`, `found` (YYYY-MM-DD), `where` (file or area),
  `kind`, `severity` (`high`, `medium` or `low`), `action` (the planned fix
  or the reason it is accepted), `channel` and `status` (`open`, `fixed` or
  `accepted`). Read them with `... local get securityDebt`. Update `status`
  when the fix lands.
- **Two other channels, each only with the user's yes:**
  - `advisory`: a draft GitHub security advisory on the repository, which
    only its maintainers see. Offer it for a finding in code already
    released or deployed. Give the user the text first; the draft is
    created after the yes.
  - `private-tracker`: an issue in the project's tracker, only when the
    user has confirmed that the tracker is private to the team. The
    confirmation is `trackerPrivate: true` in the local store. Ask once,
    when the first finding is deferred; the answer holds until the user
    changes it.
  Whatever the channel, the local store keeps the entry, with `channel` set.
- **A run's findings file lives in the same place.** `security-check.py`
  writes it to the `security/` folder next to the local store, readable by the
  user alone, so git never sees it. The state file gets only the last run's
  date, method, scope and result (`security.last`), never a finding. Whatever
  `security-check.py` prints, the chat is where it is shown.
- **Fixes are described as what the code now does.** A commit, a pull
  request, a test or a changelog entry for a security fix says what the
  code does now ("Expire reset tokens after one hour", "Check ownership
  before returning an invoice"), never what was possible before or how to
  exploit it. The same goes for abuse cases in the spec: write each as a
  requirement the feature meets ("rejects a reset token older than one
  hour"), not as a recipe for the attack.
- **The user sees everything in the chat.** The gate's summary to the user
  names every finding, its severity and where it went. Only the written
  record is restricted.
