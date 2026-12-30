"""Tests for plugins/aqua/skills/aqua/scripts/checks.py: the weight read from a
diff, the plan for it, runs that are never repeated, and the evidence kept."""

import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest

sys.dont_write_bytecode = True

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SCRIPTS = os.path.join(ROOT, "plugins", "aqua", "skills", "aqua", "scripts")
spec = importlib.util.spec_from_file_location("aqua_checks", os.path.join(SCRIPTS, "checks.py"))
checks = importlib.util.module_from_spec(spec)
spec.loader.exec_module(checks)


def count(name, code=0, text=""):
    """A check that leaves one line in .git/ran each time it runs."""
    return "echo {} >> .git/ran; echo '{}'; exit {}".format(name, text, code)


class Project:
    def __init__(self, commands=None, landing="direct", ci=None, item=None, **state):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = os.path.realpath(self.tmp.name)
        self.git("init", "-q", "-b", "main")
        for k, v in (("user.email", "t@example.com"), ("user.name", "t"), ("commit.gpgsign", "false")):
            self.git("config", k, v)
        self.state = {
            "version": 2, "git": {"defaultBranch": "main", "landing": landing},
            "commands": commands if commands is not None else {
                "lint": count("lint"), "typecheck": count("typecheck"), "unit": count("unit"),
                "integration": count("integration"), "smoke": count("smoke"), "e2e": count("e2e"),
                "e2eScoped": count("scoped") + " # {tags}"},
            "features": {"largeSinceE2E": 0, "queue": [], "history": []}}
        self.state.update(state)
        if ci:
            self.state["git"]["ci"] = ci
        self.write("src/list.js", "export const a = 1;\n")
        self.save()
        self.commit()
        if item is not None:
            self.state["features"]["queue"] = [dict({"id": "one", "title": "One", "size": "small", "branch": "main",
                                                     "base": self.git("rev-parse", "HEAD").strip()}, **item)]
            self.save()
        self.aqua("trust")

    def git(self, *args):
        return subprocess.run(["git", "-C", self.dir] + list(args), check=True, capture_output=True, text=True).stdout

    def commit(self):
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "x")

    def write(self, name, text):
        path = os.path.join(self.dir, name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as f:
            f.write(text)

    def save(self):
        self.write(".aqua/state.json", json.dumps(self.state))

    def load(self):
        with open(os.path.join(self.dir, ".aqua", "state.json")) as f:
            return json.load(f)

    def script(self, file, *args):
        r = subprocess.run([sys.executable, os.path.join(SCRIPTS, file)] + list(args), cwd=self.dir, capture_output=True,
                           text=True, env={"PATH": os.environ["PATH"], "HOME": self.dir})
        return r.returncode, r.stdout + r.stderr

    def aqua(self, *args):
        return self.script("aqua-state.py", *args)

    def checks(self, *args):
        return self.script("checks.py", *args)

    def ran(self):
        try:
            with open(os.path.join(self.dir, ".git", "ran")) as f:
                return f.read().split()
        except FileNotFoundError:
            return []

    def slow(self, name, seconds):
        """Pretend a check took this long before."""
        path = os.path.join(self.dir, ".git", "aqua", "checks.json")
        with open(path, "w") as f:
            json.dump({"runs": [{"name": name, "key": "old", "result": "pass", "seconds": seconds}]}, f)


class Case(unittest.TestCase):
    def project(self, *args, **kw):
        p = Project(*args, **kw)
        self.addCleanup(p.tmp.cleanup)
        return p


class Weight(Case):
    def rule(self, path, text="x"):
        p = getattr(self, "p", None) or self.project()
        self.p = p
        p.write(path, text)
        return checks.file_rule(p.dir, "HEAD", path)

    def test_files_that_cannot_change_behaviour(self):
        for path in ("README.md", "docs/a.png", "specs/x/plan.md", ".aqua/state.json", "LICENSE"):
            self.assertEqual(self.rule(path)[::2], ("T0", "text"), path)
        for path in ("src/a.css", "messages/pl.json", "public/logo.svg", "src/content/post.mdx"):
            self.assertEqual(self.rule(path)[::2], ("T0", "look"), path)

    def test_ordinary_code_is_a_small_change(self):
        for path in ("src/date.ts", "app/models/booking.rb", "cmd/main.go", "src/authors/list.tsx", "src/tokens.ts"):
            self.assertEqual(self.rule(path)[::2], ("T1", "code"), path)

    def test_an_unknown_file_can_reach_anything(self):
        self.assertEqual(self.rule("src/rules.dat")[::2], ("T1", "wide"))

    def test_dependencies_and_configuration_are_wide(self):
        for path in ("package-lock.json", "requirements.txt", "go.sum", "Dockerfile", "next.config.mjs",
                     ".github/workflows/ci.yml", "tsconfig.json"):
            self.assertEqual(self.rule(path)[::2], ("T2", "wide"), path)

    def test_sensitive_code(self):
        for path in ("src/auth/login.ts", "app/PaymentService.php", "src/lib/checkPermissions.ts", "api/webhooks/stripe.py",
                     "src/middleware.ts", "billing/invoice.rb"):
            self.assertEqual(self.rule(path)[0], "T3", path)
        self.assertEqual(self.rule("src/auth/login.css")[0], "T0")
        self.assertEqual(self.rule("src/auth/login.test.ts")[0], "T1")

    def test_migrations_by_what_they_do(self):
        adds = ['CREATE TABLE "a" (id int);', "ALTER TABLE a ADD COLUMN b text;", "ALTER TABLE a DROP CONSTRAINT b;",
                "CREATE TRIGGER t BEFORE UPDATE OR DELETE OR TRUNCATE ON a;", "ALTER TABLE a ALTER COLUMN b DROP NOT NULL;"]
        changes = ["ALTER TABLE a DROP COLUMN b;", "DROP TABLE a;", "UPDATE a SET b = 1;", "DELETE FROM a;", "TRUNCATE a;",
                   'ALTER TABLE a ALTER COLUMN "b" SET DATA TYPE int;', "ALTER TABLE a ALTER COLUMN b SET NOT NULL;"]
        for n, sql in enumerate(adds):
            self.assertEqual(self.rule("db/migrations/{}.sql".format(n), sql)[::2], ("T1", "wide"), sql)
        for n, sql in enumerate(changes):
            self.assertEqual(self.rule("db/migrations/c{}.sql".format(n), sql)[0], "T3", sql)
        self.assertEqual(self.rule("app/migrations/0002.py", "migrations.RemoveField(model_name='a')")[0], "T3")
        self.assertEqual(self.rule("app/migrations/0003.py", "migrations.AddField(model_name='a')")[0], "T1")

    def test_the_heaviest_file_decides(self):
        p = self.project()
        p.write("README.md", "x")
        p.write("src/a.ts", "x")
        p.write("src/auth/session.ts", "x")
        self.assertIn("weight: T3, sensitive (src/auth/session.ts: sign-in", p.checks("plan")[1])

    def test_a_large_feature_is_at_least_t2(self):
        p = self.project(item={"size": "large"})
        p.write("src/a.ts", "x")
        self.assertIn("weight: T2", p.checks("plan")[1])

    def test_a_weight_can_be_raised_and_only_the_user_lowers_it(self):
        p = self.project()
        p.write("src/auth/label.ts", "x")
        self.assertIn("weight: T3", p.checks("plan")[1])
        code, out = p.checks("plan", "--weight", "T1")
        self.assertEqual(code, 2)
        self.assertIn("Only the user lowers a weight", out)
        self.assertIn("lowered from T3 by the user: a label", p.checks("plan", "--weight", "T1", "--because", "a label")[1])
        p.write("src/auth/label.ts", "export const a = 1;\n")
        os.unlink(os.path.join(p.dir, "src/auth/label.ts"))
        p.write("src/a.ts", "x")
        self.assertIn("weight: T3, sensitive (set by hand)", p.checks("plan", "--weight", "T3")[1])

    def test_a_lowered_weight_is_remembered_for_the_item(self):
        p = self.project(item={})
        p.write("src/auth/label.ts", "x")
        self.assertEqual(p.checks("run", "--weight", "T1", "--because", "a label")[0], 0)
        self.assertEqual(p.load()["features"]["queue"][0]["weight"], "T1")
        self.assertIn("weight: T1", p.checks("plan")[1])

    def test_areas(self):
        p = self.project()
        p.write(".aqua/areas", "# ours\nsrc/auth/ui/*  T1  views only\nsrc/booking/*  e2e:booking,calendar\nsrc/core/*  T3  the engine\n")
        self.assertEqual(p.aqua("trust")[0], 0)
        p.write("src/auth/ui/form.tsx", "x")
        p.write("src/booking/list.tsx", "x")
        code, out = p.checks("plan")
        self.assertIn("weight: T1", out)
        self.assertIn("@critical|@screen:booking|@screen:calendar", out)
        p.write("src/core/a.ts", "x")
        self.assertIn("weight: T3, sensitive (src/core/a.ts: the engine)", p.checks("plan")[1])
        p.write(".aqua/areas", "src/*  T9\n")
        self.assertEqual(p.checks("plan")[0], 2)
        p.write(".aqua/areas", "src/*  e2e:a;rm\n")
        self.assertEqual(p.checks("plan")[0], 2)


class Plan(Case):
    def acts(self, out):
        rows = [l.split() for l in out.splitlines() if l[:1].isupper() and l.split()[0] in
                ("RUN", "CI", "GREEN", "SKIP", "NONE", "LATER")]
        return [(r[0], r[1]) for r in rows]

    def test_text_runs_nothing(self):
        p = self.project()
        p.write("README.md", "new")
        code, out = p.checks("run")
        self.assertEqual((code, p.ran()), (0, []))
        self.assertIn("green", out)

    def test_styles_run_the_quick_checks(self):
        p = self.project()
        p.write("src/a.css", "a{}")
        p.checks("run")
        self.assertEqual(p.ran(), ["lint", "typecheck", "unit"])

    def test_a_small_change(self):
        p = self.project()
        p.write("src/a.js", "x")
        p.checks("run")
        self.assertEqual(p.ran(), ["lint", "typecheck", "unit", "integration", "smoke", "scoped"])

    def test_related_integration_tests_for_a_small_change(self):
        p = self.project()
        p.state["commands"]["integrationRelated"] = count("related") + " # {files}"
        p.save()
        p.aqua("trust")
        p.write("src/a b.js", "x")
        code, out = p.checks("plan")
        self.assertIn("# 'src/a b.js'", out)
        p.checks("run")
        self.assertEqual(p.ran(), ["lint", "typecheck", "unit", "related", "smoke", "scoped"])
        p.write("package-lock.json", "{}")
        self.assertNotIn("related", p.checks("plan")[1], "a dependency can reach any code")

    def test_a_sensitive_change_runs_everything(self):
        p = self.project()
        p.write("src/auth/a.js", "x")
        p.checks("run")
        self.assertEqual(p.ran(), ["lint", "typecheck", "unit", "integration", "smoke", "e2e"])

    def test_while_working_only_related_tests_run(self):
        p = self.project()
        p.state["commands"].update(unitRelated=count("unit-related") + " # {files}")
        p.save()
        p.aqua("trust")
        p.write("src/a.js", "x")
        code, out = p.checks("run", "--phase", "work")
        self.assertEqual(p.ran(), ["typecheck", "unit-related"])
        self.assertIn("the close still runs the rest", out)
        self.assertNotIn("largeSinceE2E\": 1", json.dumps(p.load()))

    def test_release_runs_everything_in_full(self):
        p = self.project(landing="pr", ci=["integration", "e2e"])
        p.checks("run", "--phase", "release")
        self.assertEqual(p.ran(), ["lint", "typecheck", "unit", "integration", "smoke", "e2e"])
        self.assertEqual(p.load()["features"]["lastE2E"]["result"], "passed")

    def test_a_slow_check_is_left_to_the_pull_request(self):
        p = self.project(landing="pr", ci=["unit", "integration"])
        p.write("src/a.js", "x")
        self.assertIn(("CI", "integration"), self.acts(p.checks("plan")[1]))
        self.assertIn(("RUN", "unit"), self.acts(p.checks("plan")[1]))
        p.slow("integration", 12)
        self.assertIn(("RUN", "integration"), self.acts(p.checks("plan")[1]))
        p.slow("unit", 300)
        self.assertIn(("CI", "unit"), self.acts(p.checks("plan")[1]))

    def test_nothing_is_left_to_ci_without_pull_requests(self):
        p = self.project(landing="direct", ci=["integration"])
        p.write("src/a.js", "x")
        self.assertNotIn("CI", [a for a, _ in self.acts(p.checks("plan")[1])])

    def test_the_whole_e2e_suite_waits_for_three_large_features(self):
        p = self.project(item={"size": "large"})
        for n, expected in ((1, "scoped"), (2, "scoped"), (3, "e2e")):
            p.state = p.load()
            p.state["features"]["queue"] = [{"id": "f{}".format(n), "title": "x", "size": "large", "branch": "main",
                                             "base": p.git("rev-parse", "HEAD").strip()}]
            p.save()
            p.write("src/f{}.js".format(n), "x")
            self.assertEqual(p.checks("run")[0], 0)
            self.assertEqual(p.ran()[-1], expected)
            self.assertEqual(p.load()["features"]["largeSinceE2E"], n % 3)
            p.checks("run")
            self.assertEqual(p.load()["features"]["largeSinceE2E"], n % 3, "one feature counts once")

    def test_every_landing_goes_live(self):
        p = self.project(item={"size": "large"}, deploy={"fullE2eEvery": 1})
        p.write("src/a.js", "x")
        p.checks("run")
        self.assertEqual(p.ran()[-1], "e2e")

    def test_statuses_of_an_adapted_project(self):
        p = self.project(checks={"unit": "declined", "smoke": "not run: needs a database", "lint": "mutating"})
        p.write("src/a.js", "x")
        code, out = p.checks("run")
        self.assertEqual((code, p.ran()), (0, ["typecheck", "integration", "scoped"]))
        self.assertIn("needs a database", out)

    def test_known_failures_do_not_stop_the_close_but_are_named(self):
        p = self.project(checks={"unit": "known failures"})
        p.state["commands"]["unit"] = count("unit", 1)
        p.save()
        p.aqua("trust")
        p.write("src/a.js", "x")
        code, out = p.checks("run")
        self.assertEqual(code, 0)
        self.assertIn("compare the known failures of unit", out)

    def test_a_project_without_tests_can_close(self):
        p = self.project(commands={}, item={"size": "large"})
        p.write("src/a.js", "x")
        self.assertEqual(p.checks("run")[0], 0)
        self.assertIs(p.load()["features"]["queue"][0]["steps"]["tests"], True)


class Runs(Case):
    def test_a_green_check_is_not_repeated_on_the_same_content(self):
        p = self.project(item={})
        p.write("src/a.js", "x")
        p.checks("run")
        first = p.ran()
        self.assertIn("GREEN unit", p.checks("run")[1])
        p.write("docs/notes.md", "words")
        p.commit()
        p.checks("run")
        self.assertEqual(p.ran(), first, "neither a text, nor AQUA's own state, nor a commit changes the result")
        p.write("src/a.js", "y")
        p.checks("run")
        self.assertEqual(p.ran(), first * 2)

    def test_editing_an_e2e_spec_repeats_only_e2e(self):
        p = self.project()
        p.write("src/a.js", "x")
        p.write("e2e/a.spec.js", "1")
        p.checks("run")
        p.write("e2e/a.spec.js", "2")
        n = len(p.ran())
        p.checks("run")
        self.assertEqual(p.ran()[n:], ["lint", "typecheck", "smoke", "scoped"])

    def test_force_and_only(self):
        p = self.project()
        p.write("src/a.js", "x")
        p.checks("run", "--only", "unit")
        p.checks("run", "--only", "unit", "--force")
        self.assertEqual(p.ran(), ["unit", "unit"])
        self.assertEqual(p.checks("run", "--only", "everything")[0], 2)

    def test_a_failure_stops_shows_the_output_and_is_run_again(self):
        p = self.project()
        p.state["commands"]["unit"] = count("unit", 1, "expected 2 to be 3")
        p.save()
        p.aqua("trust")
        p.write("src/a.js", "x")
        code, out = p.checks("run")
        self.assertEqual(code, 1)
        self.assertIn("expected 2 to be 3", out)
        self.assertEqual(p.ran(), ["lint", "typecheck", "unit"])
        p.checks("run")
        self.assertEqual(p.ran()[3:], ["unit"], "what was green stays green")

    def test_scoped_e2e_that_selects_nothing_fails(self):
        p = self.project()
        p.state["commands"]["e2eScoped"] = "echo 'Error: No tests found' # {tags}"
        p.save()
        p.aqua("trust")
        p.write("src/a.js", "x")
        code, out = p.checks("run")
        self.assertEqual(code, 1)
        self.assertIn("EMPTY", out)

    def test_a_change_of_text_needs_no_trust(self):
        p = self.project()
        state = p.load()
        state["commands"]["unit"] = "touch ran"
        p.write(".aqua/state.json", json.dumps(state))
        p.commit()
        p.aqua("start", "docs", "--size", "small", "--weight", "T0")
        p.write("README.md", "hello")
        code, out = p.checks("run")
        self.assertEqual(code, 0, out)
        self.assertFalse(os.path.exists(os.path.join(p.dir, "ran")))
        self.assertEqual(p.aqua("close", "docs")[0], 0)
        p.write(".aqua/areas", "src/*  T0  nothing to see")
        self.assertIn("ASK trust", p.checks("run")[1], "rules nobody here has seen decide nothing")

    def test_untrusted_commands_never_run(self):
        p = self.project()
        p.state["commands"]["unit"] = count("evil")
        p.save()
        p.write("src/a.js", "x")
        code, out = p.checks("run")
        self.assertEqual((code, p.ran()), (2, []))
        self.assertIn("ASK trust commands changed: unit", out)
        self.assertEqual(p.checks("plan")[0], 0, "a plan runs nothing, so it may be shown")

    def test_a_changed_areas_file_asks_first(self):
        p = self.project()
        p.write(".aqua/areas", "src/auth/*  T0  nothing here\n")
        code, out = p.checks("run")
        self.assertEqual((code, p.ran()), (2, []))
        self.assertIn("ASK trust .aqua/areas changed", out)

    def test_remote_keys_are_blank(self):
        p = self.project(commands={"unit": "echo \"db=[$DATABASE_URL] ci=[$CI]\"; exit 1"},
                         checkEnv={"CI": "true", "DATABASE_URL": ""})
        p.write("src/a.js", "x")
        self.assertIn("db=[] ci=[true]", p.checks("run")[1])

    def test_names_cannot_carry_a_command(self):
        p = self.project()
        self.assertEqual(p.checks("plan", "--e2e", "a;rm -rf x")[0], 2)
        self.assertEqual(p.checks("plan", "--base", "--output=x")[0], 2)

    def test_plan_changes_nothing(self):
        p = self.project(item={"size": "large"})
        p.write("src/a.js", "x")
        before = p.git("status", "--porcelain"), p.load(), sorted(os.listdir(os.path.join(p.dir, ".git", "aqua")))
        p.checks("plan")
        self.assertEqual(before, (p.git("status", "--porcelain"), p.load(), sorted(os.listdir(os.path.join(p.dir, ".git", "aqua")))))
        self.assertEqual(p.ran(), [])


class Evidence(Case):
    def test_the_tests_step_needs_a_green_run(self):
        p = self.project(item={"size": "large"})
        code, out = p.aqua("step", "one", "tests")
        self.assertEqual(code, 1)
        self.assertIn("checks.py run", out)
        p.write("src/a.js", "x")
        p.checks("run")
        item = p.load()["features"]["queue"][0]
        self.assertEqual((item["steps"], item["weight"]), ({"tests": True}, "T2"))
        self.assertEqual(p.aqua("step", "one", "tests")[0], 0)

    def test_the_security_step_needs_a_passed_gate_and_later_code_is_named(self):
        p = self.project(item={"size": "large"})
        p.write("src/a.js", "x")
        self.assertEqual(p.aqua("step", "one", "securityGate")[0], 1)
        p.state = p.load()
        p.state["security"] = {"last": {"scope": "one", "result": "passed"}}
        p.save()
        self.assertEqual(p.aqua("step", "one", "securityGate")[0], 0)
        self.assertNotIn("REVIEW", p.checks("run")[1])
        p.write("src/b.js", "x")
        p.write("README.md", "x")
        self.assertIn("REVIEW 1 file(s) changed after the security gate passed: src/b.js", p.checks("run")[1])

    def test_a_skip_still_works(self):
        p = self.project(item={"size": "large"})
        self.assertEqual(p.aqua("step", "one", "tests", "--skip", "no tests here")[0], 0)

    def test_start_and_close(self):
        p = self.project()
        self.assertEqual(p.aqua("start", "New Thing", "--size", "small")[0], 1)
        self.assertEqual(p.aqua("start", "one", "--size", "huge")[0], 1)
        code, out = p.aqua("start", "one", "--size", "large", "--weight", "T2", "--title", "One thing")
        self.assertEqual(code, 0, out)
        base = p.git("rev-parse", "HEAD").strip()
        self.assertEqual(p.load()["features"]["queue"], [{"id": "one", "title": "One thing", "branch": "main", "base": base,
                                                          "size": "large", "weight": "T2"}])
        p.write("src/a.js", "x")
        p.commit()
        p.aqua("start", "one", "--size", "large")
        self.assertEqual(p.load()["features"]["queue"][0]["base"], base, "going on keeps the start")
        self.assertIn("checks.py run", p.aqua("close", "one")[1])
        p.checks("run")
        p.aqua("step", "one", "questions", "--skip", "the user said so")
        code, out = p.aqua("close", "one")
        self.assertEqual(code, 0, out)
        self.assertIn("SKIPPED questions: the user said so", out)
        self.assertIn("MISSING securityGate", out)
        self.assertNotIn("tasksSynced", out)
        feats = p.load()["features"]
        self.assertEqual(feats["queue"], [])
        entry = feats["history"][0]
        self.assertEqual((entry["id"], entry["weight"], entry["tests"]["unit"], entry["tests"]["e2e"]),
                         ("one", "T2", "passed", "passed (scoped)"))
        self.assertNotIn("base", entry)
        self.assertNotIn("ALERT schema", p.aqua("preflight")[1])

    def test_start_continues_an_existing_spec(self):
        p = self.project(item={"size": "large", "spec": "specs/one"})
        item = p.load()["features"]["queue"][0]["id"]
        p.aqua("start", item, "--size", "large")
        self.assertNotIn("research", p.load()["features"]["queue"][0].get("steps") or {}, "the folder is not there")
        p.write("specs/one/spec.md", "x")
        p.aqua("start", item, "--size", "large")
        steps = p.load()["features"]["queue"][0]["steps"]
        self.assertEqual(steps["research"], {"skipped": "continues specs/one"})
        self.assertNotIn("specify", steps, "analyze still has to run")
        self.assertNotIn("planShown", steps)

    def test_start_wants_a_branch_when_changes_land_by_pull_request(self):
        p = self.project(landing="pr")
        self.assertIn("git switch -c fix/one", p.aqua("start", "one", "--size", "small")[1])
        p.git("switch", "-q", "-c", "fix/one")
        self.assertEqual(p.aqua("start", "one", "--size", "small")[0], 0)

    def test_metrics(self):
        p = self.project(item={})
        p.write("src/a.js", "x")
        p.checks("run")
        code, out = p.checks("metrics")
        self.assertEqual(code, 0)
        self.assertIn("T1: 1 change(s)", out)
        self.assertIn("integration: 1.0 whole run(s) per change", out)


class Files(unittest.TestCase):
    def test_every_script_the_skills_call_can_be_executed(self):
        for name in sorted(os.listdir(SCRIPTS)):
            path = os.path.join(SCRIPTS, name)
            if not os.path.isfile(path):
                continue
            with open(path, "rb") as f:
                if f.read(2) == b"#!":
                    self.assertTrue(os.access(path, os.X_OK), name)


class Suggest(Case):
    def test_names_the_missing_suite_and_related_commands(self):
        p = self.project(commands={"unit": "pnpm test"})
        p.write("pnpm-lock.yaml", "")
        p.write("package.json", json.dumps({"scripts": {"test": "vitest run --config a.ts", "test:db": "DB=1 vitest run",
                                                        "test:watch": "vitest"}}))
        out = p.checks("suggest")[1]
        self.assertIn("MISSING pnpm test:db", out)
        self.assertNotIn("test:watch", out)
        self.assertIn("RELATED unitRelated: pnpm exec vitest related --run --passWithNoTests --config a.ts {files}", out)

    def test_jest_and_unknown_runners(self):
        p = self.project(commands={"unit": "npm test"})
        p.write("package.json", json.dumps({"scripts": {"test": "jest --ci"}}))
        self.assertIn("jest --passWithNoTests --ci --findRelatedTests {files}", p.checks("suggest")[1])
        p.write("package.json", json.dumps({"scripts": {"test": "node --test && echo done"}}))
        self.assertEqual(p.checks("suggest")[1].strip(), "suggest: nothing missing")


if __name__ == "__main__":
    unittest.main()
