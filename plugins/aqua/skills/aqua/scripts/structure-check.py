#!/usr/bin/env python3
"""AQUA's placement checker: does the code live where .aqua/structure.json
says it may?

Usage: python3 structure-check.py [--root DIR] [--manifest FILE] <command> [args]

--manifest FILE reads the rules from a draft manifest outside the project, so
a proposal can be counted without writing anything into it (files, full,
manifest and config work; baseline does not).

  files PATH...   Check the given files (the fast mode for editor hooks).
  full            Check every source file of the project, and every feature
                  folder for its entry file.
  baseline        Record the violations that exist now in
                  .aqua/structure-baseline.json. Later runs count only
                  violations that are not in it. Run it when the user asks,
                  or when adapting an existing project, never to hide a
                  violation the agent just made. It refuses to replace a
                  baseline that exists; the user re-records it with --force.
  manifest        Check the manifest itself and print what is wrong.
  scan            Read only, works without a manifest: where the source
                  lives, how each top-level folder is named (by role or by
                  feature) and which framework it looks like. aqua-adapt
                  starts from it to propose a manifest. Prints counts and
                  folder names, never contents.
  config TOOL     Print the boundary tool's config for the manifest, so the
                  rules live in one place. TOOL is eslint (the config of
                  eslint-plugin-boundaries) or importlinter (the contracts
                  of import-linter). Write the output to the tool's config
                  file yourself; the guard protects that file afterwards.

Rules checked here (the standard is in references/structure.md):
  R1  placement: a source file lives in a declared zone, and feature code
      lives in a feature folder.
  R3  a feature folder has an entry file (full mode only).
  R7  no folder named utils, helpers, misc, common, stuff or services at
      zone level.
  R8  a source file over maxFileLines lines is a warning, never a block.

Imports (R2, R3 isolation, R4) are checked by the stack's own boundary tool,
which knows how the language resolves them. This script does not parse
imports and never runs a command from the manifest: a committed file must
not run commands on a teammate's machine. The agent runs the manifest's
boundaryTool commands as project checks.

Output: one line per violation, `RULE path: why. Fix: how`. Exit 0 when the
code is clean, when the mode is "warn", or when there is no manifest; exit 2
when the mode is "block" and a violation outside the baseline exists. R8
never counts. The script fails open: a manifest it cannot read, or any
error of its own, prints a note on stderr and exits 0.

Python 3 standard library only.
"""

import json
import os
import posixpath
import re
import subprocess
import sys

sys.dont_write_bytecode = True

MANIFEST = os.path.join(".aqua", "structure.json")
BASELINE_DEFAULT = os.path.join(".aqua", "structure-baseline.json")
SOURCE_EXT = {
    ".py", ".js", ".jsx", ".mjs", ".cjs", ".ts", ".tsx", ".mts", ".cts", ".vue", ".svelte", ".astro",
    ".go", ".java", ".kt", ".kts", ".scala", ".cs", ".fs", ".rb", ".php", ".rs", ".swift", ".dart",
    ".ex", ".exs", ".c", ".cc", ".cpp", ".h", ".hpp", ".m", ".lua", ".clj",
}
SKIP_DIRS = {".git", "node_modules", ".venv", "venv", "__pycache__", "dist", "build", "target", ".next",
             ".nuxt", ".svelte-kit", "vendor", "coverage", ".turbo", ".gradle", "bin", "obj"}
DEFAULT_BANNED = ["utils", "helpers", "misc", "common", "stuff", "services"]
MANIFEST_KEYS = {"version", "profile", "mode", "roots", "bannedZoneNames", "maxFileLines", "boundaryTool", "baseline",
                 "protect"}
ROOT_KEYS = {"path", "entry", "features", "featureEntry", "shared", "platform", "allowedTopLevel",
             "crossFeature", "ignore", "package"}
PROFILES = {"feature", "frontend-fsd", "service", "monorepo"}
ERROR_RULES = {"R1", "R3", "R7"}


class Problem(Exception):
    pass


def tidy(path):
    """A manifest path in the form file paths are compared in: `./src/` is
    `src`, and every spelling of the project root (`.`, `./`, "") is ""."""
    path = posixpath.normpath(path or ".").strip("/")
    return "" if path == "." else path


def join(*parts):
    """A project path from its parts; the project root is an empty part."""
    return "/".join(p for p in parts if p)


def root_entries(manifest):
    """The roots, with `path` and `features` tidied."""
    return [dict(r, path=tidy(r["path"]), features=tidy(r["features"])) for r in manifest["roots"]]


def note(text):
    print("structure: " + text, file=sys.stderr)


def glob_regex(pattern):
    """A path glob: ** crosses folders, * and ? do not."""
    out, i = "", 0
    while i < len(pattern):
        c = pattern[i]
        if pattern.startswith("**/", i):
            out += "(?:.*/)?"
            i += 3
        elif pattern.startswith("**", i):
            out += ".*"
            i += 2
        elif c == "*":
            out += "[^/]*"
            i += 1
        elif c == "?":
            out += "[^/]"
            i += 1
        else:
            out += re.escape(c)
            i += 1
    return re.compile("^" + out + "$")


def matches(pattern, path):
    return bool(glob_regex(pattern).match(path))


def find_root(start):
    d = os.path.abspath(start)
    while True:
        if os.path.exists(os.path.join(d, MANIFEST)):
            return d
        parent = os.path.dirname(d)
        if parent == d:
            return None
        d = parent


def load_manifest(root, draft=None):
    path = draft or os.path.join(root, MANIFEST)
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError) as e:
        raise Problem("cannot read {}: {}".format(MANIFEST, e if isinstance(e, ValueError) else e.strerror))
    if not isinstance(data, dict):
        raise Problem("{} must hold one JSON object".format(MANIFEST))
    return data


def strings(value):
    return isinstance(value, list) and all(isinstance(x, str) and x for x in value)


def manifest_problems(m):
    """What is wrong with the manifest, one sentence each."""
    out = ["unknown key `{}`".format(k) for k in sorted(set(m) - MANIFEST_KEYS)]
    if m.get("version") != 1:
        out.append("`version` must be 1")
    if "profile" in m and m["profile"] not in PROFILES:
        out.append("`profile` must be one of {}".format(", ".join(sorted(PROFILES))))
    if "mode" in m and m["mode"] not in ("warn", "block"):
        out.append("`mode` must be \"warn\" or \"block\"")
    if "maxFileLines" in m and not (isinstance(m["maxFileLines"], int) and not isinstance(m["maxFileLines"], bool)
                                    and m["maxFileLines"] > 0):
        out.append("`maxFileLines` must be a positive whole number")
    if "baseline" in m and not (isinstance(m["baseline"], str) and m["baseline"] and not m["baseline"].startswith("/")
                                and ".." not in m["baseline"].split("/")):
        out.append("`baseline` must be a path inside the project")
    if "protect" in m and not strings(m["protect"]):
        out.append("`protect` must be a list of file patterns")
    if "bannedZoneNames" in m and not strings(m["bannedZoneNames"]):
        out.append("`bannedZoneNames` must be a list of names")
    roots = m.get("roots")
    if not isinstance(roots, list) or not roots:
        out.append("`roots` must list at least one root")
        return out
    seen = set()
    for n, r in enumerate(roots):
        tag = "roots[{}]".format(n)
        if not isinstance(r, dict):
            out.append("{} must be an object".format(tag))
            continue
        out += ["{} has unknown key `{}`".format(tag, k) for k in sorted(set(r) - ROOT_KEYS)]
        p = r.get("path")
        if not isinstance(p, str) or p.startswith("/") or ".." in p.split("/"):
            out.append("{}.path must be a folder inside the project, such as \"src\", or \".\" for the project "
                       "root".format(tag))
        elif tidy(p) in seen:
            out.append("{}.path `{}` appears twice".format(tag, p))
        else:
            seen.add(tidy(p))
        if not isinstance(r.get("features"), str) or not r.get("features"):
            out.append("{}.features must be a folder pattern, such as \"features/*\"".format(tag))
        if "package" in r and not (isinstance(r["package"], str) and re.fullmatch(r"[A-Za-z_]\w*(\.[A-Za-z_]\w*)*", r["package"])):
            out.append("{}.package must be a dotted Python import name, such as \"shop\"".format(tag))
        for key in ("entry", "featureEntry", "shared", "platform", "allowedTopLevel", "ignore"):
            if key in r and not strings(r[key]):
                out.append("{}.{} must be a list of names".format(tag, key))
        if "crossFeature" in r and not (isinstance(r["crossFeature"], list) and all(
                isinstance(x, list) and len(x) == 2 and strings(x) for x in r["crossFeature"])):
            out.append("{}.crossFeature must be a list of [from, to] pairs".format(tag))
        top = r.get("allowedTopLevel")
        if strings(top):
            for key in ("entry", "shared", "platform"):
                for name in r.get(key) or []:
                    if name not in top:
                        out.append("{}.{} names `{}`, which is not in allowedTopLevel".format(tag, key, name))
    return out


class Rules:
    def __init__(self, root, manifest):
        self.root = root
        self.mode = manifest.get("mode", "warn")
        self.banned = set(manifest.get("bannedZoneNames") or DEFAULT_BANNED)
        self.max_lines = manifest.get("maxFileLines", 400)
        self.roots = []
        for r in root_entries(manifest):
            base, features = r["path"], r["features"]
            parent = features.rsplit("/", 1)[0] if "/" in features else ""
            self.roots.append({
                "base": base,
                "features": features,
                "parent": parent,
                "entryFiles": r.get("featureEntry") or [],
                "top": set(r.get("allowedTopLevel") or []),
                "zones": {k: set(r.get(k) or []) for k in ("shared", "platform")},
                "ignore": [glob_regex(g) for g in r.get("ignore") or []],
            })
        baseline = manifest.get("baseline")
        if not isinstance(baseline, str) or not baseline or baseline.startswith("/") or ".." in baseline.split("/"):
            baseline = BASELINE_DEFAULT
        self.baseline_path = os.path.join(root, baseline)
        self.baseline = self.read_baseline()

    def read_baseline(self):
        try:
            with open(self.baseline_path, encoding="utf-8") as f:
                return {(v["rule"], v["path"]) for v in json.load(f).get("violations", [])}
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            return set()

    def rel(self, path):
        full = os.path.abspath(path)  # relative paths are relative to where the command runs
        try:
            rel = os.path.relpath(os.path.realpath(full), os.path.realpath(self.root))
        except ValueError:
            return None
        return None if rel.startswith("..") else rel.replace(os.sep, "/")

    def which_root(self, rel):
        best = None
        for r in self.roots:
            if not r["base"] or rel == r["base"] or rel.startswith(r["base"] + "/"):
                if best is None or len(r["base"]) > len(best["base"]):
                    best = r
        return best

    def check_file(self, rel, read_lines=True):
        """Violations of one file: [(rule, path, why, fix)]."""
        if os.path.splitext(rel)[1].lower() not in SOURCE_EXT:
            return []
        r = self.which_root(rel)
        if r is None:
            return []
        inside = rel[len(r["base"]):].lstrip("/")
        if any(g.match(inside) for g in r["ignore"]):
            return []
        parts = inside.split("/")
        if not r["base"] and parts[0].startswith("."):
            return []  # .aqua, .claude, .storybook, .eslintrc.cjs: tooling, not the app's code
        out = []
        top = parts[0]
        where = r["base"] or "the project root"
        if r["top"] and top not in r["top"]:
            if len(parts) == 1:
                out.append(("R1", rel, "`{}` sits directly in {} and is not a declared entry file".format(top, where),
                            "move it into a declared zone ({}) or declare it in allowedTopLevel with the user's yes".format(
                                ", ".join(sorted(r["top"])))))
            else:
                out.append(("R1", rel, "`{}/` is not a declared zone of {}".format(top, where),
                            "put the code in a feature folder under {}/, or in shared/ if it has no domain knowledge; "
                            "a new top-level folder needs an ADR and a manifest change".format(r["features"].split("/")[0])))
        dirs = parts[:-1]
        in_feature = False
        for depth in range(1, len(dirs) + 1):
            if matches(r["features"], "/".join(dirs[:depth])):
                in_feature = True
                break
        if not in_feature and r["parent"] != "" and matches(r["parent"], "/".join(dirs)):
            out.append(("R1", rel, "feature code sits in `{}/`, outside any feature folder".format(r["parent"]),
                        "create {}/<feature-name>/ in domain language and put the file there".format(r["parent"])))
        for name in self.zone_level_folders(r, dirs):
            if name[1] in self.banned:
                out.append(("R7", join(*name[0]), "`{}` is a catch-all name at zone level".format(name[1]),
                            "name the folder for what it holds (a feature, or a specific shared module), "
                            "or move the code into the feature that uses it"))
        if read_lines and self.max_lines:
            try:
                with open(os.path.join(self.root, rel), "rb") as f:
                    lines = sum(1 for _ in f)
            except OSError:
                lines = 0
            if lines > self.max_lines:
                out.append(("R8", rel, "{} lines, over the {} the manifest allows".format(lines, self.max_lines),
                            "split the slice: one file, one reason to change"))
        seen, unique = set(), []
        for v in out:
            if (v[0], v[1]) not in seen:
                seen.add((v[0], v[1]))
                unique.append(v)
        return unique

    def zone_level_folders(self, r, dirs):
        """(path parts, name) of each folder at zone level on this file's path:
        the top level of the root, and the direct children of features, shared
        and platform."""
        found = []
        if dirs:
            found.append(([r["base"], dirs[0]], dirs[0]))
        parents = [r["parent"]] if r["parent"] else []
        parents += sorted(r["zones"]["shared"] | r["zones"]["platform"])
        for p in parents:
            depth = len(p.split("/"))
            if len(dirs) > depth and matches(p, "/".join(dirs[:depth])):
                found.append(([r["base"]] + dirs[:depth + 1], dirs[depth]))
        return found

    def feature_entries(self, source_files):
        """R3 (entry file): each feature folder holds one of its entry files."""
        out = []
        for r in self.roots:
            if not r["entryFiles"]:
                continue
            folders = set()
            for rel in source_files:
                if self.which_root(rel) is not r:
                    continue
                dirs = rel[len(r["base"]):].lstrip("/").split("/")[:-1]
                for depth in range(1, len(dirs) + 1):
                    if matches(r["features"], "/".join(dirs[:depth])):
                        folders.add("/".join(dirs[:depth]))
                        break
            for folder in sorted(folders):
                if not any(os.path.exists(os.path.join(self.root, r["base"], folder, e)) for e in r["entryFiles"]):
                    out.append(("R3", join(r["base"], folder),
                                "feature has no entry file ({})".format(" or ".join(r["entryFiles"])),
                                "add the file that exports what other code may use; nothing else imports the feature"))
        return out


def zone_layers(manifest, r):
    entry, shared, platform = r.get("entry") or [], r.get("shared") or [], r.get("platform") or []
    top = r.get("allowedTopLevel") or []
    plain = set(entry) | set(shared) | set(platform)
    if manifest.get("profile") == "frontend-fsd":
        return [(name, "plain" if name in plain else "slices") for name in top if "." not in name]
    features = r["features"].split("/")[0]
    layers = [(n, "plain") for n in entry if "." not in n] + [(features, "slices")]
    layers += [(n, "plain") for n in platform] + [(n, "plain") for n in shared]
    return layers


def js_string(text):
    return json.dumps(text)


def config_eslint(manifest):
    """The eslint.config.mjs of eslint-plugin-boundaries (7.x, boundaries/dependencies).
    A layer may import itself and the plain layers below it; a layer of slices
    may import its own slice, and the slices of lower layers only through
    their entry file. Features may use each other only for the pairs in
    crossFeature, again through the entry file."""
    elements, policies, files = [], [], []
    # Nested roots first: the boundary tool takes the first element that matches.
    roots = sorted(root_entries(manifest), key=lambda r: -len(r["path"]))
    for r in roots:
        base = r["path"]
        name_of = base or "."
        layers = zone_layers(manifest, r)
        stars = r["features"].count("*")
        captures = ["feature"] if stars <= 1 else ["group{}".format(i) for i in range(1, stars)] + ["feature"]
        feature_layer = r["features"].split("/")[0]
        for name, kind in layers:
            tid = "{}:{}".format(name_of, name)
            if kind == "slices":
                rest = r["features"] if name == feature_layer else name + "/*"
                elements.append({"type": tid, "pattern": join(base, rest), "capture": captures})
                for e in r.get("featureEntry") or []:
                    files.append({"pattern": join(base, rest, e), "category": "entry"})
            elif "." in name:
                elements.append({"type": tid, "pattern": join(base, name), "mode": "file"})
            else:
                elements.append({"type": tid, "pattern": join(base, name, "**")})
        for i, (name, kind) in enumerate(layers):
            tid = "{}:{}".format(name_of, name)
            below = layers[i + 1:]
            plain = ["{}:{}".format(name_of, n) for n, k in below if k == "plain"]
            slices = ["{}:{}".format(name_of, n) for n, k in below if k == "slices"]
            if kind == "plain":
                policies.append({"from": {"element": {"type": tid}}, "allow": {"to": {"element": {"types": [tid] + plain}}}})
            else:
                own = {"type": tid, "captured": {c: "{{ from.element.captured." + c + " }}" for c in captures}}
                policies.append({"from": {"element": {"type": tid}}, "allow": {"to": {"element": own}}})
                if plain:
                    policies.append({"from": {"element": {"type": tid}}, "allow": {"to": {"element": {"types": plain}}}})
            for t in slices:
                policies.append({"from": {"element": {"type": tid}},
                                 "allow": {"to": {"element": {"type": t}, "file": {"categories": "entry"}}}})
        for a, b in r.get("crossFeature") or []:
            tid = "{}:{}".format(name_of, feature_layer)
            policies.append({"from": {"element": {"type": tid, "captured": {"feature": a}}},
                             "allow": {"to": {"element": {"type": tid, "captured": {"feature": b}},
                                              "file": {"categories": "entry"}}}})
    body = json.dumps({"elements": elements, "files": files, "policies": policies}, indent=2).replace("\n", "\n")
    globs = ", ".join(js_string(join(r["path"], "**/*.{ts,tsx,js,jsx,mjs,cjs}")) for r in root_entries(manifest))
    ignores = ""
    if any(not r["path"] for r in roots):  # a root at the project root also reaches build output
        ignores = '{ ignores: ["**/.next/**", "**/dist/**", "**/build/**", "**/coverage/**", "**/out/**"] }, '

    return """// Generated by `structure-check.py config eslint` from .aqua/structure.json.
// Change the manifest and generate again; do not edit the rules here.
// Needs: eslint, eslint-plugin-boundaries, @typescript-eslint/parser and
// eslint-import-resolver-typescript, each at an exact version.
import boundaries from "eslint-plugin-boundaries";
import tsParser from "@typescript-eslint/parser";

const structure = %s;

export default [%s{
  files: [%s],
  languageOptions: { parser: tsParser },
  plugins: { boundaries },
  settings: {
    "import/resolver": { typescript: { project: "./tsconfig.json" } },
    // Match from the project root, so a nested root keeps its own elements.
    "boundaries/elements": structure.elements.map((element) => ({ ...element, partialMatch: false })),
    "boundaries/files": structure.files,
  },
  rules: {
    "boundaries/dependencies": [2, { default: "disallow", policies: structure.policies }],
  },
}];
""" % (body, ignores, globs)


def config_importlinter(manifest):
    """The import-linter config (2.18): a layers contract and an independence
    contract per root; allowed feature pairs are ignored imports."""
    out = ["# Generated by `structure-check.py config importlinter` from .aqua/structure.json.",
           "# Change the manifest and generate again; do not edit the contracts here.",
           "[importlinter]"]
    roots = root_entries(manifest)
    packages = []
    for r in roots:
        package = r.get("package") or r["path"].split("/")[-1]
        if not package:
            raise Problem("a root at the project root has no folder name to import it by; "
                          "set its `package` in {}".format(MANIFEST))
        packages.append(package)
    out.append("root_packages =")
    out += ["    " + p for p in packages]
    for r, pkg in zip(roots, packages):
        layers = [n for n, _ in zone_layers(manifest, r) if "." not in n]
        out += ["", "[importlinter:contract:{}-layers]".format(pkg), "name = {}: layers point one way".format(pkg),
                "type = layers", "layers ="]
        out += ["    {}.{}".format(pkg, n) for n in layers]
        zone = r["features"].split("/")[0]
        if r["features"].count("*") == 1 and "/" in r["features"] and r["features"].endswith("/*") and r["features"].count("/") == 1:
            out += ["", "[importlinter:contract:{}-features]".format(pkg),
                    "name = {}: features use each other only through an allowed pair".format(pkg),
                    "type = independence", "modules =", "    {}.{}.*".format(pkg, zone)]
            pairs = r.get("crossFeature") or []
            if pairs:
                out.append("ignored_imports =")
                for a, b in pairs:
                    out += ["    {0}.{1}.{2} -> {0}.{1}.{3}".format(pkg, zone, a, b),
                            "    {0}.{1}.{2}.** -> {0}.{1}.{3}".format(pkg, zone, a, b)]
                out.append("unmatched_ignored_imports_alerting = none")
    return "\n".join(out) + "\n"


CONFIGS = {"eslint": config_eslint, "importlinter": config_importlinter}


LAYER_NAMES = {"controllers", "controller", "models", "model", "views", "view", "services", "service", "components",
               "hooks", "utils", "util", "helpers", "helper", "repositories", "repository", "routes", "handlers",
               "middleware", "middlewares", "entities", "dto", "dtos", "lib", "types", "store", "stores", "reducers",
               "actions", "pages", "templates", "serializers", "schemas", "mappers", "validators"}
FRAMEWORKS = [("package.json", "next", "Next.js", "src/app or app"), ("package.json", "@nestjs/core", "NestJS", "one module per feature"),
              ("package.json", "react", "React", ""), ("package.json", "vue", "Vue", ""), ("package.json", "svelte", "Svelte", ""),
              ("package.json", "express", "Express", ""), ("manage.py", "", "Django", "project package and urls.py"),
              ("go.mod", "", "Go", "cmd/<app>"), ("Gemfile", "rails", "Rails", "config and thin controllers"),
              ("pom.xml", "", "Maven (Java)", ""), ("build.gradle", "", "Gradle (Java or Kotlin)", ""),
              ("build.gradle.kts", "", "Gradle (Java or Kotlin)", ""), ("Cargo.toml", "", "Rust", ""),
              ("composer.json", "", "PHP", "")]


def cmd_scan(root):
    files = source_files(root)
    if not files:
        print("scan: no source files")
        return 0
    marker_dirs = {"src", "app", "lib", "api", "server", "backend", "frontend", "web", "client", "packages", "apps", "services"}
    by_dir = {}
    for n in files:
        parts = n.split("/")
        by_dir.setdefault(parts[0] if len(parts) > 1 else ".", []).append(parts[1:] if len(parts) > 1 else parts)
    roots = []
    for top, rest in sorted(by_dir.items()):
        if top == "." or top in ("tests", "test", "spec", "scripts", "docs", "e2e", "migrations"):
            continue
        children = {}
        for parts in rest:
            if len(parts) > 1:
                children[parts[0]] = children.get(parts[0], 0) + 1
        roots.append((top, len(rest), children))
    print("source files: {}".format(len(files)))
    layered = False
    for top, count, children in roots:
        names = sorted(children, key=lambda k: (-children[k], k))
        by_role = [n for n in children if n.lower() in LAYER_NAMES]
        by_feature = [n for n in children if n.lower() not in LAYER_NAMES]
        kind = "by role" if len(by_role) > len(by_feature) else ("by feature" if by_feature and not by_role else "mixed")
        if top in marker_dirs and kind == "by role":
            layered = True
        print("folder {}: {} files, folders {} ({})".format(
            top, count, ", ".join("{} {}".format(n, children[n]) for n in names[:8]) or "none", kind))
    loose = sorted(p[0] for p in by_dir.get(".", []))
    if loose:
        print("loose files in the project root: {}".format(", ".join(loose[:8]) + (" ..." if len(loose) > 8 else "")))
    seen = set()
    for fname, needle, label, entry in FRAMEWORKS:
        path = os.path.join(root, fname)
        if label in seen or not os.path.exists(path):
            continue
        try:
            with open(path, encoding="utf-8", errors="replace") as f:
                text = f.read(400_000)
        except OSError:
            continue
        if not needle or re.search(r'["\']' + re.escape(needle) + r'["\']', text):
            seen.add(label)
            print("framework: {} ({}){}".format(label, fname, ", entry zone: " + entry if entry else ""))
    print("layout: {}".format("organised by role, so existing code will not match; the baseline records it" if layered
                              else "no role-named folders at the top of a source root"))
    return 0


def source_files(root):
    names = None
    r = subprocess.run(["git", "-C", root, "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
                       capture_output=True, text=True)
    if r.returncode == 0:
        names = [n for n in r.stdout.split("\0") if n]
    if names is None:
        names = []
        for dp, dns, fns in os.walk(root):
            dns[:] = [d for d in dns if d not in SKIP_DIRS]
            for fn in fns:
                names.append(os.path.relpath(os.path.join(dp, fn), root).replace(os.sep, "/"))
    return [n for n in names if os.path.splitext(n)[1].lower() in SOURCE_EXT
            and not (set(n.split("/")[:-1]) & SKIP_DIRS)]


def report(rules, violations, show_known=False):
    new, known = [], 0
    for v in violations:
        if v[0] in ERROR_RULES and (v[0], v[1]) in rules.baseline:
            known += 1
        else:
            new.append(v)
    for rule, path, why, fix in new:
        print("{} {}: {}. Fix: {}".format(rule, path, why, fix))
    errors = [v for v in new if v[0] in ERROR_RULES]
    if known:
        print("structure: {} known violation(s) in the baseline are not counted".format(known))
    if not new:
        print("structure: clean")
    elif not errors:
        print("structure: {} warning(s)".format(len(new)))
    else:
        print("structure: {} violation(s), mode {}".format(len(errors), rules.mode))
    return 2 if errors and rules.mode == "block" else 0


def run(argv):
    root_arg, draft = None, None
    while len(argv) > 1 and argv[0] in ("--root", "--manifest"):
        if argv[0] == "--root":
            root_arg = argv[1]
        else:
            draft = os.path.abspath(argv[1])
        argv = argv[2:]
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__.strip())
        return 0
    cmd, args = argv[0], argv[1:]
    if cmd == "scan":
        top = subprocess.run(["git", "-C", root_arg or os.getcwd(), "rev-parse", "--show-toplevel"],
                             capture_output=True, text=True)
        return cmd_scan(top.stdout.strip() if top.returncode == 0 else os.path.abspath(root_arg or os.getcwd()))
    if draft:
        top = subprocess.run(["git", "-C", root_arg or os.getcwd(), "rev-parse", "--show-toplevel"],
                             capture_output=True, text=True)
        root = top.stdout.strip() if top.returncode == 0 else os.path.abspath(root_arg or os.getcwd())
        if cmd == "baseline":
            print("structure: baseline records into the project; leave --manifest out", file=sys.stderr)
            return 1
    else:
        root = find_root(root_arg or os.getcwd())
    if root is None:
        return 0
    try:
        manifest = load_manifest(root, draft)
    except Problem as e:
        note("{}; skipping the check".format(e))
        return 0
    problems = manifest_problems(manifest)
    if cmd == "manifest":
        for p in problems:
            print("MANIFEST " + p)
        print("manifest: ok" if not problems else "manifest: {} problem(s)".format(len(problems)))
        return 0 if not problems else 1
    if problems:
        note("{} has {} problem(s), for example: {}; run `manifest`; skipping the check".format(
            MANIFEST, len(problems), problems[0]))
        return 0
    if cmd == "config":
        if len(args) != 1 or args[0] not in CONFIGS:
            print("usage: structure-check.py config eslint|importlinter", file=sys.stderr)
            return 1
        try:
            sys.stdout.write(CONFIGS[args[0]](manifest))
        except Problem as e:
            note(str(e))
            return 1
        return 0
    rules = Rules(root, manifest)
    if cmd == "files":
        found = []
        for p in args:
            rel = rules.rel(p)
            if rel is not None:
                found += rules.check_file(rel)
        return report(rules, found)
    files = source_files(root)
    found = []
    for rel in files:
        found += rules.check_file(rel)
    found += rules.feature_entries(files)
    found = sorted(set(found))
    if cmd == "full":
        return report(rules, found)
    if cmd == "baseline":
        items = [{"rule": r, "path": p} for r, p, _, _ in found if r in ERROR_RULES]
        path = rules.baseline_path
        if os.path.exists(path) and "--force" not in args:
            print("structure: {} already exists. Only the user re-records it, by running this command with --force "
                  "themselves (in Claude Code, start it with !).".format(os.path.relpath(path, root)), file=sys.stderr)
            return 1
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            json.dump({"version": 1, "violations": items}, f, indent=2)
            f.write("\n")
        print("baseline: {} violation(s) recorded in {}".format(len(items), os.path.relpath(path, root)))
        return 0
    print("usage: structure-check.py [--root DIR] files PATH... | full | baseline [--force] | manifest | config TOOL | scan",
          file=sys.stderr)
    return 1


def main():
    try:
        return run(sys.argv[1:])
    except BrokenPipeError:
        return 0
    except Exception as e:  # fail open: a checker bug must never stop the agent
        note("internal error ({}: {}); skipping the check".format(type(e).__name__, e))
        return 0


if __name__ == "__main__":
    sys.exit(main())
