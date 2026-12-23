"""Tests for plugins/aqua/skills/aqua/scripts/structure-check.py: placement,
banned names, the size signal, the baseline, warn and block, and failing open."""

import json
import os
import subprocess
import sys
import tempfile
import time
import unittest

sys.dont_write_bytecode = True

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SCRIPT = os.path.join(ROOT, "plugins", "aqua", "skills", "aqua", "scripts", "structure-check.py")


def manifest(**over):
    m = {
        "version": 1, "profile": "feature", "mode": "warn",
        "roots": [{
            "path": "src", "entry": ["app"], "features": "features/*", "featureEntry": ["index.ts"],
            "shared": ["shared"], "platform": ["platform"],
            "allowedTopLevel": ["app", "features", "shared", "platform"],
            "crossFeature": [], "ignore": ["**/*.generated.*", "**/__generated__/**"],
        }],
        "bannedZoneNames": ["utils", "helpers", "misc", "common", "stuff", "services"],
        "maxFileLines": 400,
    }
    m.update(over)
    return m


class Project:
    def __init__(self, m=None, git=False):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = os.path.realpath(self.tmp.name)
        if git:
            subprocess.run(["git", "init", "-q", self.dir], check=True)
        if m is not None:
            self.write(".aqua/structure.json", json.dumps(m))

    def write(self, rel, text="x\n"):
        path = os.path.join(self.dir, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)

    def run(self, *args, cwd=None):
        env = {"PATH": os.environ["PATH"], "HOME": self.dir}
        return subprocess.run([sys.executable, SCRIPT] + list(args), cwd=cwd or self.dir,
                              capture_output=True, text=True, env=env)

    def close(self):
        self.tmp.cleanup()


class Base(unittest.TestCase):
    def project(self, m=None, **kw):
        p = Project(m if m is not None else manifest(), **kw)
        self.addCleanup(p.close)
        return p


class Placement(Base):
    def test_files_in_declared_zones_are_clean(self):
        p = self.project()
        for f in ("src/features/cart/index.ts", "src/features/cart/cart.ts", "src/shared/ui/button.ts",
                  "src/platform/db/client.ts", "src/app/page.ts"):
            p.write(f)
        r = p.run("files", *["src/features/cart/cart.ts", "src/shared/ui/button.ts", "src/app/page.ts"])
        self.assertEqual((r.returncode, r.stdout.strip()), (0, "structure: clean"), r.stderr)

    def test_an_undeclared_top_level_folder_is_r1(self):
        p = self.project()
        p.write("src/lib/thing.ts")
        r = p.run("files", "src/lib/thing.ts")
        self.assertIn("R1 src/lib/thing.ts: `lib/` is not a declared zone of src", r.stdout)
        self.assertIn("Fix:", r.stdout)
        self.assertEqual(r.returncode, 0)

    def test_a_loose_file_in_the_source_root_is_r1_unless_declared(self):
        p = self.project()
        p.write("src/main.ts")
        self.assertIn("R1 src/main.ts", p.run("files", "src/main.ts").stdout)
        m = manifest()
        m["roots"][0]["allowedTopLevel"].append("main.ts")
        p2 = self.project(m)
        p2.write("src/main.ts")
        self.assertIn("clean", p2.run("files", "src/main.ts").stdout)

    def test_feature_code_needs_a_feature_folder(self):
        p = self.project()
        p.write("src/features/cart.ts")
        self.assertIn("R1 src/features/cart.ts: feature code sits in `features/`", p.run("files", "src/features/cart.ts").stdout)

    def test_nested_feature_patterns(self):
        m = manifest(profile="service")
        m["roots"][0].update({"features": "modules/*/features/*", "allowedTopLevel": ["modules", "shared"],
                              "entry": [], "platform": []})
        p = self.project(m)
        p.write("src/modules/billing/features/invoice/handler.ts")
        p.write("src/modules/billing/features/loose.ts")
        self.assertIn("clean", p.run("files", "src/modules/billing/features/invoice/handler.ts").stdout)
        self.assertIn("R1 src/modules/billing/features/loose.ts", p.run("files", "src/modules/billing/features/loose.ts").stdout)

    def test_ignored_and_non_source_files_are_skipped(self):
        p = self.project()
        p.write("src/lib/api.generated.ts")
        p.write("src/lib/__generated__/types.ts")
        p.write("src/lib/readme.md")
        p.write("elsewhere/x.ts")
        r = p.run("files", "src/lib/api.generated.ts", "src/lib/__generated__/types.ts", "src/lib/readme.md",
                  "elsewhere/x.ts", "/etc/hosts")
        self.assertEqual(r.stdout.strip(), "structure: clean", r.stdout)

    def test_each_root_has_its_own_rules(self):
        m = manifest()
        m["roots"].append({"path": "api", "features": "features/*", "allowedTopLevel": ["features"]})
        p = self.project(m)
        p.write("api/features/orders/x.py")
        p.write("api/lib/y.py")
        self.assertIn("clean", p.run("files", "api/features/orders/x.py").stdout)
        self.assertIn("R1 api/lib/y.py", p.run("files", "api/lib/y.py").stdout)


class RepositoryRoot(Base):
    """A root at the project root itself (`.`), for an app whose source starts
    at the top level (#148)."""

    def app_manifest(self, path=".", **over):
        root = {"path": path, "entry": ["app"], "features": "features/*", "featureEntry": ["index.ts"],
                "shared": ["shared"], "allowedTopLevel": ["app", "features", "shared"]}
        root.update(over)
        return manifest(mode="block", roots=[root])

    def test_every_spelling_of_the_project_root_is_checked(self):
        for path in (".", "./", ""):
            with self.subTest(path=path):
                p = self.project(self.app_manifest(path))
                p.write("app/page.tsx")
                p.write("features/booking/index.ts")
                p.write("stray/oops.ts")
                p.write("loose.ts")
                self.assertEqual(p.run("manifest").stdout.strip(), "manifest: ok")
                for args in (("files", "stray/oops.ts", "loose.ts"), ("full",)):
                    r = p.run(*args)
                    self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
                    self.assertIn("R1 stray/oops.ts: `stray/` is not a declared zone of the project root", r.stdout)
                    self.assertIn("R1 loose.ts: `loose.ts` sits directly in the project root", r.stdout)
                    self.assertIn("2 violation(s)", r.stdout)

    def test_tool_folders_and_dot_files_at_the_project_root_are_not_checked(self):
        p = self.project(self.app_manifest())
        for f in (".aqua/hooks/structure-check.py", ".claude/hooks/x.py", ".storybook/main.ts", ".eslintrc.cjs",
                  "app/page.tsx"):
            p.write(f)
        r = p.run("full")
        self.assertEqual((r.returncode, r.stdout.strip()), (0, "structure: clean"), r.stderr)

    def test_paths_of_r3_and_r7_have_no_leading_slash(self):
        p = self.project(self.app_manifest())
        p.write("utils/a.ts")
        p.write("features/cart/cart.ts")
        out = p.run("full").stdout
        self.assertIn("R7 utils:", out)
        self.assertIn("R3 features/cart:", out)

    def test_a_nested_root_wins_over_the_project_root(self):
        m = self.app_manifest()
        m["roots"].append({"path": "packages/web/src", "features": "modules/*", "allowedTopLevel": ["modules"]})
        p = self.project(m)
        p.write("packages/web/src/modules/cart/a.ts")
        p.write("packages/web/src/oops/b.ts")
        out = p.run("full").stdout
        self.assertIn("R1 packages/web/src/oops/b.ts: `oops/` is not a declared zone of packages/web/src", out)
        self.assertNotIn("project root", out)

    def test_dot_slash_in_a_path_or_features_pattern_is_the_same_folder(self):
        p = self.project(self.app_manifest("./src", features="./features/*"))
        p.write("src/features/cart/cart.ts")
        p.write("src/oops/b.ts")
        out = p.run("full").stdout
        self.assertIn("R1 src/oops/b.ts", out)
        self.assertIn("R3 src/features/cart:", out)

    def test_two_spellings_of_one_root_are_a_duplicate(self):
        m = self.app_manifest()
        m["roots"].append(dict(m["roots"][0], path="./"))
        self.assertIn("appears twice", self.project(m).run("manifest").stdout)

    def test_manifest_never_accepts_a_root_that_cannot_match(self):
        for path in (".", "./", "", "src", "./src", "src/", "packages//web"):
            with self.subTest(path=path):
                p = self.project(self.app_manifest(path))
                self.assertEqual(p.run("manifest").stdout.strip(), "manifest: ok")
                probe = "/".join(x for x in (os.path.normpath(path or "."), "oops", "a.ts") if x != ".")
                p.write(probe)
                self.assertIn("R1 " + probe, p.run("files", probe).stdout)

    def test_eslint_config_for_the_project_root_has_relative_patterns(self):
        out = self.project(self.app_manifest()).run("config", "eslint").stdout
        self.assertIn('"pattern": "features/*"', out)
        self.assertIn('"pattern": "app/**"', out)
        self.assertIn('files: ["**/*.{ts,tsx,js,jsx,mjs,cjs}"]', out)
        self.assertIn('export default [{ ignores: ["**/.next/**"', out)
        self.assertIn("partialMatch: false", out)
        self.assertNotIn('"pattern": "./', out)
        self.assertNotIn('"pattern": "/', out)

    def test_importlinter_at_the_project_root_needs_a_package_name(self):
        r = self.project(self.app_manifest()).run("config", "importlinter")
        self.assertEqual((r.returncode, r.stdout), (1, ""), r.stderr)
        self.assertIn("package", r.stderr)
        out = self.project(self.app_manifest(package="shop")).run("config", "importlinter").stdout
        self.assertIn("shop.features", out)


class Names(Base):
    def test_banned_names_at_zone_level(self):
        p = self.project()
        for f in ("src/shared/utils/a.ts", "src/features/common/a.ts", "src/platform/helpers/a.ts"):
            p.write(f)
        out = p.run("files", "src/shared/utils/a.ts", "src/features/common/a.ts", "src/platform/helpers/a.ts").stdout
        for folder in ("src/shared/utils", "src/features/common", "src/platform/helpers"):
            self.assertIn("R7 " + folder + ":", out)

    def test_the_same_names_are_fine_inside_a_feature(self):
        p = self.project()
        p.write("src/features/cart/utils/money.ts")
        self.assertIn("clean", p.run("files", "src/features/cart/utils/money.ts").stdout)

    def test_a_top_level_banned_folder_is_named_once_per_file_and_in_full_once(self):
        p = self.project(git=True)
        p.write("src/utils/a.ts")
        p.write("src/utils/b.ts")
        out = p.run("full").stdout
        self.assertEqual(out.count("R7 src/utils:"), 1, out)


class Size(Base):
    def test_a_long_file_is_a_warning_and_never_blocks(self):
        p = self.project(manifest(mode="block", maxFileLines=10))
        p.write("src/features/cart/index.ts", "\n".join("x" for _ in range(11)) + "\n")
        r = p.run("files", "src/features/cart/index.ts")
        self.assertIn("R8 src/features/cart/index.ts: 11 lines, over the 10", r.stdout)
        self.assertIn("1 warning(s)", r.stdout)
        self.assertEqual(r.returncode, 0)


class Modes(Base):
    def test_warn_prints_and_exits_0_block_exits_2(self):
        for mode, code in (("warn", 0), ("block", 2)):
            p = self.project(manifest(mode=mode))
            p.write("src/lib/a.ts")
            r = p.run("files", "src/lib/a.ts")
            self.assertEqual(r.returncode, code, (mode, r.stdout))
            self.assertIn("R1 src/lib/a.ts", r.stdout)

    def test_the_baseline_hides_known_violations_only(self):
        p = self.project(manifest(mode="block"), git=True)
        p.write("src/lib/old.ts")
        p.write("src/features/cart/index.ts")
        self.assertEqual(p.run("full").returncode, 2)
        r = p.run("baseline")
        self.assertIn("1 violation(s) recorded", r.stdout)
        with open(os.path.join(p.dir, ".aqua", "structure-baseline.json")) as f:
            self.assertEqual(json.load(f)["violations"], [{"rule": "R1", "path": "src/lib/old.ts"}])
        r = p.run("full")
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("1 known violation(s)", r.stdout)
        p.write("src/lib/new.ts")
        r = p.run("full")
        self.assertEqual(r.returncode, 2)
        self.assertIn("R1 src/lib/new.ts", r.stdout)
        self.assertNotIn("old.ts:", r.stdout)

    def test_full_names_a_feature_without_an_entry_file(self):
        p = self.project(git=True)
        p.write("src/features/cart/index.ts")
        p.write("src/features/orders/orders.ts")
        out = p.run("full").stdout
        self.assertIn("R3 src/features/orders: feature has no entry file (index.ts)", out)
        self.assertNotIn("src/features/cart:", out)

    def test_full_works_without_git_and_skips_dependency_folders(self):
        p = self.project()
        p.write("src/features/cart/index.ts")
        p.write("src/node_modules/pkg/a.ts")
        p.write("src/lib/a.ts")
        out = p.run("full").stdout
        self.assertIn("R1 src/lib/a.ts", out)
        self.assertNotIn("node_modules", out)


class FailOpen(Base):
    def test_no_manifest_is_a_silent_no_op(self):
        p = Project(None)
        self.addCleanup(p.close)
        p.write("src/lib/a.ts")
        for args in (("files", "src/lib/a.ts"), ("full",), ("baseline",), ("manifest",)):
            r = p.run(*args)
            self.assertEqual((r.returncode, r.stdout, r.stderr), (0, "", ""), args)
        self.assertFalse(os.path.exists(os.path.join(p.dir, ".aqua")))

    def test_a_manifest_that_cannot_be_read_is_skipped_with_a_note(self):
        p = Project(None)
        self.addCleanup(p.close)
        p.write(".aqua/structure.json", "{ not json")
        p.write("src/lib/a.ts")
        r = p.run("files", "src/lib/a.ts")
        self.assertEqual((r.returncode, r.stdout), (0, ""))
        self.assertIn("skipping the check", r.stderr)

    def test_a_manifest_with_problems_is_named_by_manifest_and_skipped_elsewhere(self):
        p = self.project(manifest(mode="strict", extra=1))
        p.write("src/lib/a.ts")
        r = p.run("files", "src/lib/a.ts")
        self.assertEqual((r.returncode, r.stdout), (0, ""))
        self.assertIn("run `manifest`", r.stderr)
        r = p.run("manifest")
        self.assertEqual(r.returncode, 1)
        self.assertIn("MANIFEST unknown key `extra`", r.stdout)
        self.assertIn("MANIFEST `mode` must be", r.stdout)

    def test_a_valid_manifest_passes_the_manifest_check(self):
        self.assertIn("manifest: ok", self.project().run("manifest").stdout)

    def test_zones_must_be_allowed_top_level_folders(self):
        m = manifest()
        m["roots"][0]["shared"] = ["kit"]
        self.assertIn("names `kit`, which is not in allowedTopLevel", self.project(m).run("manifest").stdout)

    def test_works_from_a_subfolder_and_with_root(self):
        p = self.project()
        p.write("src/lib/a.ts")
        sub = os.path.join(p.dir, "src", "features")
        os.makedirs(sub, exist_ok=True)
        self.assertIn("R1 src/lib/a.ts", p.run("files", "../lib/a.ts", cwd=sub).stdout)
        self.assertIn("R1 src/lib/a.ts", p.run("files", os.path.join(p.dir, "src", "lib", "a.ts"), cwd=sub).stdout)
        self.assertIn("R1 src/lib/a.ts", p.run("--root", p.dir, "files", os.path.join(p.dir, "src", "lib", "a.ts"), cwd="/").stdout)

    def test_leaves_no_bytecode(self):
        p = self.project()
        p.write("src/lib/a.ts")
        copy = tempfile.TemporaryDirectory()
        self.addCleanup(copy.cleanup)
        target = os.path.join(copy.name, "structure-check.py")
        with open(SCRIPT, encoding="utf-8") as src, open(target, "w", encoding="utf-8") as dst:
            dst.write(src.read())
        for args in (["files", "src/lib/a.ts"], ["full"], ["manifest"]):
            subprocess.run([sys.executable, target] + args, cwd=p.dir, capture_output=True,
                           env={"PATH": os.environ["PATH"], "HOME": p.dir})
        self.assertEqual(os.listdir(copy.name), ["structure-check.py"])


class Draft(Base):
    def test_a_draft_manifest_is_counted_without_writing_into_the_project(self):
        p = Project(None, git=True)
        self.addCleanup(p.close)
        p.write("src/controllers/a.ts")
        p.write("src/features/cart/index.ts")
        outside = tempfile.TemporaryDirectory()
        self.addCleanup(outside.cleanup)
        draft = os.path.join(outside.name, "draft.json")
        with open(draft, "w") as f:
            json.dump(manifest(), f)
        r = p.run("--manifest", draft, "full")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("R1 src/controllers/a.ts", r.stdout)
        self.assertEqual(sorted(os.listdir(os.path.join(p.dir))), [".git", "src"])
        self.assertEqual(p.run("--manifest", draft, "baseline").returncode, 1)
        self.assertEqual(sorted(os.listdir(p.dir)), [".git", "src"])
        self.assertIn("manifest: ok", p.run("--manifest", draft, "manifest").stdout)

    def test_a_missing_draft_is_skipped_with_a_note(self):
        p = Project(None, git=True)
        self.addCleanup(p.close)
        r = p.run("--manifest", "/nonexistent/draft.json", "full")
        self.assertEqual((r.returncode, r.stdout), (0, ""))
        self.assertIn("skipping the check", r.stderr)


class Scan(Base):
    def test_scan_reads_a_layered_project_without_a_manifest(self):
        p = Project(None, git=True)
        self.addCleanup(p.close)
        for f in ("src/controllers/a.ts", "src/models/b.ts", "src/utils/c.ts", "src/app/page.ts", "main.ts", "tests/t.ts"):
            p.write(f)
        p.write("package.json", '{"dependencies": {"next": "15.0.0", "preact": "1"}}')
        r = p.run("scan")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("source files: 6", r.stdout)
        self.assertIn("folder src: 4 files", r.stdout)
        self.assertIn("(by role)", r.stdout)
        self.assertIn("loose files in the project root: main.ts", r.stdout)
        self.assertIn("framework: Next.js (package.json), entry zone: src/app or app", r.stdout)
        self.assertNotIn("framework: React", r.stdout)
        self.assertIn("organised by role", r.stdout)
        self.assertNotIn("folder tests", r.stdout)

    def test_scan_names_a_feature_layout_and_never_prints_contents(self):
        p = Project(None, git=True)
        self.addCleanup(p.close)
        p.write("src/orders/index.ts", "SECRET_VALUE")
        p.write("src/billing/index.ts", "SECRET_VALUE")
        p.write("manage.py")
        out = p.run("scan").stdout
        self.assertIn("(by feature)", out)
        self.assertIn("framework: Django (manage.py)", out)
        self.assertNotIn("SECRET_VALUE", out)

    def test_scan_of_an_empty_project(self):
        p = Project(None, git=True)
        self.addCleanup(p.close)
        self.assertIn("no source files", p.run("scan").stdout)


class Speed(Base):
    def test_files_mode_is_fast_on_a_large_tree(self):
        p = self.project()
        for i in range(2000):
            p.write("src/features/f{}/index.ts".format(i % 200), "x\n")
            p.write("src/features/f{}/a{}.ts".format(i % 200, i), "x\n")
        started = time.time()
        r = p.run("files", "src/features/f1/a1.ts")
        self.assertLess(time.time() - started, 1.0)
        self.assertEqual(r.returncode, 0)


if __name__ == "__main__":
    unittest.main()
