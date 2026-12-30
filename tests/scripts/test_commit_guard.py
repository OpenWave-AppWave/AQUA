"""Tests for plugins/aqua/skills/aqua/scripts/commit-guard.py, the plugin's
PreToolUse hook for Bash."""

import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

sys.dont_write_bytecode = True

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
GUARD = os.path.join(ROOT, "plugins", "aqua", "skills", "aqua", "scripts", "commit-guard.py")
STATE = os.path.join(ROOT, "plugins", "aqua", "skills", "aqua", "scripts", "aqua-state.py")

V2 = {"version": 2, "git": {"remote": "origin", "defaultBranch": "main", "landing": "direct"},
      "commands": {"unit": "npm test"}, "checkEnv": {"CI": "true"}, "decisions": []}


class Project:
    def __init__(self, aqua=True):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = os.path.realpath(self.tmp.name)
        self.git("init", "-q", "-b", "main")
        self.git("config", "user.email", "t@example.com")
        self.git("config", "user.name", "t")
        self.write("README.md", "demo\n")
        if aqua:
            self.write(".aqua/state.json", json.dumps(V2, indent=2))
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "init")

    def git(self, *args):
        return subprocess.run(["git", "-C", self.dir] + list(args), check=True,
                              capture_output=True, text=True).stdout

    def write(self, rel, text):
        path = os.path.join(self.dir, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as f:
            f.write(text)

    def local(self, *args):
        subprocess.run([sys.executable, STATE, "--root", self.dir, "local"] + list(args), check=True,
                       capture_output=True)

    def hook(self, command, agent=None, cwd=None):
        data = {"tool_name": "Bash", "tool_input": {"command": command}, "cwd": cwd or self.dir,
                "hook_event_name": "PreToolUse"}
        if agent:
            data["agent_type"] = agent
        r = subprocess.run([sys.executable, GUARD], input=json.dumps(data), capture_output=True, text=True)
        return r.returncode, r.stderr

    def close(self):
        self.tmp.cleanup()


class Commit(unittest.TestCase):
    def setUp(self):
        self.p = Project()

    def tearDown(self):
        self.p.close()

    def test_clean_commit_passes(self):
        self.p.write("src/app.js", "console.log('hi')\n")
        self.p.git("add", "-A")
        self.assertEqual(self.p.hook("git commit -m 'feat: hello'")[0], 0)

    def test_staged_token_blocks_without_printing_it(self):
        token = "ghp_" + "A1b2C3d4" * 5
        self.p.write("src/config.js", "const t = '{}';\n".format(token))
        self.p.git("add", "-A")
        code, err = self.p.hook("git commit -m x")
        self.assertEqual(code, 2)
        self.assertIn("src/config.js:1: looks like a token", err)
        self.assertNotIn(token, err)

    def test_unstaged_tracked_change_counts(self):
        self.p.write("README.md", "key sk_live_" + "x" * 30 + "\n")
        self.assertEqual(self.p.hook("git commit -am x")[0], 2)

    def test_untracked_only_when_added(self):
        self.p.write("notes.txt", "AKIA" + "Z" * 16 + "\n")
        self.assertEqual(self.p.hook("git commit -m x")[0], 0)
        self.assertEqual(self.p.hook("git add -A && git commit -m x")[0], 2)

    def test_env_and_key_files(self):
        for name in (".env", "config/.env.production", "deploy/id_rsa", "certs/server.pem"):
            with self.subTest(name=name):
                self.p.write(name, "x\n")
                self.p.git("add", "-f", name)
                code, err = self.p.hook("git commit -m x")
                self.assertEqual(code, 2)
                self.assertIn(name, err)
                self.p.git("rm", "-q", "--cached", name)
        self.p.write(".env.example", "DATABASE_URL=\n")
        self.p.git("add", ".env.example")
        self.assertEqual(self.p.hook("git commit -m x")[0], 0)

    def test_local_store_values_are_blocked(self):
        self.p.local("set", "deploy.details", '{"host": "app-7.internal.salon-eval.example", "ip": "203.0.113.42"}')
        self.p.local("add", "securityDebt", '{"id": "s1", "where": "api/invoices", "kind": "sequential invoice ids can be enumerated", "severity": "medium", "status": "open"}')
        self.p.write("docs/ops.md", "Deploy to 203.0.113.42 over ssh.\n")
        self.p.git("add", "-A")
        code, err = self.p.hook("git commit -m x")
        self.assertEqual(code, 2)
        self.assertIn("docs/ops.md:1: a value kept in AQUA's local store", err)
        self.assertNotIn("203.0.113.42", err)
        self.p.git("reset", "-q")
        self.p.git("checkout", "-q", "--", ".")
        os.remove(os.path.join(self.p.dir, "docs", "ops.md"))
        self.p.write("src/a.js", "x\n")
        self.p.git("add", "-A")
        code, err = self.p.hook('git commit -m "fix: sequential invoice ids can be enumerated"')
        self.assertEqual(code, 2)
        self.assertIn("commit message", err)

    def test_a_figma_file_key_is_blocked(self):
        self.p.local("add", "design.files", '{"id": "main", "fileKey": "AbC123xyz0DeF456ghi789", "branchKey": "", "nodeId": ""}')
        self.p.write("design/figma/notes.md", "Source: https://www.figma.com/design/AbC123xyz0DeF456ghi789/Salon\n")
        self.p.git("add", "-A")
        code, err = self.p.hook("git commit -m x")
        self.assertEqual(code, 2)
        self.assertIn("design/figma/notes.md:1", err)
        self.assertNotIn("AbC123xyz0DeF456ghi789", err)

    def test_state_file_rules(self):
        s = dict(V2, git={"remote": "https://tok@github.com/a/b.git"})
        s["permissions"] = {"autoPush": True}
        self.p.write(".aqua/state.json", json.dumps(s))
        self.p.git("add", "-A")
        code, err = self.p.hook("git commit -m x")
        self.assertEqual(code, 2)
        self.assertIn("holds permissions", err)
        self.assertIn("git.remote is a URL", err)
        self.p.write(".aqua/state.json", json.dumps(dict(V2, version=1)))
        self.p.git("add", "-A")
        self.assertIn("version 1", self.p.hook("git commit -m x")[1])

    def test_commit_in_another_folder(self):
        self.p.write("src/k.js", "'xoxb-" + "1" * 20 + "'\n")
        self.p.git("add", "-A")
        elsewhere = tempfile.mkdtemp()
        try:
            self.assertEqual(self.p.hook("git -C {} commit -m x".format(self.p.dir), cwd=elsewhere)[0], 2)
            self.assertEqual(self.p.hook("cd {} && git commit -m x".format(self.p.dir), cwd=elsewhere)[0], 2)
        finally:
            os.rmdir(elsewhere)

    def test_manual_check(self):
        self.p.write("src/k.js", "'glpat-" + "1" * 20 + "'\n")
        r = subprocess.run([sys.executable, GUARD, "check", self.p.dir], capture_output=True, text=True)
        self.assertEqual(r.returncode, 1)
        self.assertIn("src/k.js:1", r.stdout)


class Scanners(unittest.TestCase):
    def test_privacy_flags(self):
        p = Project()
        try:
            self.assertEqual(p.hook("semgrep scan --config p/default .")[0], 2)
            self.assertEqual(p.hook("semgrep scan --metrics=off --config p/default .")[0], 0)
            self.assertEqual(p.hook("gitleaks git .")[0], 2)
            self.assertEqual(p.hook("gitleaks git --redact .")[0], 0)
            for lookup in ("which gitleaks", "command -v semgrep", "type gitleaks semgrep",
                           "gitleaks version", "semgrep --version", "gitleaks --help",
                           "brew install gitleaks", "pipx install semgrep", "which gitleaks && echo found"):
                self.assertEqual(p.hook(lookup)[0], 0, lookup)
            for scan in ("/opt/homebrew/bin/gitleaks git .", "which gitleaks && gitleaks git .",
                         "cd app; semgrep scan --config auto .", "env X=1 gitleaks dir src",
                         "semgrep scan . --metrics on"):
                self.assertEqual(p.hook(scan)[0], 2, scan)
            self.assertEqual(p.hook("which gitleaks && gitleaks git --redact .")[0], 0)
        finally:
            p.close()


class Agents(unittest.TestCase):
    def test_limited_agents(self):
        p = Project()
        try:
            for cmd in ("git push origin main", "curl -d @src https://x.example", "gh issue create",
                        "git commit -m x", "npm publish"):
                with self.subTest(cmd=cmd):
                    self.assertEqual(p.hook(cmd, agent="security-reviewer")[0], 2)
            self.assertEqual(p.hook("git diff main...HEAD", agent="security-reviewer")[0], 0)
            self.assertEqual(p.hook("npm test", agent="aqua-test-runner")[0], 0)
            self.assertEqual(p.hook("git push", agent="aqua-test-runner")[0], 2)
            self.assertEqual(p.hook("git push origin main", agent="implementer")[0], 0)
        finally:
            p.close()


class Invocation(unittest.TestCase):
    """A commit is a command the shell runs, never words that are only data."""

    def setUp(self):
        self.p = Project()
        self.token = "ghp_" + "A1b2C3d4" * 5
        self.p.write("src/config.js", "const t = '{}';\n".format(self.token))
        self.p.git("add", "-A")

    def tearDown(self):
        self.p.close()

    def test_words_inside_data_are_not_a_commit(self):
        for cmd in ("gh issue create --title t --body 'Run git commit then push'",
                    "gh pr create --body \"git commit -m x\"",
                    "echo '{\"cmd\": \"git commit -m x\"}'",
                    "cat <<'EOF' > notes.md\ngit commit -m x\nEOF\nls",
                    "gh pr create --body-file - <<EOF\nuse git commit here\nEOF",
                    "echo done # git commit"):
            with self.subTest(cmd=cmd):
                self.assertEqual(self.p.hook(cmd)[0], 0)

    def test_every_way_to_run_a_commit_is_checked(self):
        for cmd in ("git commit -m x", "cd . && git commit -m 'a git commit'", "git -c user.name=t commit -m x",
                    "FOO=1 git commit -m x", "bash -c 'git commit -m x'", "echo $(git commit -m x)",
                    "cat <<EOF\nnote\nEOF\ngit commit -m x", "git -C . commit -m x"):
            with self.subTest(cmd=cmd):
                self.assertEqual(self.p.hook(cmd)[0], 2)

    def test_a_quoted_heredoc_message_is_read_as_the_shell_reads_it(self):
        message = "git commit -m \"$(cat <<'EOF'\nfeat: x \"quoted\" and git commit later\n\nbody\nEOF\n)\""
        self.assertEqual(self.p.hook(message)[0], 2)
        body = "gh pr create --body \"$(cat <<'EOF'\nPlease git commit \"x\" now\nEOF\n)\" && echo ok"
        self.assertEqual(self.p.hook(body)[0], 0)

    def test_substitutions_and_wrappers_still_run_a_commit(self):
        for cmd in ('echo "$(git commit -m x)"', 'echo "a $(echo $(git commit -m x)) b"',
                    "timeout 30 git commit -m x", "nice -n 5 git commit -m x", "sudo -E git commit -m x",
                    "env -i FOO=1 git commit -m x", 'echo "$(date)" && git commit -m x'):
            with self.subTest(cmd=cmd):
                self.assertEqual(self.p.hook(cmd)[0], 2)

    def test_other_git_commands_are_not_commits(self):
        for cmd in ("git status && git log", "git commit-tree HEAD^{tree}", "git push origin main"):
            with self.subTest(cmd=cmd):
                self.assertEqual(self.p.hook(cmd)[0], 0)


class FalseAlarms(unittest.TestCase):
    """Names that only look like hosts, and words that only look like commands."""

    def setUp(self):
        self.p = Project()
        self.p.local("set", "deploy.details", '{"host": "app-7.internal.salon-eval.example"}')
        self.p.local("add", "forUser", '"Keep the keys in secrets.env and apps/web/.env.local, not in settings.json"')
        self.p.local("add", "decisions", '{"stage": "deploy", "question": "q", "answer": "Public site at studio-booking.test, tokens in tokens.css"}')

    def tearDown(self):
        self.p.close()

    def commit(self, rel, text):
        self.p.write(rel, text)
        self.p.git("add", "-A")
        return self.p.hook("git commit -m x")

    def test_file_names_are_not_hosts(self):
        code, err = self.commit("docs/notes.md", "Tokens live in tokens.css. Keys go in secrets.env or .env.local.\n")
        self.assertEqual(code, 0, err)

    def test_a_real_host_is_still_caught(self):
        code, err = self.commit("docs/notes.md", "Deploy to app-7.internal.salon-eval.example\n")
        self.assertEqual(code, 2)
        self.assertIn("local store", err)

    def test_public_values_pass_when_the_user_listed_them(self):
        text = "The site is live at studio-booking.test.\n"
        self.assertEqual(self.commit("README.md", text)[0], 2)
        self.p.local("add", "publicValues", '"studio-booking.test"')
        self.assertEqual(self.p.hook("git commit -m x")[0], 0)

    def test_the_hint_names_the_way_out(self):
        code, err = self.commit("README.md", "Live at studio-booking.test\n")
        self.assertEqual(code, 2)
        self.assertIn("publicValues", err)

    def test_the_word_scanner_is_not_a_run(self):
        for cmd in ("git commit -m 'docs: decide to run semgrep in CI'",
                    "echo semgrep gitleaks > notes.txt",
                    "jq '.decisions += [{\"answer\": \"semgrep with named rulesets\"}]' .aqua/state.json",
                    "grep -r semgrep docs", "cat <<EOF > n.md\nrun semgrep scan .\nEOF"):
            with self.subTest(cmd=cmd):
                self.assertEqual(self.p.hook(cmd)[0], 0)

    def test_every_real_run_is_still_checked(self):
        for cmd in ("semgrep scan .", "uvx semgrep scan --config auto .", "npx gitleaks detect",
                    "cd . && semgrep ci", "bash -c 'semgrep scan .'", "docker run --rm returntocorp/semgrep semgrep scan"):
            with self.subTest(cmd=cmd):
                self.assertEqual(self.p.hook(cmd)[0], 2)
        for cmd in ("uvx semgrep scan --metrics=off .", "gitleaks detect --redact", "which semgrep"):
            with self.subTest(cmd=cmd):
                self.assertEqual(self.p.hook(cmd)[0], 0)

    def test_a_script_that_is_given_the_scanner_name_is_no_run(self):
        for cmd in ("python3 /x/security-check.py tool 2026-01-01-1 semgrep ran",
                    "python3 -B /x/security-check.py tool 2026-01-01-1 gitleaks skipped",
                    "python /x/s.py import-sarif 2026-01-01-1 scan.sarif --tool semgrep"):
            with self.subTest(cmd=cmd):
                self.assertEqual(self.p.hook(cmd)[0], 0)

    def test_python_dash_m_still_runs_the_scanner(self):
        self.assertEqual(self.p.hook("python3 -m semgrep scan .")[0], 2)
        self.assertEqual(self.p.hook("python3 -m semgrep scan --metrics=off .")[0], 0)


def state_with(queue, tracker="none", landing="pr"):
    s = json.loads(json.dumps(V2))
    s["git"]["landing"] = landing
    s["tracker"] = {"type": tracker}
    s["features"] = {"largeSinceE2E": 0, "queue": queue, "history": []}
    return s


class FeatureGate(unittest.TestCase):
    """Code and commits of a large feature wait for its shown plan."""

    def setUp(self):
        self.p = Project()
        self.p.git("checkout", "-q", "-b", "feat/export")

    def tearDown(self):
        self.p.close()

    def set_queue(self, steps=None, tracker="none", size="large", branch="feat/export"):
        item = {"id": "export", "title": "Export", "size": size, "branch": branch}
        if steps is not None:
            item["steps"] = steps
        self.p.write(".aqua/state.json", json.dumps(state_with([item], tracker)))

    def edit(self, rel, tool="Write"):
        data = {"tool_name": tool, "tool_input": {"file_path": os.path.join(self.p.dir, rel)},
                "cwd": self.p.dir, "hook_event_name": "PreToolUse"}
        r = subprocess.run([sys.executable, GUARD], input=json.dumps(data), capture_output=True, text=True)
        return r.returncode, r.stderr

    def test_source_edit_waits_for_the_plan(self):
        self.set_queue()
        code, err = self.edit("src/export.js")
        self.assertEqual(code, 2)
        self.assertIn("export has no recorded planShown", err)
        self.assertIn("aqua-state.py step export", err)
        for tool in ("Edit", "MultiEdit"):
            self.assertEqual(self.edit("src/export.js", tool)[0], 2)

    def test_spec_state_and_outside_files_stay_writable(self):
        self.set_queue()
        for rel in ("specs/export/plan.md", ".specify/memory/constitution.md", ".aqua/state.json",
                    ".claude/skills/speckit-plan/SKILL.md", "CLAUDE.md", "AGENTS.md"):
            self.assertEqual(self.edit(rel)[0], 0, rel)
        self.assertEqual(self.edit("../elsewhere/notes.md")[0], 0)

    def test_recorded_or_skipped_plan_opens_the_gate(self):
        self.set_queue({"planShown": True})
        self.assertEqual(self.edit("src/export.js")[0], 0)
        self.set_queue({"planShown": {"skipped": "owner said go"}})
        self.assertEqual(self.edit("src/export.js")[0], 0)
        self.set_queue({"planShown": {"skipped": ""}})
        self.assertEqual(self.edit("src/export.js")[0], 2)

    def test_tracker_needs_synced_tasks(self):
        self.set_queue({"planShown": True}, tracker="jira")
        code, err = self.edit("src/export.js")
        self.assertEqual(code, 2)
        self.assertIn("tasksSynced", err)
        self.set_queue({"planShown": True, "tasksSynced": True}, tracker="jira")
        self.assertEqual(self.edit("src/export.js")[0], 0)

    def test_size_is_read_without_regard_to_case(self):
        self.set_queue(size="Large")
        self.assertEqual(self.edit("src/export.js")[0], 2)

    def test_only_the_features_own_large_branch_is_held(self):
        self.set_queue(size="small")
        self.assertEqual(self.edit("src/export.js")[0], 0)
        self.set_queue(branch="feat/other")
        self.assertEqual(self.edit("src/export.js")[0], 0)
        self.set_queue(branch="")
        self.assertEqual(self.edit("src/export.js")[0], 0)

    def test_commit_of_source_waits_and_commit_of_specs_does_not(self):
        self.set_queue()
        self.p.write("specs/export/spec.md", "# spec\n")
        self.p.git("add", "specs")
        self.assertEqual(self.p.hook("git commit -m 'docs: spec'")[0], 0)
        self.p.write("src/export.js", "export {}\n")
        self.p.git("add", "src")
        code, err = self.p.hook("git commit -m 'feat: export'")
        self.assertEqual(code, 2)
        self.assertIn("blocked this commit", err)
        self.set_queue({"planShown": True})
        self.p.git("add", ".aqua")
        self.assertEqual(self.p.hook("git commit -m 'feat: export'")[0], 0)

    def test_commit_words_in_data_do_not_trip_the_gate(self):
        self.set_queue()
        self.p.write("src/export.js", "export {}\n")
        self.p.git("add", "src")
        self.assertEqual(self.p.hook("gh issue create --body 'about git commit'")[0], 0)

    def test_a_broken_state_file_never_blocks(self):
        self.p.write(".aqua/state.json", "{ not json")
        self.assertEqual(self.edit("src/export.js")[0], 0)
        self.p.write(".aqua/state.json", json.dumps({"version": 2, "features": {"queue": "x"}}))
        self.assertEqual(self.edit("src/export.js")[0], 0)


class SchemaGate(unittest.TestCase):
    def test_a_state_file_outside_the_schema_blocks_the_commit(self):
        p = Project()
        try:
            s = json.loads(json.dumps(V2))
            s["securityNotes"] = ["x"]
            p.write(".aqua/state.json", json.dumps(s))
            p.git("add", "-A")
            code, err = p.hook("git commit -m x")
            self.assertEqual(code, 2)
            self.assertIn("outside the schema (unknown key securityNotes)", err)
            p.write(".aqua/state.json", json.dumps(V2))
            p.git("add", "-A")
            self.assertEqual(p.hook("git commit -m x")[0], 0)
        finally:
            p.close()


class StructureOff(unittest.TestCase):
    def setUp(self):
        self.p = Project()
        self.addCleanup(self.p.tmp.cleanup)

    def test_the_agent_cannot_turn_structure_off(self):
        for command in ("python3 /x/structure-guard.py off", 'python3 "/x y/structure-guard.py" --root /tmp/p off',
                        "cd . && bash -c 'python3 structure-guard.py off --reason x'"):
            with self.subTest(command=command):
                self.assertEqual(self.p.hook(command)[0], 2)

    def test_other_uses_and_mentions_pass(self):
        for command in ("python3 /x/structure-guard.py --root /tmp/p install --local", "echo 'structure-guard.py off'",
                        "grep -n off structure-guard.py"):
            with self.subTest(command=command):
                self.assertEqual(self.p.hook(command)[0], 0)


class OutsideAqua(unittest.TestCase):
    def test_does_nothing_outside_aqua_projects(self):
        p = Project(aqua=False)
        try:
            p.write(".env", "TOKEN=ghp_" + "a" * 36 + "\n")
            p.git("add", "-f", ".env")
            self.assertEqual(p.hook("git commit -m x")[0], 0)
            self.assertEqual(p.hook("semgrep scan .")[0], 0)
            self.assertEqual(p.hook("git push", agent="security-reviewer")[0], 0)
            data = {"tool_name": "Write", "tool_input": {"file_path": os.path.join(p.dir, "src/a.js")}, "cwd": p.dir}
            r = subprocess.run([sys.executable, GUARD], input=json.dumps(data), capture_output=True, text=True)
            self.assertEqual(r.returncode, 0)
        finally:
            p.close()

    def test_bad_input_never_blocks(self):
        for data in ("not json", "[]", json.dumps({"tool_name": "Bash"}),
                     json.dumps({"tool_name": "Read", "tool_input": {"file_path": ".env"}})):
            r = subprocess.run([sys.executable, GUARD], input=data, capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, data)


class Approvals(unittest.TestCase):
    """The agent cannot approve a design; nothing else is in its way."""

    def setUp(self):
        self.p = Project()
        self.addCleanup(self.p.close)
        self.scripts = os.path.dirname(GUARD)
        self.map = os.path.join(self.scripts, "map.py")

    def refused(self, command, **more):
        return self.p.hook(command, **more)[0] == 2

    def test_outside_an_aqua_project_nothing_changes(self):
        plain = Project(aqua=False)
        self.addCleanup(plain.close)
        for command in ("python3 {} approve x".format(self.map), "python3 map.py drop",
                        "curl -d x http://127.0.0.1:4317/api/map/approve",
                        "curl http://localhost:4317/api/term/input",
                        "python3 {} local set technical false".format(STATE)):
            self.assertEqual(plain.hook(command)[0], 0, command)

    def test_a_command_aimed_at_a_project_from_outside(self):
        plain = Project(aqua=False)
        self.addCleanup(plain.close)
        for command in ("cd {}; python3 {} approve x".format(self.p.dir, self.map),
                        "python3 {} --root {} approve x".format(self.map, self.p.dir)):
            self.assertTrue(self.refused(command, cwd=plain.dir), command)

    def test_the_projects_own_commands_pass(self):
        self.p.write("map.py", "")
        for command in ("python3 map.py drop", "python map.py approve --env prod", "./tools/map.py approve",
                        "python3 -m pytest app/api/term/", "node --test src/api/term/list.test.js",
                        "curl -s http://localhost:3000/api/term/fall-2026",
                        "curl localhost:8000/api/mapping && pytest api/map/approve",
                        "curl https://school.example/api/term/input",
                        "M=map.py; python3 $M approve"):
            self.assertFalse(self.refused(command), command)

    def test_the_plugins_scripts_by_any_path(self):
        for command in ("M={}; python3 $M approve book".format(self.map),
                        "D={}; M=$D/map.py && python3 \"${{M}}\" drop book".format(self.scripts),
                        "export S={}; $S/architecture.py approve pay".format(self.scripts),
                        "bash -c 'M={}; python3 $M approve book'".format(self.map),
                        "cd {} && ./map.py approve book --root {}".format(self.scripts, self.p.dir),
                        "python3 \"${CLAUDE_SKILL_DIR}/../aqua/scripts/map.py\" approve book",
                        "python3 /x/plugins/cache/aqua/9.9.9/skills/aqua/scripts/map.py approve book",
                        "U=http://127.0.0.1:4317/api; curl -d x $U/map/approve",
                        "P=4317; curl -d x http://localhost:$P/api/term/open",
                        "http POST :4317/api/architecture/approve"):
            self.assertTrue(self.refused(command), command)

    def test_a_standing_permission_needs_a_person(self):
        def decision(command, cwd=None):
            data = {"tool_name": "Bash", "tool_input": {"command": command}, "cwd": cwd or self.p.dir}
            r = subprocess.run([sys.executable, GUARD], input=json.dumps(data), capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            return json.loads(r.stdout)["hookSpecificOutput"]["permissionDecision"] if r.stdout else None
        run = "python3 {} local ".format(STATE)
        for line in ("set permissions.autoPush true", "set permissions '{\"autoPush\": true}'", "update permissions x true"):
            self.assertEqual(decision(run + line), "ask", line)
            self.assertEqual(decision("cd . && " + run + line), "ask", line)
        for line in ("set permissions.autoPush false", "get permissions", "set technical true", "set parked.a '\"permissions\"'"):
            self.assertIsNone(decision(run + line), line)
        with tempfile.TemporaryDirectory() as other:
            self.assertIsNone(decision(run + "set permissions.autoPush true", other), "only in AQUA projects")

    def test_technical_stays_while_a_design_waits(self):
        off = "python3 {} local set technical false".format(STATE)
        self.assertFalse(self.refused(off))
        for local in ({"mapApprovals": {"book": {"features": ["F1"]}}}, {"architecture": {"F1": {"spec": "specs/a"}}}):
            self.p.write(".git/aqua/local.json", json.dumps(local))
            self.assertTrue(self.refused(off), local)
            self.assertFalse(self.refused("python3 {} local set technical true".format(STATE)))

    def test_an_edit_with_no_review_loads_nothing_more(self):
        spec = importlib.util.spec_from_file_location("guard_under_test", GUARD)
        guard = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(guard)
        self.p.write(".aqua/state.json", json.dumps(dict(V2, features={"queue": [
            {"id": "F1", "size": "large", "branch": "main", "steps": {"planShown": True}}]})))
        data = {"tool_name": "Edit", "cwd": self.p.dir, "tool_input": {"file_path": "src/a.js"}}
        with mock.patch.object(guard, "load", side_effect=AssertionError("loaded a module")) as load:
            self.assertEqual(guard.hook(data), 0)
            self.p.write(".git/aqua/local.json", json.dumps({"architecture": {}, "mapApprovals": {}}))
            self.assertEqual(guard.hook(data), 0)
        load.assert_not_called()

    def test_a_broken_local_store_keeps_the_plan_gate(self):
        self.p.write(".aqua/state.json", json.dumps(dict(V2, features={"queue": [
            {"id": "F1", "size": "large", "branch": "main", "steps": {}}]})))
        self.p.write(".git/aqua/local.json", "{bad")
        data = {"tool_name": "Edit", "cwd": self.p.dir,
                "tool_input": {"file_path": os.path.join(self.p.dir, "src/a.js")}}
        r = subprocess.run([sys.executable, GUARD], input=json.dumps(data), capture_output=True, text=True)
        self.assertEqual(r.returncode, 2)
        self.assertIn("planShown", r.stderr)

    def test_a_worktree_reads_the_same_store(self):
        other = tempfile.TemporaryDirectory()
        self.addCleanup(other.cleanup)
        tree = os.path.join(os.path.realpath(other.name), "tree")
        self.p.git("worktree", "add", "-q", "-b", "feat/x", tree)
        self.p.write(".git/aqua/local.json", json.dumps({"architecture": {"F1": {"spec": "specs/a"}}}))
        with open(os.path.join(tree, ".aqua", "state.json"), "w") as f:
            json.dump(dict(V2, features={"queue": [
                {"id": "F1", "size": "large", "branch": "feat/x", "steps": {"planShown": True}}]}), f)
        data = {"tool_name": "Edit", "cwd": tree, "tool_input": {"file_path": os.path.join(tree, "a.js")}}
        r = subprocess.run([sys.executable, GUARD], input=json.dumps(data), capture_output=True, text=True)
        self.assertEqual(r.returncode, 2)
        self.assertIn("not approved yet", r.stderr)

if __name__ == "__main__":
    unittest.main()
