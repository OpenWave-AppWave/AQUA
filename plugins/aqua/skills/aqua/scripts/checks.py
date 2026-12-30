#!/usr/bin/env python3
"""AQUA's checks: which tests a change needs, read from its diff, each run once.

Usage: python3 checks.py [--root DIR] <command> [args]

  plan [options]   Print the change's test weight with the file that decided it,
                   and every check with what happens to it: RUN here, CI (the
                   pull request runs it), GREEN (already passed on this exact
                   content), SKIP or NONE. Changes nothing.
  run [options]    Do what `plan` prints, cheapest first, and stop at the first
                   failure. Prints one line per check, and the end of the
                   output of a failed one; full logs go to .git/aqua/logs/.
                   A green close of a feature records its weight, its `tests`
                   step and the end-to-end counter in .aqua/state.json.
  suggest          Name test scripts of package.json that no command in the
                   state file covers, and the commands that run only the tests
                   related to a change. Changes nothing.
  metrics          Print how long the closed changes took, by weight, next to
                   the goals in references/testing.md.

Options of plan and run:
  --phase work     While building: type check and related tests only.
  --phase close    Before the change closes (the default).
  --phase release  Every check in full, for a release or a deploy.
  --item ID        The queue item. Default: the one built on this branch.
  --base REV       The commit the change starts from, without a queue item.
  --weight Tn      Raise the weight (T0 to T3).
  --because TEXT   With --weight: the user's reason, which allows a lower one.
  --e2e NAMES      Comma-separated tags or spec files for the scoped e2e run,
                   on top of the ones .aqua/areas names.
  --only NAMES     run: only these checks, comma-separated.
  --force          run: also run what is already green.

.aqua/areas is optional: one `glob  what  reason` per line, where * also
crosses /. `what` is a weight (T0 to T3), which wins over the built-in rules
for those files, or `e2e:name,name`, the scoped tests that cover them. The last
matching line of each kind wins.

The commands come from .aqua/state.json and run only while they are the ones
this clone trusts (aqua-state.py trust). Results stay in .git/aqua/checks.json.
Python 3 standard library only. Exit code 0 when green, 1 on a failed check, 2
on a usage or state error.
"""

import datetime
import fnmatch
import hashlib
import importlib.util
import json
import os
import re
import shlex
import statistics
import subprocess
import sys
import time

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
WEIGHTS = ("T0", "T1", "T2", "T3")
SUITES = ("lint", "typecheck", "contract", "audit", "unit", "integration", "smoke", "e2e")
SLOW = 60  # seconds; a slower check that the pull request runs is left to it
FRESH = 24 * 3600  # a green result is not reused after a day
BUDGET = {"unit": 120, "integration": 300, "smoke": 60, "e2e": 900}
E2E_EVERY = 3
NAME = re.compile(r"[\w@.:/\[\]()+-]+")

TEXT = re.compile(r"(\.(md|mdx|rst|adoc|txt)$|(^|/)(LICENSE|NOTICE|CODEOWNERS|\.gitignore|\.editorconfig|\.gitattributes)[^/]*$)", re.I)
TEXT_DIRS = re.compile(r"^(docs?|specs|design|\.aqua|\.specify|\.claude|\.github/ISSUE_TEMPLATE)/", re.I)
PAGES = re.compile(r"(^|/)(src|app|pages|content|site|website|public)/", re.I)
LOOK = re.compile(r"(\.(css|scss|sass|less|svg|png|jpe?g|gif|webp|avif|ico|woff2?|ttf|otf)$|"
                  r"(^|/)(messages|locales?|i18n|translations|lang)/.*\.(json|ya?ml|po|xliff|properties|strings|arb)$)", re.I)
MANIFEST = re.compile(r"(^|/)(package-lock\.json|pnpm-lock\.yaml|yarn\.lock|bun\.lockb?|npm-shrinkwrap\.json|"
                      r"requirements[^/]*\.txt|poetry\.lock|uv\.lock|Pipfile\.lock|pyproject\.toml|go\.(mod|sum)|"
                      r"Cargo\.(toml|lock)|Gemfile(\.lock)?|composer\.(json|lock)|pom\.xml|build\.gradle(\.kts)?|"
                      r"[^/]+\.csproj|mix\.(exs|lock)|pubspec\.(yaml|lock))$", re.I)
RUNTIME = re.compile(r"(^|/)(Dockerfile[^/]*|(docker-)?compose[^/]*\.ya?ml|tsconfig[^/]*\.json|"
                     r"(next|nuxt|vite|webpack|rollup|babel|svelte|astro|remix|metro)\.config\.\w+|\.env\.example)$|"
                     r"^(\.github/workflows|\.gitlab-ci|\.circleci)", re.I)
RUNNER = re.compile(r"(^|/)(vitest|jest|playwright|cypress|karma)\.[\w.]*(config|setup)?[\w.]*\.?\w+$|(^|/)(conftest\.py|pytest\.ini)$", re.I)
TESTS = re.compile(r"(\.(test|spec|e2e|cy)\.\w+$|(^|/)(tests?|__tests__|e2e|cypress|spec)/|(^|/)test_[^/]+\.py$|_test\.(py|go|rb)$)", re.I)
E2E_FILES = re.compile(r"((^|/)(e2e|cypress|playwright)/|\.(e2e|cy)\.\w+$|(^|/)(playwright|cypress)\.config\.\w+$)", re.I)
CODE = re.compile(r"\.(m?[jt]sx?|c[jt]s|vue|svelte|astro|py|rb|go|rs|java|kt|kts|cs|php|swift|dart|ex|exs|scala|c|cc|cpp|h|hpp|sh)$", re.I)
DATA = re.compile(r"(^|/)(migrations?|migrate|drizzle|alembic|schema)/|\.sql$|(^|/)schema\.prisma$", re.I)
# A migration that only adds, or changes a constraint or an index, keeps what is stored; these do not.
CHANGES_DATA = re.compile(
    r"(?im:\bDROP\s+(TABLE|COLUMN|TYPE|SCHEMA)\b|\bRENAME\s+(TO|COLUMN)\b|^\s*TRUNCATE\b|\bDELETE\s+FROM\b|"
    r"\bUPDATE\s+[\"`\[\w.\]]+\s+SET\b|\bALTER\s+COLUMN\s+\S+\s+(SET\s+DATA\s+)?TYPE\b|\bSET\s+NOT\s+NULL\b)|"
    r"\b(RemoveField|DeleteModel|AlterField|RenameField|RenameModel|RunPython|RunSQL|drop_(table|column)|alter_column|"
    r"rename_(table|column)|remove_column|change_column\w*|op\.execute|dropTable|dropColumn|renameColumn|renameTable|"
    r"alterColumn|changeColumn)\s*\(")
SENSITIVE = {
    "sign-in": "auth authn authz oauth oauth2 sso saml login logout signin signup password passwords session sessions "
               "csrf jwt impersonate impersonation",
    "permissions": "permission permissions rbac acl policy policies middleware",
    "money": "payment payments billing checkout refund refunds payout payouts stripe paypal deposit deposits charge charges",
    "personal data": "gdpr rodo pii",
    "secrets": "secret secrets crypto encryption vault webhook webhooks",
}
SENSITIVE = {word: kind for kind, words in SENSITIVE.items() for word in words.split()}


def load(name, file):
    spec = importlib.util.spec_from_file_location(name, os.path.join(HERE, file))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


aqua = load("aqua_state", "aqua-state.py")
Stop = aqua.StateError


def obj(value):
    return value if isinstance(value, dict) else {}


# ---- the change ---------------------------------------------------------

def changed_files(root, base):
    """Every file that differs from base: committed, uncommitted and new."""
    if aqua.git(root, "rev-parse", "--verify", "-q", base + "^{commit}") is None:
        raise Stop("{} is not a commit here".format(base))
    files = aqua.git_lines(root, "diff", "--name-only", "--no-renames", "--relative", "-z", base, "--")
    return sorted(set(files + aqua.git_lines(root, "ls-files", "--others", "--exclude-standard", "-z")))


def words(path):
    return re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", path).replace("OAuth", "oauth").lower()


def read_areas(root):
    weights, specs = [], []
    try:
        with open(os.path.join(root, ".aqua", "areas"), encoding="utf-8") as f:
            lines = f.read().splitlines()
    except OSError:
        return weights, specs
    for n, line in enumerate(lines, 1):
        parts = line.split("#")[0].split(None, 2)
        if not parts:
            continue
        what = parts[1] if len(parts) > 1 else ""
        if what in WEIGHTS:
            weights.append((parts[0], what, parts[2].strip() if len(parts) > 2 else "set in .aqua/areas"))
        elif what.startswith("e2e:") and all(NAME.fullmatch(x) for x in what[4:].split(",")):
            specs.append((parts[0], what[4:].split(",")))
        else:
            raise Stop(".aqua/areas line {}: write `glob  T0..T3 or e2e:name,name  reason`".format(n))
    return weights, specs


def weigh(root, base, path, areas):
    """(weight, reason, kind) for one changed file. kind: text, look, code or wide
    (it can reach any code, so related tests are not enough)."""
    # last match wins, and an area never hides that a file can reach everything
    for glob, weight, reason in reversed(areas):
        if fnmatch.fnmatch(path, glob):
            kind = file_rule(root, base, path)[2]
            return weight, reason, kind
    return file_rule(root, base, path)


def file_rule(root, base, path):
    if MANIFEST.search(path):
        return "T2", "dependencies", "wide"
    if TEXT_DIRS.search(path) or (TEXT.search(path) and not PAGES.search(path)):
        return "T0", "text", "text"
    if LOOK.search(path) or TEXT.search(path):
        return "T0", "copy or looks", "look"
    if RUNTIME.search(path):
        return "T2", "build or runtime configuration", "wide"
    if RUNNER.search(path):
        return "T1", "test configuration", "wide"
    if TESTS.search(path):
        return "T1", "tests", "code"
    if DATA.search(path):
        if re.search(r"\.(sql|py|rb|php|[jt]s|prisma)$", path) and CHANGES_DATA.search(added_text(root, base, path)):
            return "T3", "a migration that changes or removes stored data", "wide"
        return "T1", "database schema", "wide"
    hit = next((w for w in re.split(r"[^a-z0-9]+", words(path)) if w in SENSITIVE), None)
    if hit and CODE.search(path):
        return "T3", "{} (`{}` in the path)".format(SENSITIVE[hit], hit), "code"
    return "T1", "code" if CODE.search(path) else "not a file type AQUA knows", "code" if CODE.search(path) else "wide"


def added_text(root, base, path):
    r = aqua.run(["git", "-C", root, "diff", "--relative", "-U0", base, "--", path], root)
    text = "\n".join(l[1:] for l in (r.stdout if r else "").splitlines() if l.startswith("+") and not l.startswith("+++"))
    if text:
        return text
    try:
        with open(os.path.join(root, path), encoding="utf-8", errors="replace") as f:
            return f.read(500_000)
    except OSError:
        return "DROP TABLE"  # a deleted migration


class Change:
    def __init__(self, root, state, opts):
        self.root, self.state = root, state
        self.item = self.find_item(opts)
        self.base = opts.get("base") or obj(self.item).get("base")
        if not self.base:
            branch = obj(state.get("git")).get("defaultBranch") or "main"
            self.base = aqua.git(root, "merge-base", branch, "HEAD") or "HEAD"
        self.files = changed_files(root, self.base)
        weights, specs = read_areas(root)
        self.rules = [(f,) + weigh(root, self.base, f, weights) for f in self.files]
        self.kinds = {k for _, _, _, k in self.rules}
        self.specs = []
        for f in self.files:
            if E2E_FILES.search(f) and TESTS.search(f) and re.search(r"\.(test|spec|e2e|cy)\.\w+$", f) and \
                    os.path.isfile(os.path.join(root, f)):
                self.specs.append(f)  # its own specs always run
            hit = next((names for glob, names in reversed(specs) if fnmatch.fnmatch(f, glob)), [])
            self.specs += [n for n in hit if n not in self.specs]
        self.set_weight(opts)

    def find_item(self, opts):
        queue = [i for i in obj(self.state.get("features")).get("queue") or [] if isinstance(i, dict)]
        if opts.get("item"):
            item = next((i for i in queue if str(i.get("id")) == opts["item"]), None)
            if item is None:
                raise Stop("no item with id {} in features.queue".format(opts["item"]))
            return item
        if opts.get("base"):
            return None
        branch = aqua.git(self.root, "rev-parse", "--abbrev-ref", "HEAD") or ""
        return next((i for i in queue if i.get("base") and i.get("branch") in ("", None, branch)), None)

    def set_weight(self, opts):
        top = max(self.rules, key=lambda r: (WEIGHTS.index(r[1]), r[2] != "tests"), default=None)
        self.weight, self.why = (top[1], "{}: {}".format(top[0], top[2])) if top else ("T0", "nothing changed")
        self.floor = self.weight
        asked = opts.get("weight") or obj(self.item).get("weight")
        if asked not in WEIGHTS:
            asked = None
        if obj(self.item).get("size") == "large" and WEIGHTS.index(self.weight) < 2:
            self.weight, self.why = "T2", "a large feature"
        if asked and WEIGHTS.index(asked) > WEIGHTS.index(self.weight):
            self.weight, self.why = asked, "set by hand" if opts.get("weight") else "set when the change was sized"
        elif opts.get("weight") and WEIGHTS.index(asked) < WEIGHTS.index(self.weight):
            if not opts.get("because"):
                raise Stop("this change weighs {} ({}). Only the user lowers a weight: add --because \"<their reason>\"".format(
                    self.weight, self.why))
            self.weight, self.why = asked, "lowered from {} by the user: {}".format(self.weight, opts["because"])
        else:
            note = obj(read_ledger(self.root)["lowered"]).get(str(obj(self.item).get("id")))
            if note and asked and not opts.get("weight"):
                self.weight, self.why = asked, note


# ---- results -------------------------------------------------------------

def ledger_path(root):
    return os.path.join(os.path.dirname(aqua.local_path(root)), "checks.json")


def read_ledger(root):
    try:
        data = obj(aqua.read_json(ledger_path(root)))
    except Stop:
        data = {}  # a broken cache only costs a second run
    return {"version": 1, "lowered": obj(data.get("lowered")), "runs": [r for r in data.get("runs") or [] if isinstance(r, dict)],
            "closed": [c for c in data.get("closed") or [] if isinstance(c, dict)]}


def save_ledger(root, ledger):
    ledger["runs"], ledger["closed"] = ledger["runs"][-400:], ledger["closed"][-400:]
    aqua.write_json(ledger_path(root), ledger, private=True)


def content_key(files, suite):
    """The content a check depends on: texts change no result, and e2e specs
    none but their own."""
    h = hashlib.sha256()
    for path in sorted(files):
        if TEXT_DIRS.search(path) or (TEXT.search(path) and not PAGES.search(path) and not MANIFEST.search(path)):
            continue
        if suite in ("unit", "integration") and E2E_FILES.search(path):
            continue
        h.update("{}\0{}\n".format(path, files[path]).encode())
    return h.hexdigest()


def now():
    return datetime.datetime.now().replace(microsecond=0)


def green(ledger, name, key, command):
    for r in reversed(ledger["runs"]):
        if r.get("name") == name and r.get("key") == key and r.get("command") == command:
            if r.get("result") != "pass":
                return None
            try:
                age = (now() - datetime.datetime.fromisoformat(r["at"])).total_seconds()
            except (KeyError, ValueError, TypeError):
                return None
            return r if 0 <= age < FRESH else None
    return None


def usual(ledger, name):
    """Median seconds of the last five green runs, or None."""
    past = [r["seconds"] for r in ledger["runs"] if r.get("name") == name and r.get("result") == "pass"
            and isinstance(r.get("seconds"), (int, float))][-5:]
    return statistics.median(past) if past else None


def span(seconds):
    if seconds is None:
        return "time unknown"
    return "{:.0f} s".format(seconds) if seconds < 90 else "{:.0f} min".format(seconds / 60)


# ---- the plan ------------------------------------------------------------

def fill(command, mark, values):
    return command.replace("{" + mark + "}", values)


def scoped_e2e(command, names):
    if "{specs}" in command:
        return fill(command, "specs", " ".join(shlex.quote(n) for n in names)) if names else None
    tags = ["@critical"] + [n if n.startswith("@") else "@screen:" + n for n in names if n != "@critical" and "/" not in n]
    return fill(command, "tags", "|".join(tags))


def e2e_due(state, change, ledger):
    """(large features since the last whole run with this one, how many may wait)."""
    feats = obj(state.get("features"))
    every = obj(state.get("deploy")).get("fullE2eEvery")
    every = every if isinstance(every, int) and not isinstance(every, bool) and every > 0 else E2E_EVERY
    done = feats.get("largeSinceE2E")
    done = done if isinstance(done, int) else 0
    counted = any(c.get("item") == obj(change.item).get("id") for c in ledger["closed"]) if change.item else False
    return done + (not counted), every


def plan(root, state, change, ledger, opts):
    """[{name, act, command, why, usual}] in the order they run."""
    commands = {k: v for k, v in obj(state.get("commands")).items() if isinstance(v, str) and v.strip()}
    status = obj(state.get("checks"))
    phase, weight = opts.get("phase", "close"), WEIGHTS.index(change.weight)
    git_info = obj(state.get("git"))
    ci = git_info.get("ci") if git_info.get("landing") == "pr" and phase != "release" else None
    ci = [c for c in ci if isinstance(c, str)] if isinstance(ci, list) else []
    code = [f for f, _, _, kind in change.rules if kind == "code" and CODE.search(f)
            and not E2E_FILES.search(f) and os.path.isfile(os.path.join(root, f))]
    narrow = "wide" not in change.kinds and bool(code)
    out = []

    def add(name, act, command="", why="", scope=None):
        out.append({"name": name, "act": act, "command": command, "why": why, "scope": scope or name,
                    "usual": usual(ledger, scope or name)})

    def related(name):
        command = commands.get(name + "Related")
        return fill(command, "files", " ".join(shlex.quote(f) for f in code)) if command and narrow else None

    def check(name, why=""):
        """Run a whole check here, unless the pull request does it and it is slow."""
        command = commands.get(name)
        if not command:
            return add(name, "NONE", why="no command set")
        slow = usual(ledger, name)
        if name in ci and (slow > SLOW if slow is not None else name in ("integration", "e2e")):
            add(name, "CI", command, "the pull request runs it" + (", {} here".format(span(slow)) if slow else ""))
            part = related(name)
            if part:
                add(name, "RUN", part, "tests related to the change", name + ":related")
            return None
        return add(name, "RUN", command, why)

    if phase == "release":
        for name in ("lint", "typecheck", "contract", "audit", "unit", "integration", "smoke", "e2e"):
            check(name)
    elif not change.files or change.kinds == {"text"} and weight == 0:
        return []
    elif phase == "work":
        if commands.get("typecheck"):
            check("typecheck")
        for name in ("unit", "integration"):
            part = related(name)
            if part:
                add(name, "RUN", part, "tests related to the change", name + ":related")
            elif name == "unit" and commands.get(name) and (usual(ledger, name) or 0) <= SLOW:
                check(name)
            elif commands.get(name):
                add(name, "SKIP", why="runs at the close; no command for related tests" if narrow or not code else
                    "runs at the close; this change can reach any code")
    else:
        check("lint")
        check("typecheck")
        if weight and commands.get("contract"):
            check("contract")
        if any(r[2] == "dependencies" for r in change.rules) and commands.get("audit"):
            check("audit", "dependencies changed")
        check("unit")
        if weight:
            part = related("integration") if weight == 1 else None
            if part:
                add("integration", "RUN", part, "tests related to the change", "integration:related")
            elif commands.get("integration"):
                check("integration")
            check("smoke")
            e2e_checks(commands, e2e_due(state, change, ledger), change, weight, opts, check, add)
        elif commands.get("visual"):
            add("visual", "NONE", why="run commands.visual for the screens you touched")
    held = {"mutating": "it changes files; the user runs it", "declined": "declined by the user"}
    files = aqua.contents(root) if any(c["act"] == "RUN" for c in out) else {}
    for c in out:
        word = str(status.get(c["name"]) or "")
        if c["act"] in ("RUN", "CI") and (word in held or word.startswith("not run") and word != "not run: not set up"):
            c.update(act="SKIP", why=held.get(word, word))
        if c["act"] == "RUN":
            c["key"] = content_key(files, c["name"])
            done = None if opts.get("force") else green(ledger, c["scope"], c["key"], digest(c["command"]))
            if done:
                c.update(act="GREEN", why="passed on this content, " + done["at"].replace("T", " ")[:16])
    return out


def e2e_checks(commands, due, change, weight, opts, check, add):
    if not commands.get("e2e"):
        return add("e2e", "NONE", why="no command set")
    count, every = due
    if weight == 3:
        return check("e2e", "a sensitive change runs the whole suite")
    if weight == 2 and count >= every:
        return check("e2e", "{} large features since the last whole run".format(count))
    command = commands.get("e2eScoped")
    names = change.specs + [n for n in opts.get("e2e", []) if n not in change.specs]
    if command:
        command = scoped_e2e(command, names)
    if command:
        add("e2e", "RUN", command, "only what the change touched", "e2e:scoped")
    else:
        add("e2e", "SKIP", why="name what the change touched with --e2e, or map it in .aqua/areas"
            if commands.get("e2eScoped") else "no e2eScoped command; the whole suite is not run instead")
    if weight == 2:
        add("e2e", "LATER", why="the whole suite waits: {} of {} large features, or a release".format(count, every))
    return None


def digest(command):
    return hashlib.sha256(command.encode()).hexdigest()[:16]


def show(change, checks, phase):
    label = {"T0": "no change to behaviour", "T1": "a small change", "T2": "a feature or a wide change",
             "T3": "sensitive"}[change.weight]
    print("weight: {}, {} ({})".format(change.weight, label, change.why))
    print("files: {} changed since {}".format(len(change.files), str(change.base)[:12]))
    if not checks:
        print("Nothing to run: only text changed." if change.files else "Nothing to run: no file changed.")
        return
    for c in checks:
        note = c["why"]
        if c["act"] == "RUN":
            note = ", ".join(x for x in (note, span(c["usual"])) if x)
        print("{:5} {:12} {}{}".format(c["act"], c["name"], note, "\n      " + c["command"] if c["act"] == "RUN" else ""))
    todo = [c for c in checks if c["act"] == "RUN"]
    known = sum(c["usual"] or 0 for c in todo)
    if todo:
        print("here: {} check(s), about {}{}".format(len(todo), span(known), " plus the ones never timed"
                                                      if any(c["usual"] is None for c in todo) else ""))
    if known > SLOW:
        print("Run this in the background and go on with work that does not touch these files.")
    if phase == "close" and change.weight == "T0":
        print("Look at the screens the change touches.")


# ---- running -------------------------------------------------------------

def environment(root, state, local):
    env = dict(os.environ)
    ci = obj(state.get("checkEnv")).get("CI")
    if isinstance(ci, str):
        env["CI"] = ci
    for key in aqua.blank_keys(root, state, local):
        env[key] = ""
    return env


NOTHING = re.compile(r"\bno tests? (files? )?(found|ran|matched)|\b0 tests? (passed|ran)|Total: 0 tests", re.I)


def execute(root, check, env):
    log = os.path.join(os.path.dirname(aqua.local_path(root)), "logs", check["scope"].replace(":", "-") + ".log")
    os.makedirs(os.path.dirname(log), mode=0o700, exist_ok=True)
    start = time.time()
    with open(log, "wb") as f:
        code = subprocess.run(check["command"], shell=True, cwd=root, env=env, stdin=subprocess.DEVNULL,
                              stdout=f, stderr=subprocess.STDOUT).returncode
    with open(log, encoding="utf-8", errors="replace") as f:
        text = f.read()
    return code, round(time.time() - start, 1), text, log


def tail(text, lines=60, size=6000):
    text = re.sub(r"\x1b\[[0-9;?]*[A-Za-z]", "", text).rstrip()
    return "\n".join(text.splitlines()[-lines:])[-size:]


def refuse_untrusted(root, state, local):
    asks = [l for l in aqua.trust_report(root, state, local.get("trusted")) if "AQUA.md changed" not in l]
    if asks:
        raise Stop(asks[0])


def cmd_run(root, state, opts):
    _, local = aqua.load_local(root)
    ledger, change = read_ledger(root), Change(root, state, opts)
    checks = plan(root, state, change, ledger, opts)
    phase, only = opts.get("phase", "close"), opts.get("only")
    # a change of text runs no command, so it needs no trust, unless rules
    # nobody here has seen could be what made it one
    if any(c["act"] == "RUN" and (not only or c["name"] in only) for c in checks) or \
            os.path.isfile(os.path.join(root, ".aqua", "areas")):
        refuse_untrusted(root, state, local)
    print("weight: {} ({})".format(change.weight, change.why))
    env, compare, passed = None, [], []
    for c in checks:
        if only and c["name"] not in only:
            continue
        if c["act"] != "RUN":
            print("{:5} {:12} {}".format(c["act"], c["name"], c["why"]))
            if c["act"] == "GREEN":
                passed.append(c)
            continue
        env = env or environment(root, state, local)
        code, seconds, text, log = execute(root, c, env)
        empty = code == 0 and c["scope"] == "e2e:scoped" and NOTHING.search(text)
        known = code != 0 and obj(state.get("checks")).get(c["name"]) == "known failures"
        ledger["runs"].append({"name": c["scope"], "key": c["key"], "command": digest(c["command"]),
                               "result": "compare" if known else "pass" if code == 0 and not empty else "fail",
                               "seconds": seconds, "at": now().isoformat(), "item": obj(change.item).get("id") or "",
                               "phase": phase})
        save_ledger(root, ledger)
        if empty:
            print("EMPTY {:12} it selected no test, so it proves nothing. Fix commands.e2eScoped, the names in "
                  ".aqua/areas or --e2e.\n      {}".format(c["name"], c["command"]))
            return 1
        if known:
            compare.append(c["name"])
            print("CHECK {:12} {} failed; it has known failures. Compare with the run before the first edit "
                  "(testing.md): {}".format(c["name"], span(seconds), log))
            continue
        if code != 0:
            print("FAIL  {:12} exit {} after {}. The end of {}:\n{}".format(c["name"], code, span(seconds), log, tail(text)))
            return 1
        passed.append(c)
        print("PASS  {:12} {}{}".format(c["name"], span(seconds), " ({})".format(c["why"]) if c["why"] else ""))
        limit = BUDGET.get(c["scope"])
        if limit and seconds > limit:
            print("SLOW  {:12} over its budget of {}. Offer the user a queue item that splits or speeds it up.".format(
                c["name"], span(limit)))
    if only or phase == "work":
        print("green so far; the close still runs the rest" if phase == "work" else "green: only " + ", ".join(only))
        return 0
    close(root, change, checks, passed, compare, ledger, phase, opts)
    return 0


def close(root, change, checks, passed, compare, ledger, phase, opts):
    """Record a green close: evidence for `aqua-state.py step ID tests`, the
    weight, and the e2e counter."""
    left = [c["name"] for c in checks if c["act"] == "CI"]
    item_id = obj(change.item).get("id") or ""
    path, state = aqua.load_state(root)
    feats = state.setdefault("features", {})
    whole = next((c for c in checks if c["scope"] == "e2e" and c["act"] in ("RUN", "GREEN", "CI")), None)
    before = any(c.get("item") == item_id and item_id for c in ledger["closed"])
    if whole:
        feats["largeSinceE2E"] = 0
        feats["lastE2E"] = {"date": aqua.today(), "result": "left to the pull request" if whole["act"] == "CI" else "passed"}
    elif change.weight == "T2" and obj(change.item).get("size") == "large" and not before and phase == "close":
        feats["largeSinceE2E"] = e2e_due(state, change, ledger)[0]
    item = next((i for i in feats.get("queue") or [] if isinstance(i, dict) and item_id and i.get("id") == item_id), None)
    if item is not None and phase == "close":
        item["weight"] = change.weight
        if opts.get("because"):
            ledger["lowered"][item_id] = change.why
        if item.get("size") == "large":
            if not isinstance(item.get("steps"), dict):
                item["steps"] = {}
            item["steps"]["tests"] = True
    if whole or item is not None:
        aqua.write_json(path, aqua.ordered(state), private=False)
    done = now()
    ledger["closed"] = [c for c in ledger["closed"] if not (item_id and c.get("item") == item_id)]
    ledger["closed"].append({
        "item": item_id, "weight": change.weight, "phase": phase, "at": done.isoformat(),
        "started": started(root, change, ledger, item_id), "key": content_key(aqua.contents(root), "e2e"),
        "seconds": round(sum(r.get("seconds") or 0 for r in ledger["runs"] if item_id and r.get("item") == item_id)),
        "results": {c["name"]: {"RUN": "passed", "GREEN": "passed", "CI": "on the pull request"}.get(c["act"], c["why"])
                    + (" (related tests)" if c["scope"].endswith(":related") else " (scoped)" if c["scope"] == "e2e:scoped" else "")
                    for c in checks if c["act"] in ("RUN", "GREEN", "CI", "SKIP") and c["name"] not in compare},
        "left": left})
    save_ledger(root, ledger)
    late = changed_since_gate(root, item_id)
    if late:
        print("REVIEW {} file(s) changed after the security gate passed: {}. Review those changes before the commit "
              "(security-method.md).".format(len(late), ", ".join(late[:8]) + (", ..." if len(late) > 8 else "")))
    print("green{}{}".format("" if not left else "; the pull request still has to pass " + ", ".join(left),
                             "" if not compare else "; compare the known failures of " + ", ".join(compare)))


def changed_since_gate(root, item_id):
    """Code files that differ from what the item's security gate saw."""
    seen = obj(aqua.read_json(aqua.gate_path(root))).get(item_id) if item_id else None
    if not isinstance(seen, dict):
        return []
    files = aqua.contents(root)
    return sorted(f for f in set(files) | set(seen) if files.get(f) != seen.get(f)
                  and not TEXT_DIRS.search(f) and not TEXT.search(f) and not TESTS.search(f))


def started(root, change, ledger, item_id):
    """When work on the change began: its branch's creation, or its first check."""
    branch = aqua.git(root, "rev-parse", "--abbrev-ref", "HEAD") or ""
    default = obj(change.state.get("git")).get("defaultBranch") or "main"
    if branch not in ("HEAD", "", default):
        log = (aqua.git(root, "reflog", "show", "--date=unix", "--format=%gd", branch) or "").splitlines()
        m = re.search(r"\{(\d+)\}", log[-1]) if log else None
        if m:
            return datetime.datetime.fromtimestamp(int(m.group(1))).isoformat()
    first = next((r for r in ledger["runs"] if item_id and r.get("item") == item_id), None)
    return first["at"] if first else ""


# ---- suggest and metrics ---------------------------------------------------

def cmd_suggest(root, state):
    commands = {k: v for k, v in obj(state.get("commands")).items() if isinstance(v, str)}
    try:
        with open(os.path.join(root, "package.json"), encoding="utf-8") as f:
            scripts = obj(obj(json.load(f)).get("scripts"))
    except (OSError, ValueError):
        scripts = {}
    used = " ".join(commands.values())
    found = False
    runner = "pnpm" if os.path.exists(os.path.join(root, "pnpm-lock.yaml")) else \
        "yarn" if os.path.exists(os.path.join(root, "yarn.lock")) else "npm run"
    for name, text in scripts.items():
        if not isinstance(text, str) or not re.match(r"test\b|e2e\b|integration\b", name) or re.search(r"watch|:ui|debug", name):
            continue
        called = re.search(r"(^|\s){}(\s|$)".format(re.escape(name)), used) or \
            (name == "test" and re.search(r"\b(npm|pnpm|yarn|bun)( run)? test(\s|$)", used))
        if not called:
            found = True
            print("MISSING {} {}: no command in the state file runs this test script. Ask which it is "
                  "(usually `integration`) and record it.".format(runner, name))
    for suite in ("unit", "integration"):
        if commands.get(suite) and not commands.get(suite + "Related"):
            name = next((n for n in sorted(scripts, key=len, reverse=True)
                         if re.search(r"(^|\s){}(\s|$)".format(re.escape(n)), commands[suite])), None)
            text = scripts.get(name) if name else commands[suite]
            related = related_command(root, text if isinstance(text, str) else "")
            if related:
                found = True
                print("RELATED {}Related: {}".format(suite, related))
    if not isinstance(obj(state.get("git")).get("ci"), list) and os.path.isdir(os.path.join(root, ".github", "workflows")):
        found = True
        print("CI git.ci: list the commands a required check on every pull request runs, such as [\"lint\", \"unit\"]. "
              "Read .github/workflows first.")
    if not found:
        print("suggest: nothing missing")


def related_command(root, text):
    if re.search(r"[;&|<>`$]", text):
        return None
    tool = "pnpm exec " if os.path.exists(os.path.join(root, "pnpm-lock.yaml")) else \
        "yarn " if os.path.exists(os.path.join(root, "yarn.lock")) else "npm exec --no -- "
    m = re.fullmatch(r"((?:\w+=\S*\s+)*)vitest(?:\s+run)?((?:\s+--?\S+(?:\s+[^-\s]\S*)?)*)", text.strip())
    if m:
        return "{}{}vitest related --run --passWithNoTests{} {{files}}".format(m.group(1), tool, m.group(2))
    m = re.fullmatch(r"((?:\w+=\S*\s+)*)jest((?:\s+--?\S+)*)", text.strip())
    if m:
        return "{}{}jest --passWithNoTests{} --findRelatedTests {{files}}".format(m.group(1), tool, m.group(2))
    return None


GOALS = {"T0": 10, "T1": 10, "T2": 24 * 60, "T3": 24 * 60}


def cmd_metrics(root, state):
    ledger = read_ledger(root)
    closed = [c for c in ledger["closed"] if c.get("item")]
    print("closed changes measured here: {}".format(len(closed)))
    for weight in WEIGHTS:
        mine = [c for c in closed if c.get("weight") == weight]
        spans = []
        for c in mine:
            try:
                spans.append((datetime.datetime.fromisoformat(c["at"]) - datetime.datetime.fromisoformat(c["started"])).total_seconds() / 60)
            except (KeyError, ValueError, TypeError):
                pass
        if mine:
            print("{}: {} change(s), start to green close {} (goal {}), checks here {} each".format(
                weight, len(mine), "median {:.0f} min".format(statistics.median(spans)) if spans else "not timed",
                "10 min" if GOALS[weight] == 10 else "a day", span(statistics.median(c.get("seconds") or 0 for c in mine))))
    ids = {c["item"] for c in closed}
    for suite in ("unit", "integration", "e2e"):
        runs = [r for r in ledger["runs"] if r.get("name") == suite and r.get("item") in ids]
        if runs and ids:
            print("{}: {:.1f} whole run(s) per change (goal 1 or less), {} each".format(
                suite, len(runs) / len(ids), span(statistics.median(r.get("seconds") or 0 for r in runs))))
    history = [h for h in obj(state.get("features")).get("history") or [] if isinstance(h, dict)]
    if history:
        fixes = sum(1 for h in history if re.match(r"(fix|hotfix|revert)\b", str(h.get("branch") or h.get("title") or ""), re.I))
        print("weight recorded: {} of {} closed items; fixes: {:.0f}% of them (goal 16% or less)".format(
            sum(1 for h in history if h.get("weight")), len(history), 100 * fixes / len(history)))


# ---- main ------------------------------------------------------------------

def options(args, run):
    opts, args = {}, list(args)
    lists = ("--e2e", "--only")
    while args:
        a = args.pop(0)
        if a == "--force" and run:
            opts["force"] = True
            continue
        if a not in ("--phase", "--item", "--base", "--weight", "--because") + lists or not args or (a == "--only" and not run):
            raise Stop("unknown or incomplete option {}; run with --help".format(a))
        value = args.pop(0)
        opts[a[2:]] = [x for x in value.split(",") if x] if a in lists else value
    if opts.get("phase", "close") not in ("work", "close", "release"):
        raise Stop("--phase is work, close or release")
    if "weight" in opts and opts["weight"] not in WEIGHTS:
        raise Stop("--weight is one of {}".format(", ".join(WEIGHTS)))
    if any(not NAME.fullmatch(n) for n in opts.get("e2e", [])):
        raise Stop("--e2e takes tags or spec file names, comma-separated")
    if any(n not in SUITES for n in opts.get("only", [])):
        raise Stop("--only takes {}".format(", ".join(SUITES)))
    if str(opts.get("base") or "").startswith("-"):
        raise Stop("--base takes a commit")
    return opts


def main(argv):
    root = None
    if len(argv) >= 2 and argv[0] == "--root":
        root, argv = argv[1], argv[2:]
    if not argv or argv[0] in ("-h", "--help", "help"):
        print(__doc__.strip())
        return 0
    root = aqua.find_root(root or os.getcwd())
    try:
        if argv[0] not in ("plan", "run", "suggest", "metrics"):
            raise Stop("unknown command; run with --help")
        _, state = aqua.load_state(root)
        if state is None:
            raise Stop("no .aqua/state.json here")
        if aqua.git(root, "rev-parse", "--verify", "-q", "HEAD") is None:
            raise Stop("this needs a git repository with a commit")
        if argv[0] == "suggest":
            cmd_suggest(root, state)
        elif argv[0] == "metrics":
            cmd_metrics(root, state)
        else:
            opts = options(argv[1:], argv[0] == "run")
            if argv[0] == "run":
                return cmd_run(root, state, opts)
            change = Change(root, state, opts)
            show(change, plan(root, state, change, read_ledger(root), opts), opts.get("phase", "close"))
    except Stop as e:
        print("checks: {}".format(e), file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
