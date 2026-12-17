#!/usr/bin/env python3
"""List the configuration a project reads from env and credential files,
without printing any value.

Usage: python3 env-scan.py [project-dir]

For every env file (.env, .env.*, *.env, .envrc), .mcp.json, .npmrc,
.yarnrc.yml and .pypirc under the project (dependency and build folders
skipped) it prints whether git tracks the file, each key name, and what kind
of value the key holds: empty, a reference to another variable, local, a
remote host, something that looks like a secret, or a plain value. It also
lists variables already set in the current shell that point at a remote
host. Values, passwords and paths are never printed, only key names, host
names and the program name of an MCP server. A host name is printed only
when it reads as one (an IP address, localhost, a dotted name, or a short
service name); anything else is reported as a host that is not readable.
When in doubt a value counts as remote. The summary ends with the keys
to blank for checks: every key that points at a remote host or holds a known
token, in env files or in the shell. Exit code is 0; the findings are in the
output.
"""

import json
import os
import re
import subprocess
import sys
from urllib.parse import parse_qs

SKIP_ALWAYS = {
    ".git", "node_modules", ".venv", "vendor", "dist", "build", ".next",
    ".nuxt", ".turbo", ".cache", "target", "__pycache__", ".tox", ".gradle",
    "Pods", ".terraform", "coverage", ".aqua-join.partial",
}
VENV_NAMES = {"env", "venv"}  # skipped only when they hold a virtualenv
ENV_NAME = re.compile(r"^(\.env(\..+)?|.+\.env|\.envrc)$")
EXAMPLE_NAME = re.compile(r"(example|sample|template|dist|defaults?)", re.I)
RC_FILES = {".npmrc", ".yarnrc.yml", ".pypirc"}

# Prefixes of tokens that are secret wherever they appear. Keep this list in
# step with the copy in tests/scripts/test_env_scan.py.
SECRET_VALUE = re.compile(
    r"(sk_live_|sk_test_|rk_live_|rk_test_|whsec_|"
    r"ghp_|gho_|ghu_|ghs_|ghr_|github_pat_|glpat-|glptt-|"
    r"xox[abprs]-|xapp-|"
    r"sk-ant-|sk-proj-|sk-[A-Za-z0-9]{32,}|hf_[A-Za-z0-9]{30,}|"
    r"AKIA[0-9A-Z]{12}|ASIA[0-9A-Z]{12}|AIza[0-9A-Za-z_\-]{20}|"
    r"npm_[0-9A-Za-z]{20}|pypi-[0-9A-Za-z_\-]{20}|"
    r"dop_v1_|FlyV1 |shpat_|shpss_|SG\.[0-9A-Za-z_\-]{16,}\.|"
    r"AccountKey=|SharedAccessSignature|"
    r"eyJ[0-9A-Za-z_\-]{8,}\.eyJ[0-9A-Za-z_\-]{8,}\.|"
    r"-----BEGIN [A-Z ]*PRIVATE KEY)"
)
SECRET_KEY = re.compile(r"(SECRET|TOKEN|PASSWORD|PASSWD|PRIVATE|API_?KEY|AUTH|CREDENTIAL|_KEY$)", re.I)
PUBLIC_KEY = re.compile(r"(PUBLIC|PUBLISHABLE|^VITE_|^NEXT_PUBLIC_|^EXPO_PUBLIC_|^REACT_APP_)", re.I)
HOST_KEY = re.compile(
    r"(HOST|HOSTS|HOSTNAME|URL|URI|DSN|ADDR|ADDRESS|ENDPOINT|SERVER|SERVERS|"
    r"CONNECTION|CONNECTION_STRING|CONN|BROKERS?|NODES|DATASOURCE)$", re.I)
SCHEME = re.compile(r"^(?:[a-zA-Z][a-zA-Z0-9+.\-]*:)*([a-zA-Z][a-zA-Z0-9+.\-]*)://", re.I)
KV_HOST = re.compile(r"(?:^|[;\s])(?:server|host|data source|address|addr)\s*=\s*([^;\s]+)", re.I)
KV_PASSWORD = re.compile(r"(?:^|[;\s])(?:password|pwd)\s*=\s*[^;\s]", re.I)
PLACEHOLDER = re.compile(r"^(<.*>|\$\{?[A-Za-z_][A-Za-z0-9_]*\}?|x+|\*+|your[-_].*|change[-_]?me|todo|tbd|replace[-_]?me|\.\.\.)$", re.I)
KEY_OK = re.compile(r"^[A-Za-z_@/][A-Za-z0-9_.\-@/:]*$")
# Query parameters that carry a credential or a request signature.
SECRET_QUERY = {
    "password", "pass", "pwd", "token", "access_token", "refresh_token", "id_token",
    "api_key", "apikey", "key", "secret", "client_secret", "auth", "sig", "signature",
    "x-amz-signature", "x-amz-security-token", "x-goog-signature", "x-goog-credential",
}
# Schemes where anything before @ is a credential (a token used as the user
# name counts). For ssh and databases a bare user name is not secret.
TOKEN_USERINFO = {"http", "https", "git+https", "ws", "wss", "ftp", "ftps"}
IPV4 = re.compile(r"^\d{1,3}(\.\d{1,3}){3}$")
HOST_LABEL = re.compile(r"^[a-z0-9](?:[a-z0-9-]{0,38}[a-z0-9])?$")
SERVICE_NAME = re.compile(r"^[a-z][a-z-]{0,27}[0-9]{0,2}$")


def readable_host(host):
    """True when host reads as a host name, so printing it cannot print a
    password or a token that sits where a host was expected."""
    h = host.strip()
    if re.search(r"[a-z]", h) and re.search(r"[A-Z]", h):
        return False  # host names are not written in mixed case; passwords are
    h = h.lower()
    if h.startswith("[") and h.endswith("]"):
        h = h[1:-1]
    if h in ("localhost", "0.0.0.0", "::1", "host.docker.internal"):
        return True
    if IPV4.match(h):
        return True
    if ":" in h:  # IPv6
        return bool(re.fullmatch(r"[0-9a-f:.]{2,45}", h))
    if "." in h:
        labels = h.split(".")
        return (len(h) <= 253 and all(HOST_LABEL.match(x) for x in labels)
                and labels[-1].isalpha() and len(labels[-1]) >= 2)
    # One label: a compose service or an internal name such as db, redis-1
    # or mongo2. Digits only at the end.
    return bool(SERVICE_NAME.match(h))


def describe_hosts(hosts):
    shown = sorted({h.lower() for h in hosts if readable_host(h)})
    hidden = len({h for h in hosts if not readable_host(h)})
    if hidden:
        shown.append("{} not readable".format(hidden) if shown else "not readable")
    return ", ".join(shown)


def is_local_host(host):
    host = host.strip().strip("[]").lower()
    if host in ("", "localhost", "0.0.0.0", "::1", "host.docker.internal"):
        return True
    if host.endswith(".localhost") or host.startswith("127."):
        return True
    return host.startswith("/")  # unix socket path


def strip_port(hostport):
    hp = hostport.strip()
    if hp.startswith("["):
        return hp[1:hp.find("]")] if "]" in hp else hp
    if hp.count(":") == 1:
        return hp.split(":", 1)[0]
    return hp


def hosts_in(value):
    """Return (hosts, has_password, kind) for a value, or None if no host
    could be found. Handles scheme://, jdbc:scheme://, several hosts,
    ?host= query parameters and key=value connection strings."""
    m = SCHEME.match(value)
    if m:
        scheme = m.group(1).lower()
        rest = value[m.end():]
        netloc = re.split(r"[/?#;\s]", rest, maxsplit=1)[0]
        password = False
        if "@" in netloc:
            userinfo, netloc = netloc.rsplit("@", 1)
            password = ":" in userinfo or (scheme in TOKEN_USERINFO and userinfo != "")
        hosts = [strip_port(h) for h in netloc.split(",") if h.strip()]
        try:
            q = parse_qs(rest.split("?", 1)[1].split("#", 1)[0], keep_blank_values=True) if "?" in rest else {}
        except ValueError:
            q = {}
        q = {k.lower(): v for k, v in q.items()}
        for k in ("host", "hostaddr"):
            for v in q.get(k, []):
                hosts.extend(strip_port(h) for h in v.split(","))
        if any(k in SECRET_QUERY for k in q) or KV_PASSWORD.search(rest):
            password = True
        return hosts, password
    kv = KV_HOST.findall(value)
    if kv:
        hosts = []
        for h in kv:
            h = re.sub(r"^tcp:", "", h.strip(), flags=re.I)
            hosts.extend(strip_port(x.split("\\")[0]) for x in h.split(","))
        return hosts, bool(KV_PASSWORD.search(value))
    return None


def classify(key, value, example=False):
    value = value.strip().strip('"').strip("'").strip()
    if value == "":
        return "empty"
    if re.fullmatch(r"\$\{?[A-Za-z_][A-Za-z0-9_]*\}?", value):
        return "taken from another variable"
    if SECRET_VALUE.search(value):
        return "looks like a secret"
    if value.startswith(("/", "./", "../")) or value.lower().startswith("file:"):
        return "local path or same-origin URL"
    found = hosts_in(value)
    if found is not None:
        hosts, password = found
        remote = sorted({h for h in hosts if not is_local_host(h)})
        creds = ", with a password (secret)" if password and (remote or not example) else ""
        if not hosts:  # sqlite:///file, postgresql:///db: a file or local socket
            return "local" + creds
        if remote:
            return "REMOTE, host " + describe_hosts(remote) + creds
        return "local" + creds
    if HOST_KEY.search(key) and not PLACEHOLDER.match(value):
        if re.fullmatch(r"[A-Za-z0-9.\-\[\]:,]+", value):
            hosts = [strip_port(h) for h in value.split(",")]
            remote = sorted({h for h in hosts if not is_local_host(h)})
            return ("REMOTE, host " + describe_hosts(remote)) if remote else "local"
        return "REMOTE (host not readable)"
    if PUBLIC_KEY.search(key):
        return "value set (public)"
    if SECRET_KEY.search(key):
        if example or PLACEHOLDER.match(value):
            return "value set (placeholder or example)"
        return "secret by name (value set)"
    return "value set"


def env_pairs(lines):
    """Yield (key, value) from dotenv-style lines, keeping multi-line quoted
    values whole so their inner lines are never read as keys."""
    it = iter(lines)
    for raw in it:
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[len("export "):].lstrip()
        if "=" not in line:
            continue
        key, value = line.split("=", 1)
        key, value = key.strip(), value.strip()
        if value[:1] in ('"', "'"):
            q = value[0]
            body = value[1:]
            while not re.search(r"(?<!\\)" + re.escape(q), body):
                nxt = next(it, None)
                if nxt is None:
                    break
                body += "\n" + nxt.rstrip("\n")
            value = q + body
        if re.match(r"^[A-Za-z_][A-Za-z0-9_.\-]*$", key):
            yield key, value


def scan_env(path, example):
    with open(path, encoding="utf-8", errors="replace") as f:
        return [(k, classify(k, v, example)) for k, v in env_pairs(f)]


def program_name(command):
    """The program an MCP server runs, without its folder or arguments, so
    a path or a token written into the command is never printed."""
    if not isinstance(command, str) or not command.strip():
        return ""
    first = command.strip().split()[0]
    name = os.path.basename(first.replace("\\", "/"))
    if SECRET_VALUE.search(command) or not re.fullmatch(r"[A-Za-z0-9._+\-]{1,40}", name):
        return "command not readable"
    return "command " + name


def scan_mcp(path):
    rows = []
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    except ValueError:
        return [("(file)", "not valid JSON; do not open it, ask the user to check it")]
    servers = data.get("mcpServers") if isinstance(data, dict) else None
    if not isinstance(servers, dict):
        return [("(file)", "no mcpServers object")]
    for name, cfg in servers.items():
        if not isinstance(cfg, dict):
            continue
        kind = str(cfg.get("type") or ("stdio" if "command" in cfg else "http"))
        target = program_name(cfg.get("command"))
        url = cfg.get("url")
        if isinstance(url, str):
            target = "url " + classify("URL", url)
        rows.append(("server " + str(name), kind + (", " + target if target else "")))
        args = cfg.get("args")
        if isinstance(args, list):
            for i, a in enumerate(args):
                kind_a = classify("ARG", str(a))
                if kind_a not in ("value set", "empty"):
                    rows.append(("  arg {}".format(i), kind_a))
        for section in ("env", "headers"):
            block = cfg.get(section)
            if isinstance(block, dict):
                for k, v in block.items():
                    rows.append(("  {} {}".format(section[:-1] if section == "headers" else "env", k),
                                 classify(str(k), str(v))))
    return rows


def scan_rc(path):
    name = os.path.basename(path)
    rows = []
    with open(path, encoding="utf-8", errors="replace") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith(("#", ";", "[")):
                continue
            if name == ".yarnrc.yml":
                sep = ":"
            elif name == ".pypirc":
                c, e = line.find(":"), line.find("=")
                sep = ":" if c != -1 and (e == -1 or c < e) else "="
            else:
                sep = "="
            if sep not in line:
                continue
            key, value = line.split(sep, 1)
            key = key.strip().strip('"').strip("'")
            if not KEY_OK.match(key):
                continue  # never print text that may be part of a value
            if value.strip() == "":
                continue  # a YAML section header
            rows.append((key, classify(key, value)))
    return rows


def git_state(path):
    folder, name = os.path.split(path)
    try:
        inside = subprocess.run(["git", "-C", folder, "rev-parse", "--is-inside-work-tree"],
                                capture_output=True, text=True)
        if inside.returncode != 0:
            return "no git repository"
        r = subprocess.run(["git", "-C", folder, "ls-files", "--error-unmatch", "--", name],
                           capture_output=True, text=True)
        return "tracked by git" if r.returncode == 0 else "not tracked"
    except OSError:
        return "no git repository"


def walk(root):
    found = []
    for dirpath, dirnames, filenames in os.walk(root):
        keep = []
        for d in dirnames:
            if d in SKIP_ALWAYS:
                continue
            if d in VENV_NAMES and os.path.exists(os.path.join(dirpath, d, "pyvenv.cfg")):
                continue
            keep.append(d)
        dirnames[:] = keep
        for n in filenames:
            if ENV_NAME.match(n) or n in RC_FILES or n == ".mcp.json":
                found.append(os.path.join(dirpath, n))
    return sorted(found)


def main():
    root = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else ".")
    remote, tracked_secrets, unreadable = [], [], []
    seen_keys, blank = set(), set()
    files = walk(root)
    for path in files:
        rel = os.path.relpath(path, root)
        name = os.path.basename(path)
        example = bool(EXAMPLE_NAME.search(name))
        try:
            if name == ".mcp.json":
                rows = scan_mcp(path)
            elif name in RC_FILES:
                rows = scan_rc(path)
            else:
                rows = scan_env(path, example)
        except (OSError, ValueError, TypeError, AttributeError) as e:
            print("== {}: unreadable ({}); treat it as pointing at a remote host".format(rel, type(e).__name__))
            unreadable.append(rel)
            continue
        state = git_state(path)
        print("== {} ({}{})".format(rel, state, ", example file" if example else ""))
        if not rows:
            print("   (no keys)")
        for key, kind in rows:
            seen_keys.add(key.strip())
            print("   {}: {}".format(key, kind))
            if kind.startswith("REMOTE") and name not in RC_FILES:
                remote.append("{} {}".format(rel, key.strip()))
            if name not in RC_FILES and name != ".mcp.json" and not example and \
                    (kind.startswith("REMOTE") or kind.startswith("looks like a secret")):
                blank.add(key.strip())
            secretish = kind.startswith(("looks like a secret", "secret by name")) or "(secret)" in kind
            if state == "tracked by git" and secretish:
                tracked_secrets.append("{} {}".format(rel, key.strip()))
    if not files:
        print("No env or credential config files found.")

    shell = []
    service = re.compile(r"^(DATABASE|DB|PG|MYSQL|MARIADB|MONGO|REDIS|AMQP|RABBIT|KAFKA|ELASTIC|SUPABASE|FIREBASE)", re.I)
    for k, v in sorted(os.environ.items()):
        if k in seen_keys or service.match(k):
            kind = classify(k, v)
            if kind.startswith("REMOTE") or (k in seen_keys and kind.startswith("looks like a secret")):
                shell.append("{} ({})".format(k, kind))
                blank.add(k)
    print()
    print("Summary")
    print("  files: {}".format(len(files)))
    print("  keys pointing at a remote host: {}".format(", ".join(remote) if remote else "none"))
    print("  possible secrets in files git tracks: {}".format(", ".join(tracked_secrets) if tracked_secrets else "none"))
    print("  unreadable files: {}".format(", ".join(unreadable) if unreadable else "none"))
    print("  set in this shell and pointing at a remote host or holding a token: {}".format(", ".join(shell) if shell else "none"))
    print("  blank for checks: {}".format(", ".join(sorted(blank)) if blank else "none"))


if __name__ == "__main__":
    main()
