#!/usr/bin/env python3
"""AQUA's local dashboard: a page on 127.0.0.1 that shows a project's specs,
stack, stages, product map and agents, and runs Claude Code in it.

    dashboard.py [PROJECT] [--port N] [--no-open]
    dashboard.py --install      once, to start it as `aqua .` from any folder
    dashboard.py --uninstall    removes that command

It opens the browser on a file only this user can read, which holds a code
that signs the browser in once. No secret is printed or passed to a program
as an argument. It listens on 127.0.0.1 only and answers only to Host
127.0.0.1 or localhost; every API call needs the cookie of the sign-in.
Standard library only.
"""

import argparse
import base64
import glob
import hashlib
import hmac
import importlib.util
import json
import os
import pathlib
import re
import secrets
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
import uuid
import webbrowser
from http.cookies import CookieError, SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

sys.dont_write_bytecode = True

HERE = os.path.dirname(os.path.realpath(__file__))  # the real file: `aqua` is a link to it
PAGE = os.path.join(HERE, "page")
PLUGIN = os.path.realpath(os.path.join(HERE, "..", "..", ".."))
MAP_SCRIPT = os.path.join(PLUGIN, "skills", "aqua", "scripts", "map.py")
spec = importlib.util.spec_from_file_location("aqua_map", MAP_SCRIPT)
product_map = importlib.util.module_from_spec(spec)
spec.loader.exec_module(product_map)
architecture = product_map.load("aqua_architecture", "architecture.py")
spec = importlib.util.spec_from_file_location("aqua_terminal", os.path.join(HERE, "terminal.py"))
terminal = importlib.util.module_from_spec(spec)
spec.loader.exec_module(terminal)
# The sign-in: CODE works once and gives the browser SESSION (an HttpOnly
# cookie) and KEY (kept in the page's storage, which unlike a cookie belongs to
# one port, so another local server cannot get it).
CODE, SESSION_SECRET, KEY = (secrets.token_urlsafe(32) for _ in range(3))
CODE_LIFE = 300  # seconds the sign-in file works
SIGN_IN = {"used": False, "until": 0, "file": None, "lock": threading.Lock()}
STREAMS = ("/api/stream", "/api/term/stream")  # EventSource cannot send KEY
# No mode without permission checks: what runs from a page always has them.
MODES = {"plan", "manual", "acceptEdits", "auto"}
TEXT = {"capture_output": True, "text": True, "encoding": "utf-8", "errors": "replace"}
UNTRACKED_MOST = 500
MODEL = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:/@\[\]-]{0,120}$")  # an alias such as opus, or a full name
EFFORTS = {"low", "medium", "high", "xhigh", "max"}
NAME = re.compile(r"^[a-z0-9][a-z0-9-]{0,63}$")
SESSION = re.compile(r"^[0-9a-fA-F-]{36}$")
RUNS = {}  # ponytail: in-memory, runs are gone when the server stops
RUN_LOCK = threading.Lock()


def obj(value):
    """value when it is an object, else an empty one: a state file can hold anything."""
    return value if isinstance(value, dict) else {}


def same_secret(given, secret):
    return hmac.compare_digest(str(given).encode("utf-8", "replace"), secret.encode())


def read(path):
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            return f.read()
    except OSError:
        return None


def project_dir(path):
    path = os.path.realpath(os.path.expanduser(path or ""))
    if not os.path.isdir(path):
        raise ValueError("not a folder: " + path)
    return path


def project(path, seen=None):
    """Everything the page shows about one project, read fresh each time.
    `seen` is the stamp of the version the page already has."""
    path = project_dir(path)
    state = read(os.path.join(path, ".aqua", "state.json"))
    try:
        state = json.loads(state) if state else None
    except ValueError:
        state = {"error": ".aqua/state.json is not valid JSON"}
    specs = []
    for d in sorted(glob.glob(os.path.join(path, "specs", "*", ""))):
        files = {os.path.basename(f): read(f) for f in sorted(glob.glob(os.path.join(d, "*.md")))}
        if files:
            specs.append({"id": os.path.basename(os.path.dirname(d)), "files": files})
    agents = [{"name": os.path.basename(f)[:-3], "text": read(f)}
              for f in sorted(glob.glob(os.path.join(path, ".claude", "agents", "*.md")))]
    out = {"path": path, "state": state, "specs": specs, "agents": agents,
           "claudeMd": read(os.path.join(path, "CLAUDE.md"))}
    # The page asks every two seconds: it gets the files only when they changed.
    out["stamp"] = text_hash(json.dumps(out))
    return {"same": True} if seen == out["stamp"] else out


HISTORY = {}  # what git says about the map; it changes only with a commit or an edit


def text_hash(text):
    return hashlib.sha256((text or "").encode("utf-8")).hexdigest()


def before(root, head, doc):
    """The flow as it was before the change on screen: the last built version
    of one that is changing, otherwise the last commit. None when the design
    is the same."""
    key = (root, head, doc.rel, doc.digest(), doc.status)
    if key not in HISTORY:
        found, commits = None, ["HEAD"]
        if doc.status == "changing":
            commits += (product_map.aqua.git(root, "log", "--format=%H", "-30", "--", doc.rel) or "").split()
        for commit in commits:
            text = product_map.aqua.git(root, "show", "{}:{}".format(commit, doc.rel))
            old = product_map.Doc(doc.name, doc.rel, text + "\n") if text else None
            if old and old.digest() != doc.digest() and (doc.status != "changing" or old.status == "live"):
                found = text
                break
        HISTORY[key] = found
    return HISTORY[key]


def approval(root, items, queued, doc):
    """The approval that still matters: of a design on its way, or one that
    holds back a feature in the queue. An old one of a built flow does not."""
    entry = items.get(doc.name) if isinstance(items, dict) else None
    waits = isinstance(entry, dict) and queued & set(entry.get("features") or [])
    return product_map.approval(root, items, doc) if waits or doc.status in ("planned", "changing") else "none"


def read_map(path):
    """The product map: every file with its text, what it was before, whether
    the user approved it, and what is wrong with it."""
    root = product_map.aqua.find_root(project_dir(path))
    docs = product_map.docs(root)
    local = product_map.aqua.load_local(root)[1]
    head = product_map.aqua.git(root, "rev-parse", "HEAD") or ""
    files = product_map.tracked(root) if docs else []
    key = (root, head, "behind", tuple((d.name, d.status, tuple(d.code)) for d in docs.values()))
    if key not in HISTORY:
        HISTORY[key] = product_map.behind(root) if docs and head else {}
    items = local.get(product_map.KEY)
    queue = ((product_map.aqua.load_state(root)[1] or {}).get("features") or {}).get("queue")
    queued = {str(i.get("id")) for i in queue if isinstance(i, dict)} if isinstance(queue, list) else set()
    return {"technical": local.get("technical") is not False, "docs": [
        {"name": d.name, "kind": d.kind, "rel": d.rel, "title": d.title, "status": d.status, "features": d.features, "text": d.text,
         "hash": text_hash(d.text), "before": before(root, head, d) if head else None,
         "approval": approval(root, items, queued, d), "problems": product_map.problems(root, d, files),
         "behind": HISTORY[key].get(d.name) or []} for d in docs.values()]}


def map_doc(body):
    """(root, the file of the map) a request names, if it still is what the
    page showed: nobody approves or overwrites a text they have not seen."""
    root = product_map.aqua.find_root(project_dir(body.get("path")))
    doc = product_map.docs(root).get(body.get("name"))
    if doc is None:
        raise ValueError("no such flow")
    if text_hash(doc.text) != body.get("hash"):
        raise ValueError("this file changed since the page showed it; look at the new version first")
    return root, doc


def save_map(body):
    root, doc = map_doc(body)
    file, text = os.path.realpath(os.path.join(root, doc.rel)), body.get("text")
    if not file.startswith(os.path.realpath(root) + os.sep):
        raise ValueError("the file lies outside the project")
    if not isinstance(text, str) or not text.strip():
        raise ValueError("the text is empty")
    with open(file, "w", encoding="utf-8", newline="\n") as f:
        f.write(text.replace("\r\n", "\n").rstrip("\n") + "\n")


def approve_map(body):
    """The user's click on Approve. commit-guard.py keeps the agent from
    calling this."""
    root, doc = map_doc(body)
    r = subprocess.run([sys.executable, "-B", MAP_SCRIPT, "--root", root, "approve", doc.name], timeout=120,
                       env=dict(os.environ, PYTHONIOENCODING="utf-8"), **TEXT)
    if r.returncode:
        raise ValueError((r.stderr or r.stdout).strip() or "could not approve")


# ---- the work in progress: the feature, its scope and its changes --------

def in_progress(path):
    """(root, the state, the queue item built on the current branch or None,
    the commit its changes count from)."""
    root = product_map.aqua.find_root(project_dir(path))
    git = product_map.aqua.git
    state = obj(product_map.aqua.load_state(root)[1])
    branch = git(root, "rev-parse", "--abbrev-ref", "HEAD") or ""
    queue = obj(state.get("features")).get("queue")
    item = next((i for i in queue if isinstance(i, dict) and branch and i.get("branch") == branch), None) \
        if isinstance(queue, list) else None
    base = item.get("base") if item else None
    default = obj(state.get("git")).get("defaultBranch") or "main"
    if not base and branch != default:
        base = git(root, "merge-base", default, "HEAD")
    if not base or git(root, "rev-parse", "--verify", "--quiet", "{}^{{commit}}".format(base)) is None:
        base = "HEAD"
    return root, branch, item, base


def lines_changed(root, base):
    """{path: (added, removed)}, None for a binary file."""
    out = {}
    for row in product_map.git_lines(root, "diff", "--numstat", "--no-renames", "-z", base, "--") or []:
        added, removed, name = row.split("\t", 2)
        out[name] = (None, None) if added == "-" else (int(added), int(removed))
    return out


def work(path):
    """What is being built: the feature with its steps, what waits for the
    user, the flows it is about, and every file changed so far."""
    root, branch, item, base = in_progress(path)
    docs, local = product_map.docs(root), product_map.aqua.load_local(root)[1]
    if product_map.aqua.git(root, "rev-parse", "HEAD") is None:
        return {"path": project_dir(path), "branch": branch, "item": None, "queue": [], "unbuilt": product_map.unbuilt(root), "scope": [], "waiting": [], "files": []}
    waiting, scope, shown = [], [], None
    if item:
        item_id, entries = str(item.get("id")), local.get(product_map.KEY)
        opened = [n for n, e in obj(entries).items() if isinstance(e, dict) and item_id in (e.get("features") or [])]
        scope = [n for n, d in docs.items() if n != "system" and (item_id in d.features or n in opened)]
        waiting = [{"kind": "map", "name": n, "title": docs[n].title if n in docs else n}
                   for n, _ in product_map.waiting(root, local, item_id)]
        review = architecture.status_of(root, local, item_id)
        if review in ("open", "changed"):
            entry = local[architecture.KEY][item_id]
            text = read(os.path.join(root, entry["spec"], architecture.DESIGN))
            waiting.append({"kind": "architecture", "name": entry["spec"], "title": architecture.DESIGN,
                            "hash": text_hash(text), "ready": text is not None})
        shown = {k: item.get(k) for k in ("id", "title", "size", "weight", "spec")}
        shown["steps"] = item.get("steps") if isinstance(item.get("steps"), dict) else {}
    counts, files = lines_changed(root, base), []
    changed = product_map.changed(root, base)
    # A folder nobody ignored yet can hold thousands of files: only so many are read.
    untracked = sorted(set(product_map.git_lines(root, "ls-files", "-z", "--others", "--exclude-standard") or []) & set(changed))
    for name in untracked[UNTRACKED_MOST:]:
        del changed[name]
    for name, letter in sorted(changed.items()):
        full = os.path.join(root, name)
        added, removed = counts.get(name, (None, None))
        if name not in counts and os.path.isfile(full) and os.path.getsize(full) < 1_000_000:
            added, removed = (read(full) or "").count("\n"), 0  # a new file git does not track yet
        covers = [n for n, d in docs.items() if d.covers(name)]
        code = product_map.is_product_code(name)
        files.append({"path": name, "status": letter, "added": added, "removed": removed, "flows": covers,
                      "changed": os.path.getmtime(full) if os.path.exists(full) else 0,
                      # Code of another process while this feature is about its own.
                      "outside": bool(code and scope and [n for n in covers if n != "system"] and not set(covers) & set(scope)),
                      "unmapped": bool(code and docs and letter == "A" and not covers)})
    queue = obj(obj(product_map.aqua.load_state(root)[1]).get("features")).get("queue")
    queue = [{"id": i.get("id"), "title": i.get("title") or i.get("id"), "size": i.get("size")}
             for i in queue if isinstance(i, dict)] if isinstance(queue, list) else []
    return {"queue": queue, "unbuilt": product_map.unbuilt(root), "path": project_dir(path), "branch": branch, "item": shown, "scope": scope, "waiting": waiting, "files": files,
            "untracked": len(untracked), "hidden": max(0, len(untracked) - UNTRACKED_MOST)}


def diff(path, name):
    """One changed file against the start of the feature, as git prints it."""
    root, _, _, base = in_progress(path)
    if name not in product_map.changed(root, base):  # only what the page listed, never any path
        raise ValueError("no change in this file")
    r = subprocess.run(["git", "-C", root, "diff", "--no-color", "--no-ext-diff", "--no-renames", base, "--", name],
                       timeout=30, **TEXT)
    text = r.stdout
    if not text:
        body = (read(os.path.join(root, name)) or "").split("\n")
        text = "@@ -0,0 +1,{} @@\n+".format(len(body)) + "\n+".join(body)
    return text[:300_000]


def approve_architecture(body):
    """The user's click on Approve for the design of one feature."""
    shown = work(body.get("path"))
    asked = next((w for w in shown["waiting"] if w["kind"] == "architecture"), None)
    if not asked or asked["hash"] != body.get("hash"):
        raise ValueError("this file changed since the page showed it; look at the new version first")
    r = subprocess.run([sys.executable, "-B", architecture.__file__, "--root", project_dir(body.get("path")), "approve",
                        str(shown["item"]["id"])], timeout=120, env=dict(os.environ, PYTHONIOENCODING="utf-8"), **TEXT)
    if r.returncode:
        raise ValueError((r.stderr or r.stdout).strip() or "could not approve")


def installed_plugin():
    """Whether this is a plugin Claude Code installed, not a clone."""
    config = os.path.realpath(os.environ.get("CLAUDE_CONFIG_DIR") or os.path.expanduser("~/.claude"))
    return PLUGIN.startswith(os.path.join(config, "plugins") + os.sep)


def plugin_args():
    """A run uses the AQUA this dashboard belongs to. An installed plugin is
    loaded anyway; a copy started with --plugin-dir is not."""
    if installed_plugin() or not os.path.isfile(os.path.join(PLUGIN, ".claude-plugin", "plugin.json")):
        return []
    return ["--plugin-dir", PLUGIN]


def save_agent(path, name, text, delete=False):
    """Write or delete .claude/agents/<name>.md. A new file needs a plain name;
    one that exists keeps whatever name it has."""
    name = name if isinstance(name, str) else ""
    root = project_dir(path)
    folder = os.path.join(root, ".claude", "agents")
    file = os.path.join(folder, name + ".md")
    plain = name and not name.startswith(".") and not re.search(r"[\\/\x00-\x1f]", name)
    if not (plain and (NAME.match(name) or os.path.lexists(file))):
        raise ValueError("agent name: lowercase letters, digits and dashes")
    if not os.path.realpath(folder).startswith(os.path.join(root, "")):
        raise ValueError(".claude/agents leads outside the project")
    if delete:
        if os.path.lexists(file):
            os.remove(file)  # a link itself, never what it points at
        return
    if not isinstance(text, str) or not text.strip():
        raise ValueError("the text is empty; to remove the agent use Delete")
    if os.path.islink(file):
        raise ValueError("this agent file is a link; edit the file it points at yourself")
    os.makedirs(folder, exist_ok=True)
    with open(file, "w", encoding="utf-8") as f:
        f.write(text)


def dirs(path):
    """The folders inside `path`, for the page's folder picker. AQUA projects are marked."""
    path = project_dir(path or "~")
    names = sorted((n for n in os.listdir(path) if not n.startswith(".") and os.path.isdir(os.path.join(path, n))),
                   key=str.lower)
    return {"path": path, "parent": os.path.dirname(path), "home": os.path.expanduser("~"),
            "dirs": [{"name": n, "aqua": os.path.isfile(os.path.join(path, n, ".aqua", "state.json"))} for n in names]}


# ---- GitHub, Jira and Figma, as the project already uses them ----------

PULLS = {}  # (project, branch) -> (time, answer): GitHub is asked once a minute at most


def checks(rollup):
    """One word for all checks of a pull request: fail, running, pass or none."""
    words = {str(c.get("conclusion") or c.get("state") or c.get("status") or "").upper() for c in rollup or []}
    if words & {"FAILURE", "ERROR", "TIMED_OUT", "CANCELLED", "ACTION_REQUIRED", "STARTUP_FAILURE"}:
        return "fail"
    if words & {"QUEUED", "IN_PROGRESS", "PENDING", "EXPECTED", "WAITING", "REQUESTED", ""}:
        return "running"
    return "pass" if words else "none"


def github(root):
    """The repository and the current branch's pull request, asked through the
    user's own `gh`. The dashboard never sees a token."""
    git = product_map.aqua.git
    remote = git(root, "remote", "get-url", "origin")
    if not remote:
        return {"state": "no remote"}
    m = product_map.aqua.GITHUB.search(remote)
    if not m:
        return {"state": "other host"}
    name = "{}/{}".format(m.group(1), m.group(2))
    out = {"state": "no pr", "name": name, "url": "https://github.com/" + name}
    branch = git(root, "rev-parse", "--abbrev-ref", "HEAD")
    if not shutil.which("gh"):
        return dict(out, state="no gh")
    if not branch or branch == "HEAD":
        return out
    kept = PULLS.get((root, branch))
    if kept and time.time() - kept[0] < 60:
        return kept[1]
    try:
        r = subprocess.run(["gh", "pr", "view", branch, "--repo", name, "--json",
                            "number,title,url,state,isDraft,reviewDecision,statusCheckRollup"], cwd=root, timeout=15, **TEXT)
    except (OSError, subprocess.TimeoutExpired):
        r = None
    if r is None:
        out["state"] = "unreachable"
    elif r.returncode == 0:
        pr = json.loads(r.stdout)
        out.update(state="pr", pr={"number": pr["number"], "title": pr["title"], "url": pr["url"],
                                   "state": "draft" if pr.get("isDraft") and pr["state"] == "OPEN" else pr["state"].lower(),
                                   "review": (pr.get("reviewDecision") or "").lower().replace("_", " "),
                                   "checks": checks(pr.get("statusCheckRollup"))})
    elif "auth login" in r.stderr or "GH_TOKEN" in r.stderr:
        out["state"] = "signed out"
    elif "no pull requests found" not in r.stderr:
        out["state"] = "unreachable"
    PULLS[(root, branch)] = (time.time(), out)
    return out


def links(path):
    root, _, item, _ = in_progress(path)
    state, local = obj(product_map.aqua.load_state(root)[1]), obj(product_map.aqua.load_local(root)[1])
    tracker, design = obj(state.get("tracker")), obj(state.get("design"))
    key = obj(tracker.get("map")).get(str(item.get("id"))) if item else None
    out = {"github": github(root), "tracker": {"type": tracker.get("type") or "none", "project": tracker.get("project") or "",
                                               "key": key if isinstance(key, str) else ""}, "figma": {"on": bool(design)}}
    known = obj(local.get("design")).get("files")
    file = known[0] if isinstance(known, list) and known and isinstance(known[0], dict) else {}
    if design and re.fullmatch(r"[A-Za-z0-9]+", str(file.get("fileKey") or "")):
        out["figma"]["url"] = "https://www.figma.com/design/" + file["fileKey"]
    return out


# ---- what the chat box suggests ----------------------------------------

AQUA_COMMANDS = [("aqua next", "Build the next feature in the queue"),
                 ("aqua map", "Map a process: paste client notes, or name a flow to change"),
                 ("aqua map from code", "Draw the architecture and the processes from the code"),
                 ("aqua map check", "Check that the map still matches the code"),
                 ("aqua status", "Stages, queue and what waits for you"),
                 ("aqua adapt", "Bring this folder's existing code into AQUA"),
                 ("aqua", "Start or continue AQUA, or describe a feature after it")]


def front_matter(text):
    """The plain keys at the top of a SKILL.md or a command file. A folded or
    indented value is joined into one line."""
    m, out, key = re.match(r"---\r?\n(.*?)\r?\n---", text or "", re.S), {}, None
    for line in m.group(1).splitlines() if m else []:
        pair = re.match(r"([\w-]+):\s*(.*)$", line)
        if pair:
            key, value = pair.group(1), pair.group(2).strip()
            out[key] = "" if re.fullmatch(r"[>|][+-]?", value) else value.strip("\"'")
        elif key and line.startswith((" ", "\t")):
            out[key] = (out[key] + " " + line.strip()).strip()
    return out


def commands_in(folder, prefix=""):
    """The skills and slash commands under a .claude folder or a plugin."""
    out = []
    for file in sorted(glob.glob(os.path.join(folder, "skills", "*", "SKILL.md"))):
        meta = front_matter(read(file))
        if meta.get("user-invocable", "").lower() != "false":
            out.append((prefix + os.path.basename(os.path.dirname(file)), meta))
    base = os.path.join(folder, "commands")
    for file in sorted(glob.glob(os.path.join(base, "**", "*.md"), recursive=True)):
        out.append((prefix + os.path.relpath(file, base)[:-3].replace(os.sep, ":"), front_matter(read(file))))
    return out


def installed_plugins(config, root):
    """{plugin name: folder} of the plugins that are on for this project."""
    def load(*parts):
        try:
            data = json.loads(read(os.path.join(*parts)) or "{}")
        except ValueError:
            data = {}
        return data if isinstance(data, dict) else {}
    on = {}
    for parts in ((config, "settings.json"), (root, ".claude", "settings.json"), (root, ".claude", "settings.local.json")):
        on.update(load(*parts).get("enabledPlugins") or {})
    out = {}
    for name, entries in (load(config, "plugins", "installed_plugins.json").get("plugins") or {}).items():
        for e in entries if isinstance(entries, list) else [entries]:
            if isinstance(e, dict) and e.get("installPath") and on.get(name) is not False \
                    and (not e.get("projectPath") or os.path.realpath(e["projectPath"]) == root):
                out[name.split("@")[0]] = e["installPath"]
    return out


def commands(path):
    """What can follow a / in the chat box: AQUA's own first, then the
    project's, the user's and the plugins', then what Claude Code itself named
    when a run started here."""
    root = project_dir(path)
    config = os.path.realpath(os.environ.get("CLAUDE_CONFIG_DIR") or os.path.expanduser("~/.claude"))
    found = {name: {"name": name, "description": text, "from": "AQUA"} for name, text in AQUA_COMMANDS}
    plugins = installed_plugins(config, root)
    plugins["aqua"] = PLUGIN
    sources = [(root + "/.claude", "", "project"), (config, "", "yours")] + \
        [(folder, name + ":", name) for name, folder in plugins.items()]
    for folder, prefix, label in sources:
        for name, meta in commands_in(folder, prefix):
            found.setdefault(name, {"name": name, "description": meta.get("description", "")[:300],
                                    "hint": meta.get("argument-hint", ""), "from": label})
    found.pop("aqua:aqua", None)  # /aqua, above
    for run in RUNS.values():
        for name in run["commands"] if run["path"] == root else []:
            found.setdefault(name, {"name": name, "description": "", "from": "Claude Code"})
    return list(found.values())


def files(path):
    """What can follow an @: the project's files, without what git ignores."""
    root = project_dir(path)
    return sorted(product_map.tracked(root))[:20000]


def chats_dir(path):
    """Where Claude Code keeps this folder's conversations."""
    # ponytail: Claude Code's own encoding; very long paths it shortens are not found.
    base = os.environ.get("CLAUDE_CONFIG_DIR") or os.path.expanduser("~/.claude")
    return os.path.join(base, "projects", re.sub(r"[^A-Za-z0-9]", "-", project_dir(path)))


TITLES = {}  # file -> (mtime, size, title), so a refresh re-reads only changed chats


def title(file):
    stat = os.stat(file)
    cached = TITLES.get(file)
    if cached and cached[:2] == (stat.st_mtime, stat.st_size):
        return cached[2]
    titles = {}
    with open(file, encoding="utf-8", errors="replace") as f:
        for line in f:
            if not ('"ai-title"' in line or '"summary"' in line or '"last-prompt"' in line):
                continue  # skip parsing the long lines that cannot be a title
            try:
                e = json.loads(line)
            except ValueError:
                continue
            key = {"ai-title": "aiTitle", "summary": "summary", "last-prompt": "lastPrompt"}.get(e.get("type"))
            if key and e.get(key):
                titles[e["type"]] = e[key]
    text = (titles.get("ai-title") or titles.get("summary") or titles.get("last-prompt") or "")[:120]
    TITLES[file] = (stat.st_mtime, stat.st_size, text)
    return text


def chats(path):
    """The folder's Claude Code conversations, newest first, with their titles.
    A chat still running elsewhere (the terminal, VS Code) is here too: its file
    grows as it goes."""
    files = [f for f in glob.glob(os.path.join(chats_dir(path), "*.jsonl")) if SESSION.match(os.path.basename(f)[:-6])]
    files.sort(key=os.path.getmtime, reverse=True)
    return [{"id": os.path.basename(f)[:-6], "title": title(f), "updated": os.path.getmtime(f),
             "size": os.path.getsize(f)} for f in files[:100]]


def chat(path, sid, start=0):
    """A conversation's messages from byte `start` on, in the shape `claude -p`
    streams them, and where to read from next time. Only whole lines are read,
    so a line being written is picked up on the next call."""
    if not SESSION.match(sid or ""):
        raise ValueError("bad session id")
    with open(os.path.join(chats_dir(path), sid + ".jsonl"), "rb") as f:
        f.seek(max(0, start))
        data = f.read()
    data = data[:data.rfind(b"\n") + 1]
    events = []
    for line in data.decode("utf-8", "replace").splitlines():
        try:
            e = json.loads(line)
        except ValueError:
            continue
        if e.get("type") in ("user", "assistant") and not e.get("isSidechain") and not e.get("isMeta"):
            events.append({"type": e["type"], "message": e.get("message") or {}, "at": e.get("timestamp")})
    return {"events": events, "next": max(0, start) + len(data)}


def subagents(path, sid):
    """What the agents of a conversation did: each with the prompt it got and
    its messages. Claude Code keeps them in files beside the conversation's."""
    if not SESSION.match(sid or ""):
        raise ValueError("bad session id")
    out = []
    for file in sorted(glob.glob(os.path.join(chats_dir(path), sid, "subagents", "**", "agent-*.jsonl"), recursive=True),
                       key=os.path.getmtime)[-60:]:
        events = []
        for line in (read(file) or "").splitlines():
            try:
                e = json.loads(line)
            except ValueError:
                continue
            if e.get("type") in ("user", "assistant") and not e.get("isMeta"):
                events.append({"type": e["type"], "message": e.get("message") or {}})
        first = (events[0]["message"].get("content") if events else "") or ""
        prompt = first if isinstance(first, str) else "".join(c.get("text", "") for c in first if isinstance(c, dict))
        out.append({"prompt": prompt, "events": events[1:][-300:]})
    return out


ATTACHED = os.path.join(os.path.dirname(product_map.diagram.cache_path()), "attached")
ATTACH_MAX = 50 * 1024 * 1024


def attached_dir(path):
    """Where the files the user gave Claude in this project's chats are kept:
    outside the project, so none gets into a commit."""
    return os.path.join(ATTACHED, text_hash(project_dir(path))[:16])


def attach(path, name, length, stream):
    """Keep a copy of a file the user dropped on the page."""
    if not 0 <= length <= ATTACH_MAX:
        raise ValueError("a file can have 50 MB at most")
    name = re.sub(r"[\x00-\x1f\x7f]", "", re.split(r"[\\/]", name or "")[-1]).strip()
    stem, ext = os.path.splitext(name)
    name = stem[:80] + ext[:20]
    if name in ("", ".", ".."):
        name = "file"
    home = attached_dir(path)
    for old in glob.glob(os.path.join(ATTACHED, "*", "*")):
        if time.time() - os.path.getmtime(old) > 30 * 86400:
            shutil.rmtree(old, ignore_errors=True)
    folder = os.path.join(home, uuid.uuid4().hex[:8])  # two files of one name both stay
    os.makedirs(folder, mode=0o700)
    full = os.path.join(folder, name)
    with open(full, "wb") as f:
        while length:
            part = stream.read(min(length, 1 << 20))
            if not part:
                break
            f.write(part)
            length -= len(part)
    if length:
        shutil.rmtree(folder, ignore_errors=True)
        raise ValueError("the file did not arrive whole")
    return {"path": full, "name": name}


def trusted(path):
    """Whether the user accepted Claude Code's trust question for this folder or
    one above it. `claude -p` does not ask, so a run would use the folder's
    hooks and permission rules without it."""
    config = os.environ.get("CLAUDE_CONFIG_DIR")
    try:
        data = json.loads(read(os.path.join(config or os.path.expanduser("~"), ".claude.json")) or "{}")
    except ValueError:
        return False
    yes = {os.path.normcase(os.path.realpath(k)) for k, v in obj(obj(data).get("projects")).items()
           if obj(v).get("hasTrustDialogAccepted") is True}
    folders = [path]
    # A linked worktree is trusted with its repository. Only git's own link
    # back counts: a .git file can name any folder.
    dirs = (product_map.aqua.git(path, "rev-parse", "--absolute-git-dir", "--git-common-dir", "--show-toplevel") or "").splitlines()
    if len(dirs) == 3:
        own, common, top = (os.path.realpath(os.path.join(path, d)) for d in dirs)
        back = (read(os.path.join(own, "gitdir")) or "").strip()
        if os.path.dirname(own) == os.path.join(common, "worktrees") and os.path.realpath(back) == os.path.join(top, ".git"):
            folders.append(os.path.dirname(common))
    for folder in folders:
        while True:
            if os.path.normcase(folder) in yes:
                return True
            if os.path.dirname(folder) == folder:
                break
            folder = os.path.dirname(folder)
    return False


def running(resume, after):
    """Whether a turn is still at work in the session a message would go to.
    `after` is the run the page shows, which may not know its session yet."""
    return any(r["status"] == "running" and (r["id"] == after or resume and resume in (r["session"], r["resume"]))
               for r in list(RUNS.values()))


def with_files(prompt, path, given):
    """The message with the files it comes with, by path. Only files that this
    page attached."""
    home = os.path.realpath(attached_dir(path)) + os.sep
    given = given or []
    for f in given:
        if not isinstance(f, str) or not os.path.realpath(f).startswith(home):
            raise ValueError("not an attached file")
        if not os.path.isfile(f):
            raise ValueError("an attached file is gone; add it again: " + os.path.basename(f))
    if not given:
        return prompt
    return (prompt or "Look at the attached files.") + "\n\nAttached files, read them first:\n" + "\n".join("- " + f for f in given)


def start_run(body):
    with RUN_LOCK:  # two messages at once must not both start on one session
        return new_run(body)


def new_run(body):
    path = os.path.realpath(os.path.expanduser(body.get("path") or ""))
    if body.get("create"):
        os.makedirs(path, exist_ok=True)
    path = project_dir(path)
    prompt = with_files((body.get("prompt") or "").strip(), path, body.get("files"))
    if not prompt:
        raise ValueError("empty prompt")
    mode = body.get("mode") or "acceptEdits"
    if mode not in MODES:
        raise ValueError("unknown permission mode")
    if not trusted(path):
        raise ValueError("Claude Code does not trust this folder yet: {}. Open the Terminal here, run `claude`, answer yes "
                         "when it asks whether you trust the folder, leave it, and send again.".format(path))
    if running(body.get("resume"), body.get("after")):
        raise ValueError("Claude is still working on this session. Wait for it to finish, or press Stop.")
    claude = shutil.which("claude")
    if not claude:
        raise ValueError("`claude` is not on the dashboard's PATH")
    # stream-json both ways: permission requests and AQUA's questions come out as
    # control requests, and the user's answers from the page go back in on stdin.
    cmd = [claude, "-p", "--input-format", "stream-json", "--output-format", "stream-json", "--verbose",
           "--include-partial-messages", "--permission-prompt-tool", "stdio", "--permission-mode", mode] + plugin_args()
    if os.path.isdir(attached_dir(path)):  # also for the files of earlier messages
        cmd += ["--add-dir", attached_dir(path)]
    if body.get("resume"):
        if not SESSION.match(body["resume"]):
            raise ValueError("bad session id")
        cmd += ["--resume", body["resume"]]
    if body.get("model"):
        if not MODEL.match(body["model"]):
            raise ValueError("bad model name")
        cmd += ["--model", body["model"]]
    if body.get("effort"):
        if body["effort"] not in EFFORTS:
            raise ValueError("unknown effort")
        cmd += ["--effort", body["effort"]]
    if body.get("agent"):
        if not NAME.match(body["agent"]):
            raise ValueError("bad agent name")
        cmd += ["--agent", body["agent"]]
    # The prompt goes in on stdin, so it can never be read as a flag.
    # AQUA_DASHBOARD tells map.py that the user has the map on screen already.
    proc = subprocess.Popen(cmd, cwd=path, env=dict(os.environ, AQUA_DASHBOARD="1", CLAUDE_CODE_FORWARD_SUBAGENT_TEXT="1"), stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace", bufsize=1,
                            start_new_session=True,  # a group of its own, so what it starts can be stopped with it
                            creationflags=getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0))
    run = {"id": uuid.uuid4().hex[:12], "path": path, "prompt": prompt, "mode": mode,
           "agent": body.get("agent") or "", "session": body.get("resume") or "",
           "resume": body.get("resume") or "", "ended": None, "commands": [],
           "agents": set(), "seen": 0,
           "status": "running", "started": time.time(), "lines": [], "proc": proc,
           "pending": {}, "lock": threading.Lock()}
    RUNS[run["id"]] = run

    def finish(seen=None):
        """Let claude exit, unless something happened since `seen`."""
        with run["lock"]:
            if seen in (None, run["seen"]):
                close(proc)

    def follow():
        try:
            write(run, {"type": "user", "message": {"role": "user", "content": prompt}})
        except ValueError:  # claude exited before it read the message; its output says why
            pass
        for line in proc.stdout:
            line = line.rstrip("\n")
            run["lines"].append(line)
            try:
                event = json.loads(line)
            except ValueError:
                continue
            if not isinstance(event, dict):
                continue
            run["seen"] += 1
            if event.get("session_id"):
                run["session"] = event["session_id"]
            if event.get("subtype") == "init":
                run["commands"] = [str(c).lstrip("/") for c in event.get("slash_commands") or []]
            request = obj(event.get("request"))
            if event.get("type") == "control_request" and request.get("subtype") == "can_use_tool":
                run["pending"][event.get("request_id")] = request
            elif event.get("type") == "control_cancel_request":
                run["pending"].pop(event.get("request_id"), None)
            elif event.get("subtype") == "task_started" and "agent" in str(event.get("task_type") or "agent"):
                run["agents"].add(event.get("task_id"))
            elif event.get("subtype") == "task_notification" and event.get("task_id") in run["agents"]:
                run["agents"].discard(event["task_id"])
                if not run["agents"]:  # claude normally goes on with what they found; if it does not, let it exit
                    timer = threading.Timer(90, finish, [run["seen"]])
                    timer.daemon = True
                    timer.start()
            elif event.get("type") == "result" and not run["agents"]:
                finish()  # the turn is over. With agents still at work it is not: exiting would stop them

    def pump():
        try:
            follow()
        finally:  # whatever happened, the run does not stay "running"
            with run["lock"]:
                close(proc)
            proc.wait()
            run["pending"].clear()
            run["ended"] = time.time()
            if run["status"] == "running":
                run["status"] = "done" if proc.returncode == 0 else "failed (%d)" % proc.returncode

    threading.Thread(target=pump, daemon=True).start()
    return run


def close(proc):
    try:
        proc.stdin.close()
    except OSError:  # it is gone, and what was still to be sent with it
        pass


def write(run, message):
    with run["lock"]:
        if not run["proc"].stdin.closed:
            try:
                run["proc"].stdin.write(json.dumps(message) + "\n")
                run["proc"].stdin.flush()
            except OSError:
                close(run["proc"])
                raise ValueError("this run has ended")


def signal_group(proc, kill=False):
    """Stop claude and what it started."""
    if os.name == "nt":
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(proc.pid)], **TEXT)
        return
    try:
        os.killpg(proc.pid, signal.SIGKILL if kill else signal.SIGTERM)
    except OSError:  # nothing of it is left
        pass


def stop(runs, wait=3):
    """Ask each run to end, then end what is still there."""
    for run in runs:
        run["status"] = "stopped"
        signal_group(run["proc"])
    until = time.time() + wait
    for run in runs:
        try:
            run["proc"].wait(max(0, until - time.time()))
        except subprocess.TimeoutExpired:
            pass
        signal_group(run["proc"], kill=True)


def answer(body):
    """The user's reply to a permission request or a question, sent back to claude."""
    run = RUNS.get(body.get("id"))
    request = run and run["pending"].pop(body.get("request_id"), None)
    if not request:
        raise ValueError("nothing waits for this answer")
    if body.get("behavior") == "allow":
        given = dict(request.get("input") or {})
        if body.get("answers"):  # AskUserQuestion: question text -> the chosen label(s)
            given["answers"] = {str(k): str(v) for k, v in body["answers"].items()}
        reply = {"behavior": "allow", "updatedInput": given}
        if body.get("always") and request.get("permission_suggestions"):
            # Claude Code's own rule for "don't ask again", never one the page made up,
            # and never one that turns the checks off.
            reply["updatedPermissions"] = [s for s in request["permission_suggestions"]
                                           if not (isinstance(s, dict) and s.get("mode") and s["mode"] not in MODES)]
    else:
        reply = {"behavior": "deny", "message": body.get("message") or "The user denied this in the AQUA dashboard."}
    # Recorded in the run's output, so a page that opens the run later sees it answered,
    # and before claude gets it, so nothing that follows from it can come first.
    run["lines"].append(json.dumps({"type": "control_answered", "request_id": body["request_id"],
                                    "behavior": reply["behavior"], "answers": body.get("answers") or {}}))
    write(run, {"type": "control_response",
                "response": {"subtype": "success", "request_id": body["request_id"], "response": reply}})


def public(run):
    out = {k: v for k, v in run.items() if k not in ("lines", "proc", "pending", "lock", "commands", "agents", "seen")}
    out["waiting"] = len(run["pending"])
    return out


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def handle_one_request(self):
        try:
            super().handle_one_request()
        except (BrokenPipeError, ConnectionResetError):  # the page was reloaded or closed meanwhile
            self.close_connection = True

    def guard(self, api=True):
        port = self.server.server_address[1]
        if self.headers.get("Host") not in ("127.0.0.1:%d" % port, "localhost:%d" % port):
            self.send(403, {"error": "host"})
            return False
        if api:
            try:
                cookie = SimpleCookie(self.headers.get("Cookie") or "").get("aqua_%d" % port)
            except CookieError:
                cookie = None
            signed = cookie is not None and same_secret(cookie.value, SESSION_SECRET)
            if not signed or urlparse(self.path).path not in STREAMS and not same_secret(
                    self.headers.get("X-Aqua-Key") or "", KEY):
                self.send(403, {"error": "This page is not signed in. Stop the dashboard and start it again: aqua ."})
                return False
        return True

    def login(self):
        """Once: the code from the sign-in file for the cookie and the page's key."""
        with SIGN_IN["lock"]:
            good = not SIGN_IN["used"] and time.time() < SIGN_IN["until"] \
                and same_secret(self.query.get("code", [""])[0], CODE)
            if good:
                SIGN_IN["used"] = True
                forget_sign_in()
        if not good:
            return self.send(403, b"<!DOCTYPE html><p>This sign-in was used or is too old. Stop the dashboard and "
                                  b"start it again: <code>aqua .</code></p>", "text/html; charset=utf-8")
        self.send(200, "<!DOCTYPE html><meta charset=utf-8><script>localStorage.aquaKey={};location.replace('/')</script>"
                  .format(json.dumps(KEY)).encode(), "text/html; charset=utf-8",
                  {"Set-Cookie": "aqua_%d=%s; Path=/; HttpOnly; SameSite=Strict" % (self.server.server_address[1], SESSION_SECRET)})

    def send(self, code, data, kind="application/json", headers=None):
        body = data if isinstance(data, bytes) else json.dumps(data).encode()
        self.send_response(code)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        for name, value in (headers or {}).items():
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(body)

    def answer_with(self, handle):
        try:
            handle()
        except (BrokenPipeError, ConnectionResetError):
            raise
        except (ValueError, OSError, product_map.Problem, subprocess.TimeoutExpired) as e:
            self.send(400, {"error": str(e)})
        except Exception as e:  # a file of the project in a shape nobody expected
            self.send(500, {"error": "{}: {}".format(type(e).__name__, e)})

    def do_GET(self):
        self.answer_with(self.get)

    def do_POST(self):
        self.answer_with(self.post)

    def get(self):
        url = urlparse(self.path)
        self.query = parse_qs(url.query)
        if url.path == "/":
            if self.guard(api=False):
                with open(os.path.join(PAGE, "index.html"), "rb") as f:
                    self.send(200, f.read().replace(b"@@MERMAID@@", product_map.diagram.INTEGRITY.encode()),
                              "text/html; charset=utf-8")
            return
        if re.fullmatch(r"/[a-z]+\.(js|css)", url.path) and os.path.isfile(os.path.join(PAGE, url.path[1:])):
            if self.guard(api=False):
                with open(os.path.join(PAGE, url.path[1:]), "rb") as f:
                    self.send(200, f.read(), "text/css; charset=utf-8" if url.path.endswith("css")
                              else "text/javascript; charset=utf-8")
            return
        if url.path == "/login":
            if self.guard(api=False):
                self.login()
            return
        if url.path == "/mermaid.js":
            if self.guard(api=False):
                self.mermaid()
            return
        if not self.guard():
            return
        if url.path == "/api/project":
            return self.send(200, project(self.query.get("path", [""])[0] or self.server.start,
                                          self.query.get("seen", [None])[0]))
        if url.path == "/api/work":
            return self.send(200, work(self.query.get("path", [""])[0] or self.server.start))
        if url.path == "/api/links":
            return self.send(200, links(self.query.get("path", [""])[0] or self.server.start))
        if url.path == "/api/diff":
            return self.send(200, {"diff": diff(self.query.get("path", [""])[0] or self.server.start,
                                                self.query.get("file", [""])[0])})
        if url.path == "/api/map":
            return self.send(200, read_map(self.query.get("path", [""])[0] or self.server.start))
        if url.path in ("/api/commands", "/api/files"):
            return self.send(200, (commands if url.path.endswith("commands") else files)(
                self.query.get("path", [""])[0] or self.server.start))
        if url.path == "/api/dirs":
            return self.send(200, dirs(self.query.get("path", [""])[0]))
        if url.path == "/api/chats":
            return self.send(200, chats(self.query.get("path", [""])[0] or self.server.start))
        if url.path == "/api/chat":
            return self.send(200, chat(self.query.get("path", [""])[0] or self.server.start,
                                       self.query.get("id", [""])[0], int(self.query.get("from", ["0"])[0])))
        if url.path == "/api/subagents":
            return self.send(200, subagents(self.query.get("path", [""])[0] or self.server.start,
                                            self.query.get("id", [""])[0]))
        if url.path == "/api/runs":
            return self.send(200, [public(r) for r in RUNS.values()])
        if url.path == "/api/term/list":
            return self.send(200, terminal.listed(project_dir(self.query.get("path", [""])[0] or self.server.start)))
        if url.path == "/api/term/stream":
            # After a lost connection the browser says what it had.
            at = self.headers.get("Last-Event-ID") or self.query.get("from", ["0"])[0]
            return self.term_stream(terminal.find(self.query.get("id", [""])[0]), int(at))
        if url.path == "/api/stream":
            return self.stream(RUNS.get(self.query.get("id", [""])[0]))
        self.send(404, {"error": "not found"})

    def mermaid(self):
        """The library that draws the diagrams, from this machine's copy. The
        page checks its hash, and offers the download when there is none."""
        path = product_map.diagram.cached()
        if not path:
            return self.send(404, {"error": "the diagram library is not downloaded"})
        with open(path, "rb") as f:
            self.send(200, f.read(), "text/javascript; charset=utf-8")

    def post(self):
        url = urlparse(self.path)
        self.query = parse_qs(url.query)
        if not self.guard():
            return
        port = self.server.server_address[1]
        if self.headers.get("Origin") not in (None, "http://127.0.0.1:%d" % port, "http://localhost:%d" % port):
            return self.send(403, {"error": "origin"})
        if url.path == "/api/mermaid":  # the user's click: the only download of it
            self.rfile.read(int(self.headers.get("Content-Length") or 0))
            if not product_map.diagram.fetch():
                raise ValueError("the diagram library could not be downloaded")
            return self.send(200, {"ok": True})
        if url.path == "/api/attach":  # the file itself, not JSON
            return self.send(200, attach(self.query.get("path", [""])[0], self.query.get("name", [""])[0],
                                         int(self.headers.get("Content-Length") or 0), self.rfile))
        body = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")
        if url.path == "/api/run":
            return self.send(200, public(start_run(body)))
        if url.path == "/api/term/open":
            term = terminal.start(project_dir(body.get("path")), body.get("cols"), body.get("rows"))
            return self.send(200, {"id": term["id"], "name": term["name"]})
        if url.path == "/api/term/input":
            terminal.type_in(body.get("id"), str(body.get("text") or ""))
            return self.send(200, {"ok": True})
        if url.path == "/api/term/resize":
            terminal.resize(body.get("id"), body.get("cols"), body.get("rows"))
            return self.send(200, {"ok": True})
        if url.path == "/api/term/end":
            terminal.end(terminal.find(body.get("id")))
            return self.send(200, {"ok": True})
        if url.path == "/api/answer":
            answer(body)
            return self.send(200, {"ok": True})
        if url.path == "/api/stop":
            run = RUNS.get(body.get("id"))
            if run and run["status"] == "running":
                stop([run])
            return self.send(200, {"ok": True})
        if url.path in ("/api/map/save", "/api/map/approve"):
            (save_map if url.path.endswith("save") else approve_map)(body)
            return self.send(200, read_map(body.get("path")))
        if url.path == "/api/architecture/approve":
            approve_architecture(body)
            return self.send(200, work(body.get("path")))
        if url.path == "/api/agent":
            save_agent(body.get("path"), body.get("name"), body.get("text"), body.get("delete") is True)
            return self.send(200, {"ok": True})
        self.send(404, {"error": "not found"})

    def term_stream(self, term, at):
        """A terminal's output as it comes, in base64: it is bytes, not text.
        `ready` once what it had printed before is out."""
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        before, ready = term["gone"] + len(term["out"]), False
        try:
            if at >= before:
                self.wfile.write(b"event: ready\ndata: 1\n\n")
                ready = True
            for data, at in terminal.output(term, at):
                self.wfile.write(b": quiet\n\n" if data is None else
                                 b"id: %d\ndata: %s\n\n" % (at, base64.b64encode(data)))
                if not ready and at >= before:
                    self.wfile.write(b"event: ready\ndata: 1\n\n")
                    ready = True
            self.wfile.write(b"event: end\ndata: 1\n\n")
        except (BrokenPipeError, ConnectionResetError):
            pass

    def stream(self, run):
        """Server-sent events: every output line of a run, then `end`."""
        if not run:
            return self.send(404, {"error": "no such run"})
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        i = 0
        try:
            while True:
                lines = run["lines"][i:]
                for line in lines:
                    self.wfile.write(b"data: " + line.encode() + b"\n\n")
                i += len(lines)
                if run["status"] != "running" and i >= len(run["lines"]):
                    self.wfile.write(b"event: end\ndata: " + run["status"].encode() + b"\n\n")
                    return
                self.wfile.flush()
                time.sleep(0.3)  # ponytail: polling, a Condition if many viewers ever matter
        except (BrokenPipeError, ConnectionResetError):
            pass


# What `aqua` is for an installed plugin. Claude Code keeps each version in a
# folder of its own, so a link would stay on the old one after an update.
LAUNCHER = """#!/usr/bin/env python3
# AQUA dashboard launcher: starts the newest installed version of the plugin.
import os, re, sys
versions = {versions!r}
script = os.path.join({inside!r})
# Claude Code marks a version that was updated or uninstalled with .orphaned_at.
found = [d for d in (os.listdir(versions) if os.path.isdir(versions) else []) if os.path.isfile(os.path.join(versions, d, script))
         and not os.path.exists(os.path.join(versions, d, ".orphaned_at"))]
if not found:
    sys.exit("The AQUA plugin is not installed any more. Install it in Claude Code, or delete " + os.path.abspath(__file__))
newest = max(found, key=lambda d: ([int(n) for n in re.findall("[0-9]+", d)][:3], os.path.getmtime(os.path.join(versions, d))))
os.execv(sys.executable, [sys.executable, os.path.join(versions, newest, script)] + sys.argv[1:])
"""


def is_ours(path):
    if os.path.islink(path):
        return os.path.realpath(path).endswith(os.path.join(os.sep, "aqua-dashboard", "scripts", "dashboard.py"))
    return "AQUA dashboard launcher" in (read(path) or "")[:200]


def command_folders():
    """The folders `aqua` can live in: those the shell already looks in first."""
    home = os.path.expanduser("~")
    return [os.path.join(home, ".local", "bin"), os.path.join(home, "bin"), "/opt/homebrew/bin", "/usr/local/bin"]


def uninstall():
    """Remove the `aqua` command, when it is this dashboard's."""
    if os.name == "nt":
        print("--uninstall is not supported on Windows, where --install makes no command.", file=sys.stderr)
        return 1
    found = [shutil.which("aqua")] + [os.path.join(d, "aqua") for d in command_folders()]
    ours = [p for p in dict.fromkeys(found) if p and os.path.lexists(p) and is_ours(p)]
    for path in ours:
        os.unlink(path)
        print("Removed: {}".format(path))
    if not ours:
        print("There is no `aqua` command of this dashboard. Nothing was changed.")
    return 0


def install():
    """Make the command `aqua` in a folder the shell already looks in: a link
    to this file in a clone, a launcher for an installed plugin. Never
    replaces a command of that name that is not this dashboard."""
    if os.name == "nt":
        print("--install is not supported on Windows. Start the dashboard with: python \"{}\" <project folder>"
              .format(os.path.realpath(__file__)), file=sys.stderr)
        return 1
    me = os.path.realpath(__file__)
    on_path = [os.path.normpath(p) for p in os.environ.get("PATH", "").split(os.pathsep) if p]
    known = command_folders()
    folder = next((d for d in known if d in on_path and os.path.isdir(d) and os.access(d, os.W_OK)), known[0])
    link, other = os.path.join(folder, "aqua"), shutil.which("aqua")
    for path in (other, link):
        if path and os.path.lexists(path) and not is_ours(path):
            print("There is already another `aqua` command at {}. Nothing was changed.".format(path), file=sys.stderr)
            return 1
    os.makedirs(folder, exist_ok=True)
    if os.path.lexists(link):
        os.unlink(link)
    if installed_plugin():
        with open(link, "w", encoding="utf-8") as f:
            f.write(LAUNCHER.format(versions=os.path.dirname(PLUGIN), inside=os.path.relpath(me, PLUGIN)))
        os.chmod(link, 0o755)
    else:
        os.symlink(me, link)
    print("Installed: {}".format(link))
    if folder not in on_path:
        print("Your shell does not look in {} yet. Run this once, then open a new terminal:\n"
              "  echo 'export PATH=\"$HOME/.local/bin:$PATH\"' >> ~/.zshrc".format(folder))
    print("Start it in a project's folder with: aqua .")
    print("Remove it with: aqua --uninstall (or delete {})".format(link))
    return 0


def listen(port):
    """A server on `port`, or on the first free one from 4317 when none was asked for."""
    for n in [port] if port is not None else range(4317, 4337):
        try:
            return ThreadingHTTPServer(("127.0.0.1", n), Handler)
        except OSError as e:
            error = e
    sys.exit("AQUA dashboard: port {} cannot be used ({}). Choose another with --port.".format(n, error.strerror))


def forget_sign_in():
    if SIGN_IN["file"]:
        try:
            os.remove(SIGN_IN["file"])
        except OSError:
            pass
        SIGN_IN["file"] = None


def sign_in_file(port):
    """A page only this user can read that sends the browser to sign in, so the
    code is in no program's arguments and in no output."""
    folder = os.path.dirname(product_map.diagram.cache_path())
    os.makedirs(folder, mode=0o700, exist_ok=True)
    fd, path = tempfile.mkstemp(prefix="open-", suffix=".html", dir=folder)  # mode 0600
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write('<!DOCTYPE html><meta charset="utf-8"><meta http-equiv="refresh" '
                'content="0;url=http://127.0.0.1:%d/login?code=%s">' % (port, CODE))
    SIGN_IN.update(file=path, until=time.time() + CODE_LIFE)
    timer = threading.Timer(CODE_LIFE, forget_sign_in)
    timer.daemon = True
    timer.start()
    return path


def interrupt(*_):
    raise KeyboardInterrupt


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("project", nargs="?", default=os.getcwd())
    ap.add_argument("--port", type=int, help="default: the first free one from 4317")
    ap.add_argument("--no-open", action="store_true", help="print the sign-in file to open, instead of opening the browser")
    ap.add_argument("--install", action="store_true", help="make the command `aqua`, then stop")
    ap.add_argument("--uninstall", action="store_true", help="remove the command `aqua`, then stop")
    a = ap.parse_args()
    if a.install:
        sys.exit(install())
    if a.uninstall:
        sys.exit(uninstall())
    agent = bool(os.environ.get("CLAUDECODE"))  # Claude Code started this, and reads what it prints
    if agent and a.no_open:
        sys.exit("AQUA dashboard: with --no-open the user starts it, in their own terminal: aqua . "
                 "(its output would give the sign-in to the agent)")
    if not os.path.isdir(a.project):
        sys.exit("AQUA dashboard: no such folder: " + a.project)
    server = listen(a.port)
    server.daemon_threads = True
    server.start = os.path.realpath(a.project)
    for name in ("SIGTERM", "SIGHUP"):  # end what it started, like Ctrl+C does
        number = getattr(signal, name, None)
        if number is not None and signal.getsignal(number) != signal.SIG_IGN:
            signal.signal(number, interrupt)
    try:
        port = server.server_address[1]
        file = sign_in_file(port)
        print("AQUA dashboard: http://127.0.0.1:%d/" % port, flush=True)
        if agent:
            os.environ.pop("BROWSER", None)  # it could be told to print the file
        opened = not a.no_open and webbrowser.open(pathlib.Path(file).as_uri())
        if not opened and not agent:
            print("Open this file in your browser to sign in (it works once, for %d minutes): %s"
                  % (CODE_LIFE // 60, file), flush=True)
        elif not opened:
            print("No browser could be opened. Start it yourself in a terminal: aqua .", flush=True)
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        for name in ("SIGINT", "SIGTERM", "SIGHUP"):  # a second signal must not cut the cleanup short
            if hasattr(signal, name):
                signal.signal(getattr(signal, name), signal.SIG_IGN)
        forget_sign_in()
        stop([run for run in list(RUNS.values()) if run["status"] == "running"])
        for term in list(terminal.TERMS.values()):
            terminal.end(term)


if __name__ == "__main__":
    main()
