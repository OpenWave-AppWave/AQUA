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
- semgrep without --metrics=off and gitleaks without --redact;
- for the security-reviewer and test-runner agents: pushing, committing,
  publishing and sending data out.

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

COMMIT = re.compile(r"(?:^|[;&|(]\s*|\s)git(?:\s+-[cC]\s+\S+|\s+--\S+)*\s+commit\b")
ADDS = re.compile(r"\bgit(?:\s+-[cC]\s+\S+)*\s+(add|commit\s+[^;&|]*-[a-zA-Z]*a)\b")
SCANNER = re.compile(r"(?:^|(?<=[\s;&|(]))(?:\S*/)?(semgrep|gitleaks)(?=\s|$|[;&|)])")
LOOKUP = re.compile(r"\b(which|type|whereis|hash|man|command\s+-[vV]|brew\s+(?:install|upgrade|info|list)|"
                    r"apt(?:-get)?\s+install|pipx?\s+install|uv\s+tool\s+install)\s+(?:\S+\s+)*$")
INFO_ONLY = re.compile(r"^\s*(--version|-v|version|--help|-h|help)?\s*$")
ENV_FILE = re.compile(r"(^|/)(\.env(\.[^/]+)?|[^/]+\.env|\.envrc)$")
ENV_EXAMPLE = re.compile(r"(example|sample|template|dist|defaults?)", re.I)
KEY_FILE = re.compile(r"(^|/)(id_rsa|id_ed25519|id_ecdsa|[^/]+\.pem|[^/]+\.key|[^/]+\.p12|[^/]+\.pfx|"
                      r"\.npmrc|\.pypirc|credentials\.json|service-account[^/]*\.json)$")
HOSTLIKE = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b|[\w.+-]+@[\w-]+\.[\w.-]+|"
                      r"\b(?:[a-z0-9-]+\.)+[a-z]{2,}\b", re.I)
COMMON_HOSTS = {"github.com", "gitlab.com", "bitbucket.org", "codeberg.org", "localhost",
                "example.com", "example.org", "example.net", "npmjs.com", "pypi.org"}
AGENT_BLOCK = re.compile(
    r"(?:^|[;&|(]\s*|\s)(git\s+(push|commit|tag|reset|rebase|checkout|switch|merge|stash)\b|"
    r"gh\s|curl\s|wget\s|scp\s|ssh\s|rsync\s|nc\s|npm\s+publish|pnpm\s+publish|yarn\s+publish|"
    r"twine\s+upload|docker\s+push)")
LIMITED_AGENTS = ("security-reviewer", "test-runner")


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
    e-mails and URLs found in it, and every long text it holds."""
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
    found = set()
    for t in texts:
        for h in HOSTLIKE.findall(t):
            if h.lower() not in COMMON_HOSTS and not h.lower().endswith(".md"):
                found.add(h)
        if len(t.strip()) >= 16:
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
                findings.append("{}: a value kept in AQUA's local store".format(where))
                break
    return findings


# ---- the hook ----------------------------------------------------------

def scanner_findings(command):
    """A scan by semgrep or gitleaks must carry its privacy flag. Looking the
    tool up, installing it or asking for its version or help is not a scan."""
    out = []
    for segment in re.split(r"[;&|\n]+", command):
        for m in SCANNER.finditer(segment):
            args = segment[m.end():]
            if LOOKUP.search(segment[:m.start()]) or INFO_ONLY.match(args):
                continue
            tool = m.group(1)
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
    if data.get("tool_name") != "Bash":
        return 0
    command = str((data.get("tool_input") or {}).get("command") or "")
    cwd = str(data.get("cwd") or os.getcwd())
    agent = str(data.get("agent_type") or "")
    if not command:
        return 0
    reasons = []
    is_commit = bool(COMMIT.search(command))
    if not (is_commit or SCANNER.search(command)
            or any(agent.endswith(a) for a in LIMITED_AGENTS)):
        return 0
    root = aqua_root(command_dir(command, cwd))
    if root is None:
        return 0
    if any(agent.endswith(a) for a in LIMITED_AGENTS) and AGENT_BLOCK.search(command):
        reasons.append("the {} agent may not push, commit, change branches, publish or send data "
                       "out; report to the main session instead".format(agent))
    reasons += scanner_findings(command)
    if is_commit and not reasons:
        reasons += ["would commit " + f for f in check_commit(root, command, bool(ADDS.search(command)))]
    if not reasons:
        return 0
    sys.stderr.write("AQUA blocked this command:\n- " + "\n- ".join(reasons[:20]) +
                     ("\n- and {} more".format(len(reasons) - 20) if len(reasons) > 20 else "") +
                     "\nFix it without printing any value: unstage the file, move the value to an "
                     "ignored env file or AQUA's local store, or rewrite the text. " + OVERRIDE + "\n")
    return 2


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
