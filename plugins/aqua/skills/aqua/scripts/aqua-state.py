#!/usr/bin/env python3
"""AQUA's state helper: the local store, the v1 to v2 migration, the trust
check and the repository visibility check.

Usage: python3 aqua-state.py [--root DIR] <command> [args]

  path                   Print where the local store lives.
  preflight              Run before every stage. Migrates a v1 state file,
                         moves a pre-git local store into git, checks the
                         repository's visibility and compares the committed
                         commands, checkEnv and .aqua/AQUA.md with what this
                         clone last trusted, checks the state file against
                         the schema, looks for copies of AQUA's skills in
                         .claude/skills and for traces of an earlier setup,
                         lists open steps only the user can take, and says
                         when the running plugin is older than the one this
                         clone last ran. Lines that start
                         with ASK need the user's answer before any project
                         command runs.
  trust                  Record the committed commands, checkEnv keys and
                         .aqua/AQUA.md as trusted by this clone.
  env                    Print the keys every project command runs with
                         blanked: the union of the committed checkEnv, the
                         trusted checkEnv and env-scan's blank list.
  local get [KEY]        Print the local store, or one dotted key, as JSON.
  local set KEY JSON     Set a dotted key.
  local add KEY JSON     Append to the list at KEY.
  local update KEY ID JSON
                         Merge JSON into the item of the list at KEY whose
                         "id" is ID.
  local del KEY          Remove a dotted key.
  legacy [--marker WORD]...
                         List what an earlier setup left in the project, by
                         path and name: references to files that are gone,
                         code that calls Figma's API, raw Figma files, dead
                         npm scripts, files holding a work-mode marker, and
                         merged local branches. Never prints contents.
                         aqua-adapt's cleanup plan starts from it.
  docs-check             Check that every reference to a section of
                         docs/aqua.md (`docs/aqua.md#anchor`, or the file
                         named with a quoted section title on the same
                         line) names a heading that exists, across the
                         tracked text files. Prints file:line and the
                         reference, never contents. Exit 1 on a miss.
  trace [SPEC_DIR]       Check a large feature's Spec Kit trace: spec.md,
                         plan.md and tasks.md exist, the tasks carry Spec
                         Kit's task numbers (T001), the spec its
                         requirement numbers (FR-001), and no task is left
                         open. SPEC_DIR defaults to the spec of the queue
                         item on the current branch. Prints one GAP line
                         per finding. Exit 0 whatever it finds: a gap is
                         named in the summary, never a block.
  tidy                   Move every key outside the state schema (see
                         schema_problems) to the local store's `unmapped`
                         and rewrite the state file.
  start ID --size small|large [--weight Tn] [--title TEXT]
                         Begin a change: put it first in the queue, or update
                         its item, with the current branch and commit as
                         `branch` and `base`. A large item whose spec exists
                         continues it: research and questions are noted.
  close ID               End a change after a green checks.py run: move its item
                         to the history with its weight, results, steps, trace
                         gaps and date. Names the steps that are missing or
                         were skipped.
  step ID NAME [--skip REASON]
                         Record a step of the large feature ID in the queue
                         as done, or as skipped with the user's yes and the
                         reason. NAME is one of the steps in STEPS. The
                         guard holds back code and commits of a large
                         feature until planShown (and, with a tracker on,
                         tasksSynced) are recorded. `tests` needs a green run
                         of checks.py and `securityGate` a passed gate.
  migrate                Migrate a v1 state file (preflight does this).
  history                List commits whose state file or docs/aqua.md hold
                         data that belongs in the local store. Prints commit
                         ids and field names, never values.

The local store is <git common dir>/aqua/local.json: one per clone, shared by
its worktrees, never committed. Before `git init` it is .aqua/local.json with
a .aqua/.gitignore that ignores it. No value from it is ever printed except
by `local get` and `env`.

Python 3 standard library only. Exit code 0 on success, 1 on a usage or
state error, with the reason on stderr.
"""

import datetime
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile

STATE_VERSION = 2
LOCAL_VERSION = 1
STATE_REL = os.path.join(".aqua", "state.json")
AQUA_MD_REL = os.path.join(".aqua", "AQUA.md")
PRE_GIT_REL = os.path.join(".aqua", "local.json")
# The steps of a large feature, in order (aqua-feature, section 3).
STEPS = ("research", "questions", "trackerOpen", "architectureApproved", "specify", "planShown", "tasksSynced",
         "securityGate", "excessReview", "tests")
# The state file's schema, as references/state.md defines it.
STATE_KEYS = {
    "version": int, "language": str, "project": dict, "stack": dict, "deploy": dict, "git": dict,
    "commands": dict, "parts": list, "checks": dict, "checkEnv": dict, "contract": dict, "adapt": dict,
    "toolkit": dict, "agents": list, "tracker": dict, "stages": dict, "decisions": list,
    "features": dict, "design": dict, "security": dict, "structure": dict,
}
FEATURE_KEYS = {"largeSinceE2E", "lastE2E", "queue", "history"}
ITEM_KEYS = {
    "decisions": {"stage", "question", "answer", "date"},
    "features.queue": {"id", "title", "size", "weight", "spec", "branch", "base", "screens", "steps",
                       "map", "note"},
    "features.history": {"id", "title", "size", "weight", "spec", "branch", "pr", "tracker", "tests",
                         "screens", "steps", "traceGaps", "map", "date"},
}
PERMISSIONS = ("autoPush", "autoSync", "autoDeploy")
# v1 field -> permission name in the local store
V1_PERMISSIONS = {
    ("git", "autoPush"): "autoPush",
    ("tracker", "autoSync"): "autoSync",
    ("deploy", "autoDeploy"): "autoDeploy",
}
# Decisions that name hosts, accounts, access or weaknesses stay on this
# machine. Deploy-stage decisions always do.
PRIVATE_DECISION = re.compile(
    r"(secret|token|passw|credential|api[ _-]?key|\bssh\b|firewall|"
    r"vulnerab|exploit|\bcve-|leak|exposed|rotat\w* (the |a |this )?keys?|"
    r"\bip address|\bhostname|\bvps\b|auth bypass|security finding)",
    re.I)
ENV_SCAN = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                        "..", "..", "aqua-adapt", "scripts", "env-scan.py")
GIT_TIMEOUT = 30
GH_TIMEOUT = 20


class StateError(Exception):
    pass


def today():
    return datetime.date.today().isoformat()


def run(cmd, cwd, timeout=GIT_TIMEOUT):
    try:
        r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=timeout)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return r


def git(root, *args):
    r = run(["git", "-C", root] + list(args), root)
    if r is None or r.returncode != 0:
        return None
    return r.stdout.strip()


def git_lines(root, *args):
    r = run(["git", "-C", root, "-c", "core.quotepath=off"] + list(args), root)
    if r is None or r.returncode != 0:
        raise StateError("git {} failed".format(" ".join(args[:2])))
    return [x for x in r.stdout.split("\0") if x]


def contents(root):
    """{path: hash} of the working tree without ignored files, the same for a
    file before and after it is committed. Writes nothing into git."""
    out = {}
    for line in git_lines(root, "ls-files", "-s", "-z"):
        meta, path = line.split("\t", 1)
        mode, blob, _ = meta.split(" ")
        out[path] = mode + " " + blob
    algorithm = "sha256" if any(len(v) > 50 for v in out.values()) else "sha1"
    for path in set(git_lines(root, "ls-files", "-m", "-d", "-o", "--exclude-standard", "-z")):
        full = os.path.join(root, path)
        try:
            if os.path.islink(full):
                mode, data = "120000", os.fsencode(os.readlink(full))
            else:
                with open(full, "rb") as f:
                    data = f.read()
                mode = "100755" if os.access(full, os.X_OK) else "100644"
        except OSError:
            out.pop(path, None)
            continue
        out[path] = mode + " " + hashlib.new(algorithm, b"blob %d\0" % len(data) + data).hexdigest()
    return out


def gate_path(root):
    """What each open item's code was when its security gate passed."""
    return os.path.join(os.path.dirname(local_path(root)), "gated.json")


def find_root(start):
    """The folder that holds .aqua/state.json, searching up to the git root;
    without one, the git root; without git, start."""
    start = os.path.abspath(start)
    top = git(start, "rev-parse", "--show-toplevel")
    d = start
    while True:
        if os.path.isfile(os.path.join(d, STATE_REL)):
            return d
        if top and os.path.samefile(d, top):
            return top
        parent = os.path.dirname(d)
        if parent == d:
            return top or start
        d = parent


def local_path(root):
    common = git(root, "rev-parse", "--path-format=absolute", "--git-common-dir")
    if common is None:
        common = git(root, "rev-parse", "--git-common-dir")
        if common is not None and not os.path.isabs(common):
            common = os.path.normpath(os.path.join(root, common))
    if common:
        return os.path.join(common, "aqua", "local.json")
    return os.path.join(root, PRE_GIT_REL)


def read_json(path):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return None
    except ValueError as e:
        raise StateError("{} is not valid JSON ({}); fix it by hand".format(path, e.__class__.__name__))


def write_json(path, data, private):
    folder = os.path.dirname(path)
    os.makedirs(folder, mode=0o700 if private else 0o777, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=folder, prefix=".tmp-", suffix=".json")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
            f.write("\n")
        if private:
            os.chmod(tmp, 0o600)
        elif os.path.exists(path):
            os.chmod(tmp, os.stat(path).st_mode & 0o777)
        else:
            os.chmod(tmp, 0o644)
        os.replace(tmp, path)
    except BaseException:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise


def empty_local():
    return {
        "version": LOCAL_VERSION,
        "permissions": {p: False for p in PERMISSIONS},
        "deploy": {"details": {}},
        "constraints": [],
        "forUser": [],
        "securityDebt": [],
        "trackerPrivate": False,
        "decisions": [],
        "trusted": {},
        "visibility": {},
    }


def load_local(root):
    path = local_path(root)
    data = read_json(path)
    if data is None:
        return path, empty_local()
    if not isinstance(data, dict):
        raise StateError("{} does not hold a JSON object".format(path))
    if data.get("version", LOCAL_VERSION) > LOCAL_VERSION:
        raise StateError("the local store was written by a newer AQUA; update the plugin")
    base = empty_local()
    for k, v in base.items():
        data.setdefault(k, v)
    for p in PERMISSIONS:
        data["permissions"].setdefault(p, False)
    return path, data


def save_local(root, path, data):
    write_json(path, data, private=True)
    if path.endswith(PRE_GIT_REL):
        ignore = os.path.join(root, ".aqua", ".gitignore")
        lines = []
        if os.path.exists(ignore):
            with open(ignore, encoding="utf-8") as f:
                lines = f.read().splitlines()
        if "local.json" not in lines:
            with open(ignore, "a", encoding="utf-8") as f:
                f.write("local.json\n")


def load_state(root):
    path = os.path.join(root, STATE_REL)
    data = read_json(path)
    if data is not None and not isinstance(data, dict):
        raise StateError("{} does not hold a JSON object".format(STATE_REL))
    return path, data


# ---- dotted keys -------------------------------------------------------

def split_key(key):
    if not re.fullmatch(r"[A-Za-z0-9_\-]+(\.[A-Za-z0-9_\-]+)*", key or ""):
        raise StateError("bad key: {}".format(key))
    return key.split(".")


def get_key(data, key):
    cur = data
    for part in split_key(key):
        if isinstance(cur, list) and part.isdigit() and int(part) < len(cur):
            cur = cur[int(part)]
        elif isinstance(cur, dict) and part in cur:
            cur = cur[part]
        else:
            raise StateError("no such key: {}".format(key))
    return cur


def parent_of(data, key, create):
    parts = split_key(key)
    cur = data
    for part in parts[:-1]:
        if isinstance(cur, dict):
            if part not in cur:
                if not create:
                    raise StateError("no such key: {}".format(key))
                cur[part] = {}
            cur = cur[part]
        elif isinstance(cur, list) and part.isdigit() and int(part) < len(cur):
            cur = cur[int(part)]
        else:
            raise StateError("no such key: {}".format(key))
    return cur, parts[-1]


def parse_value(text):
    try:
        return json.loads(text)
    except ValueError:
        raise StateError("the value must be JSON, for example true, \"text\" or {\"id\": \"x\"}")


def check_permission_value(key, value):
    if key.startswith("permissions"):
        vals = value.values() if isinstance(value, dict) else [value]
        if any(not isinstance(v, bool) for v in vals):
            raise StateError("permissions take true or false")


# ---- migration ---------------------------------------------------------

def is_private_decision(d):
    if not isinstance(d, dict):
        return False
    if str(d.get("stage", "")).lower() == "deploy":
        return True
    text = " ".join(str(d.get(k, "")) for k in ("question", "answer"))
    return bool(PRIVATE_DECISION.search(text))


def migrate(state, local):
    """Move local-class data from a v1 state into the local store. Returns
    (moved field names, permissions that were true)."""
    moved, asked = [], []
    for (section, field), name in V1_PERMISSIONS.items():
        block = state.get(section)
        if isinstance(block, dict) and field in block:
            if block.pop(field) is True:
                asked.append(name)
            moved.append("{}.{}".format(section, field))
    deploy = state.get("deploy")
    if isinstance(deploy, dict) and "details" in deploy:
        details = deploy.pop("details")
        if details:
            merged = dict(details) if isinstance(details, dict) else {"v1": details}
            merged.update(local["deploy"].get("details") or {})
            local["deploy"]["details"] = merged
        moved.append("deploy.details")
    project = state.get("project")
    if isinstance(project, dict) and "constraints" in project:
        for c in project.pop("constraints") or []:
            if c not in local["constraints"]:
                local["constraints"].append(c)
        moved.append("project.constraints")
    adapt = state.get("adapt")
    if isinstance(adapt, dict) and "forUser" in adapt:
        for item in adapt.pop("forUser") or []:
            if item not in local["forUser"]:
                local["forUser"].append(item)
        moved.append("adapt.forUser")
    decisions = state.get("decisions")
    if isinstance(decisions, list):
        keep, private = [], []
        for d in decisions:
            (private if is_private_decision(d) else keep).append(d)
        if private:
            local["decisions"].extend(x for x in private if x not in local["decisions"])
            state["decisions"] = keep
            moved.append("decisions ({})".format(len(private)))
    state["version"] = STATE_VERSION
    for path in unknown_keys(state):
        local.setdefault("unmapped", {})[path] = delete_path(state, path)
        moved.append(path)
    return moved, asked


def ordered(state):
    """Keep "version" first so the committed diff stays small."""
    out = {"version": state.get("version")}
    out.update((k, v) for k, v in state.items() if k != "version")
    return out


def cmd_migrate(root, quiet=False):
    spath, state = load_state(root)
    if state is None:
        if not quiet:
            print("state: none")
        return []
    version = state.get("version", 1)
    if not isinstance(version, int) or version > STATE_VERSION:
        raise StateError("{} has version {}; this AQUA reads up to {}. Update the plugin.".format(
            STATE_REL, version, STATE_VERSION))
    if version == STATE_VERSION:
        if not quiet:
            print("state: v{}, nothing to migrate".format(STATE_VERSION))
        return []
    lpath, local = load_local(root)
    moved, asked = migrate(state, local)
    save_local(root, lpath, local)
    write_json(spath, ordered(state), private=False)
    lines = ["migrated: state v1 to v2; moved to the local store: {}".format(", ".join(moved) or "nothing")]
    for name in asked:
        lines.append("ASK permission {}: it was true in the committed state. Standing permissions now "
                     "live only in the local store; ask the user before setting it again.".format(name))
    if moved:
        lines.append("note: earlier commits still hold the moved fields; `aqua-state.py history` lists them")
    lines.append("note: commit .aqua/state.json on its own as the migration")
    for line in lines:
        print(line)
    return lines


# ---- pre-git store -----------------------------------------------------

def relocate_pre_git(root):
    old = os.path.join(root, PRE_GIT_REL)
    new = local_path(root)
    if os.path.abspath(old) == os.path.abspath(new) or not os.path.exists(old):
        return None
    if os.path.exists(new):
        raise StateError("both {} and {} exist; merge them by hand".format(PRE_GIT_REL, new))
    data = read_json(old)
    write_json(new, data, private=True)
    os.unlink(old)
    ignore = os.path.join(root, ".aqua", ".gitignore")
    if os.path.exists(ignore):
        with open(ignore, encoding="utf-8") as f:
            rest = [l for l in f.read().splitlines() if l.strip() != "local.json"]
        if rest:
            with open(ignore, "w", encoding="utf-8") as f:
                f.write("\n".join(rest) + "\n")
        else:
            os.unlink(ignore)
    return "moved the local store into git's folder"


# ---- visibility --------------------------------------------------------

GITHUB = re.compile(r"github\.com[:/]+([A-Za-z0-9_.\-]+)/([A-Za-z0-9_.\-]+?)(?:\.git)?/?$")


def visibility(root, state):
    remote_name = ((state or {}).get("git") or {}).get("remote") or "origin"
    url = git(root, "remote", "get-url", remote_name)
    if url is None:
        remotes = (git(root, "remote") or "").split()
        if not remotes:
            return "no remote"
        url = git(root, "remote", "get-url", remotes[0])
    url = url or ""
    if url.startswith(("/", "./", "../", "file://")) or re.match(r"^[A-Za-z]:[\\/]", url):
        return "local remote"
    m = GITHUB.search(url)
    if not m:
        return "unknown"
    r = run(["gh", "repo", "view", "{}/{}".format(m.group(1), m.group(2)),
             "--json", "visibility", "--jq", ".visibility"], root, timeout=GH_TIMEOUT)
    if r is None or r.returncode != 0:
        return "unknown"
    v = r.stdout.strip().lower()
    return v if v in ("public", "private", "internal") else "unknown"


# ---- trust -------------------------------------------------------------

def sha256_file(path):
    try:
        with open(path, "rb") as f:
            return hashlib.sha256(f.read()).hexdigest()
    except FileNotFoundError:
        return None


def snapshot(root, state):
    state = state or {}
    commands = state.get("commands") if isinstance(state.get("commands"), dict) else {}
    check_env = state.get("checkEnv") if isinstance(state.get("checkEnv"), dict) else {}
    return {
        "commands": {k: v for k, v in commands.items() if isinstance(v, str)},
        "checkEnv": sorted(k for k in check_env if k != "CI"),
        "aquaMd": sha256_file(os.path.join(root, AQUA_MD_REL)),
        "areas": sha256_file(os.path.join(root, ".aqua", "areas")),
    }


def trust_report(root, state, trusted):
    now = snapshot(root, state)
    if not trusted:
        named = sorted(k for k, v in now["commands"].items() if v)
        if not named and not now["aquaMd"] and not now["areas"]:
            return []
        return ["ASK trust new: this clone has not trusted this project's commands yet. Show the user "
                "{}, then run `aqua-state.py trust` after a yes.".format(" and ".join(
                    (["commands " + ", ".join(named)] if named else []) +
                    ([".aqua/AQUA.md"] if now["aquaMd"] else []) +
                    ([".aqua/areas, which sets how much testing a file gets"] if now["areas"] else [])))]
    out = []
    old = trusted.get("commands", {})
    changed = sorted(k for k in set(old) | set(now["commands"])
                     if old.get(k, "") != now["commands"].get(k, ""))
    if changed:
        out.append("ASK trust commands changed: {}. Show the user the old and new command for each "
                   "and run none of them before a yes.".format(", ".join(changed)))
    dropped = sorted(set(trusted.get("checkEnv", [])) - set(now["checkEnv"]))
    if dropped:
        out.append("ASK trust checkEnv dropped: {}. These keys stay blank until the user agrees "
                   "to unblank them.".format(", ".join(dropped)))
    if trusted.get("aquaMd") != now["aquaMd"]:
        out.append("ASK trust .aqua/AQUA.md changed since this clone trusted it. Show the user "
                   "`git diff` of it before following it.")
    if trusted.get("areas") != now["areas"]:
        out.append("ASK trust .aqua/areas changed: it sets how much testing a file gets. Show the user `git diff` "
                   "of it.")
    return out


def blank_keys(root, state, local):
    keys = set()
    check_env = (state or {}).get("checkEnv")
    if isinstance(check_env, dict):
        keys.update(k for k in check_env if k != "CI")
    keys.update((local.get("trusted") or {}).get("checkEnv", []))
    if os.path.isfile(ENV_SCAN):
        r = run([sys.executable, ENV_SCAN, root], root, timeout=120)
        if r is not None and r.returncode == 0:
            for line in r.stdout.splitlines():
                line = line.strip()
                if line.startswith("blank for checks:"):
                    rest = line.split(":", 1)[1].strip()
                    if rest != "none":
                        keys.update(k.strip() for k in rest.split(",") if k.strip())
    return sorted(k for k in keys if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", k))


# ---- history -----------------------------------------------------------

def unknown_keys(state):
    """Paths of keys in a state file that the schema does not have. Names
    only, never values."""
    out = [k for k in state if k not in STATE_KEYS]
    feats = state.get("features")
    if isinstance(feats, dict):
        out += ["features." + k for k in feats if k not in FEATURE_KEYS]
    for path, allowed in ITEM_KEYS.items():
        items = state.get("decisions") if path == "decisions" else \
            (feats or {}).get(path.split(".")[1]) if isinstance(feats, dict) else None
        for n, item in enumerate(items if isinstance(items, list) else []):
            if isinstance(item, dict):
                out += ["{}[{}].{}".format(path, n, k) for k in item if k not in allowed]
    return out


def schema_problems(state):
    """What keeps a version 2 state file outside the schema: unknown keys and
    sections of the wrong type. Names only."""
    out = ["unknown key {}".format(k) for k in unknown_keys(state)]
    for key, kind in STATE_KEYS.items():
        if key in state and not (isinstance(state[key], kind) and not isinstance(state[key], bool)):
            out.append("{} must be {}".format(key, {int: "a number", str: "text", dict: "an object",
                                                    list: "a list"}[kind]))
    return out


def delete_path(state, path):
    """Remove a path from unknown_keys() from the state and return its value."""
    m = re.fullmatch(r"(decisions|features\.queue|features\.history)\[(\d+)\]\.(.+)", path)
    if m:
        node = state["decisions"] if m.group(1) == "decisions" else state["features"][m.group(1).split(".")[1]]
        return node[int(m.group(2))].pop(m.group(3))
    if path.startswith("features."):
        return state["features"].pop(path.split(".", 1)[1])
    return state.pop(path)


def named_path(state, path):
    """The same path with the item's id in place of its number, which changes."""
    m = re.fullmatch(r"features\.(queue|history)\[(\d+)\]\.(.+)", path)
    item = state["features"][m.group(1)][int(m.group(2))] if m else {}
    return "features.{}[{}].{}".format(m.group(1), item["id"], m.group(3)) if item.get("id") else path


def cmd_tidy(root):
    spath, state = load_state(root)
    if state is None or state.get("version") != STATE_VERSION:
        raise StateError("tidy needs a version {} state file".format(STATE_VERSION))
    paths = unknown_keys(state)
    if not paths:
        print("tidy: nothing outside the schema")
        return
    lpath, local = load_local(root)
    store = local.setdefault("unmapped", {})
    linked, moved = [], []
    for path in paths:
        name, value = named_path(state, path), delete_path(state, path)
        m = re.fullmatch(r"features\.queue\[(.+)\]\.tracker", name)
        if m and isinstance(value, str) and value and isinstance(state.get("tracker", {}), dict):
            links = state.setdefault("tracker", {}).setdefault("map", {})
            if links.setdefault(m.group(1), value) == value:
                linked.append("{} = {}".format(m.group(1), value))
                continue
        store[name] = value
        moved.append(name)
    save_local(root, lpath, local)
    write_json(spath, ordered(state), private=False)
    if linked:
        print("tidy: kept the issue links in tracker.map: " + ", ".join(linked))
    if moved:
        print("tidy: moved {} to the local store (`unmapped`)".format(", ".join(moved)))
    print("Commit .aqua/state.json on its own.")


def misplaced_fields(state):
    """Fields a version 2 state file must not hold: permissions and
    local-class data. Names only."""
    out = private_fields(state)
    for key in ("permissions", "securityDebt", "trusted", "trackerPrivate"):
        if key in state:
            out.append(key)
    for (section, field), _ in V1_PERMISSIONS.items():
        name = "{}.{}".format(section, field)
        if field in (state.get(section) or {}) and name not in out:
            out.append(name)
    return [f for f in out if not f.startswith("decisions")]


def private_fields(state):
    """Names of local-class fields with content in a state object."""
    if not isinstance(state, dict):
        return []
    out = []
    for (section, field), _ in V1_PERMISSIONS.items():
        if ((state.get(section) or {}).get(field)) is True:
            out.append("{}.{}".format(section, field))
    if (state.get("deploy") or {}).get("details"):
        out.append("deploy.details")
    if (state.get("project") or {}).get("constraints"):
        out.append("project.constraints")
    if (state.get("adapt") or {}).get("forUser"):
        out.append("adapt.forUser")
    n = sum(1 for d in state.get("decisions") or [] if is_private_decision(d))
    if n:
        out.append("decisions ({})".format(n))
    return out


def cmd_history(root):
    if git(root, "rev-parse", "--git-dir") is None:
        print("history: no git repository")
        return
    revs = git(root, "log", "--all", "--format=%H", "--", STATE_REL) or ""
    found = 0
    for rev in revs.split():
        blob = git(root, "show", "{}:{}".format(rev, STATE_REL.replace(os.sep, "/")))
        try:
            fields = private_fields(json.loads(blob)) if blob else []
        except ValueError:
            fields = ["(not valid JSON)"]
        if fields:
            found += 1
            print("{} {}: {}".format(rev[:12], STATE_REL, ", ".join(fields)))
    docs = git(root, "log", "--all", "--format=%H", "--", "docs/aqua.md") or ""
    for rev in docs.split():
        print("{} docs/aqua.md: written from decisions; review it".format(rev[:12]))
        found += 1
    if not found:
        print("history: no commit holds local-class data")


# ---- local copies of AQUA's skills ---------------------------------------

def local_copies(root):
    """Names of AQUA's skills that the project also holds as its own copies
    in .claude/skills, the trace of a setup made by hand before the plugin."""
    skills = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    try:
        names = sorted(n for n in os.listdir(skills)
                       if os.path.isfile(os.path.join(skills, n, "SKILL.md")))
    except OSError:
        return []
    return [n for n in names
            if os.path.isfile(os.path.join(root, ".claude", "skills", n, "SKILL.md"))]


def plugin_version():
    """The version of the plugin this script belongs to, or None when the
    skills were copied by hand."""
    here = os.path.dirname(os.path.abspath(__file__))
    manifest = os.path.join(here, "..", "..", "..", ".claude-plugin", "plugin.json")
    try:
        with open(manifest, encoding="utf-8") as f:
            return str(json.load(f).get("version") or "") or None
    except (OSError, ValueError, AttributeError):
        return None


def version_tuple(text):
    return tuple(int(x) for x in re.findall(r"\d+", text or "")[:3])


REF = re.compile(r"`((?:\.claude|docs|\.aqua|specs|scripts)/[\w./-]+|[\w-]+(?:/[\w.-]+)*\.(?:md|mdx|json|py|sh|mjs))`")
RAW_FIGMA = re.compile(rb'"type"\s*:\s*"DOCUMENT"')
# Raw files that tests read are test data, not leftovers.
TEST_DATA = re.compile(r"(^|/)(tests?|__tests__|e2e|fixtures?|__fixtures__)/")
# Branches that stay although everything on them is merged.
LASTING = re.compile(r"(main|master|trunk|develop(ment)?|dev|next|stag(e|ing)|preview|prod(uction)?|gh-pages|release([/-].*)?)$")
PLACE = re.compile(r"`([\w.-]+(?:/[\w.-]*)+)`")


SCRIPT_PATH = re.compile(r"(?:^|[\s=])((?:\.{1,2}/)?[\w.-]+(?:/[\w.-]+)+\.(?:js|mjs|cjs|ts|py|sh))")


def legacy_inventory(root, markers=()):
    """What an earlier setup left in the project, by category: lists of file
    paths, reference names and branch names, never contents. A quick look;
    aqua-adapt's cleanup plan completes it with git grep."""
    out = {}
    try:
        dangling, instructions = [], str(((load_state(root)[1] or {}).get("git") or {}).get("conventions") or "")
        for name in ("CLAUDE.md", "AGENTS.md", os.path.join(".aqua", "AQUA.md")):
            try:
                with open(os.path.join(root, name), encoding="utf-8", errors="replace") as f:
                    text = f.read(200_000)
            except OSError:
                continue
            instructions += "\n" + text
            # A bare file name can mean one in a folder the same text names.
            places = {""} | {p if p.endswith("/") else os.path.dirname(p) for p in PLACE.findall(text)}
            for ref in sorted(set(REF.findall(text))):
                if not re.search(r"[<>*{}$~]|://|^/", ref) and not any(
                        os.path.exists(os.path.join(root, d, ref)) for d in (places if "/" not in ref else {""})):
                    dangling.append("{}: `{}`".format(name, ref))
        if dangling:
            out["references to missing files or sections in the instructions"] = dangling
        hits = git(root, "grep", "-l", "-I", "-e", "api.figma.com", "--", ".", ":!*.md", ":!*.mdx",
                   ":!node_modules", ":!.aqua", ":!.claude/skills")
        if hits and hits.split():
            out["files that call Figma's API themselves"] = hits.split()
        raw = []
        for name in (git(root, "ls-files", "*.json") or "").split()[:3000]:
            if TEST_DATA.search(name):
                continue
            try:
                with open(os.path.join(root, name), "rb") as f:
                    if RAW_FIGMA.search(f.read(400)):
                        raw.append(name)
            except OSError:
                continue
        if raw:
            out["raw Figma files kept in the repository"] = raw
        try:
            with open(os.path.join(root, "package.json"), encoding="utf-8") as f:
                scripts = json.load(f).get("scripts") or {}
        except (OSError, ValueError, AttributeError):
            scripts = {}
        dead = ["scripts.{}: {}".format(k, m) for k, v in scripts.items() if isinstance(v, str)
                for m in SCRIPT_PATH.findall(v) if not os.path.exists(os.path.join(root, m))
                and not git(root, "check-ignore", m)]  # git ignores what a build writes
        if dead:
            out["npm scripts that point to a missing file"] = dead
        for marker in markers:
            found = (git(root, "grep", "-l", "-I", "-i", "-F", "-e", marker, "--", ".", ":!node_modules", ":!.aqua") or "").split()
            if found:
                out["old work-mode marker {!r}".format(marker)] = found
        base = ((load_state(root)[1] or {}).get("git") or {}).get("defaultBranch") or "main"
        if git(root, "rev-parse", "--verify", "--quiet", base) is None:
            base = (git(root, "rev-parse", "--abbrev-ref", "HEAD") or "").strip() or base
        merged = [b.strip("* ") for b in (git(root, "branch", "--merged", base, "--format=%(refname:short)") or "").split()]
        merged = [b for b in merged if b and b != base and not b.startswith("archive/") and not LASTING.match(b)
                  and not re.search(r"(?<![\w/.-])" + re.escape(b) + r"(?![\w/-])", instructions)]
        if merged:
            out["local branches already merged into {}".format(base)] = merged
    except Exception:  # a quick look must never stop a preflight
        return out
    return out


def legacy_traces(root):
    """The inventory as short counts, for the preflight alert."""
    return ["{}: {}".format(k, len(v)) for k, v in legacy_inventory(root).items()]


def cmd_legacy(root, args):
    markers = []
    while args:
        if args[0] == "--marker" and len(args) > 1:
            markers.append(args[1])
            args = args[2:]
        else:
            raise StateError("usage: legacy [--marker WORD]...")
    inventory = legacy_inventory(root, markers)
    for key, items in inventory.items():
        print("{} ({}):".format(key, len(items)))
        for item in items[:25]:
            print("  " + item)
        if len(items) > 25:
            print("  and {} more".format(len(items) - 25))
    print("legacy: clean" if not inventory else "legacy: {} group(s) left".format(len(inventory)))


DOC_TEXT = (".md", ".mdx", ".txt", ".yml", ".yaml", ".json", ".sh", ".py", ".js", ".mjs", ".ts")
DOC_REF = re.compile(r"docs/aqua\.md(?:#([\w%-]+))?")
SECTION_WORD = r"(?:section|sekcj\w*|rozdzia\w*|§)"
QUOTE = r"[\"“„]([^\"”“„\n]{3,60})[\"”“]"
TITLED = re.compile(r"\b" + SECTION_WORD + r"\s*:?\s*" + QUOTE + "|" + QUOTE + r"\s+" + SECTION_WORD + r"\b", re.I)


def slug(heading):
    """The anchor GitHub makes from a heading."""
    text = re.sub(r"[`*_]", "", heading.strip().lower())
    return re.sub(r"\s", "-", re.sub(r"[^\w\s-]", "", text, flags=re.UNICODE))


def doc_headings(root):
    path = os.path.join(root, "docs", "aqua.md")
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            lines = f.read().splitlines()
    except OSError:
        return None
    heads, fenced = [], False
    for line in lines:
        if line.lstrip().startswith("```"):
            fenced = not fenced
        elif not fenced:
            m = re.match(r"#{1,6}\s+(.+?)\s*#*\s*$", line)
            if m:
                heads.append(m.group(1))
    return heads


def docs_references(root):
    """[(file, line number, kind, value)] for every reference to a section of
    docs/aqua.md in the tracked text files: kind "anchor" or "title"."""
    refs = []
    names = git(root, "ls-files") or ""
    for name in names.splitlines()[:5000]:
        if not name.endswith(DOC_TEXT) or name == "docs/aqua.md":
            continue
        try:
            with open(os.path.join(root, name), encoding="utf-8", errors="strict") as f:
                text = f.read(300_000)
        except (OSError, UnicodeDecodeError):
            continue
        for n, line in enumerate(text.splitlines(), 1):
            found = list(DOC_REF.finditer(line))
            for m in found:
                if m.group(1):
                    refs.append((name, n, "anchor", m.group(1)))
            if found:
                for a, b in TITLED.findall(line):
                    refs.append((name, n, "title", (a or b).strip()))
    return refs


def cmd_docs_check(root):
    heads = doc_headings(root)
    refs = docs_references(root)
    if heads is None:
        if refs:
            for name, n, kind, value in refs:
                print("MISSING {}:{} refers to docs/aqua.md {}, and the file does not exist".format(name, n, value))
            raise StateError("docs/aqua.md does not exist, but {} reference(s) point into it".format(len(refs)))
        print("docs: no docs/aqua.md, no references")
        return
    anchors = {slug(h) for h in heads}
    titles = {h.strip().lower() for h in heads} | {re.sub(r"[`*_]", "", h).strip().lower() for h in heads}
    missing = []
    for name, n, kind, value in refs:
        known = (kind == "anchor" and value.lower() in anchors) or (kind == "title" and value.lower() in titles)
        if not known:
            missing.append("MISSING {}:{} {} `{}` is not a heading of docs/aqua.md".format(name, n, kind, value))
    for line in missing:
        print(line)
    if missing:
        raise StateError("{} reference(s) to docs/aqua.md name a section that does not exist".format(len(missing)))
    print("docs: {} reference(s) to {} section(s), all found".format(len(refs), len(heads)))


TASK_LINE = re.compile(r"^\s*[-*]\s+\[( |x|X)\]\s+(T\d{2,4})\b", re.M)


def trace_gaps(spec_dir):
    gaps = []
    texts = {}
    for name in ("spec.md", "plan.md", "tasks.md"):
        try:
            with open(os.path.join(spec_dir, name), encoding="utf-8", errors="replace") as f:
                texts[name] = f.read(2_000_000)
        except OSError:
            texts[name] = None
        if texts[name] is None:
            gaps.append("{} is missing".format(name))
        elif not texts[name].strip():
            gaps.append("{} is empty".format(name))
    spec, tasks = texts.get("spec.md"), texts.get("tasks.md")
    if spec and not re.search(r"\bFR-\d{2,4}\b", spec):
        gaps.append("spec.md has no numbered requirements (FR-001): it was not written with speckit-specify")
    if tasks:
        found = TASK_LINE.findall(tasks)
        if not found:
            gaps.append("tasks.md has no numbered tasks (T001): it was not written with speckit-tasks")
        else:
            open_tasks = sorted({t for mark, t in found if mark == " "})
            if open_tasks:
                gaps.append("{} task(s) still open: {}".format(len(open_tasks), ", ".join(open_tasks[:8]) +
                                                              (", ..." if len(open_tasks) > 8 else "")))
    return gaps


def cmd_trace(root, args):
    if len(args) > 1:
        raise StateError("usage: trace [SPEC_DIR]")
    if args:
        spec = args[0]
    else:
        _, state = load_state(root)
        branch = git(root, "rev-parse", "--abbrev-ref", "HEAD") or ""
        queue = ((state or {}).get("features") or {}).get("queue") or []
        item = next((i for i in queue if isinstance(i, dict) and i.get("branch") == branch and i.get("spec")), None)
        if item is None:
            raise StateError("no queue item on this branch has a spec; name the folder: trace specs/<id>")
        spec = item["spec"]
    path = spec if os.path.isabs(spec) else os.path.join(root, spec)
    if not os.path.isdir(path):
        raise StateError("{} is not a folder".format(spec))
    gaps = trace_gaps(path)
    for gap in gaps:
        print("GAP " + gap)
    print("trace: clean" if not gaps else "trace: {} gap(s); name them in the summary and the history entry".format(len(gaps)))


# ---- commands ----------------------------------------------------------

def map_alert(root):
    """Flows of the product map whose code changed outside AQUA, and designs
    that no feature builds. Never stops preflight."""
    if not os.path.isfile(os.path.join(root, "docs", "architecture", "system.md")):
        return
    script = os.path.join(os.path.dirname(os.path.abspath(__file__)), "map.py")
    r = run([sys.executable, "-B", script, "--root", root, "behind"], root)
    names = [x.split(":")[0][7:] for x in (r.stdout if r else "").splitlines() if x.startswith("BEHIND ")]
    if names:
        print("ALERT map: code of these flows changed in commits that did not update the product map: {}. "
              "`map.py behind` names the commits; offer to update the flows (map.md).".format(", ".join(names)))
    r = run([sys.executable, "-B", script, "--root", root, "unbuilt"], root)
    names = [x[8:] for x in (r.stdout if r else "").splitlines() if x.startswith("UNBUILT ")]
    if names:
        print("ALERT queue: no feature in the queue builds these designs of the product map: {}. Propose how to split "
              "them into features and in which order, and queue them after the user's yes (aqua-map, Design, step 6). "
              "Do not say that the queue is empty before that.".format(", ".join(names)))


def stage_alert(state):
    """Stages left pending although the work after them is there: `next` would
    run them again."""
    stages, commands = state.get("stages") or {}, state.get("commands") or {}
    if state.get("adapt") or not isinstance(stages, dict):
        return
    begun = {"toolkit": bool((state.get("toolkit") or {}).get("packages")), "agents": bool(state.get("agents"))}
    if stages.get("init") == "pending" and commands.get("unit") and any(begun.values()):
        print("ALERT stage: init is pending, but the project is scaffolded and a later stage has begun. Check that the "
              "cold start passed (aqua-init, section 3), finish what is missing, and set stages.init to done. Do not "
              "scaffold again.")
    if stages.get("toolkit") == "pending" and begun["agents"]:
        print("ALERT stage: toolkit is pending, but the project has its agents. Finish what is open in it and set "
              "stages.toolkit to done.")


def cmd_preflight(root):
    lines = []
    moved = relocate_pre_git(root)
    if moved:
        print("local: " + moved)
    _, state = load_state(root)
    if state is None:
        print("state: none")
    else:
        if state.get("version", 1) != STATE_VERSION:
            cmd_migrate(root)
            _, state = load_state(root)
        else:
            print("state: v{}".format(STATE_VERSION))
            problems = schema_problems(state)
            if problems:
                print("ALERT schema: .aqua/state.json is outside the schema ({}). `aqua-state.py tidy` "
                      "moves unknown keys to the local store; fix the rest by hand. If the project was "
                      "set up with a newer AQUA than this plugin, update the plugin instead. The "
                      "commit guard blocks a state file like this.".format("; ".join(problems[:8])
                                                              + ("; and {} more".format(len(problems) - 8) if len(problems) > 8 else "")))
            bad = misplaced_fields(state)
            if bad:
                print("ALERT state: .aqua/state.json holds {}. A committed file grants nothing and must "
                      "not hold these; tell the user, ignore them and remove them in a commit after a "
                      "yes.".format(", ".join(bad)))
    lpath, local = load_local(root)
    vis = visibility(root, state)
    prev = (local.get("visibility") or {}).get("value")
    shown = vis + (" (treated as public)" if vis == "unknown" else "")
    print("visibility: " + shown)
    if prev in ("private", "internal") and vis in ("public", "unknown") and vis != prev:
        print("ALERT visibility: the repository was {} and is now {}. Everything committed is "
              "readable by others; run `aqua-state.py history` and tell the user what it lists.".format(prev, vis))
    local["visibility"] = {"value": vis, "checked": today()}
    copies = local_copies(root)
    if copies:
        print("ALERT copies: .claude/skills holds copies of AQUA's skills ({}), from a setup made "
              "by hand. They can differ from the plugin. aqua-adapt takes the project over and "
              "removes only these copies.".format(", ".join(copies)))
    traces = legacy_traces(root) if state is not None else []
    if traces:
        print("ALERT legacy: an earlier setup left traces ({}). aqua-adapt's cleanup plan inventories "
              "them; do not delete any before the user has seen the plan.".format("; ".join(traces)))
    if local.get("forUser"):
        print("ALERT forUser: {} step(s) only the user can take are open (`aqua-state.py local get "
              "forUser`). Remind the user. An adapt is not done while one is open.".format(len(local["forUser"])))
    if state is not None:
        map_alert(root)
        stage_alert(state)
    running = plugin_version()
    seen = (local.get("plugin") or {}).get("version")
    if running and seen and version_tuple(running) < version_tuple(seen):
        print("ALERT version: AQUA {} is running, but this clone last ran {}. Its rules may be older "
              "than the project's. Update the plugin and restart Claude Code, or go on knowing that.".format(running, seen))
    elif running and (not seen or version_tuple(running) > version_tuple(seen)):
        local["plugin"] = {"version": running, "checked": today()}
    for line in trust_report(root, state, local.get("trusted")):
        print(line)
    keys = blank_keys(root, state, local)
    print("checkEnv: " + (" ".join(keys) if keys else "none"))
    perms = [p for p in PERMISSIONS if local["permissions"].get(p) is True]
    print("permissions: " + (", ".join(perms) if perms else "none"))
    if state is not None or os.path.exists(lpath):
        save_local(root, lpath, local)
    print("ok")
    return lines


def cmd_trust(root):
    _, state = load_state(root)
    lpath, local = load_local(root)
    snap = snapshot(root, state)
    snap["date"] = today()
    local["trusted"] = snap
    save_local(root, lpath, local)
    print("trusted: commands {}; checkEnv {}; .aqua/AQUA.md {}".format(
        ", ".join(sorted(k for k, v in snap["commands"].items() if v)) or "none",
        " ".join(snap["checkEnv"]) or "none",
        "recorded" if snap["aquaMd"] else "absent"))


def cmd_local(root, args):
    if not args:
        raise StateError("local needs get, set, add, update or del")
    op, rest = args[0], args[1:]
    lpath, local = load_local(root)
    if op == "get":
        if len(rest) > 1:
            raise StateError("usage: local get [KEY]")
        print(json.dumps(get_key(local, rest[0]) if rest else local, indent=2, ensure_ascii=False))
        return
    if op == "set" and len(rest) == 2:
        value = parse_value(rest[1])
        check_permission_value(rest[0], value)
        parent, last = parent_of(local, rest[0], create=True)
        if not isinstance(parent, dict):
            raise StateError("cannot set {}".format(rest[0]))
        parent[last] = value
    elif op == "add" and len(rest) == 2:
        value = parse_value(rest[1])
        parent, last = parent_of(local, rest[0], create=True)
        lst = parent.setdefault(last, []) if isinstance(parent, dict) else None
        if not isinstance(lst, list):
            raise StateError("{} is not a list".format(rest[0]))
        if isinstance(value, dict) and "id" in value and any(
                isinstance(x, dict) and x.get("id") == value["id"] for x in lst):
            raise StateError("an item with id {} exists; use local update".format(value["id"]))
        lst.append(value)
    elif op == "update" and len(rest) == 3:
        value = parse_value(rest[2])
        if not isinstance(value, dict):
            raise StateError("update takes a JSON object")
        lst = get_key(local, rest[0])
        items = [x for x in lst if isinstance(x, dict) and str(x.get("id")) == rest[1]] if isinstance(lst, list) else []
        if not items:
            raise StateError("no item with id {} in {}".format(rest[1], rest[0]))
        items[0].update(value)
    elif op == "del" and len(rest) == 1:
        parent, last = parent_of(local, rest[0], create=False)
        if isinstance(parent, dict) and last in parent:
            del parent[last]
        else:
            raise StateError("no such key: {}".format(rest[0]))
    else:
        raise StateError("usage: local set KEY JSON | add KEY JSON | update KEY ID JSON | del KEY")
    save_local(root, lpath, local)
    print("local: {} {}".format(op, rest[0]))


def queue_of(root):
    """(path, state, queue) of a version 2 state file, for a change."""
    path, state = load_state(root)
    if state is None:
        raise StateError("no {}".format(STATE_REL))
    if state.get("version") != STATE_VERSION:
        raise StateError("{} is not version {}; run preflight".format(STATE_REL, STATE_VERSION))
    feats = state.setdefault("features", {})
    if not isinstance(feats, dict) or not isinstance(feats.setdefault("queue", []), list):
        raise StateError("features.queue is not a list; fix it by hand")
    return path, state, feats["queue"]


def cmd_start(root, args):
    opts = {}
    rest = list(args[1:])
    while rest:
        name = rest.pop(0)
        if name not in ("--size", "--weight", "--title") or not rest:
            raise StateError("usage: start ID --size small|large [--weight Tn] [--title TEXT]")
        opts[name[2:]] = rest.pop(0)
    item_id = args[0] if args else ""
    if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", item_id):
        raise StateError("the id is a short kebab-case slug of the title, such as csv-export")
    if opts.get("size") not in ("small", "large") or opts.get("weight", "T1") not in ("T0", "T1", "T2", "T3"):
        raise StateError("--size is small or large, --weight is T0 to T3")
    path, state, queue = queue_of(root)
    branch, base = git(root, "rev-parse", "--abbrev-ref", "HEAD"), git(root, "rev-parse", "HEAD")
    if not base:
        raise StateError("this needs a git repository with a commit")
    git_info = state.get("git") if isinstance(state.get("git"), dict) else {}
    if git_info.get("landing") == "pr" and branch == (git_info.get("defaultBranch") or "main"):
        raise StateError("changes land by pull request here: create the branch first, for example `git switch -c "
                         "{}/{}`".format("feat" if opts["size"] == "large" else "fix", item_id))
    item = next((i for i in queue if isinstance(i, dict) and i.get("id") == item_id), None)
    if item is None:
        item = {"id": item_id, "title": opts.get("title") or item_id}
    else:
        queue.remove(item)
    queue.insert(0, item)
    # an item that goes on keeps the commit it started from
    if item.get("branch") != branch or not item.get("base"):
        item.update(branch=branch, base=base)
    item["size"] = opts["size"]
    item.update({k: opts[k] for k in ("weight", "title") if k in opts})
    if item["size"] == "large" and item.get("spec") and os.path.isdir(os.path.join(root, str(item["spec"]))):
        steps = item["steps"] = item.get("steps") if isinstance(item.get("steps"), dict) else {}
        for name in ("research", "questions"):
            steps.setdefault(name, {"skipped": "continues {}".format(item["spec"])})
    write_json(path, ordered(state), private=False)
    print("start: {} ({}) on {} from {}".format(item_id, item["size"], branch, item["base"][:12]))


def cmd_close(root, args):
    if len(args) != 1:
        raise StateError("usage: close ID")
    path, state, queue = queue_of(root)
    item = next((i for i in queue if isinstance(i, dict) and i.get("id") == args[0]), None)
    if item is None:
        raise StateError("no item with id {} in features.queue".format(args[0]))
    steps = item.get("steps") if isinstance(item.get("steps"), dict) else {}
    closed = (read_json(os.path.join(os.path.dirname(local_path(root)), "checks.json")) or {}).get("closed") or []
    run_of = next((c for c in reversed(closed) if isinstance(c, dict) and c.get("item") == args[0]), None)
    if run_of is None and not isinstance(steps.get("tests"), dict):
        raise StateError("no green run is recorded for {}. Run `checks.py run` first.".format(args[0]))
    entry = {k: v for k, v in item.items() if k in ITEM_KEYS["features.history"]}
    key = ((state.get("tracker") or {}).get("map") or {}).get(args[0])
    if isinstance(key, str):
        entry["tracker"] = key
    entry["tests"] = (run_of or {}).get("results") or {}
    if item.get("size") == "large" and item.get("spec") and os.path.isdir(os.path.join(root, str(item["spec"]))):
        gaps = trace_gaps(os.path.join(root, item["spec"]))
        if gaps:
            entry["traceGaps"] = gaps
    entry["date"] = today()
    queue.remove(item)
    state["features"].setdefault("history", []).append(entry)
    write_json(path, ordered(state), private=False)
    print("close: {} is in the history. Commit it with the change.".format(args[0]))
    if item.get("size") == "large":
        tracker = (state.get("tracker") or {}).get("type") not in (None, "", "none")
        for name in STEPS:
            value = steps.get(name)
            if isinstance(value, dict):
                print("SKIPPED {}: {}".format(name, value.get("skipped") or "no reason"))
            elif value is not True and name != "architectureApproved" and (tracker or name not in ("trackerOpen", "tasksSynced")):
                print("MISSING {}: say so in the summary".format(name))
    for gap in entry.get("traceGaps") or []:
        print("GAP " + gap)
    for name in (run_of or {}).get("left") or []:
        print("WAITS {}: the pull request has to pass it".format(name))


def require_evidence(root, state, item_id, name):
    """Two steps are recorded only when their own script saw them pass."""
    if name == "tests":
        closed = (read_json(os.path.join(os.path.dirname(local_path(root)), "checks.json")) or {}).get("closed") or []
        if not any(isinstance(c, dict) and c.get("item") == item_id for c in closed):
            raise StateError("no green run is recorded for {}. `checks.py run` runs its tests and records this step "
                             "itself.".format(item_id))
    if name == "securityGate":
        last = (state.get("security") or {}).get("last") or {}
        if last.get("scope") != item_id or last.get("result") != "passed":
            raise StateError("no passed security gate is recorded for {}. Run `security-check.py gate <run> --record` "
                             "on a run with --label {} first.".format(item_id, item_id))
        path = gate_path(root)
        seen = read_json(path) or {}
        seen[item_id] = contents(root)
        write_json(path, dict(list(seen.items())[-10:]), private=True)


def cmd_step(root, args):
    skip = None
    if "--skip" in args:
        at = args.index("--skip")
        skip = " ".join(args[at + 1:]).strip()
        args = args[:at]
        if not skip:
            raise StateError("--skip needs the reason")
    if len(args) != 2 or args[1] not in STEPS:
        raise StateError("usage: step ID NAME [--skip REASON]; NAME is one of {}".format(", ".join(STEPS)))
    item_id, name = args
    if name == "architectureApproved":
        raise StateError("only the user records this step, with architecture.py approve or drop")
    path, state = load_state(root)
    if state is None:
        raise StateError("no {}".format(STATE_REL))
    if state.get("version") != STATE_VERSION:
        raise StateError("{} is not version {}; run preflight".format(STATE_REL, STATE_VERSION))
    queue = (state.get("features") or {}).get("queue")
    items = [i for i in queue if isinstance(i, dict) and str(i.get("id")) == item_id] if isinstance(queue, list) else []
    if not items:
        raise StateError("no item with id {} in features.queue".format(item_id))
    if skip is None:
        require_evidence(root, state, item_id, name)
    if not isinstance(items[0].get("steps"), dict):
        items[0]["steps"] = {}
    items[0]["steps"][name] = True if skip is None else {"skipped": skip}
    write_json(path, ordered(state), private=False)
    print("step: {} {}{}".format(item_id, name, "" if skip is None else " (skipped)"))


def main(argv):
    root = None
    if len(argv) >= 2 and argv[0] == "--root":
        root, argv = argv[1], argv[2:]
    if not argv or argv[0] in ("-h", "--help", "help"):
        print(__doc__.strip())
        return 0
    root = find_root(root or os.getcwd())
    cmd, args = argv[0], argv[1:]
    try:
        if cmd == "path" and not args:
            print(local_path(root))
        elif cmd == "preflight" and not args:
            cmd_preflight(root)
        elif cmd == "trust" and not args:
            cmd_trust(root)
        elif cmd == "env" and not args:
            _, state = load_state(root)
            _, local = load_local(root)
            print(" ".join(blank_keys(root, state, local)))
        elif cmd == "local":
            cmd_local(root, args)
        elif cmd == "legacy":
            cmd_legacy(root, args)
        elif cmd == "docs-check" and not args:
            cmd_docs_check(root)
        elif cmd == "trace":
            cmd_trace(root, args)
        elif cmd == "tidy" and not args:
            cmd_tidy(root)
        elif cmd == "start":
            cmd_start(root, args)
        elif cmd == "close":
            cmd_close(root, args)
        elif cmd == "step":
            cmd_step(root, args)
        elif cmd == "migrate" and not args:
            cmd_migrate(root)
        elif cmd == "history" and not args:
            cmd_history(root)
        else:
            raise StateError("unknown command; run with --help")
    except StateError as e:
        print("aqua-state: {}".format(e), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
