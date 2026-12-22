"""Tests for plugins/aqua/skills/aqua/scripts/security-check.py: runs, findings,
the independent check, the verdict, comparing runs and keeping secrets out."""

import json
import os
import subprocess
import sys
import tempfile
import unittest

sys.dont_write_bytecode = True

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SCRIPT = os.path.join(ROOT, "plugins", "aqua", "skills", "aqua", "scripts", "security-check.py")


def finding(**over):
    f = {
        "title": "Reset token is predictable", "severity": "high", "category": "session",
        "file": "src/reset.js", "line": 6, "attacker": "anyone who can request a reset",
        "path": "requestReset builds the token from Math.random and returns it",
        "missing_control": "an unpredictable token", "impact": "account takeover",
        "fix": "use crypto.randomBytes",
    }
    f.update(over)
    return f


class Project:
    def __init__(self, git=True):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = os.path.realpath(self.tmp.name)
        if git:
            self.git("init", "-q")
            self.git("config", "user.email", "t@example.com")
            self.git("config", "user.name", "t")
            self.write("README.md", "hi\n")
            self.git("add", "-A")
            self.git("commit", "-q", "-m", "init")

    def git(self, *args):
        return subprocess.run(["git"] + list(args), cwd=self.dir, capture_output=True, text=True, check=True).stdout

    def write(self, rel, text="x\n"):
        path = os.path.join(self.dir, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)

    def run(self, *args, stdin=None):
        env = {"PATH": os.environ["PATH"], "HOME": self.dir}
        return subprocess.run([sys.executable, SCRIPT] + list(args), cwd=self.dir, input=stdin,
                              capture_output=True, text=True, env=env)

    def start(self, *args):
        r = self.run("start", *args)
        assert r.returncode == 0, r.stderr
        return r.stdout.split("run: ")[1].split()[0]

    def add(self, run, findings):
        return self.run("add", run, stdin=json.dumps(findings))

    def verify(self, run, verdicts, verifier="independent"):
        return self.run("verify", run, stdin=json.dumps({"verifier": verifier, "verdicts": verdicts}))

    def load(self, run):
        common = self.git("rev-parse", "--path-format=absolute", "--git-common-dir").strip()
        with open(os.path.join(common, "aqua", "security", run + ".json"), encoding="utf-8") as f:
            return json.load(f)

    def close(self):
        self.tmp.cleanup()


def verdict(id_, v="confirmed", **over):
    d = {"id": id_, "verdict": v, "reason": "read every step of the path", "evidence": "src/reset.js:6"}
    d.update(over)
    return d


class Base(unittest.TestCase):
    def setUp(self):
        self.p = Project()
        self.addCleanup(self.p.close)


class TestStart(Base):
    def test_scope_lists_changed_and_untracked_files(self):
        base = self.p.git("rev-parse", "HEAD").strip()
        self.p.write("src/reset.js")
        self.p.git("add", "-A")
        self.p.git("commit", "-q", "-m", "feature")
        self.p.write("src/new.js")
        r = self.p.run("start", "--scope", "feature", "--base", base, "--label", "reset")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("src/reset.js", r.stdout)
        self.assertIn("src/new.js", r.stdout)
        self.assertNotIn("README.md", r.stdout)

    def test_run_ids_count_up_and_file_is_private(self):
        a, b = self.p.start(), self.p.start()
        self.assertTrue(a.endswith("-1") and b.endswith("-2"))
        common = self.p.git("rev-parse", "--path-format=absolute", "--git-common-dir").strip()
        mode = os.stat(os.path.join(common, "aqua", "security", a + ".json")).st_mode & 0o777
        self.assertEqual(mode, 0o600)

    def test_file_is_outside_the_working_tree(self):
        self.p.start()
        self.assertEqual(self.p.git("status", "--short").strip(), "")

    def test_bad_base_and_scope_are_refused(self):
        self.assertNotEqual(self.p.run("start", "--base", "nope").returncode, 0)
        self.assertNotEqual(self.p.run("start", "--scope", "galaxy").returncode, 0)

    def test_needs_git(self):
        q = Project(git=False)
        self.addCleanup(q.close)
        r = q.run("start")
        self.assertEqual(r.returncode, 1)
        self.assertIn("git", r.stderr)


class TestAdd(Base):
    def test_adds_candidates_with_ids(self):
        run = self.p.start()
        r = self.p.add(run, [finding(), finding(title="No ownership check", category="authz", file="src/a.js")])
        self.assertEqual(r.returncode, 0, r.stderr)
        d = self.p.load(run)
        self.assertEqual([f["id"] for f in d["findings"]], ["F1", "F2"])
        self.assertEqual({f["status"] for f in d["findings"]}, {"candidate"})
        self.assertTrue(d["reviewed"])

    def test_empty_list_records_a_review_with_nothing_found(self):
        run = self.p.start()
        self.assertEqual(self.p.add(run, []).returncode, 0)
        self.assertTrue(self.p.load(run)["reviewed"])

    def test_malformed_finding_rejects_everything(self):
        run = self.p.start()
        r = self.p.add(run, [finding(), finding(severity="spicy", line=0)])
        self.assertEqual(r.returncode, 1)
        self.assertIn("severity", r.stderr)
        self.assertEqual(self.p.load(run)["findings"], [])
        self.assertFalse(self.p.load(run)["reviewed"])

    def test_missing_and_unknown_fields(self):
        run = self.p.start()
        f = finding()
        del f["impact"]
        f["extra"] = "x"
        r = self.p.add(run, [f])
        self.assertEqual(r.returncode, 1)
        self.assertIn("impact", r.stderr)
        self.assertIn("extra", r.stderr)

    def test_secret_in_a_field_is_refused(self):
        run = self.p.start()
        for secret in ("AKIA" + "ABCDEFGHIJKLMNOP", "ghp_" + "a" * 36, "-----BEGIN RSA PRIVATE KEY-----",
                       "https://user:hunter22@db.example.com/x", "sk-" + "a" * 30):
            r = self.p.add(run, [finding(impact="the key is " + secret)])
            self.assertEqual(r.returncode, 1, secret)
            self.assertIn("secret", r.stderr)
            self.assertNotIn(secret, r.stderr + r.stdout)

    def test_same_defect_is_not_added_twice(self):
        run = self.p.start()
        self.p.add(run, [finding()])
        r = self.p.add(run, [finding(line=9)])
        self.assertIn("skipped 1", r.stdout)
        self.assertEqual(len(self.p.load(run)["findings"]), 1)

    def test_not_reviewed_is_kept(self):
        run = self.p.start()
        body = json.dumps({"findings": [], "notReviewed": ["vendor/: third-party code"]})
        self.assertEqual(self.p.run("add", run, stdin=body).returncode, 0)
        self.assertEqual(self.p.load(run)["notReviewed"], ["vendor/: third-party code"])

    def test_bad_input_and_unknown_run(self):
        run = self.p.start()
        self.assertEqual(self.p.run("add", run, stdin="not json").returncode, 1)
        self.assertEqual(self.p.run("add", run, stdin="").returncode, 1)
        self.assertEqual(self.p.run("add", "2000-01-01-1", stdin="[]").returncode, 1)
        self.assertEqual(self.p.run("add", "../../etc/passwd", stdin="[]").returncode, 1)


class TestVerify(Base):
    def setUp(self):
        super().setUp()
        self.run_id = self.p.start()
        self.p.add(self.run_id, [finding(), finding(title="Looks like SQL injection", category="injection",
                                                    file="src/q.js", severity="medium")])

    def test_confirmed_and_refuted(self):
        r = self.p.verify(self.run_id, [verdict("F1"), verdict("F2", "refuted", evidence="src/q.js:3",
                                                               reason="the value is a constant allowlist entry")])
        self.assertEqual(r.returncode, 0, r.stderr)
        d = self.p.load(self.run_id)
        self.assertEqual([f["status"] for f in d["findings"]], ["confirmed", "refuted"])
        self.assertEqual(d["verifier"], "independent")

    def test_verifier_can_change_the_severity(self):
        self.p.verify(self.run_id, [verdict("F1", severity="critical"), verdict("F2", "refuted")])
        f = self.p.load(self.run_id)["findings"][0]
        self.assertEqual((f["severity"], f["reportedSeverity"]), ("critical", "high"))

    def test_evidence_is_required_for_confirmed_and_refuted(self):
        r = self.p.verify(self.run_id, [verdict("F1", evidence="somewhere")])
        self.assertEqual(r.returncode, 1)
        self.assertIn("evidence", r.stderr)
        self.assertEqual(self.p.load(self.run_id)["findings"][0]["status"], "candidate")

    def test_unclear_needs_a_reason_only(self):
        r = self.p.verify(self.run_id, [verdict("F1", "unclear", evidence="", reason="the helper is in a dependency")])
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_unknown_ids_are_ignored_and_findings_stay_unchecked(self):
        r = self.p.verify(self.run_id, [verdict("F9"), verdict("F1")])
        self.assertEqual(r.returncode, 0)
        self.assertIn("F9", r.stderr)
        self.assertIn("still unchecked: F2", r.stdout)

    def test_bad_verifier_and_verdict(self):
        self.assertEqual(self.p.verify(self.run_id, [verdict("F1")], verifier="me").returncode, 1)
        self.assertEqual(self.p.verify(self.run_id, [verdict("F1", "maybe")]).returncode, 1)

    def test_same_session_is_recorded(self):
        self.p.verify(self.run_id, [verdict("F1"), verdict("F2", "refuted")], verifier="same-session")
        self.assertEqual(self.p.load(self.run_id)["verifier"], "same-session")
        out = self.p.run("gate", self.run_id).stdout
        self.assertIn("same session (not independent)", out)


class TestGate(Base):
    def gate(self, run, *flags):
        return self.p.run("gate", run, *flags)

    def test_no_review_is_incomplete(self):
        run = self.p.start()
        r = self.gate(run)
        self.assertEqual(r.returncode, 2)
        self.assertIn("INCOMPLETE", r.stdout)

    def test_clean_review_passes(self):
        run = self.p.start()
        self.p.add(run, [])
        r = self.gate(run)
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("PASSED", r.stdout)

    def test_unchecked_finding_is_incomplete(self):
        run = self.p.start()
        self.p.add(run, [finding()])
        r = self.gate(run)
        self.assertEqual(r.returncode, 2)
        self.assertIn("INCOMPLETE", r.stdout)
        self.assertIn("F1", r.stdout)

    def test_confirmed_high_blocks_until_fixed(self):
        run = self.p.start()
        self.p.add(run, [finding()])
        self.p.verify(run, [verdict("F1")])
        self.assertIn("BLOCKED", self.gate(run).stdout)
        self.assertEqual(self.p.run("set", run, "F1", '{"disposition":"fixed"}').returncode, 0)
        r = self.gate(run)
        self.assertEqual(r.returncode, 0, r.stdout)

    def test_confirmed_high_cannot_be_deferred_or_accepted(self):
        run = self.p.start()
        self.p.add(run, [finding()])
        self.p.verify(run, [verdict("F1")])
        for disp in ("deferred", "accepted"):
            r = self.p.run("set", run, "F1", json.dumps({"disposition": disp, "action": "later"}))
            self.assertEqual(r.returncode, 1, disp)
        self.assertIn("BLOCKED", self.gate(run).stdout)

    def test_unclear_high_may_be_accepted_with_a_reason(self):
        run = self.p.start()
        self.p.add(run, [finding()])
        self.p.verify(run, [verdict("F1", "unclear", evidence="", reason="the helper is in a dependency")])
        self.assertIn("BLOCKED", self.gate(run).stdout)
        self.assertEqual(self.p.run("set", run, "F1", '{"disposition":"accepted"}').returncode, 1)
        self.assertEqual(self.p.run("set", run, "F1", '{"disposition":"accepted","action":"vendor confirmed"}').returncode, 0)
        self.assertEqual(self.gate(run).returncode, 0)

    def test_refuted_finding_never_counts(self):
        run = self.p.start()
        self.p.add(run, [finding()])
        self.p.verify(run, [verdict("F1", "refuted")])
        r = self.gate(run)
        self.assertEqual(r.returncode, 0)
        self.assertIn("1 dropped as refuted", r.stdout)
        self.assertNotEqual(self.p.run("set", run, "F1", '{"disposition":"fixed"}').returncode, 0)

    def test_medium_needs_a_decision_then_passes_when_deferred(self):
        run = self.p.start()
        self.p.add(run, [finding(severity="medium")])
        self.p.verify(run, [verdict("F1")])
        r = self.gate(run)
        self.assertEqual(r.returncode, 2)
        self.assertIn("NEEDS DECISION", r.stdout)
        self.assertEqual(self.p.run("set", run, "F1", '{"disposition":"deferred"}').returncode, 1)
        self.assertEqual(self.p.run("set", run, "F1", '{"disposition":"deferred","action":"next sprint"}').returncode, 0)
        self.assertEqual(self.gate(run).returncode, 0)

    def test_severity_set_by_the_verifier_decides(self):
        run = self.p.start()
        self.p.add(run, [finding(severity="medium")])
        self.p.verify(run, [verdict("F1", severity="high")])
        self.assertIn("BLOCKED", self.gate(run).stdout)

    def test_json_output(self):
        run = self.p.start()
        self.p.add(run, [])
        data = json.loads(self.gate(run, "--json").stdout)
        self.assertEqual(data["result"], "PASSED")
        self.assertEqual(data["summary"]["confirmed"], 0)


class TestRecord(Base):
    def read_state(self):
        with open(os.path.join(self.p.dir, ".aqua", "state.json"), encoding="utf-8") as f:
            return f.read()

    def state(self, version=2):
        self.p.write(".aqua/state.json", json.dumps({"version": version, "language": "en", "features": {"queue": []}}))

    def test_record_writes_only_the_last_run_without_findings(self):
        self.state()
        run = self.p.start("--scope", "feature", "--label", "password-reset")
        self.p.add(run, [finding()])
        self.p.verify(run, [verdict("F1")])
        self.p.run("set", run, "F1", '{"disposition":"fixed"}')
        self.p.run("tool", run, "semgrep", "ran")
        r = self.p.run("gate", run, "--record")
        self.assertEqual(r.returncode, 0, r.stdout)
        text = self.read_state()
        state = json.loads(text)
        last = state["security"]["last"]
        self.assertEqual(last["result"], "passed")
        self.assertEqual(last["scope"], "password-reset")
        self.assertEqual(last["tools"], ["semgrep"])
        self.assertEqual(last["verifier"], "independent")
        for word in ("Math.random", "token", "F1", "predictable", "src/reset.js"):
            self.assertNotIn(word, text)
        self.assertEqual(list(state)[0], "version")

    def test_same_session_check_is_recorded_as_such(self):
        self.state()
        run = self.p.start()
        self.p.add(run, [finding(severity="low")])
        self.p.verify(run, [verdict("F1")], verifier="same-session")
        self.p.run("set", run, "F1", '{"disposition":"accepted","action":"internal tool"}')
        self.assertEqual(self.p.run("gate", run, "--record").returncode, 0)
        self.assertEqual(json.loads(self.read_state())["security"]["last"]["verifier"], "same-session")

    def test_nothing_recorded_when_the_gate_fails(self):
        self.state()
        run = self.p.start()
        self.p.add(run, [finding()])
        r = self.p.run("gate", run, "--record")
        self.assertEqual(r.returncode, 2)
        self.assertNotIn("security", json.loads(self.read_state()))

    def test_no_state_file_is_not_an_error(self):
        run = self.p.start()
        self.p.add(run, [])
        r = self.p.run("gate", run, "--record")
        self.assertEqual(r.returncode, 0)
        self.assertIn("nothing recorded", r.stdout)

    def test_v1_state_is_left_alone(self):
        self.state(version=1)
        run = self.p.start()
        self.p.add(run, [])
        self.p.run("gate", run, "--record")
        self.assertNotIn("security", json.loads(self.read_state()))


class TestCompare(Base):
    def test_new_still_present_and_gone(self):
        a = self.p.start()
        self.p.add(a, [finding(), finding(title="Open redirect", category="client-side", file="src/r.js")])
        self.p.verify(a, [verdict("F1"), verdict("F2")])
        b = self.p.start()
        self.p.add(b, [finding(line=40), finding(title="Missing rate limit", category="availability", file="src/l.js",
                                                  severity="low")])
        self.p.verify(b, [verdict("F1"), verdict("F2")])
        out = json.loads(self.p.run("compare", b, "--json").stdout)
        self.assertEqual(out["new"], ["F2"])
        self.assertEqual([x["id"] for x in out["stillPresent"]], ["F1"])
        self.assertEqual(out["notSeenAgain"], ["F2"])
        self.assertEqual(out["previous"], a)

    def test_refuted_findings_do_not_count_as_present(self):
        a = self.p.start()
        self.p.add(a, [finding()])
        self.p.verify(a, [verdict("F1", "refuted")])
        b = self.p.start()
        self.p.add(b, [])
        out = json.loads(self.p.run("compare", b, "--json").stdout)
        self.assertEqual(out["notSeenAgain"], [])

    def test_first_run_has_nothing_to_compare(self):
        a = self.p.start()
        r = self.p.run("compare", a)
        self.assertEqual(r.returncode, 1)
        self.assertIn("no earlier run", r.stderr)


class TestSarifAndTools(Base):
    def sarif(self, results):
        path = os.path.join(self.p.dir, "scan.sarif")
        with open(path, "w", encoding="utf-8") as f:
            json.dump({"runs": [{"results": results}]}, f)
        return path

    def result(self, rule="js.lang.eval", line=3, level="error", **extra):
        r = {"ruleId": rule, "level": level, "message": {"text": "eval of user input"},
             "locations": [{"physicalLocation": {"artifactLocation": {"uri": "src/a.js"}, "region": {"startLine": line}}}]}
        r.update(extra)
        return r

    def test_import_makes_candidates_that_still_need_the_check(self):
        run = self.p.start()
        path = self.sarif([self.result(), self.result(rule="x.y", line=9, level="warning")])
        r = self.p.run("import-sarif", run, path, "--tool", "semgrep")
        self.assertEqual(r.returncode, 0, r.stderr)
        d = self.p.load(run)
        self.assertEqual([(f["source"], f["status"], f["severity"]) for f in d["findings"]],
                         [("semgrep", "candidate", "high"), ("semgrep", "candidate", "medium")])
        self.assertIn("INCOMPLETE", self.p.run("gate", run).stdout)
        self.assertEqual(d["tools"][0]["name"], "semgrep")

    def test_security_severity_score_wins(self):
        run = self.p.start()
        path = self.sarif([self.result(properties={"security-severity": "9.8"})])
        self.p.run("import-sarif", run, path, "--tool", "semgrep")
        self.assertEqual(self.p.load(run)["findings"][0]["severity"], "critical")

    def test_results_without_a_place_are_skipped(self):
        run = self.p.start()
        path = self.sarif([{"ruleId": "x", "message": {"text": "m"}}])
        r = self.p.run("import-sarif", run, path, "--tool", "semgrep")
        self.assertEqual(r.returncode, 0)
        self.assertEqual(self.p.load(run)["findings"], [])

    def test_bad_sarif_file(self):
        run = self.p.start()
        self.assertEqual(self.p.run("import-sarif", run, os.path.join(self.p.dir, "none.sarif"), "--tool", "x").returncode, 1)

    def test_tool_status(self):
        run = self.p.start()
        self.assertEqual(self.p.run("tool", run, "strix", "declined", "needs a yes for its provider").returncode, 0)
        self.assertEqual(self.p.run("tool", run, "strix", "maybe").returncode, 1)
        self.p.add(run, [])
        out = self.p.run("gate", run).stdout
        self.assertIn("tool strix: declined", out)


class TestList(Base):
    def test_list_newest_first(self):
        self.assertIn("no runs", self.p.run("list").stdout)
        a, b = self.p.start(), self.p.start()
        self.p.add(b, [])
        lines = self.p.run("list").stdout.splitlines()
        self.assertTrue(lines[0].startswith(b) and "PASSED" in lines[0])
        self.assertTrue(lines[1].startswith(a) and "INCOMPLETE" in lines[1])

    def test_no_bytecode_left_behind(self):
        with tempfile.TemporaryDirectory() as copy:
            target = os.path.join(copy, "security-check.py")
            with open(SCRIPT, encoding="utf-8") as src, open(target, "w", encoding="utf-8") as dst:
                dst.write(src.read())
            env = {"PATH": os.environ["PATH"], "HOME": self.p.dir}
            subprocess.run([sys.executable, target, "start"], cwd=self.p.dir, capture_output=True, env=env, check=True)
            self.assertEqual(os.listdir(copy), ["security-check.py"])


if __name__ == "__main__":
    unittest.main()
