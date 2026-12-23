"""Tests for plugins/aqua/skills/aqua/scripts/structure-guard.py (the project's
structure hooks) and the generators and baseline rule of structure-check.py."""

import json
import os
import subprocess
import sys
import tempfile
import unittest

sys.dont_write_bytecode = True

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SCRIPTS = os.path.join(ROOT, "plugins", "aqua", "skills", "aqua", "scripts")
GUARD = os.path.join(SCRIPTS, "structure-guard.py")
CHECK = os.path.join(SCRIPTS, "structure-check.py")


def manifest(**over):
    m = {
        "version": 1, "profile": "feature", "mode": "warn",
        "roots": [{
            "path": "src", "entry": ["app"], "features": "features/*", "featureEntry": ["index.ts"],
            "shared": ["shared"], "platform": ["platform"],
            "allowedTopLevel": ["app", "features", "shared", "platform"], "crossFeature": [],
        }],
    }
    m.update(over)
    return m


class Project:
    def __init__(self, m=None):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = os.path.realpath(self.tmp.name)
        subprocess.run(["git", "init", "-q", self.dir], check=True)
        if m is not None:
            self.write(".aqua/structure.json", json.dumps(m))

    def write(self, rel, text="x\n"):
        path = os.path.join(self.dir, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)

    def env(self):
        return {"PATH": os.environ["PATH"], "HOME": self.dir, "CLAUDE_PROJECT_DIR": self.dir}

    def hook(self, word, event, script=GUARD):
        event = dict(event, cwd=self.dir)
        return subprocess.run([sys.executable, script, word], input=json.dumps(event), cwd=self.dir,
                              capture_output=True, text=True, env=self.env())

    def run(self, script, *args):
        return subprocess.run([sys.executable, script] + list(args), cwd=self.dir, capture_output=True,
                              text=True, env=self.env())

    def close(self):
        self.tmp.cleanup()


def edit(project, rel, tool="Write"):
    return {"tool_name": tool, "tool_input": {"file_path": os.path.join(project.dir, rel)}}


class Base(unittest.TestCase):
    def project(self, m="default"):
        p = Project(manifest() if m == "default" else m)
        self.addCleanup(p.close)
        return p


class Pre(Base):
    def test_protected_files_are_blocked_until_the_user_allows(self):
        p = self.project()
        for rel in (".aqua/structure.json", "eslint.config.mjs", "web/eslint.config.js", ".importlinter", "tach.toml",
                    ".aqua/hooks/structure-check.py", ".aqua/structure-baseline.json"):
            if rel != ".aqua/structure.json":
                p.write(rel)
            r = p.hook("pre", edit(p, rel, "Edit"))
            self.assertEqual(r.returncode, 2, (rel, r.stderr))
            self.assertIn("ask the user", r.stderr)
        r = p.run(GUARD, "allow", "5")
        self.assertEqual(r.returncode, 0, r.stderr)
        for rel in (".aqua/structure.json", "eslint.config.mjs"):
            self.assertEqual(p.hook("pre", edit(p, rel, "Edit")).returncode, 0)
        p.run(GUARD, "revoke")
        self.assertEqual(p.hook("pre", edit(p, "eslint.config.mjs", "Edit")).returncode, 2)

    def test_an_expired_allowance_does_not_count(self):
        p = self.project()
        p.write("eslint.config.mjs")
        mark = os.path.join(p.dir, ".git", "aqua", "structure-allow")
        os.makedirs(os.path.dirname(mark), exist_ok=True)
        with open(mark, "w") as f:
            json.dump({"until": 1}, f)
        self.assertEqual(p.hook("pre", edit(p, "eslint.config.mjs", "Edit")).returncode, 2)

    def test_creating_a_protected_file_for_the_first_time_is_allowed(self):
        p = self.project()
        self.assertEqual(p.hook("pre", edit(p, "eslint.config.mjs")).returncode, 0)
        self.assertEqual(p.hook("pre", edit(p, ".aqua/structure-baseline.json")).returncode, 0)

    def test_extra_protected_paths_from_the_manifest(self):
        p = self.project(manifest(protect=["tests/arch/**"]))
        p.write("tests/arch/ArchTest.java")
        self.assertEqual(p.hook("pre", edit(p, "tests/arch/ArchTest.java", "Edit")).returncode, 2)

    def test_an_agent_cannot_allow_itself(self):
        p = self.project()
        for cmd in ("python3 .aqua/hooks/structure-guard.py allow", "python3 .aqua/hooks/structure-guard.py allow 240",
                    "echo '{}' > .git/aqua/structure-allow", "python3 .aqua/hooks/structure-check.py baseline --force",
                    "cd x && python3 \"$f/structure-guard.py\" revoke"):
            r = p.hook("pre", {"tool_name": "Bash", "tool_input": {"command": cmd}})
            self.assertEqual(r.returncode, 2, cmd)
            self.assertIn("only the user", r.stderr)
        for cmd in ("npm test", "git status", "python3 .aqua/hooks/structure-check.py full"):
            self.assertEqual(p.hook("pre", {"tool_name": "Bash", "tool_input": {"command": cmd}}).returncode, 0, cmd)

    def test_block_mode_stops_a_new_file_outside_the_zones_but_warn_does_not(self):
        warn = self.project()
        self.assertEqual(warn.hook("pre", edit(warn, "src/lib/a.ts")).returncode, 0)
        block = self.project(manifest(mode="block"))
        r = block.hook("pre", edit(block, "src/lib/a.ts"))
        self.assertEqual(r.returncode, 2)
        self.assertIn("R1 src/lib/a.ts", r.stderr)
        self.assertEqual(block.hook("pre", edit(block, "src/features/cart/index.ts")).returncode, 0)
        block.write("src/lib/old.ts")
        self.assertEqual(block.hook("pre", edit(block, "src/lib/old.ts", "Edit")).returncode, 0)

    def test_the_baseline_lets_known_paths_through_in_block_mode(self):
        p = self.project(manifest(mode="block"))
        p.write(".aqua/structure-baseline.json", json.dumps({"version": 1, "violations": [{"rule": "R1", "path": "src/lib/a.ts"}]}))
        self.assertEqual(p.hook("pre", edit(p, "src/lib/a.ts")).returncode, 0)

    def test_does_nothing_without_a_manifest_or_with_a_broken_one(self):
        p = self.project(None)
        self.assertEqual((p.hook("pre", edit(p, "eslint.config.mjs")).returncode,
                          p.hook("post", edit(p, "src/lib/a.ts")).returncode,
                          p.hook("stop", {}).returncode), (0, 0, 0))
        p.write(".aqua/structure.json", "{ nope")
        self.assertEqual(p.hook("pre", edit(p, ".aqua/structure.json")).returncode, 0)
        r = subprocess.run([sys.executable, GUARD, "pre"], input="not json", capture_output=True, text=True,
                           cwd=p.dir, env=p.env())
        self.assertEqual(r.returncode, 0)

    def test_files_outside_the_project_and_other_tools_pass(self):
        p = self.project()
        self.assertEqual(p.hook("pre", {"tool_name": "Write", "tool_input": {"file_path": "/etc/hosts"}}).returncode, 0)
        self.assertEqual(p.hook("pre", {"tool_name": "Read", "tool_input": {"file_path": ".aqua/structure.json"}}).returncode, 0)


class PostAndStop(Base):
    def test_post_returns_violations_for_the_agent_to_fix(self):
        p = self.project()
        p.write("src/lib/a.ts")
        r = p.hook("post", edit(p, "src/lib/a.ts"))
        self.assertEqual(r.returncode, 0)
        out = json.loads(r.stdout)
        self.assertEqual(out["decision"], "block")
        self.assertIn("R1 src/lib/a.ts", out["reason"])

    def test_post_is_silent_for_clean_baselined_and_missing_files(self):
        p = self.project()
        p.write("src/features/cart/index.ts")
        self.assertEqual(p.hook("post", edit(p, "src/features/cart/index.ts")).stdout, "")
        self.assertEqual(p.hook("post", edit(p, "src/lib/gone.ts")).stdout, "")
        p.write("src/lib/a.ts")
        p.write(".aqua/structure-baseline.json", json.dumps({"version": 1, "violations": [{"rule": "R1", "path": "src/lib/a.ts"}]}))
        self.assertEqual(p.hook("post", edit(p, "src/lib/a.ts")).stdout, "")

    def test_stop_blocks_once_in_block_mode_only(self):
        p = self.project(manifest(mode="block"))
        p.write("src/lib/a.ts")
        out = json.loads(p.hook("stop", {}).stdout)
        self.assertEqual(out["decision"], "block")
        self.assertIn("1 violation(s)", out["reason"])
        self.assertEqual(p.hook("stop", {"stop_hook_active": True}).stdout, "")
        warn = self.project()
        warn.write("src/lib/a.ts")
        self.assertEqual(warn.hook("stop", {}).stdout, "")

    def test_stop_is_quiet_when_clean(self):
        p = self.project(manifest(mode="block"))
        p.write("src/features/cart/index.ts")
        self.assertEqual(p.hook("stop", {}).stdout, "")


class Install(Base):
    def test_install_copies_the_scripts_and_merges_the_hooks_keeping_other_keys(self):
        p = self.project()
        p.write(".claude/settings.json", json.dumps({
            "permissions": {"allow": ["Bash(npm test)"]},
            "hooks": {"PreToolUse": [{"matcher": "Bash", "hooks": [{"type": "command", "command": "echo mine"}]}]}}))
        r = p.run(GUARD, "install")
        self.assertEqual(r.returncode, 0, r.stderr)
        for name in ("structure-guard.py", "structure-check.py"):
            self.assertTrue(os.access(os.path.join(p.dir, ".aqua", "hooks", name), os.X_OK))
        with open(os.path.join(p.dir, ".claude", "settings.json")) as f:
            s = json.load(f)
        self.assertEqual(s["permissions"], {"allow": ["Bash(npm test)"]})
        pre = s["hooks"]["PreToolUse"]
        self.assertEqual(pre[0]["hooks"][0]["command"], "echo mine")
        self.assertIn("Bash", pre[1]["matcher"])
        self.assertIn("Edit", s["hooks"]["PostToolUse"][0]["matcher"])
        self.assertEqual(len(s["hooks"]["Stop"]), 1)
        again = p.run(GUARD, "install")
        self.assertEqual(again.returncode, 0)
        with open(os.path.join(p.dir, ".claude", "settings.json")) as f:
            self.assertEqual(json.load(f), s)

    def test_the_installed_hook_command_fails_open_without_the_script(self):
        p = self.project()
        p.run(GUARD, "install")
        with open(os.path.join(p.dir, ".claude", "settings.json")) as f:
            command = json.load(f)["hooks"]["PreToolUse"][0]["hooks"][0]["command"]
        os.remove(os.path.join(p.dir, ".aqua", "hooks", "structure-guard.py"))
        r = subprocess.run(["sh", "-c", command], input="{}", capture_output=True, text=True, cwd=p.dir, env=p.env())
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_the_installed_hook_blocks_through_its_command(self):
        p = self.project()
        p.write("eslint.config.mjs")
        p.run(GUARD, "install")
        with open(os.path.join(p.dir, ".claude", "settings.json")) as f:
            command = json.load(f)["hooks"]["PreToolUse"][0]["hooks"][0]["command"]
        sub = os.path.join(p.dir, "src")
        os.makedirs(sub)
        r = subprocess.run(["sh", "-c", command], input=json.dumps(dict(edit(p, "eslint.config.mjs", "Edit"), cwd=sub)),
                           capture_output=True, text=True, cwd=sub, env=p.env())
        self.assertEqual(r.returncode, 2, r.stderr)

    def test_a_broken_settings_file_is_not_overwritten(self):
        p = self.project()
        p.write(".claude/settings.json", "{ nope")
        r = p.run(GUARD, "install")
        self.assertEqual(r.returncode, 1)
        with open(os.path.join(p.dir, ".claude", "settings.json")) as f:
            self.assertEqual(f.read(), "{ nope")

    def test_install_works_before_the_manifest_exists(self):
        p = self.project(None)
        self.assertEqual(p.run(GUARD, "install").returncode, 0)
        self.assertTrue(os.path.exists(os.path.join(p.dir, ".aqua", "hooks", "structure-check.py")))

    def test_local_install_writes_the_ignored_settings_file_only(self):
        p = self.project()
        r = p.run(GUARD, "install", "--local")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("settings.local.json", r.stdout)
        self.assertTrue(os.path.exists(os.path.join(p.dir, ".claude", "settings.local.json")))
        self.assertFalse(os.path.exists(os.path.join(p.dir, ".claude", "settings.json")))

    def test_root_installs_into_another_folder(self):
        p = self.project()
        other = tempfile.TemporaryDirectory()
        self.addCleanup(other.cleanup)
        folder = os.path.realpath(other.name)
        subprocess.run(["git", "init", "-q", folder], check=True)
        r = subprocess.run([sys.executable, GUARD, "--root", folder, "install"], cwd=p.dir, capture_output=True,
                           text=True, env=p.env())
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue(os.path.exists(os.path.join(folder, ".claude", "settings.json")))
        self.assertTrue(os.path.exists(os.path.join(folder, ".aqua", "hooks", "structure-check.py")))
        self.assertFalse(os.path.exists(os.path.join(p.dir, ".claude")))

    def test_install_refuses_unknown_arguments(self):
        self.assertEqual(self.project().run(GUARD, "install", "--all").returncode, 1)

    def test_the_copy_runs_on_its_own(self):
        p = self.project()
        p.write("src/lib/a.ts")
        p.run(GUARD, "install")
        copy = os.path.join(p.dir, ".aqua", "hooks", "structure-check.py")
        self.assertIn("R1 src/lib/a.ts", p.run(copy, "full").stdout)


class Off(Base):
    def installed(self, *args):
        p = self.project()
        p.write(".aqua/state.json", json.dumps({"version": 2, "language": "en"}))
        p.write(".claude/settings.json", json.dumps({"model": "x", "hooks": {"Stop": [{"hooks": [
            {"type": "command", "command": "echo mine"}]}]}}))
        self.assertEqual(p.run(GUARD, "install", *args).returncode, 0)
        p.write(".aqua/structure-baseline.json", "{}")
        return p

    def read(self, p, rel):
        with open(os.path.join(p.dir, rel), encoding="utf-8") as f:
            return json.load(f)

    def test_off_removes_everything_aqua_added_and_records_the_choice(self):
        p = self.installed()
        r = p.run(os.path.join(p.dir, ".aqua/hooks/structure-guard.py"), "off", "--reason", "our own layout")
        self.assertEqual(r.returncode, 0, r.stderr)
        for gone in (".aqua/hooks", ".aqua/structure.json", ".aqua/structure-baseline.json"):
            self.assertFalse(os.path.exists(os.path.join(p.dir, gone)), gone)
        settings = self.read(p, ".claude/settings.json")
        self.assertEqual(settings, {"model": "x", "hooks": {"Stop": [{"hooks": [
            {"type": "command", "command": "echo mine"}]}]}})
        self.assertEqual(self.read(p, ".aqua/state.json")["structure"], {"mode": "off", "reason": "our own layout"})

    def test_off_also_removes_local_hooks_and_can_run_twice(self):
        p = self.installed("--local")
        self.assertEqual(p.run(GUARD, "off").returncode, 0)
        self.assertNotIn("structure-guard", json.dumps(self.read(p, ".claude/settings.local.json")))
        r = p.run(GUARD, "off")
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_install_refuses_once_off(self):
        p = self.installed()
        p.run(GUARD, "off")
        r = p.run(GUARD, "install")
        self.assertEqual(r.returncode, 1)
        self.assertIn("turned structure off", r.stderr)
        self.assertFalse(os.path.exists(os.path.join(p.dir, ".aqua/hooks")))

    def test_a_broken_settings_file_stops_off_before_anything_is_removed(self):
        p = self.installed()
        p.write(".claude/settings.local.json", "{")
        self.assertEqual(p.run(GUARD, "off").returncode, 1)
        self.assertTrue(os.path.exists(os.path.join(p.dir, ".aqua/structure.json")))

    def test_off_deletes_no_file_outside_aqua_that_the_manifest_names(self):
        p = self.installed()
        p.write("package.json", "{}")
        for name in ("package.json", ".aqua/../package.json", ".aqua/state.json"):
            with self.subTest(name=name):
                m = self.read(p, ".aqua/structure.json")
                m["baseline"] = name
                p.write(".aqua/structure.json", json.dumps(m))
                self.assertEqual(p.run(GUARD, "off").returncode, 0)
                self.assertTrue(os.path.exists(os.path.join(p.dir, "package.json")))
                self.assertTrue(os.path.exists(os.path.join(p.dir, ".aqua/state.json")))
                self.assertEqual(p.run(GUARD, "off").returncode, 0)
                p.write(".aqua/structure.json", json.dumps(m))

    def test_off_leaves_hooks_that_are_not_aquas(self):
        p = self.installed()
        settings = self.read(p, ".claude/settings.json")
        settings["hooks"]["Notification"] = []
        settings["hooks"]["SessionStart"] = "not a list"
        p.write(".claude/settings.json", json.dumps(settings))
        self.assertEqual(p.run(GUARD, "off").returncode, 0)
        left = self.read(p, ".claude/settings.json")["hooks"]
        self.assertEqual((left["Notification"], left["SessionStart"]), ([], "not a list"))

    def test_an_agent_cannot_turn_it_off(self):
        p = self.installed()
        for command in ("python3 .aqua/hooks/structure-guard.py off",
                        'python3 "x/structure-guard.py" --root "/tmp/a b" off --reason x',
                        "python3 x/structure-guard.py --root . allow"):
            with self.subTest(command=command):
                r = p.hook("pre", {"tool_name": "Bash", "tool_input": {"command": command}})
                self.assertEqual(r.returncode, 2, r.stderr)


class Baseline(Base):
    def test_an_existing_baseline_is_not_replaced_without_force(self):
        p = self.project()
        p.write("src/lib/a.ts")
        self.assertEqual(p.run(CHECK, "baseline").returncode, 0)
        p.write("src/lib/b.ts")
        r = p.run(CHECK, "baseline")
        self.assertEqual(r.returncode, 1)
        self.assertIn("Only the user re-records it", r.stderr)
        self.assertEqual(p.run(CHECK, "baseline", "--force").returncode, 0)
        with open(os.path.join(p.dir, ".aqua", "structure-baseline.json")) as f:
            self.assertEqual(len(json.load(f)["violations"]), 2)


class Generators(Base):
    def test_eslint_config_follows_the_manifest(self):
        m = manifest()
        m["roots"][0]["crossFeature"] = [["orders", "cart"]]
        p = self.project(m)
        out = p.run(CHECK, "config", "eslint").stdout
        self.assertIn("eslint-plugin-boundaries", out)
        self.assertIn('"type": "src:features"', out)
        self.assertIn('"pattern": "src/features/*/index.ts"', out)
        self.assertIn('"feature": "orders"', out)
        self.assertIn('"feature": "cart"', out)
        self.assertIn('"files": ["src/**/*.{ts,tsx,js,jsx,mjs,cjs}"]'.replace('"files": ', "files: "), out)

    def test_importlinter_config_follows_the_manifest(self):
        m = manifest()
        m["roots"][0].update({"package": "shop", "path": "src/shop", "crossFeature": [["orders", "cart"]]})
        p = self.project(m)
        out = p.run(CHECK, "config", "importlinter").stdout
        self.assertIn("root_packages =\n    shop", out)
        self.assertIn("    shop.app\n    shop.features\n    shop.platform\n    shop.shared", out)
        self.assertIn("    shop.features.*", out)
        self.assertIn("shop.features.orders -> shop.features.cart", out)
        self.assertIn("shop.features.orders.** -> shop.features.cart", out)

    def test_importlinter_without_pairs_has_no_ignore_lines(self):
        m = manifest()
        m["roots"][0].update({"package": "shop", "path": "src/shop"})
        self.assertNotIn("ignored_imports", self.project(m).run(CHECK, "config", "importlinter").stdout)

    def test_a_polyglot_manifest_gets_both_roots(self):
        m = manifest()
        m["roots"].append({"path": "api/shop", "package": "shop", "features": "features/*",
                           "allowedTopLevel": ["features", "shared"], "shared": ["shared"]})
        p = self.project(m)
        self.assertIn('"type": "api/shop:features"', p.run(CHECK, "config", "eslint").stdout)
        self.assertIn("root_packages =\n    src\n    shop", p.run(CHECK, "config", "importlinter").stdout)

    def test_an_unknown_tool_or_a_missing_manifest(self):
        p = self.project()
        r = p.run(CHECK, "config", "nope")
        self.assertEqual(r.returncode, 1)
        self.assertIn("usage", r.stderr)
        q = self.project(None)
        self.assertEqual((q.run(CHECK, "config", "eslint").returncode, q.run(CHECK, "config", "eslint").stdout), (0, ""))

    def test_the_package_name_must_be_a_python_name(self):
        m = manifest()
        m["roots"][0]["package"] = "not valid!"
        self.assertIn("package must be a dotted Python import name", self.project(m).run(CHECK, "manifest").stdout)


if __name__ == "__main__":
    unittest.main()
