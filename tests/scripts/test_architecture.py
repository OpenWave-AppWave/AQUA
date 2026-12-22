"""Tests for plugins/aqua/skills/aqua/scripts/architecture.py and the part of
commit-guard.py that waits for the user's approval."""

import json
import os
import subprocess
import sys
import tempfile
import unittest

sys.dont_write_bytecode = True
os.environ["AQUA_MERMAID"] = "off"  # no download; test_diagram_check.py covers Mermaid itself

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SCRIPTS = os.path.join(ROOT, "plugins", "aqua", "skills", "aqua", "scripts")
ARCH, GUARD, STATE = (os.path.join(SCRIPTS, n) for n in ("architecture.py", "commit-guard.py", "aqua-state.py"))
DESIGN = "# Architecture\n\n```mermaid\nflowchart LR\n  a --> b\n```\n"
DESIGN_REL = "specs/001-pay/architecture.md"


class Review(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = os.path.realpath(self.tmp.name)
        subprocess.run(["git", "init", "-q", "-b", "feat/pay", self.dir], check=True)
        for key, value in (("user.email", "t@example.com"), ("user.name", "t")):
            subprocess.run(["git", "-C", self.dir, "config", key, value], check=True)
        self.queue(steps={"planShown": True})
        self.write("specs/001-pay/spec.md", "# spec\n")
        subprocess.run(["git", "-C", self.dir, "add", "-A"], check=True)
        subprocess.run(["git", "-C", self.dir, "commit", "-q", "-m", "init"], check=True)

    def queue(self, size="large", steps=None):
        self.write(".aqua/state.json", json.dumps({"version": 2, "features": {"queue": [
            {"id": "pay", "title": "Pay", "size": size, "branch": "feat/pay", "steps": steps or {}}]}}))

    def write(self, rel, text):
        path = os.path.join(self.dir, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8", newline="") as f:
            f.write(text)

    def run_script(self, script, *args):
        r = subprocess.run([sys.executable, script, "--root", self.dir] + list(args), capture_output=True, text=True)
        return r.returncode, (r.stdout + r.stderr).strip()

    def arch(self, *args):
        return self.run_script(ARCH, *args)

    def opened(self, design=DESIGN):
        self.assertEqual(self.arch("open", "pay", "specs/001-pay")[0], 0)
        if design:
            self.write(DESIGN_REL, design)

    def guard(self, tool, tool_input):
        r = subprocess.run([sys.executable, GUARD], capture_output=True, text=True,
                           input=json.dumps({"tool_name": tool, "tool_input": tool_input, "cwd": self.dir}))
        return r.returncode, r.stderr

    def edit(self, rel="src/pay.js"):
        return self.guard("Write", {"file_path": os.path.join(self.dir, rel)})

    def bash(self, command):
        return self.guard("Bash", {"command": command})

    def steps(self):
        with open(os.path.join(self.dir, ".aqua/state.json"), encoding="utf-8") as f:
            return json.load(f)["features"]["queue"][0]["steps"]

    def test_without_a_review_nothing_changes(self):
        self.assertEqual(self.arch("status", "pay"), (0, "none"))
        self.assertEqual(self.edit()[0], 0)

    def test_code_waits_for_the_approval_and_specs_do_not(self):
        self.opened()
        code, err = self.edit()
        self.assertEqual(code, 2)
        self.assertIn("not approved yet", err)
        self.assertIn("approve pay", err)
        self.assertEqual(self.edit(DESIGN_REL)[0], 0)
        self.assertEqual(self.arch("approve", "pay")[0], 0)
        self.assertEqual(self.arch("status", "pay"), (0, "approved"))
        self.assertEqual(self.edit()[0], 0)
        self.assertIs(self.steps()["architectureApproved"], True)

    def test_approval_does_not_replace_the_plan(self):
        self.queue()
        self.opened()
        code, err = self.edit()
        self.assertEqual(code, 2)
        self.assertIn("planShown", err)
        self.assertIn("architecture", err)
        self.arch("approve", "pay")
        self.assertEqual(self.edit()[0], 2)

    def test_a_later_change_ends_the_approval(self):
        self.opened()
        self.arch("approve", "pay")
        self.write(DESIGN_REL, DESIGN.replace("\n", "\r\n"))
        self.assertEqual(self.arch("status", "pay"), (0, "approved"))
        self.write(DESIGN_REL, DESIGN + "\nOne more service.\n")
        self.assertEqual(self.arch("status", "pay"), (0, "changed"))
        self.assertIn("changed after", self.edit()[1])
        self.arch("open", "pay", "specs/001-pay")
        self.assertEqual(self.arch("status", "pay"), (0, "changed"))
        self.arch("approve", "pay")
        self.assertEqual(self.edit()[0], 0)
        os.unlink(os.path.join(self.dir, DESIGN_REL))
        self.assertEqual(self.edit()[0], 2)

    def test_commit_of_code_waits_too(self):
        self.opened()
        self.write("src/pay.js", "export {}\n")
        subprocess.run(["git", "-C", self.dir, "add", "src"], check=True)
        self.assertEqual(self.bash("git commit -m 'feat: pay'")[0], 2)
        self.arch("approve", "pay")
        self.assertEqual(self.bash("git commit -m 'feat: pay'")[0], 0)

    def test_nothing_to_approve(self):
        self.assertEqual(self.arch("approve", "pay")[0], 1)
        self.opened(design=None)
        self.assertIn("does not exist", self.arch("approve", "pay")[1])
        self.write(DESIGN_REL, "# words only\n")
        self.assertIn("no mermaid", self.arch("approve", "pay")[1])
        self.write(DESIGN_REL, DESIGN.replace("a -->", "a[Pay (card)] -->"))
        self.assertIn("cannot be drawn, line 5", self.arch("approve", "pay")[1])
        self.assertEqual(self.arch("status", "pay"), (0, "open"))

    def test_not_for_a_user_who_is_not_technical(self):
        self.run_script(STATE, "local", "set", "technical", "false")
        code, out = self.arch("open", "pay", "specs/001-pay")
        self.assertEqual(code, 1)
        self.assertIn("not technical", out)
        self.assertEqual(self.edit()[0], 0)

    def test_a_user_found_to_be_not_technical_is_never_stuck(self):
        self.opened()
        self.run_script(STATE, "local", "set", "technical", "false")
        self.assertEqual(self.edit()[0], 0)

    def test_open_checks_the_feature_and_the_folder(self):
        self.assertEqual(self.arch("open", "other", "specs/001-pay")[0], 1)
        for folder in ("specs/none", "../", "specs/../.aqua", "/tmp"):
            self.assertEqual(self.arch("open", "pay", folder)[0], 1, folder)
        self.queue(size="small")
        self.assertEqual(self.arch("open", "pay", "specs/001-pay")[0], 1)

    def test_drop_goes_on_without_the_review(self):
        self.opened()
        self.assertEqual(self.arch("drop", "pay")[0], 0)
        self.assertEqual(self.edit()[0], 0)
        self.assertIn("skipped", self.steps()["architectureApproved"])

    def test_the_agent_cannot_approve(self):
        for command in ('python3 "{}" approve pay'.format(ARCH), "{} drop pay".format(ARCH),
                        "cd x && python3 {} --root /p approve pay".format(ARCH),
                        "bash -c 'python3 {} approve pay'".format(ARCH),
                        "python3 {} --root /p local set architecture.pay.approved '\"x\"'".format(STATE),
                        "{} local del architecture".format(STATE)):
            self.assertEqual(self.bash(command)[0], 2, command)
        for command in ("{} open pay specs/001-pay".format(ARCH), "{} view pay".format(ARCH),
                        "{} status approve".format(ARCH), "echo 'architecture.py approve pay'",
                        "{} local get architecture".format(STATE),
                        "{} local set architectureReview '\"always\"'".format(STATE)):
            self.assertEqual(self.bash(command)[0], 0, command)
        code, out = self.run_script(STATE, "step", "pay", "architectureApproved")
        self.assertEqual(code, 1)
        self.assertIn("only the user", out)

    def test_view_puts_options_side_by_side_and_escapes(self):
        self.opened(design=None)
        self.assertEqual(self.arch("view", "pay")[0], 1)
        self.write("specs/001-pay/alternatives.md",
                   "# Alternatives\n\nWhy.\n\n## A: direct\n\n```mermaid\nflowchart LR\n  a[\"<script>x</script>\"] --> b\n```\n\n"
                   "- **Good at:** speed\n  and calm\n\n## B: queue\n\n| Part | Owns |\n|---|---|\n| x | y |\n| lone\n")
        code, path = self.arch("view", "pay")
        self.assertEqual(code, 0)
        path = path.split("\n")[0]
        self.assertIn(os.path.join(".git", "aqua"), path)
        with open(path, encoding="utf-8") as f:
            text = f.read()
        self.assertEqual(text.count("<article>"), 2)
        self.assertNotIn("<script>x", text)
        self.assertIn("<strong>Good at:</strong> speed and calm", text)
        self.assertIn("<th>Part</th>", text)
        self.assertIn('integrity="sha384-', text)


    def test_view_before_git_init_stays_out_of_the_project(self):
        subprocess.run(["rm", "-rf", os.path.join(self.dir, ".git")], check=True)
        self.opened()
        code, out = self.arch("view", "pay")
        self.assertEqual(code, 0)
        self.assertFalse(out.startswith(self.dir), out)


if __name__ == "__main__":
    unittest.main()
