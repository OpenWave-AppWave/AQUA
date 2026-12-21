#!/usr/bin/env python3
"""AQUA's Figma helper: reads a design, never writes to it.

Usage: python3 figma.py [--root DIR] <command> [args]

  parse URL              Print the file key, branch key and node id of a
                         Figma link as JSON. Nothing is fetched.
  token status           Say whether a token is set up, never its value.
  token open             Create the token file (only you can read it) and
                         open it in a text editor, for the user to paste
                         the token into.
  fetch URL|KEY [--variables]
                         Download the file through Figma's REST API into
                         .git/aqua/figma/<key>/, after a cheap version check
                         that skips the download when nothing changed.
                         --variables also tries the variables endpoint
                         (Enterprise plans only). Every request is logged
                         first; a 429 stops all requests until Figma's
                         Retry-After has passed. The last line says whether
                         the model is current, out of date or missing.
  model KEY [--out FILE] Build the compact design model from the download
                         (default design/figma/model.json) and print a short
                         summary, with what changed since the last model.
  summary [FILE]         Print the summary of a model again.
  diff OLD NEW           Print what changed between two models.
  check-tokens FILE... [--except V,V...] [--model FILE]
                         Compare the design's colours, font sizes and radii
                         with the values in the given code files. --except
                         names design values a recorded merge or deviation
                         replaced, so they do not count as missing.
  render URL|KEY NODE[,NODE...] [--scale N]
                         Render screens to PNG through Figma's REST API, all
                         in one request, into .git/aqua/figma/<key>/screens/,
                         to compare a built page with the design without the
                         MCP. Counts like a file download. N is 0.01 to 4,
                         default 1.
  path [ID|URL|KEY] [--screens]
                         Print where the download of a design file lives, so
                         a project's own scripts read it from there and keep
                         no copy: .git/aqua/figma/<key>/file.json, or with
                         --screens the folder of rendered screens. ID is a
                         design file id of the state file. Without an
                         argument it works when the project has one file.
                         Exits 1 when nothing is downloaded yet.
  deviations import FILE
                         Add the rows of an existing register (the first
                         markdown table in FILE, whatever its column names)
                         to design/deviations.md in AQUA's format, numbered
                         after the rows there, skipping rows already in it.
  budget                 Print the requests counted and the limits.
  budget seat KIND       Set the Figma seat: view, collab, dev or full. View
                         and Collab seats get monthly limits: file downloads
                         and MCP calls. A 429 that names a View or Collab
                         seat sets it on its own.
  budget add mcp TOOL... Record Figma MCP calls before making them (whoami
                         is free). Exits 2 when the limit is reached.

The token is read from FIGMA_TOKEN, or else from ~/.config/aqua/figma-token.
It is sent only to api.figma.com, in the X-Figma-Token header, and is never
printed, logged or written anywhere else.

Python 3 standard library only. Exit code 0 on success, 1 on a usage or
data error, 2 when Figma refused or the budget stops a request, with the
reason on stderr.
"""

import colorsys
import contextlib
import datetime
import glob
import hashlib
import http.client
import json
import math
import os
import re
import subprocess
import sys
import unicodedata
import urllib.error
import urllib.parse
import urllib.request

try:
    import fcntl
except ImportError:  # Windows: no lock, the budget may overshoot by one
    fcntl = None

sys.dont_write_bytecode = True

API = "https://api.figma.com"
_override = os.environ.get("AQUA_FIGMA_API", "")
if re.match(r"^http://(127\.0\.0\.1|localhost):\d+$", _override):
    API = _override  # tests only: a local fake of Figma's API
# AQUA's own caps for Dev and Full seats or an unknown seat, far below Figma's
# per-minute limits: https://developers.figma.com/docs/rest-api/rate-limits/
REST_PER_DAY = 20
MCP_PER_DAY = 60
# View and Collab seats. Downloading a file and rendering images (both Tier 1)
# are limited per month:
# Figma's table says up to 20, its own examples say 6 and "may be lower".
# The version check (Tier 3) and variables (Tier 2) are per minute and do
# not count here. MCP: up to 20 a month,
# https://developers.figma.com/docs/figma-mcp-server/rate-limits-access/
LOW_FILE_PER_MONTH = 5
LOW_MCP_PER_MONTH = 18
MONTHLY_ENDPOINTS = {"files", "images"}
MAX_IMAGE_BYTES = 40 * 1000 * 1000
FREE_TOOLS = {"whoami"}
TIMEOUT = 120
MODEL_SCHEMA = 1  # raise when build_model changes what it writes, so old models count as out of date
HIDDEN_RATIO = 1.25
MODEL_DEFAULT = os.path.join("design", "figma", "model.json")
TOKEN_FILE = os.path.join("~", ".config", "aqua", "figma-token")

NOTE_NAMES = re.compile(r"hand-?off|notes?\b|notatk|readme|annotation|adnotac|opis\b|spec\b|docs?\b|guide", re.I)
SYSTEM_PAGES = re.compile(r"design ?system|\bds\b|tokens?|foundation|fundament|\batom|molecul|molekuł|component|komponent|style ?guide|library|bibliotek", re.I)
DRAFT_PAGES = re.compile(r"draft|\bwip\b|robocz|archiv|archiwum|\bold\b|\bstare\b|playground|sandbox|scratch|brudnopis|\btests?\b|\btesty\b", re.I)
VIEWPORT_WORDS = re.compile(r"\b(mobile|mobilna|mobilny|mob|phone|telefon|desktop|dsk|web|tablet|tab|\d{3,4}(px)?)\b", re.I)
INTERACTIVE = re.compile(r"button|przycisk|btn|input|field|pole|link|checkbox|radio|toggle|switch|select|dropdown|tab\b|zakładk|menu", re.I)
STATE_AXIS = re.compile(r"^(state|stan|status)$", re.I)
NEEDED_STATES = {"hover": re.compile(r"hover|najech", re.I),
                 "focus": re.compile(r"focus|fokus", re.I),
                 "disabled": re.compile(r"disabled|nieaktyw|wyłącz|inactive", re.I)}
VOLATILE = {"absoluteRenderBounds", "absoluteBoundingBox", "relativeTransform", "size",
            "scrollBehavior", "layoutVersion"}


def fail(msg, code=1):
    sys.stderr.write(msg.rstrip() + "\n")
    sys.exit(code)


def now():
    return datetime.datetime.now(datetime.timezone.utc)


# ---- places ----------------------------------------------------------------

def git(root, *args):
    try:
        r = subprocess.run(["git", "-C", root] + list(args), capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return r.stdout.strip() if r.returncode == 0 else None


def find_root(start):
    top = git(start, "rev-parse", "--show-toplevel")
    return top or os.path.abspath(start)


def store_dir(root):
    """.git/aqua/figma in the main clone: local, shared by worktrees, never committed."""
    common = git(root, "rev-parse", "--git-common-dir")
    if not common or "\n" in common:
        fail("This is not a git repository. AQUA keeps Figma downloads inside .git, so run `git init` first.")
    # git prints it relative to the directory it ran in, which is root
    d = os.path.join(os.path.abspath(os.path.join(root, common)), "aqua", "figma")
    os.makedirs(d, mode=0o700, exist_ok=True)
    return d


def local_design_files(root):
    """design.files of the local store: [{id, fileKey, branchKey, nodeId}].
    Empty on any problem. Keys are never printed by the caller."""
    common = git(root, "rev-parse", "--git-common-dir")
    if not common or "\n" in common:
        return []
    try:
        with open(os.path.join(os.path.abspath(os.path.join(root, common)), "aqua", "local.json"), encoding="utf-8") as f:
            files = ((json.load(f).get("design") or {}).get("files")) or []
    except (OSError, ValueError, AttributeError):
        return []
    return [x for x in files if isinstance(x, dict)]


def cmd_path(root, args):
    screens = "--screens" in args
    args = [a for a in args if a != "--screens"]
    if len(args) > 1:
        fail("Usage: figma.py path [ID|URL|KEY] [--screens]")
    files = local_design_files(root)
    if not args:
        if len(files) != 1:
            fail("Name the file: a design file id from the state file, a link or a key.")
        ref = files[0].get("branchKey") or files[0].get("fileKey")
    else:
        match = next((f for f in files if f.get("id") == args[0]), None)
        ref = (match.get("branchKey") or match.get("fileKey")) if match else None
        if ref is None:
            parsed = parse_url(args[0])
            ref = parsed["branchKey"] or parsed["fileKey"]
    path = os.path.join(store_dir(root), ref, "screens" if screens else "file.json")
    if not os.path.exists(path):
        fail("Nothing {} for this file yet. Run `figma.py {}` first.".format(
            "rendered" if screens else "downloaded", "render" if screens else "fetch"))
    print(path)


DEVIATIONS = os.path.join("design", "deviations.md")
DEVIATION_HEADER = ["#", "Screen", "Design", "Product", "Why", "Category", "Status"]
DEVIATION_COLUMNS = {
    "#": ("#", "id", "no", "nr", "lp"),
    "Screen": ("screen", "page", "view", "ekran", "where", "component"),
    "Design": ("design", "figma", "expected", "projekt", "spec"),
    "Product": ("product", "code", "implementation", "actual", "built", "produkt", "kod"),
    "Why": ("why", "reason", "rationale", "justification", "notes", "note", "powod", "uzasadnienie"),
    "Category": ("category", "kind", "type", "kategoria"),
    "Status": ("status", "state", "decision", "stan"),
}
DEVIATION_CATEGORIES = (("accessib", "accessibility"), ("a11y", "accessibility"), ("wcag", "accessibility"),
                        ("contrast", "accessibility"), ("legal", "legal"), ("complian", "legal"),
                        ("tech", "technical"), ("content", "content"), ("copy", "content"))


def table_cells(line):
    line = line.strip()
    if line.startswith("|"):
        line = line[1:]
    if line.endswith("|"):
        line = line[:-1]
    return [c.strip().replace("\\|", "|") for c in re.split(r"(?<!\\)\|", line)]


def first_table(text):
    """(header cells, rows) of the first markdown table in text, or None."""
    lines = text.splitlines()
    for i in range(len(lines) - 1):
        if lines[i].lstrip().startswith("|") and re.fullmatch(r"\s*\|?[\s:|-]+\|[\s:|-]*", lines[i + 1]):
            header, rows = table_cells(lines[i]), []
            for line in lines[i + 2:]:
                if not line.lstrip().startswith("|"):
                    break
                rows.append(table_cells(line))
            return header, rows
    return None


def plain(text):
    """A column name without case, accents and a leading #, to compare."""
    folded = unicodedata.normalize("NFKD", text.lower()).encode("ascii", "ignore").decode()
    return folded.strip("# ").strip()


def deviation_status(text):
    low = text.lower().strip()
    if low.startswith("accepted"):
        return text.strip()
    if low.startswith(("fixed", "done", "resolved", "closed")):
        return "fixed"
    return "proposed"


def cmd_deviations(root, args):
    if len(args) != 2 or args[0] != "import":
        fail("Usage: figma.py deviations import FILE")
    src = args[1] if os.path.isabs(args[1]) else os.path.join(root, args[1])
    try:
        with open(src, encoding="utf-8") as f:
            table = first_table(f.read())
    except OSError as e:
        fail("Cannot read {}: {}".format(args[1], e.strerror))
    if table is None:
        fail("No markdown table found in {}.".format(args[1]))
    header, rows = table
    index = {}
    for target, names in DEVIATION_COLUMNS.items():
        for n, cell in enumerate(header):
            if plain(cell) in names or (target == "#" and cell.strip() == "#"):
                index.setdefault(target, n)
    if "Design" not in index and "Product" not in index:
        fail("The table needs a Design or a Product column; found: {}.".format(", ".join(header)))
    dest = os.path.join(root, DEVIATIONS)
    existing, last = [], None
    if os.path.exists(dest):
        with open(dest, encoding="utf-8") as f:
            text = f.read()
        old = first_table(text)
        existing = old[1] if old else []
        last = text
    seen = {tuple(c.lower() for c in r[1:4]) for r in existing if len(r) >= 4}
    number = max([int(r[0]) for r in existing if r and r[0].isdigit()] or [0])
    new_lines, mapping, skipped = [], [], 0
    for r in rows:
        def cell(name):
            n = index.get(name)
            return r[n].strip() if n is not None and n < len(r) else ""
        key = (cell("Screen").lower(), cell("Design").lower(), cell("Product").lower())
        if not any(key[1:]) or key in seen:
            skipped += 1
            continue
        seen.add(key)
        number += 1
        raw = cell("Category").lower()
        category = next((v for k, v in DEVIATION_CATEGORIES if k in raw), "design")
        row = [str(number), cell("Screen"), cell("Design"), cell("Product"), cell("Why"), category,
               deviation_status(cell("Status"))]
        new_lines.append("| " + " | ".join(c.replace("|", "\\|") for c in row) + " |")
        mapping.append("  {} -> #{}".format(cell("#") or "row", number))
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    if last is None:
        out = "| " + " | ".join(DEVIATION_HEADER) + " |\n|" + "---|" * len(DEVIATION_HEADER) + "\n" + \
            "".join(l + "\n" for l in new_lines)
    else:
        lines = last.splitlines()
        at = max([i for i, l in enumerate(lines) if l.lstrip().startswith("|")] or [-1])
        if at < 0:
            lines += ["", "| " + " | ".join(DEVIATION_HEADER) + " |", "|" + "---|" * len(DEVIATION_HEADER)]
            at = len(lines) - 1
        out = "\n".join(lines[:at + 1] + new_lines + lines[at + 1:]) + "\n"
    if new_lines:
        with open(dest, "w", encoding="utf-8", newline="\n") as f:
            f.write(out)
    print("deviations: imported {}, skipped {} (empty or already there) into {}".format(
        len(new_lines), skipped, DEVIATIONS))
    for line in mapping:
        print(line)


def token_path():
    return os.path.expanduser(TOKEN_FILE)


def read_token():
    t = os.environ.get("FIGMA_TOKEN", "").strip()
    if t:
        return t
    p = token_path()
    try:
        with open(p, encoding="utf-8") as f:
            t = f.read().strip()
    except OSError:
        return ""
    if os.name == "posix" and os.stat(p).st_mode & 0o077:
        os.chmod(p, 0o600)
    return t


def token_problem(t):
    if not t:
        return "no token yet"
    if any(c.isspace() for c in t) or len(t) < 20:
        return "the token file holds something that is not a single token"
    return ""


# ---- links -----------------------------------------------------------------

def parse_url(text):
    text = text.strip()
    if re.fullmatch(r"[A-Za-z0-9]{10,64}", text):
        return {"fileKey": text, "branchKey": "", "nodeId": ""}
    u = urllib.parse.urlparse(text)
    host = (u.hostname or "").lower()
    if host not in ("figma.com", "www.figma.com"):
        fail("Not a Figma link: expected https://www.figma.com/design/<key>/...")
    parts = [p for p in u.path.split("/") if p]
    if len(parts) < 2 or parts[0] not in ("design", "file", "proto"):
        fail("This Figma link does not point at a design file (expected /design/<key>/...).")
    key, branch = parts[1], ""
    if len(parts) >= 4 and parts[2] == "branch":
        branch = parts[3]
    node = urllib.parse.parse_qs(u.query).get("node-id", [""])[0].replace("-", ":")
    if not re.fullmatch(r"[A-Za-z0-9]+", key) or (branch and not re.fullmatch(r"[A-Za-z0-9]+", branch)):
        fail("The file key in this link has unexpected characters.")
    if node and not re.fullmatch(r"[0-9]+:[0-9]+", node):
        node = ""
    return {"fileKey": key, "branchKey": branch, "nodeId": node}


# ---- budget ----------------------------------------------------------------

def log_path(d):
    return os.path.join(d, "requests.jsonl")


def read_log(d):
    out = []
    try:
        with open(log_path(d), encoding="utf-8") as f:
            for line in f:
                try:
                    out.append(json.loads(line))
                except ValueError:
                    pass
    except OSError:
        pass
    return out


def append_log(d, entry):
    entry = dict(entry, t=now().isoformat(timespec="seconds"))
    with open(log_path(d), "a", encoding="utf-8") as f:
        f.write(json.dumps(entry, sort_keys=True) + "\n")


@contextlib.contextmanager
def locked(d):
    """One check-and-count at a time, across worktrees that share the log."""
    with open(os.path.join(d, "requests.lock"), "a") as f:
        if fcntl:
            fcntl.flock(f, fcntl.LOCK_EX)
        try:
            yield
        finally:
            if fcntl:
                fcntl.flock(f, fcntl.LOCK_UN)


def seat(d):
    try:
        with open(os.path.join(d, "seat"), encoding="utf-8") as f:
            return f.read().strip()
    except OSError:
        return ""


def low_seat(d):
    return seat(d) in ("view", "collab")


def limits(d):
    """(window, rest limit, mcp limit): a day for Dev and Full seats or an
    unknown seat, 30 days for View and Collab seats."""
    if low_seat(d):
        return "month", LOW_FILE_PER_MONTH, LOW_MCP_PER_MONTH
    return "day", REST_PER_DAY, MCP_PER_DAY


def rest_unit(window):
    return "downloads and renders" if window == "month" else "requests"


def span(window):
    """The period a count covers: the calendar day, or a rolling 30 days."""
    return "in the last 30 days" if window == "month" else "today"


def per(window):
    return "every 30 days" if window == "month" else "a day"


def counted(window, endpoint):
    """Whether a REST request counts against the budget of this window."""
    return window == "day" or endpoint in MONTHLY_ENDPOINTS


def counts(entries, window):
    if window == "month":
        since = (now() - datetime.timedelta(days=30)).isoformat(timespec="seconds")
        keep = lambda t: t >= since
    else:
        day = now().date().isoformat()
        keep = lambda t: t.startswith(day)
    c = {"rest": 0, "mcp": 0}
    for e in entries:
        if not (keep(e.get("t", "")) and e.get("kind") in c and e.get("status") == "sent"):
            continue
        if e["kind"] == "rest" and not counted(window, e.get("endpoint", "")):
            continue
        c[e["kind"]] += 1
    return c


def blocked_until(entries):
    until = None
    for e in entries:
        if e.get("blockedUntil"):
            until = e["blockedUntil"]
    if until and until > now().isoformat(timespec="seconds"):
        return until
    return None


def cmd_budget(root, args):
    d = store_dir(root)
    entries = read_log(d)
    window, rest_max, mcp_max = limits(d)
    if len(args) == 2 and args[0] == "seat":
        kind = args[1].lower()
        if kind not in ("view", "collab", "dev", "full"):
            fail("Usage: figma.py budget seat view|collab|dev|full")
        with open(os.path.join(d, "seat"), "w", encoding="utf-8") as f:
            f.write(kind)
        window, rest_max, mcp_max = limits(d)
        print("seat: {}; limits: {} {} and {} MCP calls {}".format(kind, rest_max, rest_unit(window), mcp_max, per(window)))
        return
    if len(args) >= 3 and args[:2] == ["add", "mcp"]:
        tools = [re.sub(r"[^a-z_]", "", t.lower())[:40] for t in args[2:]]
        paid = [t for t in tools if t and t not in FREE_TOOLS]
        with locked(d):
            c = counts(read_log(d), window)
            if c["mcp"] + len(paid) > mcp_max:
                fail("MCP budget reached: {} of {} Figma MCP calls {}. Stop and tell the user; "
                     "no call was made.".format(c["mcp"], mcp_max, span(window)), 2)
            for t in paid:
                append_log(d, {"kind": "mcp", "tool": t, "status": "sent"})
        print("mcp {} of {} {}".format(c["mcp"] + len(paid), mcp_max, span(window)))
        return
    if args:
        fail("Usage: figma.py budget [seat KIND | add mcp TOOL...]")
    c = counts(entries, window)
    print("seat: " + (seat(d) or "unknown"))
    print("rest: {} of {} {} {}".format(c["rest"], rest_max, rest_unit(window), span(window)))
    print("mcp: {} of {} {}".format(c["mcp"], mcp_max, span(window)))
    b = blocked_until(entries)
    print("blocked until: " + b if b else "blocked: no")


# ---- REST ------------------------------------------------------------------

class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """urllib would copy X-Figma-Token to wherever a redirect points."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


_OPENER = urllib.request.build_opener(_NoRedirect)


def request(d, token, path, kind_path):
    with locked(d):
        entries = read_log(d)
        b = blocked_until(entries)
        if b:
            fail("Figma asked AQUA to wait (429) until {}. No request was sent.".format(b), 2)
        window, rest_max, _ = limits(d)
        if counted(window, kind_path) and counts(entries, window)["rest"] >= rest_max:
            fail("REST budget reached: {} {} {}. No request was sent.".format(
                rest_max, rest_unit(window), span(window)), 2)
        append_log(d, {"kind": "rest", "endpoint": kind_path, "status": "sent"})
    req = urllib.request.Request(API + path, headers={"X-Figma-Token": token, "Accept": "application/json",
                                                      "User-Agent": "aqua-figma"})
    try:
        with _OPENER.open(req, timeout=TIMEOUT) as r:
            body = r.read()
        append_log(d, {"kind": "result", "endpoint": kind_path, "status": 200, "bytes": len(body)})
        return 200, body, {}
    except urllib.error.HTTPError as e:
        headers = {k.lower(): v for k, v in e.headers.items()} if e.headers else {}
        entry = {"kind": "result", "endpoint": kind_path, "status": e.code}
        if e.code == 429:
            try:
                wait = int(headers.get("retry-after", "60"))
            except ValueError:
                wait = 60
            entry["blockedUntil"] = (now() + datetime.timedelta(seconds=max(wait, 1))).isoformat(timespec="seconds")
            entry["plan"] = headers.get("x-figma-plan-tier", "")[:20]
            entry["limitType"] = headers.get("x-figma-rate-limit-type", "")[:10]
            if entry["limitType"] == "low" and not seat(d):
                # Figma says "low" for View and Collab seats
                with open(os.path.join(d, "seat"), "w", encoding="utf-8") as f:
                    f.write("view")
        append_log(d, entry)
        return e.code, b"", headers
    except (urllib.error.URLError, OSError, http.client.HTTPException) as e:
        append_log(d, {"kind": "result", "endpoint": kind_path, "status": "network"})
        fail("The request to Figma broke off ({}). It counted against the budget; do not repeat it "
             "without asking the user.".format(type(e).__name__), 2)


def explain(code, headers):
    if code == 429:
        return ("Figma's rate limit was reached{}. AQUA sends nothing more until Figma's wait time has passed "
                "(see `figma.py budget`). Seats with View or Collab access get very few requests a month."
                ).format(" (" + headers.get("x-figma-plan-tier", "") + " plan)" if headers.get("x-figma-plan-tier") else "")
    if code in (401, 403):
        return ("Figma refused the token ({}). It may have expired (tokens last at most 90 days), lack the "
                "'File content: read' scope, or belong to an account without access to this file.").format(code)
    if 300 <= code < 400:
        return ("Figma redirected the request to another address. AQUA never sends the token anywhere but "
                "api.figma.com, so it stopped.")
    if code == 404:
        return "Figma found no file with this key. Check the link, or whether the file was moved or deleted."
    return "Figma answered {}.".format(code)


def cmd_token(args):
    p = token_path()
    if args == ["status"]:
        if os.environ.get("FIGMA_TOKEN", "").strip():
            print("token: set (FIGMA_TOKEN)")
            return
        problem = token_problem(read_token())
        print("token: " + ("set ({})".format(TOKEN_FILE) if not problem else problem))
        print("file: " + p)
        return
    if args == ["open"]:
        os.makedirs(os.path.dirname(p), mode=0o700, exist_ok=True)
        if not os.path.exists(p):
            fd = os.open(p, os.O_WRONLY | os.O_CREAT, 0o600)
            os.close(fd)
        if os.name == "posix":
            os.chmod(p, 0o600)
        if sys.platform == "darwin":
            cmd = ["open", "-t", p]
        elif os.name == "nt":
            cmd = ["notepad", p]
        else:
            cmd = ["xdg-open", p]
        try:
            subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            print("opened: " + p)
        except OSError:
            print("open this file in any text editor: " + p)
        return
    fail("Usage: figma.py token status|open")


def cmd_fetch(root, args):
    if not args:
        fail("Usage: figma.py fetch URL|KEY [--variables]")
    ref = parse_url(args[0])
    want_vars = "--variables" in args[1:]
    key = ref["branchKey"] or ref["fileKey"]
    token = read_token()
    problem = token_problem(token)
    if problem:
        fail("No Figma token: {}. Run `figma.py token open`.".format(problem), 2)
    base = store_dir(root)
    d = os.path.join(base, key)
    os.makedirs(d, mode=0o700, exist_ok=True)
    raw = os.path.join(d, "file.json")
    meta_path = os.path.join(d, "meta.json")
    old_version = ""
    if os.path.exists(raw):
        try:
            with open(meta_path, encoding="utf-8") as f:
                old_version = json.load(f).get("version", "")
        except (OSError, ValueError):
            old_version = ""
    if old_version:
        code, body, headers = request(base, token, "/v1/files/{}/meta".format(key), "files/meta")
        if code != 200:
            fail(explain(code, headers), 2)
        try:
            version = str(json.loads(body).get("file", {}).get("version", ""))
        except ValueError:
            version = ""
        if version and version == old_version:
            print("unchanged: version {} is already downloaded".format(version))
            print("file: " + raw)
            print(model_state(root, key, version))
            return
    code, body, headers = request(base, token, "/v1/files/{}".format(key), "files")
    if code != 200:
        fail(explain(code, headers), 2)
    try:
        data = json.loads(body)
    except ValueError:
        fail("Figma sent something that is not JSON.", 2)
    with open(raw, "wb") as f:
        f.write(body)
    with open(meta_path, "w", encoding="utf-8") as f:
        json.dump({"version": str(data.get("version", "")), "lastModified": data.get("lastModified", ""),
                   "name": data.get("name", "")}, f)
    print("downloaded: {} ({} MB), version {}".format(data.get("name", ""), round(len(body) / 1e6, 1), data.get("version", "")))
    print("file: " + raw)
    if want_vars:
        code, body, headers = request(base, token, "/v1/files/{}/variables/local".format(key), "variables/local")
        if code == 200:
            with open(os.path.join(d, "variables.json"), "wb") as f:
                f.write(body)
            print("variables: downloaded")
        elif code in (401, 403):
            print("variables: unavailable (the REST variables API needs an Enterprise plan and a token with the "
                  "File variables scope); use the MCP instead")
        else:
            print("variables: " + explain(code, headers))
    print(model_state(root, key, str(data.get("version", ""))))


def cmd_render(root, args):
    rest, scale, it = [], "1", iter(args)
    for a in it:
        if a == "--scale":
            scale = next(it, "")
        elif a.startswith("--"):
            rest = []
            break
        else:
            rest.append(a)
    if len(rest) != 2:
        fail("Usage: figma.py render URL|KEY NODE[,NODE...] [--scale N]")
    try:
        if not 0.01 <= float(scale) <= 4:
            raise ValueError
    except ValueError:
        fail("--scale takes a number from 0.01 to 4.")
    ref = parse_url(rest[0])
    key = ref["branchKey"] or ref["fileKey"]
    nodes = [n.strip().replace("-", ":") for n in rest[1].split(",") if n.strip()]
    if not nodes or not all(re.match(r"^I?\d+:\d+(;\d+:\d+)*$", n) for n in nodes):
        fail("Node ids look like 12:34 (or 12-34, as in a link), separated by commas.")
    token = read_token()
    problem = token_problem(token)
    if problem:
        fail("No Figma token: {}. Run `figma.py token open`.".format(problem), 2)
    base = store_dir(root)
    out = os.path.join(base, key, "screens")
    os.makedirs(out, mode=0o700, exist_ok=True)
    query = urllib.parse.urlencode({"ids": ",".join(nodes), "format": "png", "scale": scale})
    code, body, headers = request(base, token, "/v1/images/{}?{}".format(key, query), "images")
    if code != 200:
        fail(explain(code, headers), 2)
    try:
        images = json.loads(body).get("images") or {}
    except ValueError:
        fail("Figma sent something that is not JSON.", 2)
    saved = 0
    for node in nodes:
        url = images.get(node)
        if not url:
            print("failed: {} (Figma could not render it: no such node, or nothing visible)".format(node))
            continue
        # The picture comes from Figma's image storage, never with the token.
        if not (url.startswith("https://") or (API != "https://api.figma.com" and url.startswith(API + "/"))):
            print("failed: {} (unexpected address)".format(node))
            continue
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "aqua-figma"})
            with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
                data = r.read(MAX_IMAGE_BYTES + 1)
        except (urllib.error.URLError, OSError, http.client.HTTPException) as e:
            print("failed: {} (download broke off: {})".format(node, type(e).__name__))
            continue
        if len(data) > MAX_IMAGE_BYTES or not data.startswith(b"\x89PNG"):
            print("failed: {} (not a PNG image)".format(node))
            continue
        path = os.path.join(out, node.replace(":", "-").replace(";", "_") + ".png")
        with open(path, "wb") as f:
            f.write(data)
        saved += 1
        print("screen: {} {}".format(node, path))
    if not saved:
        sys.exit(2)


def key_hash(key):
    """The model is committed, the file key is not: a key can open a file
    shared by link. The hash only matches a model to its file."""
    return hashlib.sha256(key.encode()).hexdigest()[:16]


def model_state(root, key, version):
    """'model: current' when a model of this file and version, built by this
    script's schema, is in design/figma; else the command that rebuilds it."""
    for p in sorted(glob.glob(os.path.join(root, "design", "figma", "*.json"))):
        try:
            with open(p, encoding="utf-8") as f:
                m = json.load(f)
        except (OSError, ValueError):
            continue
        f_ = m.get("file", {}) if isinstance(m, dict) else {}
        if f_.get("keyHash") == key_hash(key):
            if m.get("schema") == MODEL_SCHEMA and f_.get("version") == version:
                return "model: current"
            return "model: out of date; run `figma.py model {}`".format(key)
    return "model: missing; run `figma.py model {}`".format(key)


# ---- model -----------------------------------------------------------------

def hex_color(c, opacity=1.0):
    r, g, b = (max(0, min(255, round(c.get(k, 0) * 255))) for k in "rgb")
    a = c.get("a", 1) * (opacity if opacity is not None else 1)
    s = "#{:02x}{:02x}{:02x}".format(r, g, b)
    if a < 0.995:
        s += "{:02x}".format(max(0, min(255, round(a * 255))))
    return s


def solid(fills):
    for f in reversed(fills or []):
        if f.get("visible", True) and f.get("type") == "SOLID" and "color" in f:
            return f
    return None


def luminance(h):
    vals = []
    for i in (1, 3, 5):
        v = int(h[i:i + 2], 16) / 255
        vals.append(v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4)
    return 0.2126 * vals[0] + 0.7152 * vals[1] + 0.0722 * vals[2]


def contrast(a, b):
    la, lb = luminance(a), luminance(b)
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)


def viewport(width):
    if width < 600:
        return "mobile"
    if width < 1024:
        return "tablet"
    return "desktop"


def norm_name(name):
    n = VIEWPORT_WORDS.sub(" ", name.lower())
    n = re.sub(r"[^\w]+", " ", n)
    return " ".join(n.split())


def subtree_hash(node):
    def clean(n):
        if isinstance(n, dict):
            return {k: clean(v) for k, v in sorted(n.items()) if k not in VOLATILE}
        if isinstance(n, list):
            return [clean(v) for v in n]
        return n
    return hashlib.sha256(json.dumps(clean(node), sort_keys=True, separators=(",", ":")).encode()).hexdigest()[:12]


def page_kind(name, frames):
    if SYSTEM_PAGES.search(name):
        return "system"
    if DRAFT_PAGES.search(name):
        return "draft"
    return "screens" if frames else "other"


class Builder:
    def __init__(self, data, variables):
        self.data = data
        self.variables = variables
        self.components = data.get("components", {}) or {}
        self.sets = data.get("componentSets", {}) or {}
        self.styles = data.get("styles", {}) or {}
        self.colors = {}
        self.font_sizes = {}
        self.fonts = {}
        self.spacing = {}
        self.radii = {}
        self.bound = {}
        self.types = {}
        self.motion = {}
        self.set_nodes = {}
        self.comp_deps = {}

    def count(self, table, key, ref=None):
        e = table.setdefault(key, {"count": 0})
        e["count"] += 1
        if ref:
            e.setdefault("refs", set()).add(ref)

    def walk(self, node, component=None):
        """Count tokens, motion and component dependencies under node;
        component is the id of the component being defined, if any."""
        t = node.get("type", "")
        self.types[t] = self.types.get(t, 0) + 1
        if node.get("visible") is False:
            return
        fill = solid(node.get("fills"))
        if fill and t != "TEXT":
            self.count(self.colors, hex_color(fill["color"], fill.get("opacity", 1)), self.style_name(node, "fill"))
        for s in node.get("strokes") or []:
            if s.get("visible", True) and s.get("type") == "SOLID" and "color" in s:
                self.count(self.colors, hex_color(s["color"], s.get("opacity", 1)), self.style_name(node, "stroke"))
        for k in ("itemSpacing", "paddingLeft", "paddingRight", "paddingTop", "paddingBottom"):
            v = node.get(k)
            if isinstance(v, (int, float)) and v > 0:
                self.count(self.spacing, round(v, 1))
        r = node.get("cornerRadius")
        if isinstance(r, (int, float)) and r > 0:
            self.count(self.radii, round(r, 1))
        for v in (node.get("boundVariables") or {}).values():
            for alias in (v if isinstance(v, list) else [v]):
                if isinstance(alias, dict) and alias.get("id"):
                    self.bound[alias["id"]] = self.bound.get(alias["id"], 0) + 1
        if t == "TEXT":
            st = node.get("style") or {}
            size = st.get("fontSize")
            if size:
                self.count(self.font_sizes, round(size, 1), self.style_name(node, "text"))
            if st.get("fontFamily"):
                self.fonts.setdefault(st["fontFamily"], set()).add(int(st.get("fontWeight", 400)))
            if fill:
                self.count(self.colors, hex_color(fill["color"], fill.get("opacity", 1)), self.style_name(node, "fill"))
        for it in node.get("interactions") or []:
            trig = ((it.get("trigger") or {}).get("type") or "?")
            for a in it.get("actions") or []:
                if not a:
                    continue
                tr = a.get("transition") or {}
                key = "{} → {} {} {}ms {}".format(trig, a.get("navigation") or a.get("type") or "?", tr.get("type", ""),
                                                   int((tr.get("duration") or 0) * 1000),
                                                   (tr.get("easing") or {}).get("type", "")).replace("  ", " ")
                self.motion[key] = self.motion.get(key, 0) + 1
        if t == "COMPONENT_SET":
            self.set_nodes[node["id"]] = node
        comp = component
        if t == "COMPONENT":
            comp = node["id"]
            self.comp_deps.setdefault(comp, set())
        if t == "INSTANCE" and comp and node.get("componentId"):
            self.comp_deps.setdefault(comp, set()).add(node["componentId"])
        for c in node.get("children") or []:
            self.walk(c, comp)

    def style_name(self, node, kind):
        sid = (node.get("styles") or {}).get(kind)
        if sid and sid in self.styles:
            return self.styles[sid].get("name", "")
        return None


def box_of(node):
    b = node.get("absoluteBoundingBox") or {}
    if not b:
        return None
    return (b.get("x", 0), b.get("y", 0), b.get("x", 0) + b.get("width", 0), b.get("y", 0) + b.get("height", 0))


def covers(outer, inner):
    return outer[0] <= inner[0] + 0.5 and outer[1] <= inner[1] + 0.5 and \
        outer[2] >= inner[2] - 0.5 and outer[3] >= inner[3] - 0.5


def opacity(node):
    v = node.get("opacity")
    return 1.0 if not isinstance(v, (int, float)) else v


def paint(node, alpha=1.0):
    """What a node paints under its children: a colour, 'unknown' (image,
    gradient, translucent), or None (nothing). alpha is the node's opacity
    times its parents'."""
    if alpha <= 0.01:
        return None
    out = None
    for f in node.get("fills") or []:
        if not f.get("visible", True):
            continue
        if f.get("type") == "SOLID" and "color" in f:
            if f["color"].get("a", 1) * f.get("opacity", 1) >= 0.99:
                out = hex_color(f["color"])
            else:
                out = "unknown" if out is None else out
        else:
            out = "unknown"
    if out is not None and alpha < 0.99:
        return "unknown"
    return out


def text_contrast(screen):
    """Each text against the topmost layer painted before it that covers it,
    in Figma's paint order. Unknown backgrounds are skipped, never guessed."""
    layers, found = [], []

    def visit(node, parent_alpha):
        alpha = parent_alpha * opacity(node)
        if node.get("visible") is False or alpha <= 0.01:
            return
        t = node.get("type")
        box = box_of(node)
        if t == "TEXT":
            fill = solid(node.get("fills"))
            if fill and box and fill["color"].get("a", 1) * fill.get("opacity", 1) >= 0.99 and alpha >= 0.99:
                bg = None
                for lbox, col in reversed(layers):
                    if covers(lbox, box):
                        bg = col
                        break
                if bg and bg != "unknown":
                    fg = hex_color(fill["color"])
                    st = node.get("style") or {}
                    size = st.get("fontSize") or 0
                    large = size >= 24 or (size >= 18.66 and st.get("fontWeight", 400) >= 700)
                    found.append((fg, bg, 3.0 if large else 4.5, node))
            return
        p = paint(node, alpha)
        if p and box:
            layers.append((box, p))
        for c in node.get("children") or []:
            visit(c, alpha)

    visit(screen, 1.0)
    return found


def instances_in(node, out):
    if node.get("type") == "INSTANCE" and node.get("componentId"):
        out.add(node["componentId"])
    for c in node.get("children") or []:
        instances_in(c, out)
    return out


def texts_in(node, out, limit=4000):
    if node.get("type") == "TEXT" and node.get("characters"):
        out.append(node["characters"])
    for c in node.get("children") or []:
        if sum(len(x) for x in out) > limit:
            break
        texts_in(c, out, limit)
    return out


def count_text(node):
    n = 1 if node.get("type") == "TEXT" else 0
    return n + sum(count_text(c) for c in node.get("children") or [])


def count_interactions(node):
    n = len(node.get("interactions") or [])
    return n + sum(count_interactions(c) for c in node.get("children") or [])


def top_frames(page):
    """Frames on a page, looking one level into sections."""
    for n in page.get("children") or []:
        if n.get("visible") is False:
            continue
        if n.get("type") == "SECTION":
            for m in n.get("children") or []:
                if m.get("type") in ("FRAME", "COMPONENT") and m.get("visible") is not False:
                    yield m, n.get("name", "")
        elif n.get("type") == "FRAME":
            yield n, ""


def cluster(values, step, within):
    """Group near values; report which ones would merge and which sit off the
    grid. Spacing uses step 2: a 4px grid with 2px half-steps, which designs
    use on purpose (6, 10, 14), so only odd and fractional values are off it."""
    vals = sorted(values)
    merges, off = [], []
    group = []
    for v in vals:
        if group and v - group[0] >= within:
            if len(group) > 1:
                merges.append(group)
            group = []
        group.append(v)
    if len(group) > 1:
        merges.append(group)
    if step:
        off = [v for v in vals if abs(v - round(v / step) * step) > 0.01]
    return merges, off


def near_colors(cols):
    out = []
    keys = sorted(c for c in cols if len(c) == 7)
    rgb = {c: (int(c[1:3], 16), int(c[3:5], 16), int(c[5:7], 16)) for c in keys}
    for i, a in enumerate(keys):
        for b in keys[i + 1:]:
            if all(abs(x - y) <= 2 for x, y in zip(rgb[a], rgb[b])):
                out.append([a, b])
    return out


def build_model(data, variables):
    b = Builder(data, variables)
    pages, screens, notes = [], [], []
    names_seen = {}
    comp_screens = {}
    pairs = {}
    for page in (data.get("document") or {}).get("children") or []:
        frames = list(top_frames(page))
        kind = page_kind(page.get("name", ""), frames)
        pages.append({"id": page.get("id", ""), "name": page.get("name", ""), "kind": kind, "frames": len(frames)})
        for frame, section in frames:
            b.walk(frame)
            box = frame.get("absoluteBoundingBox") or {}
            w, h = round(box.get("width", 0)), round(box.get("height", 0))
            name = frame.get("name", "")
            if NOTE_NAMES.search(name):
                notes.append({"page": page.get("name", ""), "frame": name, "id": frame.get("id", ""),
                              "text": " | ".join(texts_in(frame, []))[:4000]})
                continue
            if w < 280 or h < 400 or frame.get("type") != "FRAME":
                continue
            used = instances_in(frame, set())
            sid = frame.get("id", "")
            for cid in used:
                comp_screens.setdefault(cid, set()).add(sid)
            screens.append({"id": sid, "name": name, "page": page.get("name", ""), "pageKind": kind,
                            "section": section, "width": w, "height": h, "viewport": viewport(w),
                            "texts": count_text(frame), "interactions": count_interactions(frame),
                            "components": sorted({b.components.get(c, {}).get("name", c) for c in used})[:40],
                            "hash": subtree_hash(frame)})
            names_seen.setdefault(norm_name(name), []).append(sid)
            for fg, bg, need, tnode in (text_contrast(frame) if kind == "screens" else ()):
                ratio = contrast(fg, bg)
                if ratio < need and fg != bg:
                    e = pairs.setdefault((fg, bg, need), {"fg": fg, "bg": bg, "need": need, "ratio": round(ratio, 2),
                                                          "count": 0, "screens": set(),
                                                          "example": (tnode.get("characters") or "")[:40]})
                    e["count"] += 1
                    e["screens"].add(name)
        # Everything else on the page counts for tokens too; a section itself
        # only groups the canvas.
        seen = {id(f) for f, _ in frames}
        for n in page.get("children") or []:
            for m in (n.get("children") or []) if n.get("type") == "SECTION" else [n]:
                if id(m) not in seen:
                    b.walk(m)

    by_id = {s["id"]: s for s in screens}
    # Screens with one name pair up across viewports, on one page or across
    # pages (a Desktop page and a Mobile page). The same name and viewport on
    # several pages is a duplicate.
    duplicates = []
    for norm, ids in names_seen.items():
        ports = {}
        for i in sorted(ids, key=lambda i: (by_id[i]["pageKind"] != "screens", by_id[i]["page"], i)):
            ports.setdefault(by_id[i]["viewport"], []).append(i)
        if len(ports) > 1:
            for i in ids:
                me = by_id[i]
                mates = []
                for vp, cand in ports.items():
                    if vp != me["viewport"]:
                        same = [c for c in cand if by_id[c]["page"] == me["page"]]
                        mates.append((same or cand)[0])
                me["pairs"] = sorted(mates)
        dup_pages = set()
        for cand in ports.values():
            pages_of = {by_id[c]["page"] for c in cand}
            if len(pages_of) > 1:
                dup_pages |= pages_of
        if dup_pages:
            duplicates.append({"name": by_id[ids[0]]["name"], "pages": sorted(dup_pages)})

    sets_by_id = {}
    for sid, meta in b.sets.items():
        node = b.set_nodes.get(sid, {})
        variants, props = {}, {}
        for pname, pdef in (node.get("componentPropertyDefinitions") or {}).items():
            clean = pname.split("#")[0]
            if pdef.get("type") == "VARIANT":
                variants[clean] = list(pdef.get("variantOptions") or [])
            else:
                props[clean] = pdef.get("type", "")
        sets_by_id[sid] = {"id": sid, "name": meta.get("name", ""), "description": (meta.get("description") or "")[:600],
                           "variants": variants, "properties": props, "usedOn": 0, "missingStates": []}
    singles = []
    set_screens = {}
    for cid, meta in b.components.items():
        on = comp_screens.get(cid, set())
        if meta.get("componentSetId") in sets_by_id:
            set_screens.setdefault(meta["componentSetId"], set()).update(on)
        else:
            singles.append({"id": cid, "name": meta.get("name", ""),
                            "description": (meta.get("description") or "")[:600], "usedOn": len(on)})
    for sid, s in sets_by_id.items():
        s["usedOn"] = len(set_screens.get(sid, set()))
        if INTERACTIVE.search(s["name"]):
            axis = next((k for k in s["variants"] if STATE_AXIS.match(k)), None)
            values = " ".join(s["variants"].get(axis, [])) if axis else ""
            s["missingStates"] = sorted(k for k, rx in NEEDED_STATES.items() if not rx.search(values))

    # build order: a component after the components it uses
    def owner(cid):
        return b.components.get(cid, {}).get("componentSetId") or cid
    deps = {}
    for cid, used in b.comp_deps.items():
        o = owner(cid)
        deps.setdefault(o, set()).update(owner(u) for u in used if owner(u) != o)
    names = {**{k: v["name"] for k, v in sets_by_id.items()}, **{c["id"]: c["name"] for c in singles}}
    order, done, visiting = [], set(), set()

    def visit(n):
        if n in done or n not in names:
            return
        if n in visiting:
            return
        visiting.add(n)
        for d in sorted(deps.get(n, ())):
            visit(d)
        visiting.discard(n)
        done.add(n)
        order.append(names[n])
    for n in sorted(names, key=lambda k: names[k]):
        visit(n)

    var_out = []
    if variables:
        meta = variables.get("meta", variables)
        cols = meta.get("variableCollections", {}) or {}
        for vid, v in sorted((meta.get("variables") or {}).items(), key=lambda kv: kv[1].get("name", "")):
            coll = cols.get(v.get("variableCollectionId"), {})
            modes = {m["modeId"]: m["name"] for m in coll.get("modes", [])}
            values = {}
            for mid, val in (v.get("valuesByMode") or {}).items():
                if isinstance(val, dict) and val.get("type") == "VARIABLE_ALIAS":
                    target = (meta.get("variables") or {}).get(val.get("id"), {})
                    values[modes.get(mid, mid)] = {"alias": target.get("name", val.get("id"))}
                elif isinstance(val, dict) and {"r", "g", "b"} <= set(val):
                    values[modes.get(mid, mid)] = hex_color(val)
                else:
                    values[modes.get(mid, mid)] = val
            var_out.append({"name": v.get("name", ""), "collection": coll.get("name", ""),
                            "type": v.get("resolvedType", ""), "values": values, "uses": b.bound.get(vid, 0)})

    def table(t, key_name):
        out = []
        for k in sorted(t, key=lambda x: (-t[x]["count"], str(x))):
            e = {key_name: k, "count": t[k]["count"]}
            refs = sorted(r for r in t[k].get("refs", ()) if r)
            if refs:
                e["styles"] = refs[:5]
            out.append(e)
        return out

    sp_merge, sp_off = cluster([k for k in b.spacing], 2, 2)
    fs_merge, _ = cluster([k for k in b.font_sizes], 0, 1)
    every = sorted(({**e, "screens": sorted(e["screens"])[:5]} for e in pairs.values()),
                   key=lambda x: (x["ratio"], x["fg"], x["bg"]))
    # Below HIDDEN_RATIO nobody can read the text: a hidden animation state or
    # a background the check could not see. It is shown, never fixed blindly.
    hidden = [e for e in every if e["ratio"] < HIDDEN_RATIO]
    low = [e for e in every if e["ratio"] >= HIDDEN_RATIO]
    model = {
        "schema": MODEL_SCHEMA,
        "file": {"name": data.get("name", ""), "version": str(data.get("version", "")),
                 "lastModified": data.get("lastModified", "")},
        "pages": pages,
        "screens": sorted(screens, key=lambda s: (s["page"], s["name"], s["id"])),
        "duplicates": sorted(duplicates, key=lambda d: d["name"]),
        "components": {"sets": sorted(sets_by_id.values(), key=lambda s: s["name"]),
                       "single": sorted(singles, key=lambda s: s["name"]),
                       "buildOrder": order},
        "styles": sorted(({"name": v.get("name", ""), "type": v.get("styleType", ""),
                           "description": (v.get("description") or "")[:300]} for v in b.styles.values()),
                         key=lambda s: (s["type"], s["name"])),
        "variables": var_out,
        "boundVariables": {"distinct": len(b.bound), "uses": sum(b.bound.values()),
                           "names": "downloaded" if variables else "not downloaded"},
        "tokens": {
            "colors": table(b.colors, "value"),
            "nearColors": near_colors(b.colors),
            "fontSizes": table(b.font_sizes, "value"),
            "nearFontSizes": fs_merge,
            "fonts": [{"family": f, "weights": sorted(w)} for f, w in sorted(b.fonts.items())],
            "spacing": table(b.spacing, "value"),
            "nearSpacing": sp_merge,
            "offGridSpacing": sp_off,
            "radii": table(b.radii, "value"),
        },
        "accessibility": {"lowContrast": low[:40], "lowContrastPairs": len(low),
                          "lowContrastTexts": sum(e["count"] for e in low),
                          "hidden": hidden[:20], "hiddenTexts": sum(e["count"] for e in hidden)},
        "motion": [{"interaction": k, "count": v} for k, v in sorted(b.motion.items(), key=lambda kv: (-kv[1], kv[0]))],
        "notes": notes,
        "coverage": {"nodes": sum(b.types.values()), "byType": dict(sorted(b.types.items()))},
    }
    return model


def summary_lines(m):
    out = []
    f = m["file"]
    out.append("design: {} (version {}, changed {})".format(f["name"], f["version"], f["lastModified"][:10]))
    for p in m["pages"]:
        out.append("page: {} [{}], {} frames".format(p["name"], p["kind"], p["frames"]))
    vp = {}
    for s in m["screens"]:
        if s["pageKind"] == "screens":
            vp[s["viewport"]] = vp.get(s["viewport"], 0) + 1
    out.append("screens on screen pages: " + (", ".join("{} {}".format(v, k) for k, v in sorted(vp.items())) or "none"))
    c = m["components"]
    out.append("components: {} sets, {} single".format(len(c["sets"]), len(c["single"])))
    t = m["tokens"]
    bound = m["boundVariables"]["distinct"]
    var = ("{} variables".format(len(m["variables"])) if m["variables"] else
           "{} variables, names not downloaded".format(bound) if bound else "no variables")
    out.append("tokens: {} colours, {} font sizes, {} spacing values, {} radii; {}".format(
        len(t["colors"]), len(t["fontSizes"]), len(t["spacing"]), len(t["radii"]), var))
    out.append("notes frames: {}".format(len(m["notes"])))
    for line in notices(m):
        out.append("NOTE " + line)
    for line in questions(m):
        out.append("QUESTION " + line)
    return out


def questions(m):
    """QUESTION <topic> (<count>): text. The topic is stable, so an answer
    recorded for it holds until the count grows."""
    q = []
    kinds = [p for p in m["pages"] if p["frames"]]
    if len([p for p in kinds if p["kind"] == "screens"]) > 1 or any(p["kind"] in ("draft", "other") for p in kinds):
        cand = [p["name"] for p in kinds if p["kind"] == "screens"]
        q.append(("pages", len(kinds), "which pages hold the screens to build? Proposed: " + (", ".join(cand) or "none found")))
    if m["duplicates"]:
        d = m["duplicates"][0]
        q.append(("duplicates", len(m["duplicates"]), "some screens appear on several pages, e.g. '{}' on {}. "
                  "Which page is the source?".format(d["name"], ", ".join(d["pages"]))))
    t = m["tokens"]
    if t["nearColors"]:
        q.append(("near-colours", len(t["nearColors"]), "colour pairs differ by at most 2/255, e.g. {}. "
                  "Proposed: merge each pair into the more used colour.".format(" and ".join(t["nearColors"][0]))))
    if t["nearFontSizes"]:
        q.append(("near-font-sizes", len(t["nearFontSizes"]), "font sizes differ by less than 1px, e.g. {}. "
                  "Proposed: use the whole size.".format(", ".join(str(v) for v in t["nearFontSizes"][0]))))
    if t["offGridSpacing"]:
        q.append(("off-grid", len(t["offGridSpacing"]), "spacing values are odd or fractional, off the 4px grid "
                  "and its 2px half-steps, e.g. {}. Proposed: round each to the nearest 2px step.".format(", ".join(str(v) for v in t["offGridSpacing"][:5]))))
    missing = [s for s in m["components"]["sets"] if s["missingStates"]]
    if missing:
        q.append(("missing-states", len(missing), "interactive components lack states, e.g. '{}' has no {}. "
                  "Proposed: derive them from the design's tokens.".format(missing[0]["name"], ", ".join(missing[0]["missingStates"]))))
    a = m["accessibility"]
    if a["lowContrastPairs"]:
        w = a["lowContrast"][0]
        q.append(("contrast", a["lowContrastPairs"], "colour pairs ({} texts) are below WCAG AA, the worst {} on {} at {}:1 "
                  "('{}'). They are fixed in code and recorded as deviations. Must the client approve them?".format(
                      a["lowContrastTexts"], w["fg"], w["bg"], w["ratio"], w["example"])))
    return ["{} ({}): {}".format(k, n, text) for k, n, text in q]


def notices(m):
    out = []
    if m["boundVariables"]["distinct"] and not m["variables"]:
        out.append("variables: the design uses {} variables whose names were not downloaded; read them "
                   "with the MCP's get_variable_defs".format(m["boundVariables"]["distinct"]))
    a = m["accessibility"]
    if a["hiddenTexts"]:
        h = a["hidden"][0]
        out.append("hidden-text: {} texts on screens are nearly invisible (below {}:1), e.g. '{}' on '{}'. Usually a "
                   "hidden state or a background the check cannot see: compare with the screenshot when that screen "
                   "is built".format(a["hiddenTexts"], HIDDEN_RATIO, h["example"], h["screens"][0]))
    return out


def diff_models(old, new):
    out = []

    def by(items, key="id"):
        return {i[key]: i for i in items}
    os_, ns = by(old.get("screens", [])), by(new.get("screens", []))
    for i in sorted(set(ns) - set(os_)):
        out.append("screen added: {} ({})".format(ns[i]["name"], ns[i]["page"]))
    for i in sorted(set(os_) - set(ns)):
        out.append("screen removed: {} ({})".format(os_[i]["name"], os_[i]["page"]))
    for i in sorted(set(os_) & set(ns)):
        if os_[i].get("hash") != ns[i].get("hash"):
            out.append("screen changed: {} ({})".format(ns[i]["name"], ns[i]["page"]))
    oc = {s["name"]: s for s in old.get("components", {}).get("sets", []) + old.get("components", {}).get("single", [])}
    nc = {s["name"]: s for s in new.get("components", {}).get("sets", []) + new.get("components", {}).get("single", [])}
    for n in sorted(set(nc) - set(oc)):
        out.append("component added: " + n)
    for n in sorted(set(oc) - set(nc)):
        out.append("component removed: " + n)
    for n in sorted(set(oc) & set(nc)):
        a, b = oc[n], nc[n]
        if a.get("variants") != b.get("variants") or a.get("properties") != b.get("properties"):
            out.append("component changed: " + n)
    for kind in ("colors", "fontSizes", "spacing", "radii"):
        a = {e["value"] for e in old.get("tokens", {}).get(kind, [])}
        b = {e["value"] for e in new.get("tokens", {}).get(kind, [])}
        if b - a:
            out.append("{} added: {}".format(kind, ", ".join(str(v) for v in sorted(b - a, key=str)[:10])))
        if a - b:
            out.append("{} removed: {}".format(kind, ", ".join(str(v) for v in sorted(a - b, key=str)[:10])))
    return out


def load_json(path):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except OSError:
        fail("Cannot read {}.".format(path))
    except ValueError:
        fail("{} is not valid JSON.".format(path))


def cmd_model(root, args):
    if not args:
        fail("Usage: figma.py model KEY [--out FILE]")
    ref = parse_url(args[0])
    key = ref["branchKey"] or ref["fileKey"]
    out = MODEL_DEFAULT
    if "--out" in args:
        i = args.index("--out")
        if i + 1 >= len(args):
            fail("--out needs a file")
        out = args[i + 1]
    out = out if os.path.isabs(out) else os.path.join(root, out)
    d = os.path.join(store_dir(root), key)
    raw = os.path.join(d, "file.json")
    if not os.path.exists(raw):
        fail("Nothing downloaded for this file yet. Run `figma.py fetch` first.")
    data = load_json(raw)
    var_path = os.path.join(d, "variables.json")
    variables = load_json(var_path) if os.path.exists(var_path) else None
    model = build_model(data, variables)
    model["file"]["keyHash"] = key_hash(key)
    old = None
    if os.path.exists(out):
        try:
            with open(out, encoding="utf-8") as f:
                old = json.load(f)
        except (OSError, ValueError):
            old = None
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, "w", encoding="utf-8", newline="\n") as f:
        json.dump(model, f, indent=1, sort_keys=True, ensure_ascii=False)
        f.write("\n")
    print("model: " + os.path.relpath(out, root))
    for line in summary_lines(model):
        print(line)
    if old is not None:
        changes = diff_models(old, model)
        print("changes since the last model: " + ("none" if not changes else str(len(changes))))
        for line in changes:
            print("  " + line)


def load_model(path):
    m = load_json(path)
    if m.get("schema") != MODEL_SCHEMA:
        fail("{} was built by another version of AQUA. Run `figma.py model <key>` to rebuild it.".format(path))
    return m


def cmd_summary(root, args):
    path = args[0] if args else os.path.join(root, MODEL_DEFAULT)
    for line in summary_lines(load_model(path)):
        print(line)


def cmd_diff(args):
    if len(args) != 2:
        fail("Usage: figma.py diff OLD NEW")
    changes = diff_models(load_json(args[0]), load_json(args[1]))
    print("changes: " + str(len(changes)))
    for line in changes:
        print("  " + line)


ALPHA = r"\s*(?:[,/]\s*([\d.]+%?)\s*)?\)"
RGB_RE = re.compile(r"rgba?\(\s*([\d.]+)[\s,]+([\d.]+)[\s,]+([\d.]+)" + ALPHA, re.I)
HSL_RE = re.compile(r"hsla?\(\s*([\d.]+)(?:deg)?[\s,]+([\d.]+)%[\s,]+([\d.]+)%" + ALPHA, re.I)
OKLCH_RE = re.compile(r"oklch\(\s*([\d.]+)(%?)\s+([\d.]+)\s+([\d.]+)(?:deg)?" + ALPHA, re.I)


def alpha_of(a):
    if not a:
        return 1.0
    return float(a[:-1]) / 100 if a.endswith("%") else float(a)


def rgb_hex(r, g, b, a=1.0):
    """r, g, b from 0 to 1."""
    out = "#" + "".join("{:02x}".format(max(0, min(255, round(v * 255)))) for v in (r, g, b))
    if a < 0.995:
        out += "{:02x}".format(max(0, min(255, round(a * 255))))
    return out


def hsl_rgb(h, s, l):
    return colorsys.hls_to_rgb((h % 360) / 360, l, s)


def oklch_rgb(L, C, h):
    """OKLCH to sRGB, by the OKLab matrices (Björn Ottosson, 2020)."""
    a, b = C * math.cos(math.radians(h)), C * math.sin(math.radians(h))
    l_ = (L + 0.3963377774 * a + 0.2158037573 * b) ** 3
    m_ = (L - 0.1055613458 * a - 0.0638541728 * b) ** 3
    s_ = (L - 0.0894841775 * a - 1.2914855480 * b) ** 3
    lin = (4.0767416621 * l_ - 3.3077115913 * m_ + 0.2309699292 * s_,
           -1.2684380046 * l_ + 2.6097574011 * m_ - 0.3413193965 * s_,
           -0.0041960863 * l_ - 0.7034186147 * m_ + 1.7076147010 * s_)
    return tuple(12.92 * v if v <= 0.0031308 else 1.055 * max(v, 0) ** (1 / 2.4) - 0.055 for v in lin)


def code_values(text):
    cols = {m.lower() for m in re.findall(r"#[0-9a-fA-F]{6}(?:[0-9a-fA-F]{2})?\b", text)}
    for m in re.findall(r"#([0-9a-fA-F]{3})\b", text):
        cols.add("#" + "".join(c * 2 for c in m.lower()))
    for r, g, b, a in RGB_RE.findall(text):
        cols.add(rgb_hex(float(r) / 255, float(g) / 255, float(b) / 255, alpha_of(a)))
    for h, s_, l, a in HSL_RE.findall(text):
        cols.add(rgb_hex(*hsl_rgb(float(h), float(s_) / 100, float(l) / 100), alpha_of(a)))
    for L, pct, C, h, a in OKLCH_RE.findall(text):
        cols.add(rgb_hex(*oklch_rgb(float(L) / 100 if pct else float(L), float(C), float(h)), alpha_of(a)))
    px = {float(v) for v in re.findall(r"(\d+(?:\.\d+)?)px", text)}
    rem = {round(float(v) * 16, 1) for v in re.findall(r"(\d+(?:\.\d+)?)rem", text)}
    return cols, px | rem


def cmd_check_tokens(root, args):
    model_path = os.path.join(root, MODEL_DEFAULT)
    excepted = set()
    files, i = [], 0
    while i < len(args):
        if args[i] == "--model" and i + 1 < len(args):
            model_path = args[i + 1]
            i += 2
        elif args[i] == "--except":
            # an empty list is fine: --except "" or --except at the end
            value = args[i + 1] if i + 1 < len(args) else ""
            excepted |= {v.strip().lower() for v in value.split(",") if v.strip()}
            i += 2
        elif args[i].startswith("--"):
            fail("Unknown option " + args[i])
        else:
            files.append(args[i])
            i += 1
    if not files:
        fail("Usage: figma.py check-tokens FILE... [--except V,V...] [--model FILE]")
    m = load_model(model_path)
    text = ""
    for p in files:
        try:
            with open(p, encoding="utf-8", errors="replace") as f:
                text += f.read() + "\n"
        except OSError:
            fail("Cannot read {}.".format(p))
    cols, sizes = code_values(text)
    t = m["tokens"]
    design_cols = [e["value"] for e in t["colors"] if len(e["value"]) in (7, 9)]
    def num_ok(v):
        return float(v) in sizes or "{:g}".format(float(v)) in excepted or "{:g}px".format(float(v)) in excepted
    def near(c, pool):
        """Same colour up to one step per channel: hsl() and oklch() round."""
        def parts(x):
            return [int(x[i:i + 2], 16) for i in range(1, len(x), 2)]
        return any(len(c) == len(x) and all(abs(u - v) <= 1 for u, v in zip(parts(c), parts(x))) for x in pool)
    missing_cols = sorted({c for c in design_cols if not near(c, cols) and c not in excepted})
    missing_fs = sorted({e["value"] for e in t["fontSizes"] if not num_ok(e["value"])})
    missing_r = sorted({e["value"] for e in t["radii"] if not num_ok(e["value"])})
    extra_cols = sorted(c for c in cols if not near(c, design_cols))
    print("colours: {} in the design, {} missing in code".format(len(set(design_cols)), len(missing_cols)))
    for c in missing_cols[:30]:
        print("  missing colour " + c)
    print("font sizes: {} missing in code".format(len(missing_fs)))
    for v in missing_fs[:30]:
        print("  missing font size {}px".format(v))
    print("radii: {} missing in code".format(len(missing_r)))
    for v in missing_r[:30]:
        print("  missing radius {}px".format(v))
    print("colours in code but not in the design: {}".format(len(extra_cols)))
    for c in extra_cols[:30]:
        print("  extra colour " + c)


def main(argv):
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    root = os.getcwd()
    if len(argv) >= 2 and argv[0] == "--root":
        root, argv = argv[1], argv[2:]
    if not argv:
        fail(__doc__)
    cmd, args = argv[0], argv[1:]
    if cmd == "parse":
        if len(args) != 1:
            fail("Usage: figma.py parse URL")
        print(json.dumps(parse_url(args[0]), sort_keys=True))
    elif cmd == "token":
        cmd_token(args)
    elif cmd == "budget":
        cmd_budget(find_root(root), args)
    elif cmd == "fetch":
        cmd_fetch(find_root(root), args)
    elif cmd == "render":
        cmd_render(find_root(root), args)
    elif cmd == "path":
        cmd_path(find_root(root), args)
    elif cmd == "deviations":
        cmd_deviations(find_root(root), args)
    elif cmd == "model":
        cmd_model(find_root(root), args)
    elif cmd == "summary":
        cmd_summary(find_root(root), args)
    elif cmd == "diff":
        cmd_diff(args)
    elif cmd == "check-tokens":
        cmd_check_tokens(find_root(root), args)
    else:
        fail(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
