"""Tests for plugins/aqua/skills/aqua/scripts/commit-guard.py, the plugin's
PreToolUse hook for Bash."""

import json
import os
import subprocess
import sys
import tempfile
import unittest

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


class OutsideAqua(unittest.TestCase):
    def test_does_nothing_outside_aqua_projects(self):
        p = Project(aqua=False)
        try:
            p.write(".env", "TOKEN=ghp_" + "a" * 36 + "\n")
            p.git("add", "-f", ".env")
            self.assertEqual(p.hook("git commit -m x")[0], 0)
            self.assertEqual(p.hook("semgrep scan .")[0], 0)
            self.assertEqual(p.hook("git push", agent="security-reviewer")[0], 0)
        finally:
            p.close()

    def test_bad_input_never_blocks(self):
        for data in ("not json", "[]", json.dumps({"tool_name": "Bash"}),
                     json.dumps({"tool_name": "Read", "tool_input": {"file_path": ".env"}})):
            r = subprocess.run([sys.executable, GUARD], input=data, capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, data)


if __name__ == "__main__":
    unittest.main()
