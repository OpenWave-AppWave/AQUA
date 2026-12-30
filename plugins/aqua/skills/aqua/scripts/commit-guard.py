#!/usr/bin/env python3
"""AQUA's PreToolUse guard for Bash. The plugin's hooks/hooks.json runs it
before every Bash call; AQUA's skills also run it before they commit.

Hook use: reads the hook's JSON from stdin. Exit 0 lets the call run. Exit 2
blocks it, and stderr tells Claude why: file, line and kind, never a value.

Manual use: commit-guard.py check [DIR]  checks what a commit in DIR would
take in (staged and tracked changes, and untracked files that are not
ignored) and prints the same findings. Exit 1 when there are any.

It acts only in an AQUA project (a git repository with .aqua/state.json at
its root) and blocks:
- a commit that would take in a known token, an env or key file, AQUA's
  local store, a state file that is not version 2 or that holds permissions
  or local data, or a host, IP, e-mail or other value kept in the local store;
- semgrep without --metrics=off and gitleaks without --redact, when the
  command runs them: the word in a commit message, a path or `which semgrep`
  is no run;
- for the security-reviewer and test-runner agents: pushing, committing,
  publishing and sending data out;
- on the branch of a large feature in the queue, any edit to project files and
  any commit of them until the feature's plan has been shown (and, with a
  tracker on, its tasks synced): `steps.planShown` and `steps.tasksSynced`
  in the queue item, set by `aqua-state.py step`. Spec files, `.aqua/`,
  `.specify/`, Spec Kit's skills, CLAUDE.md and AGENTS.md stay writable. When
  an architecture review is open for the feature (architecture.py), the same
  edits and commits wait until the user approved architecture.md as it is now.
  The same holds for designs of the product map opened for it (map.py);
- a standing permission (`permissions.*` in the local store) set without the
  user: Claude Code asks them to confirm it;
- the agent approving or dropping an architecture review or a design of the
  product map, or turning `technical` off while one waits: only the user does;
- in a project with a product map, the commit that moves a change to
  features.history before `map.py settle` found the map in step with it.

A commit is recognised by parsing the shell line, so the words "git commit"
inside a heredoc, a quoted message, an issue body or a JSON value are data and
never an invocation.

Any error inside the guard lets the call run: the plugin's hook runs in every
project, and a broken guard must never stop the user's work. The user can
always run a blocked command themselves.
"""

import importlib.util
import json
import os
import re
import shlex
import subprocess
import sys

sys.dont_write_bytecode = True  # leave no __pycache__ in the plugin folder
HERE = os.path.dirname(os.path.abspath(__file__))
OVERRIDE = ("If this is intended, the user can run the command themselves "
            "(in Claude Code, start it with !).")

ADDS = re.compile(r"\bgit(?:\s+-[cC]\s+\S+)*\s+(add|commit\s+[^;&|]*-[a-zA-Z]*a)\b")
INFO_ONLY = re.compile(r"^\s*(--version|-v|version|--help|-h|help)?\s*$")
ENV_FILE = re.compile(r"(^|/)(\.env(\.[^/]+)?|[^/]+\.env|\.envrc)$")
ENV_EXAMPLE = re.compile(r"(example|sample|template|dist|defaults?)", re.I)
KEY_FILE = re.compile(r"(^|/)(id_rsa|id_ed25519|id_ecdsa|[^/]+\.pem|[^/]+\.key|[^/]+\.p12|[^/]+\.pfx|"
                      r"\.npmrc|\.pypirc|credentials\.json|service-account[^/]*\.json)$")
HOSTLIKE = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b|[\w.+-]+@[\w-]+\.[\w.-]+|"
                      r"\b(?:[a-z0-9-]+\.)+[a-z]{2,}\b", re.I)
# Extensions that make a name a file, not a host (tokens.css, secrets.env).
FILE_EXT = {"css", "scss", "less", "js", "jsx", "mjs", "cjs", "ts", "tsx", "json", "jsonc", "yml", "yaml",
            "toml", "ini", "cfg", "conf", "env", "html", "htm", "svg", "png", "jpg", "jpeg", "gif", "webp",
            "ico", "map", "txt", "log", "lock", "csv", "xml", "sql", "pdf", "zip", "gz", "tgz", "md", "mdx",
            "py", "sh", "rs", "example", "sample"}
COMMON_HOSTS = {"github.com", "gitlab.com", "bitbucket.org", "codeberg.org", "localhost",
                "example.com", "example.org", "example.net", "npmjs.com", "pypi.org"}
AGENT_BLOCK = re.compile(
    r"(?:^|[;&|(]\s*|\s)(git\s+(push|commit|tag|reset|rebase|checkout|switch|merge|stash)\b|"
    r"gh\s|curl\s|wget\s|scp\s|ssh\s|rsync\s|nc\s|npm\s+publish|pnpm\s+publish|yarn\s+publish|"
    r"twine\s+upload|docker\s+push)")
SCANNERS = ("semgrep", "gitleaks")
RUNNERS = ("uvx", "npx", "pipx", "bunx", "pnpx", "uv", "docker", "poetry", "pdm", "python", "python3")
LIMITED_AGENTS = ("security-reviewer", "test-runner")
EDIT_TOOLS = ("Edit", "Write", "MultiEdit", "NotebookEdit")
# Writable before the plan is shown: AQUA's own files, the spec, and what Spec Kit writes.
OPEN_PATHS = (".aqua/", ".specify/", "specs/", "docs/architecture/", ".claude/skills/speckit-", "CLAUDE.md", "AGENTS.md")
# What the agent may not do about approvals: see forbidden().
APPROVAL_HINT = re.compile(r"approve|drop|term/|technical|architecture|mapApprovals|permissions")
HTTP_CLIENTS = ("curl", "wget", "http", "https", "xh", "nc")
INTERPRETERS = ("python", "python3", "uv", "node", "deno", "bun", "ruby", "perl")
DASHBOARD = re.compile(r"(?:https?://|(?<![\w.]))(?:(?:127\.0\.0\.1|localhost|0\.0\.0\.0|\[::1\])(?::[^/\s'\"]*)?|:\d+)"
                       r"/api/(?:(?:map|architecture)/approve|term/(?:open|input))")
ASSIGN = re.compile(r"(?:^|[\s;&|('\"])([A-Za-z_]\w*)=(\"[^\"]*\"|'[^']*'|[^\s;&|()'\"]*)")
SHELLS = ("bash", "sh", "zsh", "dash")
WRAPPERS = ("env", "command", "sudo", "time", "nohup", "exec", "builtin", "nice", "ionice", "timeout",
            "!", "{", "do", "then", "else")
GIT_VALUE_OPTIONS = ("-C", "-c", "--git-dir", "--work-tree", "--namespace", "--exec-path")


def load(name, file):
    spec = importlib.util.spec_from_file_location(name, file)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def git(cwd, *args):
    try:
        r = subprocess.run(["git", "-C", cwd] + list(args), capture_output=True, text=True,
                           timeout=30, errors="replace")
    except (OSError, subprocess.TimeoutExpired):
        return None
    return r.stdout if r.returncode == 0 else None


# ---- reading a shell line ----------------------------------------------

HEREDOC = re.compile(r"<<(-?)\s*(?:'([^']*)'|\"([^\"]*)\"|\\?([^\s;&|()<>]+))")


def skip_double(command, i):
    """Index of the closing quote of the double-quoted text that starts after
    position i - 1. A `$( ... )` inside it, a heredoc message included, may
    hold quotes of its own."""
    n = len(command)
    while i < n and command[i] != '"':
        if command[i] == "\\":
            i += 2
        elif command.startswith("$(", i):
            i = skip_substitution(command, i + 2)
        else:
            i += 1
    return i


def skip_substitution(command, i):
    """Index just after the `)` that closes a `$(` whose text starts at i."""
    n, depth, pending = len(command), 1, []
    while i < n and depth:
        c = command[i]
        if c == "\\":
            i += 2
        elif c == "'":
            j = command.find("'", i + 1)
            i = n if j < 0 else j + 1
        elif c == '"':
            i = skip_double(command, i + 1) + 1
        elif c == "<" and command.startswith("<<", i) and not command.startswith("<<<", i) \
                and HEREDOC.match(command, i):
            m = HEREDOC.match(command, i)
            pending.append((m.group(2) or m.group(3) or m.group(4), bool(m.group(1))))
            i = m.end()
        elif c == "\n":
            i += 1
            while pending:
                delim, dash = pending.pop(0)
                while i < n:
                    j = command.find("\n", i)
                    j = n if j < 0 else j
                    line = command[i:j]
                    i = j + 1
                    if (line.lstrip("\t") if dash else line) == delim:
                        break
        else:
            depth += (c == "(") - (c == ")")
            i += 1
    return i


def split_commands(command):
    """The commands in a shell line, each as a list of words with quotes taken
    off. Heredoc bodies and comments are dropped, so text that is only data
    (an issue body, a JSON value, a commit message) is never read as a command.
    A command substitution or a backtick starts a command of its own."""
    cmds, words, buf, nested = [], [], [], []
    have = False
    pending = []  # heredoc delimiters waiting for the next newline
    i, n = 0, len(command)

    def end_word():
        nonlocal buf, have
        if have:
            words.append("".join(buf))
        buf, have = [], False

    def end_command():
        nonlocal words
        end_word()
        if words:
            cmds.append(words)
        words = []

    while i < n:
        c = command[i]
        if c == "\\" and i + 1 < n:
            if command[i + 1] != "\n":
                buf.append(command[i + 1])
                have = True
            i += 2
        elif c == "'":
            j = command.find("'", i + 1)
            j = n if j < 0 else j
            buf.append(command[i + 1:j])
            have = True
            i = j + 1
        elif c == '"':
            j = skip_double(command, i + 1)
            k = command.find("$(", i + 1, j)
            while k >= 0:  # a command substitution in quotes still runs
                end = skip_substitution(command, k + 2)
                nested += split_commands(command[k + 2:end - 1])
                k = command.find("$(", end, j)
            buf.append(re.sub(r'\\(["\\$`])', r"\1", command[i + 1:j]))
            have = True
            i = j + 1
        elif c == "\n":
            end_command()
            i += 1
            while pending:
                delim, dash = pending.pop(0)
                while i < n:
                    j = command.find("\n", i)
                    j = n if j < 0 else j
                    line = command[i:j]
                    i = j + 1
                    if (line.lstrip("\t") if dash else line) == delim:
                        break
        elif c == "<" and command.startswith("<<", i) and not command.startswith("<<<", i) \
                and HEREDOC.match(command, i):
            m = HEREDOC.match(command, i)
            pending.append((m.group(2) or m.group(3) or m.group(4), bool(m.group(1))))
            end_word()
            i = m.end()
        elif c == "#" and not have:
            j = command.find("\n", i)
            i = n if j < 0 else j
        elif c in ";&|()`":
            end_command()
            i += 1
        elif c in " \t":
            end_word()
            i += 1
        else:
            buf.append(c)
            have = True
            i += 1
    end_command()
    return cmds + nested


def invocations(command, depth=0):
    """Yield (program, words, index of the program) for each command in a
    shell line, after any variable assignments and wrappers. `bash -c '...'`
    is read too."""
    for words in split_commands(command):
        i = 0
        while i < len(words) and (re.fullmatch(r"[A-Za-z_]\w*=.*", words[i]) or words[i] in WRAPPERS):
            wrapper = words[i] in WRAPPERS
            i += 1
            while wrapper and i < len(words) and re.fullmatch(r"-\S*|\d+[smhd]?", words[i]):
                i += 1  # the wrapper's own options and numbers: nice -n 5, timeout 30
        if i >= len(words):
            continue
        prog = os.path.basename(words[i])
        if prog in SHELLS and depth < 3:
            for k in range(i + 1, len(words) - 1):
                if re.fullmatch(r"-[a-z]*c[a-z]*", words[k]):
                    yield from invocations(words[k + 1], depth + 1)
                    break
        else:
            yield prog, words, i


def turns_structure_off(command):
    """Whether a shell line runs `structure-guard.py off`."""
    for _, words, i in invocations(command):
        for k in range(i, len(words)):
            if os.path.basename(words[k]) != "structure-guard.py":
                continue
            rest = words[k + 1:]
            if rest[:1] == ["--root"]:
                rest = rest[2:]
            if rest[:1] == ["off"]:
                return True
            break
    return False


def git_commits(command):
    """One entry for each `git commit` the line runs, as the folder given
    with -C ('' when none)."""
    found = []
    for prog, words, i in invocations(command):
        if prog != "git":
            continue
        j, folder = i + 1, ""
        while j < len(words) and words[j].startswith("-"):
            if words[j] == "-C" and j + 1 < len(words):
                folder = words[j + 1]
            j += 2 if words[j] in GIT_VALUE_OPTIONS else 1
        if j < len(words) and words[j] == "commit":
            found.append(folder)
    return found


def scanner_calls(command):
    """(tool, argument words) for each run of semgrep or gitleaks, started
    directly or through a runner such as uvx or docker. The word in a commit
    message, a path, `which semgrep` or `brew install semgrep` is no run."""
    found = []
    for prog, words, i in invocations(command):
        if prog in SCANNERS:
            found.append((prog, words[i + 1:]))
        elif prog in RUNNERS:
            start = i + 1
            if prog in ("python", "python3"):
                # `python3 -m semgrep` runs it; `python3 script.py ... semgrep` only
                # names it as an argument of the script.
                if "-m" not in words[i + 1:i + 4]:
                    continue
                start = words.index("-m", i + 1) + 1
            for k in range(start, min(len(words), start + 8)):
                if os.path.basename(words[k]) in SCANNERS:
                    found.append((os.path.basename(words[k]), words[k + 1:]))
                    break
    return found


# ---- where a command runs ----------------------------------------------

def command_dir(command, cwd):
    """The folder a git commit in command runs in: `cd X &&` before it or
    `git -C X`, relative to the hook's cwd."""
    d = cwd
    m = re.match(r"\s*cd\s+(\"[^\"]+\"|'[^']+'|\S+)\s*&&", command)
    if m:
        d = os.path.join(d, os.path.expanduser(m.group(1).strip("\"'")))
    m = re.search(r"\bgit\s+-C\s+(\"[^\"]+\"|'[^']+'|\S+)", command)
    if m:
        d = os.path.join(d, os.path.expanduser(m.group(1).strip("\"'")))
    return os.path.normpath(d)


def aqua_root(d):
    top = git(d, "rev-parse", "--show-toplevel")
    if not top:
        return None
    top = top.strip()
    return top if os.path.isfile(os.path.join(top, ".aqua", "state.json")) else None


def commit_message(command):
    try:
        words = shlex.split(command)
    except ValueError:
        words = command.split()
    out = []
    for i, w in enumerate(words):
        if w in ("-m", "--message") and i + 1 < len(words):
            out.append(words[i + 1])
        elif w.startswith("--message="):
            out.append(w.split("=", 1)[1])
        elif w.startswith("-m") and len(w) > 2 and not w.startswith("--"):
            out.append(w[2:])
    return "\n".join(out)


# ---- what a commit takes in --------------------------------------------

def added_lines(root, with_untracked):
    """Yield (path, line number, text) for lines a commit could take in."""
    for args in (["diff", "--cached"], ["diff"]):
        out = git(root, *args, "--no-color", "--no-ext-diff", "-U0", "--diff-filter=ACMR")
        path, num = None, 0
        for line in (out or "").splitlines():
            if line.startswith("+++ "):
                path = line[6:] if line.startswith("+++ b/") else None
            elif line.startswith("@@"):
                m = re.search(r"\+(\d+)", line)
                num = int(m.group(1)) if m else 0
            elif line.startswith("+") and path:
                yield path, num, line[1:]
                num += 1
    if with_untracked:
        for path in (git(root, "ls-files", "--others", "--exclude-standard") or "").splitlines():
            full = os.path.join(root, path)
            try:
                if os.path.getsize(full) > 1_000_000:
                    continue
                with open(full, encoding="utf-8", errors="replace") as f:
                    for n, text in enumerate(f, 1):
                        yield path, n, text.rstrip("\n")
            except OSError:
                continue


def files_taken_in(root, with_untracked):
    names = set((git(root, "diff", "--cached", "--name-only", "--diff-filter=ACMR") or "").splitlines())
    names |= set((git(root, "diff", "--name-only", "--diff-filter=ACMR") or "").splitlines())
    if with_untracked:
        names |= set((git(root, "ls-files", "--others", "--exclude-standard") or "").splitlines())
    return sorted(n for n in names if n)


def needles(local):
    """Values from the local store a commit must not carry: hosts, IPs,
    e-mails and URLs found in it, and every long text it holds. File names
    (tokens.css, .env.local) and the values the user listed in
    `publicValues` are not hosts to keep out."""
    texts = []

    def walk(x):
        if isinstance(x, dict):
            for v in x.values():
                walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)
        elif isinstance(x, str):
            texts.append(x)
    for key in ("deploy", "constraints", "forUser", "securityDebt", "decisions", "design"):
        walk(local.get(key))
    public = set()
    walk_public = local.get("publicValues")
    for v in walk_public if isinstance(walk_public, list) else []:
        if isinstance(v, str):
            public.add(v.strip().lower())
    found = set()
    for t in texts:
        for m in HOSTLIKE.finditer(t):
            h = m.group(0)
            if (h.lower() in COMMON_HOSTS or h.lower() in public
                    or h.rsplit(".", 1)[-1].lower() in FILE_EXT
                    or (m.start() and t[m.start() - 1] == ".")):  # .env.local: the name of a dotfile
                continue
            found.add(h)
        if len(t.strip()) >= 16 and t.strip().lower() not in public:
            found.add(t.strip())
    return sorted(found, key=len, reverse=True)


def check_commit(root, command, with_untracked):
    """Return the findings for a commit in root, as lines without values."""
    state_mod = load("aqua_state", os.path.join(HERE, "aqua-state.py"))
    scan = load("env_scan", os.path.join(HERE, "..", "..", "aqua-adapt", "scripts", "env-scan.py"))
    findings = []
    names = files_taken_in(root, with_untracked)
    for n in names:
        if ENV_FILE.search(n) and not ENV_EXAMPLE.search(os.path.basename(n)):
            findings.append("{}: an env file".format(n))
        elif KEY_FILE.search(n):
            findings.append("{}: a key or credentials file".format(n))
        elif n.endswith(".aqua/local.json"):
            findings.append("{}: AQUA's local store".format(n))
    if ".aqua/state.json" in names:
        path = os.path.join(root, ".aqua", "state.json")
        try:
            with open(path, encoding="utf-8") as f:
                state = json.load(f)
        except (OSError, ValueError):
            state = None
        if not isinstance(state, dict):
            findings.append(".aqua/state.json: not valid JSON")
        else:
            if state.get("version") != state_mod.STATE_VERSION:
                findings.append(".aqua/state.json: version {} (needs {}; run aqua-state.py preflight)".format(
                    state.get("version"), state_mod.STATE_VERSION))
            bad = state_mod.misplaced_fields(state) if state.get("version") == state_mod.STATE_VERSION \
                else state_mod.private_fields(state)
            if bad:
                findings.append(".aqua/state.json: holds {} (local store only)".format(", ".join(bad)))
            if state.get("version") == state_mod.STATE_VERSION:
                problems = state_mod.schema_problems(state)
                if problems:
                    findings.append(".aqua/state.json: outside the schema ({}); run aqua-state.py tidy".format(
                        "; ".join(problems[:5])))
            remote = str((state.get("git") or {}).get("remote") or "")
            if "://" in remote or "@" in remote:
                findings.append(".aqua/state.json: git.remote is a URL; record the remote's name")
    try:
        _, local = state_mod.load_local(root)
    except state_mod.StateError:
        local = {}
    pins = needles(local)
    seen = set()
    message = commit_message(command)
    for path, num, text in list(added_lines(root, with_untracked)) + [("commit message", 0, message)]:
        where = path if not num else "{}:{}".format(path, num)
        if scan.SECRET_VALUE.search(text) and (path, "token") not in seen:
            seen.add((path, "token"))
            findings.append("{}: looks like a token or private key".format(where))
        low = text.lower()
        for p in pins:
            if p.lower() in low and (path, p) not in seen:
                seen.add((path, p))
                findings.append("{}: a value kept in AQUA's local store (if it is public, with the user's yes: "
                                "aqua-state.py local add publicValues '\"<value>\"')".format(where))
                break
    return findings


# ---- the feature loop's gate -------------------------------------------

def find_project(path):
    """The nearest folder above path that holds .aqua/state.json, or None."""
    d = os.path.dirname(path)
    while True:
        if os.path.isfile(os.path.join(d, ".aqua", "state.json")):
            return d
        up = os.path.dirname(d)
        if up == d:
            return None
        d = up


def step_done(value):
    return value is True or (isinstance(value, dict) and bool(str(value.get("skipped") or "").strip()))


def gate_findings(root):
    """What the large feature on the current branch still lacks before code
    may be written: its plan shown and, with a tracker on, its tasks synced.
    Empty when no such feature is being built here."""
    try:
        with open(os.path.join(root, ".aqua", "state.json"), encoding="utf-8") as f:
            state = json.load(f)
        queue = state["features"]["queue"]
    except (OSError, ValueError, KeyError, TypeError):
        return []
    items = [i for i in queue if isinstance(i, dict) and str(i.get("size")).lower() == "large" and i.get("branch")]
    if not items:
        return []
    branch = (git(root, "rev-parse", "--abbrev-ref", "HEAD") or "").strip()
    item = next((i for i in items if i["branch"] == branch), None)
    if item is None:
        return []
    steps = item.get("steps") if isinstance(item.get("steps"), dict) else {}
    tracker = (state.get("tracker") or {}).get("type") not in (None, "", "none")
    missing = [s for s in ("planShown", "tasksSynced") if (s != "tasksSynced" or tracker) and not step_done(steps.get(s))]
    try:
        waiting = architecture_findings(root, item.get("id"))
    except Exception:  # the newer check must not take the plan gate with it
        waiting = []
    if not missing:
        return waiting
    command = "python3 {} step {} <name>".format(os.path.join(HERE, "aqua-state.py"), item.get("id"))
    return waiting + ["the large feature {} has no recorded {}: show the user the plan and the task list{}, then "
            "record each with `{}`. With the user's yes, skip one with `--skip \"<reason>\"`. Spec files, "
            ".aqua/, .specify/, Spec Kit's skills, CLAUDE.md and AGENTS.md stay writable.".format(
                item.get("id"), " and ".join(missing), " and sync the tasks to the tracker" if tracker else "", command)]


def local_store(root):
    """The clone's local store, read without loading aqua-state.py: this runs
    on every edit of a large feature, most of them with no review to look at."""
    common = os.path.join(root, ".git")
    try:
        if os.path.isfile(common):  # a worktree or a submodule
            with open(common, encoding="utf-8") as f:
                common = os.path.join(root, f.read().split(":", 1)[1].strip())
            if os.path.isfile(os.path.join(common, "commondir")):
                with open(os.path.join(common, "commondir"), encoding="utf-8") as f:
                    common = os.path.join(common, f.read().strip())
        with open(os.path.join(common, "aqua", "local.json"), encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError, IndexError):
        return {}
    return data if isinstance(data, dict) else {}


def entries(local, key):
    value = local.get(key)
    return value if isinstance(value, dict) else {}


def waiting_designs(root, local, item_id):
    """Names of the product map's designs that hold back item_id, or every
    item when item_id is None."""
    if not entries(local, "mapApprovals") or local.get("technical") is False:
        return []
    product = load("aqua_map", os.path.join(HERE, "map.py"))
    if item_id is not None:
        return [n for n, _ in product.waiting(root, local, item_id)]
    found, items = product.docs(root), local["mapApprovals"]
    return [n for n in items if n not in found or product.approval(root, items, found[n]) in ("open", "changed")]


def architecture_findings(root, item_id):
    """Why an open architecture review, or a design of the product map, still
    holds the feature's code back. Empty when nothing waits for approval."""
    local = local_store(root)
    out = []
    names = waiting_designs(root, local, str(item_id))
    if names:
        script = shlex.quote(os.path.join(HERE, "map.py"))
        gone = [n for n in names if n not in load("aqua_map", os.path.join(HERE, "map.py")).docs(root)]
        out.append("the user has not approved the current design of {}: show it to them, and they run `! python3 {} "
                   "approve {}` themselves. `drop` in place of `approve` goes on without it.{}".format(
                       ", ".join(names), script, " ".join(names),
                       " The file of {} is gone, so the user drops it: `! python3 {} drop {}`.".format(
                           ", ".join(gone), script, " ".join(gone)) if gone else ""))
    if str(item_id) not in entries(local, "architecture"):
        return out
    arch = load("aqua_architecture", os.path.join(HERE, "architecture.py"))
    status = arch.status_of(root, local, str(item_id))
    if status not in ("open", "changed"):
        return out
    return out + ["the architecture of {} {}: show it to the user, who approves it by running `! python3 {} approve {}` "
            "themselves. `drop` in place of `approve` goes on without the review.".format(
                item_id, "is not approved yet" if status == "open" else "changed after the user approved it",
                shlex.quote(os.path.join(HERE, "architecture.py")), item_id)]


# ---- approving is the user's -------------------------------------------

def expand(text, values):
    """text with the variables the same shell line set."""
    return re.sub(r"\$(?:\{(\w+)\}|(\w+))", lambda m: values.get(m.group(1) or m.group(2), m.group(0)), text)


def shell_values(command):
    """The variables a shell line sets."""
    values = {}
    for name, value in ASSIGN.findall(command):
        values[name] = expand(value.strip("\"'"), values)
    return values


def expanded_invocations(command, cwd):
    """(program, words from the program on, folder it runs in) for each command
    of a line, variables filled in and `cd` followed."""
    values = shell_values(command)
    folder = cwd
    for prog, words, i in invocations(command):
        out = []
        for w in words[i:]:
            out += expand(w, values).split() if w.startswith("$") else [expand(w, values)]
        if not out:
            continue
        prog = os.path.basename(out[0])
        if prog == "cd" and len(out) > 1:
            folder = os.path.join(folder, os.path.expanduser(out[1]))
        yield prog, out, folder


def plugin_script(word, folder):
    """The name of the AQUA script a word points to, here or in another
    installed release, else None. A project's own map.py is not one."""
    name = os.path.basename(word)
    if name not in ("architecture.py", "map.py", "aqua-state.py"):
        return None
    path = os.path.normpath(os.path.join(folder, os.path.expanduser(word)))
    if path.replace(os.sep, "/").endswith("aqua/scripts/" + name) \
            or os.path.realpath(path) == os.path.realpath(os.path.join(HERE, name)):
        return name
    return None


def approval_calls(command, cwd):
    """What a shell line does about approvals: "approve" when it approves or
    drops a design, writes the approval into the local store by hand or sends
    it to the dashboard; "technical" when it turns `technical` off;
    "permission" when it grants a standing permission."""
    found = set()
    values = shell_values(command)
    for prog, words, folder in expanded_invocations(command, cwd):
        # The dashboard's Approve buttons are the user's too, and so is its terminal.
        if prog in HTTP_CLIENTS and DASHBOARD.search(" ".join(words)):
            found.add("approve")
        if prog in INTERPRETERS and DASHBOARD.search(expand(command, values)):
            found.add("approve")
        for k, word in enumerate(words):
            name = plugin_script(word, folder)
            if not name:
                continue
            rest = words[k + 1:]
            if rest[:1] == ["--root"]:
                rest = rest[2:]
            if name != "aqua-state.py" and rest[:1] and rest[0] in ("approve", "drop"):
                found.add("approve")
            if name == "aqua-state.py" and len(rest) > 2 and rest[0] == "local" and rest[1] != "get":
                if rest[2].split(".")[0] in ("architecture", "mapApprovals"):
                    found.add("approve")
                if rest[2].split(".")[0] == "permissions" and rest[3:4] != ["false"]:
                    found.add("permission")
                if rest[1:3] == ["set", "technical"] and rest[3:4] != ["true"]:
                    found.add("technical")
            break
    return found


def approval_project(command, cwd):
    """The AQUA project a line is about: where it runs, where it `cd`s to, or
    the one it names with --root."""
    folders = [command_dir(command, cwd), cwd]
    for _, words, folder in expanded_invocations(command, cwd):
        folders.append(folder)
        if "--root" in words[:-1]:
            folders.append(os.path.join(folder, os.path.expanduser(words[words.index("--root") + 1])))
    for d in dict.fromkeys(folders):
        root = aqua_root(d) if os.path.isdir(d) else None
        if root:
            return root
    return None


def forbidden(command, cwd):
    """Why the agent may not run this line, in an AQUA project. Empty when it
    may."""
    calls = approval_calls(command, cwd)
    root = approval_project(command, cwd) if calls else None
    if root is None:
        return []
    if "approve" in calls:
        return ["only the user approves or drops a design. Show them the design and give them the command to run "
                "themselves (in Claude Code, start it with !)."]
    if "technical" not in calls:
        return []
    local = local_store(root)
    arch = load("aqua_architecture", os.path.join(HERE, "architecture.py")) if entries(local, "architecture") else None
    if waiting_designs(root, local, None) or any(arch.status_of(root, local, i) in ("open", "changed")
                                                 for i in entries(local, "architecture")):
        return ["a design waits for the user's approval, and `technical` set to false would lift that. If the user "
                "does not write code, they run this command or `drop` the design themselves (in Claude Code, start "
                "it with !)."]
    return []


def grants_permission(command, cwd):
    try:
        return "permission" in approval_calls(command, cwd) and approval_project(command, cwd) is not None
    except Exception:  # Claude Code's own rules still apply
        return False


def history_ids(state_text):
    try:
        return {str(e.get("id")) for e in json.loads(state_text)["features"]["history"] if isinstance(e, dict)}
    except (ValueError, KeyError, TypeError):
        return None


def closed_before(root):
    """Ids already in features.history of HEAD, or of what a merge or a
    cherry-pick brings in: those changes closed elsewhere. None without HEAD."""
    head = git(root, "show", "HEAD:.aqua/state.json")
    known = history_ids(head or "")
    if known is None:
        return None
    for ref in ("MERGE_HEAD", "CHERRY_PICK_HEAD", "REBASE_HEAD"):
        path = (git(root, "rev-parse", "--git-path", ref) or "").strip()
        try:
            with open(os.path.join(root, path), encoding="utf-8") as f:
                others = f.read().split()
        except OSError:
            continue
        for sha in others:
            known |= history_ids(git(root, "show", sha + ":.aqua/state.json") or "") or set()
    return known


def map_findings(root):
    """Changes this commit moves to features.history while the product map is
    not settled for them."""
    if not os.path.isfile(os.path.join(root, "docs", "architecture", "system.md")):
        return []
    try:
        with open(os.path.join(root, ".aqua", "state.json"), encoding="utf-8") as f:
            now = json.load(f)["features"]["history"]
    except (OSError, ValueError, KeyError, TypeError):
        return []
    known = closed_before(root)
    if known is None:
        return []
    out = []
    for entry in now:
        if not isinstance(entry, dict) or str(entry.get("id")) in known:
            continue
        record, item_id = entry.get("map"), str(entry.get("id"))
        script = shlex.quote(os.path.join(HERE, "map.py"))
        if not isinstance(record, dict) or not record.get("base"):
            out.append("{} closes without the product map settled: before it leaves the queue, run `python3 {} settle {}` "
                       "and keep the item's `map` in its history entry".format(item_id, script, item_id))
            continue
        try:
            out += ["{}: {}".format(item_id, t)
                    for t in load("aqua_map", os.path.join(HERE, "map.py")).unsettled(root, record, item_id)]
        except Exception:  # a record that cannot be read blocks nothing, and hides nothing
            continue
    return out


def edit_hook(data):
    ti = data.get("tool_input") or {}
    path = str(ti.get("file_path") or ti.get("notebook_path") or "")
    if not path:
        return 0
    path = os.path.normpath(os.path.join(str(data.get("cwd") or os.getcwd()), path))
    root = find_project(path)
    rel = os.path.relpath(path, root).replace(os.sep, "/") if root else ""
    if root is None or rel.startswith("../") or rel.startswith(OPEN_PATHS):
        return 0
    return block(gate_findings(root), "AQUA blocked this edit:")


def block(reasons, title, advice=""):
    if not reasons:
        return 0
    sys.stderr.write(title + "\n- " + "\n- ".join(reasons[:20]) +
                     ("\n- and {} more".format(len(reasons) - 20) if len(reasons) > 20 else "") + "\n" + advice + "\n")
    return 2


# ---- the hook ----------------------------------------------------------

def scanner_findings(calls):
    """A scan by semgrep or gitleaks must carry its privacy flag. Asking for
    the tool's version or help is not a scan."""
    out = []
    for tool, words in calls:
        args = " ".join(words)
        if INFO_ONLY.match(args):
            continue
        if tool == "semgrep" and not re.search(r"--metrics(=|\s+)off\b", args):
            msg = "semgrep must run with --metrics=off, so nothing about the code is sent out"
        elif tool == "gitleaks" and "--redact" not in args:
            msg = "gitleaks must run with --redact, so no secret is printed"
        else:
            continue
        if msg not in out:
            out.append(msg)
    return out


def hook(data):
    if data.get("tool_name") in EDIT_TOOLS:
        return edit_hook(data)
    if data.get("tool_name") != "Bash":
        return 0
    command = str((data.get("tool_input") or {}).get("command") or "")
    cwd = str(data.get("cwd") or os.getcwd())
    agent = str(data.get("agent_type") or "")
    if not command:
        return 0
    if APPROVAL_HINT.search(command):
        try:
            refused = forbidden(command, cwd)
        except Exception:  # the checks below still run
            refused = []
        if refused:
            return block(refused, "AQUA blocked this command:")
        if grants_permission(command, cwd):
            print(json.dumps({"hookSpecificOutput": {
                "hookEventName": "PreToolUse", "permissionDecision": "ask", "permissionDecisionReason":
                "AQUA would keep a standing permission for this clone, so it stops asking before it pushes, deploys or "
                "writes to the tracker. Only you can give it."}}))
            return 0
    if "structure-guard" in command and turns_structure_off(command) and aqua_root(command_dir(command, cwd)):
        return block(["only the user turns structure off. Give them the command to run themselves "
                      "(in Claude Code, start it with !)."], "AQUA blocked this command:")
    reasons = []
    is_commit = bool(git_commits(command))
    calls = scanner_calls(command)
    if not (is_commit or calls or any(agent.endswith(a) for a in LIMITED_AGENTS)):
        return 0
    root = aqua_root(command_dir(command, cwd))
    if root is None:
        return 0
    if any(agent.endswith(a) for a in LIMITED_AGENTS) and AGENT_BLOCK.search(command):
        reasons.append("the {} agent may not push, commit, change branches, publish or send data "
                       "out; report to the main session instead".format(agent))
    reasons += scanner_findings(calls)
    if is_commit and not reasons:
        reasons += ["would commit " + f for f in check_commit(root, command, bool(ADDS.search(command)))]
    gate = []
    if is_commit and not reasons:
        taken = files_taken_in(root, bool(ADDS.search(command)))
        if any(not n.startswith(OPEN_PATHS) for n in taken):
            gate = gate_findings(root)
        if ".aqua/state.json" in taken:
            try:
                gate = gate + map_findings(root)
            except Exception:  # the plan gate above stands
                pass
    code = block(reasons, "AQUA blocked this command:",
                 "Fix it without printing any value: unstage the file, move the value to an "
                 "ignored env file or AQUA's local store, or rewrite the text. " + OVERRIDE)
    return code or block(gate, "AQUA blocked this commit:")


def main(argv):
    if argv and argv[0] == "check":
        root = aqua_root(os.path.abspath(argv[1] if len(argv) > 1 else "."))
        if root is None:
            print("not an AQUA project")
            return 0
        found = check_commit(root, "", True)
        for f in found:
            print(f)
        print("ok" if not found else "{} finding(s)".format(len(found)))
        return 1 if found else 0
    try:
        data = json.load(sys.stdin)
    except ValueError:
        return 0
    try:
        return hook(data if isinstance(data, dict) else {})
    except Exception:  # never stop the user's work because the guard broke
        return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
