#!/usr/bin/env python3
"""AQUA's security gate bookkeeping: one findings file per run, an independent
check of every finding, and a verdict a script computes.

Usage: python3 security-check.py [--root DIR] <command> [args]

The method itself (what to look for, how to check a claim) is in
references/security-method.md. This script keeps the record of a run and
decides the verdict, so a run can be checked, compared and shown to have
happened. It never reads source code, never runs a scanner and never sends
anything anywhere.

A run is one JSON file in the local store, `<git common dir>/aqua/security/`,
which git never sees. Open findings tell anyone who reads them how to attack
the project, so they are never written into a tracked file (see
security-stack.md, "Where findings go").

  start [--scope feature|diff|repo] [--label NAME] [--base REF]
                  Open a run. Prints its id and path, and the files in scope
                  (changed since REF, with untracked files, or all tracked
                  files for "repo").
  add RUN         Read candidate findings from stdin (a JSON list, or
                  {"findings": [...], "notReviewed": ["path: reason"]}) and
                  add them. An empty list records a review that found
                  nothing. Rejects the whole input when one finding is
                  malformed or holds what looks like a secret.
  import-sarif RUN FILE --tool NAME
                  Add the results of a scanner's SARIF file as candidates.
                  They are checked like any other finding.
  verify RUN      Read verdicts from stdin: {"verifier": "independent" |
                  "same-session", "verdicts": [{"id", "verdict", "severity",
                  "reason", "evidence"}]}. Verdict is confirmed, refuted or
                  unclear. A refuted finding is dropped from the count.
  set RUN ID JSON Record what was decided: {"disposition": "fixed" | "deferred"
                  | "accepted", "action": "reason or planned fix"}.
  tool RUN NAME STATUS [NOTE]
                  Record an optional tool: ran, skipped, declined or failed.
  gate RUN [--record] [--json]
                  Print the verdict. Exit 0 only when it is PASSED. With
                  --record and a pass, write the last run into the state
                  file's `security.last` (date, method, scope, result, no
                  findings).
  compare RUN [PREVIOUS] [--json]
                  New findings, findings still present and findings not
                  seen again, against the previous run (default: the run
                  before this one).
  list            Runs in the local store, newest first, with their verdict.

Verdict: INCOMPLETE when no review is recorded or a finding is not checked
yet; BLOCKED while a confirmed or unclear critical or high finding is not
fixed (an unclear one may also be accepted with a reason); NEEDS DECISION
while a confirmed or unclear medium or low finding is open; else PASSED.

Python 3 standard library only.
"""

import datetime
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True

METHOD = 1
SEVERITIES = ("critical", "high", "medium", "low")
CONFIDENCE = ("high", "medium", "low")
CHANGES = ("introduced", "reopened", "exposed", "existing")
VERDICTS = ("confirmed", "refuted", "unclear")
VERIFIERS = ("independent", "same-session")
DISPOSITIONS = ("open", "fixed", "deferred", "accepted")
TOOL_STATUS = ("ran", "skipped", "declined", "failed")
SCOPES = ("feature", "diff", "repo")
CATEGORIES = ("injection", "authn", "authz", "session", "crypto", "secrets", "data-exposure", "path-file",
              "ssrf", "deserialization", "client-side", "dependency", "config", "concurrency", "availability",
              "logic", "other")
REQUIRED = ("title", "severity", "category", "file", "line", "attacker", "path", "missing_control", "impact", "fix")
FINDING_KEYS = set(REQUIRED) | {"confidence", "change", "cwe", "source", "notes"}
TEXT_LIMIT = 1500
FILE_LIST_LIMIT = 200
SARIF_LIMIT = 100
STATE_REL = os.path.join(".aqua", "state.json")

# Findings are text a person reads in the chat. A secret in them would sit in a
# file, so they name the kind and the place instead.
SECRET_PATTERNS = (
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    re.compile(r"\bgh[pousr]_[A-Za-z0-9]{30,}\b"),
    re.compile(r"\bgithub_pat_[A-Za-z0-9_]{30,}\b"),
    re.compile(r"\bsk-[A-Za-z0-9_-]{20,}\b"),
    re.compile(r"\bxox[abprs]-[A-Za-z0-9-]{10,}\b"),
    re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\b"),
    re.compile(r"\b[Bb]earer [A-Za-z0-9._~+/=-]{24,}"),
    re.compile(r"://[^/\s:@]+:[^/\s@]{3,}@"),
)


class CheckError(Exception):
    pass


# ---- locations -----------------------------------------------------------

def run(cmd, cwd):
    try:
        r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return r.stdout if r.returncode == 0 else None


def find_root(start):
    top = run(["git", "rev-parse", "--show-toplevel"], start)
    return os.path.realpath(top.strip()) if top and top.strip() else os.path.realpath(start)


def runs_dir(root):
    common = run(["git", "rev-parse", "--path-format=absolute", "--git-common-dir"], root)
    if not common or not common.strip():
        common = run(["git", "rev-parse", "--git-common-dir"], root)
        if common and common.strip() and not os.path.isabs(common.strip()):
            common = os.path.normpath(os.path.join(root, common.strip()))
    if not common or not common.strip():
        raise CheckError("this is not a git repository. The findings file lives in git's folder so that it is "
                         "never committed; run git init first")
    return os.path.join(common.strip(), "aqua", "security")


def write_json(path, data, private=True):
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


def read_json_file(path, what):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        raise CheckError("{} not found: {}".format(what, path))
    except (ValueError, UnicodeDecodeError):
        raise CheckError("{} is not valid JSON: {}".format(what, path))


def read_stdin_json(what):
    text = sys.stdin.read()
    if not text.strip():
        raise CheckError("expected {} as JSON on stdin".format(what))
    try:
        return json.loads(text)
    except ValueError:
        raise CheckError("stdin is not valid JSON ({})".format(what))


def run_path(root, ident):
    if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}-[0-9]+", ident or ""):
        # a path to the run file is fine too
        if ident and os.path.isfile(ident):
            return os.path.realpath(ident)
        raise CheckError("RUN is a run id such as 2026-01-31-1, as `start` prints it")
    path = os.path.join(runs_dir(root), ident + ".json")
    if not os.path.isfile(path):
        raise CheckError("no run {} in the local store".format(ident))
    return path


def load_run(root, ident):
    path = run_path(root, ident)
    data = read_json_file(path, "run file")
    if not isinstance(data, dict) or not isinstance(data.get("findings"), list):
        raise CheckError("{} is not a run file".format(path))
    return path, data


def list_run_files(root):
    folder = runs_dir(root)
    try:
        names = [n for n in os.listdir(folder) if re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}-[0-9]+\.json", n)]
    except OSError:
        return []
    return sorted(names, key=lambda n: tuple(int(x) for x in re.findall(r"[0-9]+", n)))


# ---- findings --------------------------------------------------------------

def looks_secret(text):
    return any(p.search(text) for p in SECRET_PATTERNS)


def fingerprint(f):
    """The same defect keeps its fingerprint when the line moves."""
    text = "{}|{}|{}".format(f.get("category", ""), f.get("file", ""), re.sub(r"[^a-z0-9]+", " ", str(f.get("title", "")).lower()).strip())
    return hashlib.sha1(text.encode("utf-8")).hexdigest()[:12]


def clean_finding(raw, n):
    """Return (finding, problems) for one candidate."""
    where = "finding {}".format(n)
    if not isinstance(raw, dict):
        return None, ["{} is not an object".format(where)]
    problems = []
    for k in raw:
        if k not in FINDING_KEYS:
            problems.append("{}: unknown field {}".format(where, k))
    for k in REQUIRED:
        v = raw.get(k)
        if k == "line":
            if isinstance(v, bool) or not isinstance(v, int) or v < 1:
                problems.append("{}: line must be a number of 1 or more".format(where))
        elif not isinstance(v, str) or not v.strip():
            problems.append("{}: {} is required".format(where, k))
    for k, allowed in (("severity", SEVERITIES), ("confidence", CONFIDENCE), ("change", CHANGES),
                       ("category", CATEGORIES)):
        if k in raw and raw[k] not in allowed:
            problems.append("{}: {} must be one of {}".format(where, k, ", ".join(allowed)))
    for k, v in raw.items():
        if isinstance(v, str):
            if len(v) > TEXT_LIMIT:
                problems.append("{}: {} is longer than {} characters".format(where, k, TEXT_LIMIT))
            if looks_secret(v):
                problems.append("{}: {} holds what looks like a secret. Name the kind of secret and where it is, "
                                "never the value".format(where, k))
        elif k not in ("line",) and v is not None:
            problems.append("{}: {} must be text".format(where, k))
    if problems:
        return None, problems
    f = {k: raw[k] for k in REQUIRED}
    f["file"] = f["file"].strip().replace("\\", "/")
    f["confidence"] = raw.get("confidence", "medium")
    f["change"] = raw.get("change", "introduced")
    f["source"] = (raw.get("source") or "aqua").strip()
    for k in ("cwe", "notes"):
        if raw.get(k):
            f[k] = raw[k]
    return f, []


def new_run(root, scope, label, base):
    folder = runs_dir(root)
    today = datetime.date.today().isoformat()
    n = 1
    while os.path.exists(os.path.join(folder, "{}-{}.json".format(today, n))):
        n += 1
    ident = "{}-{}".format(today, n)
    files, count = scope_files(root, scope, base)
    data = {
        "version": 1, "method": METHOD, "run": ident, "created": today,
        "scope": {"kind": scope, "label": label, "base": base, "files": files, "count": count},
        "reviewed": False, "verifier": None, "notReviewed": [], "tools": [], "findings": [],
    }
    return os.path.join(folder, ident + ".json"), data


def scope_files(root, scope, base):
    if scope == "repo":
        out = run(["git", "ls-files"], root) or ""
        names = [l for l in out.splitlines() if l]
    else:
        names = []
        if base:
            if run(["git", "rev-parse", "--verify", "-q", base + "^{commit}"], root) is None:
                raise CheckError("{} is not a commit in this repository".format(base))
            names += (run(["git", "diff", "--name-only", base], root) or "").splitlines()
        names += (run(["git", "ls-files", "-o", "--exclude-standard"], root) or "").splitlines()
    names = sorted(set(n for n in names if n))
    return names[:FILE_LIST_LIMIT], len(names)


# ---- verdict ---------------------------------------------------------------

def counted(run_data):
    """Findings that count: confirmed and unclear, not refuted, not unchecked."""
    return [f for f in run_data["findings"] if f.get("status") in ("confirmed", "unclear")]


def verdict_of(d):
    reasons = []
    findings = d["findings"]
    if not d.get("reviewed"):
        return "INCOMPLETE", ["no review is recorded for this run"]
    unchecked = [f for f in findings if f.get("status") == "candidate"]
    if unchecked:
        return "INCOMPLETE", ["{} finding(s) not checked yet: {}".format(
            len(unchecked), ", ".join(f["id"] for f in unchecked))]
    for f in counted(d):
        disp = f.get("disposition", "open")
        if f["severity"] in ("critical", "high"):
            ok = disp == "fixed" or (f["status"] == "unclear" and disp == "accepted")
            if not ok:
                reasons.append("{} is {} ({}) and not fixed".format(f["id"], f["severity"], f["status"]))
    if reasons:
        return "BLOCKED", reasons
    for f in counted(d):
        if f["severity"] in ("medium", "low") and f.get("disposition", "open") == "open":
            reasons.append("{} ({}) needs a decision: fix, defer or accept".format(f["id"], f["severity"]))
    if reasons:
        return "NEEDS DECISION", reasons
    return "PASSED", []


def verifier_of(d):
    """"same-session" when any finding was checked by the session that found it."""
    checked = [f for f in d["findings"] if f.get("verification")]
    if not checked:
        return None
    return "same-session" if any(f["verification"].get("by") == "same-session" for f in checked) else "independent"


def verification_label(d):
    return {None: "nothing to check", "independent": "independent",
            "same-session": "same session (not independent)"}[verifier_of(d)]


def summary(d):
    findings = d["findings"]
    c = counted(d)
    sev = {s: sum(1 for f in c if f["severity"] == s) for s in SEVERITIES}
    return {
        "confirmed": sum(1 for f in c if f["status"] == "confirmed"),
        "unclear": sum(1 for f in c if f["status"] == "unclear"),
        "dropped": sum(1 for f in findings if f.get("status") == "refuted"),
        "unchecked": sum(1 for f in findings if f.get("status") == "candidate"),
        "severity": sev,
    }


# ---- commands ----------------------------------------------------------------

def cmd_start(root, args):
    opts = {"--scope": "diff", "--label": "", "--base": None}
    i = 0
    while i < len(args):
        if args[i] in opts and i + 1 < len(args):
            opts[args[i]] = args[i + 1]
            i += 2
        else:
            raise CheckError("usage: start [--scope feature|diff|repo] [--label NAME] [--base REF]")
    if opts["--scope"] not in SCOPES:
        raise CheckError("--scope is one of {}".format(", ".join(SCOPES)))
    path, data = new_run(root, opts["--scope"], opts["--label"], opts["--base"])
    write_json(path, data)
    print("run: {}".format(data["run"]))
    print("file: {}".format(path))
    print("scope: {} files ({})".format(data["scope"]["count"], opts["--scope"]))
    for name in data["scope"]["files"]:
        print("  " + name)
    if data["scope"]["count"] > len(data["scope"]["files"]):
        print("  ... and {} more".format(data["scope"]["count"] - len(data["scope"]["files"])))


def add_findings(d, candidates, source=None):
    existing = {f["fingerprint"] for f in d["findings"]}
    n = len(d["findings"])
    added, skipped, problems = [], [], []
    clean = []
    for i, raw in enumerate(candidates, 1):
        if source and isinstance(raw, dict):
            raw = dict(raw, source=source)
        f, probs = clean_finding(raw, i)
        problems += probs
        if f:
            clean.append(f)
    if problems:
        raise CheckError("nothing added:\n  " + "\n  ".join(problems))
    for f in clean:
        fp = fingerprint(f)
        if fp in existing:
            skipped.append(f)
            continue
        existing.add(fp)
        n += 1
        f.update({"id": "F{}".format(n), "fingerprint": fp, "status": "candidate", "disposition": "open"})
        d["findings"].append(f)
        added.append(f)
    d["reviewed"] = True
    return added, skipped


def cmd_add(root, args):
    if len(args) != 1:
        raise CheckError("usage: add RUN   (candidates as JSON on stdin)")
    path, d = load_run(root, args[0])
    body = read_stdin_json("a list of findings")
    not_reviewed = []
    if isinstance(body, dict):
        not_reviewed = body.get("notReviewed") or []
        body = body.get("findings")
    if not isinstance(body, list):
        raise CheckError("stdin must be a JSON list of findings, or an object with a `findings` list")
    if not isinstance(not_reviewed, list) or not all(isinstance(x, str) and not looks_secret(x) for x in not_reviewed):
        raise CheckError("notReviewed must be a list of short texts without secrets")
    added, skipped = add_findings(d, body)
    d["notReviewed"] = sorted(set(d.get("notReviewed", [])) | set(not_reviewed))
    write_json(path, d)
    for f in added:
        print("added {} {} {} {}:{}".format(f["id"], f["severity"], f["category"], f["file"], f["line"]))
    if skipped:
        print("skipped {} already in this run".format(len(skipped)))
    print("review recorded: {} finding(s) to check".format(sum(1 for f in d["findings"] if f["status"] == "candidate")))


def sarif_severity(result):
    props = result.get("properties") or {}
    score = props.get("security-severity")
    try:
        score = float(score)
        return "critical" if score >= 9 else "high" if score >= 7 else "medium" if score >= 4 else "low"
    except (TypeError, ValueError):
        return {"error": "high", "warning": "medium"}.get(result.get("level"), "low")


def cmd_import_sarif(root, args):
    if "--tool" not in args or len(args) != 4:
        raise CheckError("usage: import-sarif RUN FILE --tool NAME")
    at = args.index("--tool")
    rest = args[:at] + args[at + 2:]
    tool = args[at + 1]
    if len(rest) != 2:
        raise CheckError("usage: import-sarif RUN FILE --tool NAME")
    path, d = load_run(root, rest[0])
    sarif = read_json_file(rest[1], "SARIF file")
    results = []
    for r in (sarif.get("runs") or []) if isinstance(sarif, dict) else []:
        results += (r.get("results") or []) if isinstance(r, dict) else []
    cands = []
    for res in results[:SARIF_LIMIT]:
        if not isinstance(res, dict):
            continue
        locs = res.get("locations") or [{}]
        phys = (locs[0] or {}).get("physicalLocation") or {}
        uri = ((phys.get("artifactLocation") or {}).get("uri")) or ""
        uri = re.sub(r"^file://", "", uri)
        if os.path.isabs(uri):
            uri = os.path.relpath(uri, root)
        line = (phys.get("region") or {}).get("startLine")
        msg = ((res.get("message") or {}).get("text") or "").strip()
        rule = str(res.get("ruleId") or "rule")
        if not uri or not isinstance(line, int) or line < 1 or not msg:
            continue
        cands.append({
            "title": "{}: {}".format(rule, msg.splitlines()[0])[:200], "severity": sarif_severity(res),
            "category": "other", "file": uri, "line": line, "attacker": "not stated by the scanner",
            "path": msg[:TEXT_LIMIT], "missing_control": "reported by rule {}".format(rule),
            "impact": "see the rule's description", "fix": "see the rule's guidance", "confidence": "low",
        })
    added, skipped = add_findings(d, cands, source=tool)
    d["tools"] = [t for t in d.get("tools", []) if t["name"] != tool] + [{"name": tool, "status": "ran", "note": "SARIF imported"}]
    write_json(path, d)
    print("imported {} result(s) from {} ({} already present)".format(len(added), tool, len(skipped)))
    if len(results) > SARIF_LIMIT:
        print("only the first {} of {} results were imported".format(SARIF_LIMIT, len(results)))


def cmd_verify(root, args):
    if len(args) != 1:
        raise CheckError("usage: verify RUN   (verdicts as JSON on stdin)")
    path, d = load_run(root, args[0])
    body = read_stdin_json("verdicts")
    if not isinstance(body, dict) or not isinstance(body.get("verdicts"), list):
        raise CheckError('stdin must be {"verifier": ..., "verdicts": [...]}')
    verifier = body.get("verifier")
    if verifier not in VERIFIERS:
        raise CheckError("verifier is one of {}".format(", ".join(VERIFIERS)))
    by_id = {f["id"]: f for f in d["findings"]}
    problems, applied, unknown = [], [], []
    for i, v in enumerate(body["verdicts"], 1):
        if not isinstance(v, dict) or v.get("id") not in by_id:
            unknown.append(str(v.get("id")) if isinstance(v, dict) else "#{}".format(i))
            continue
        where = "verdict for {}".format(v["id"])
        if v.get("verdict") not in VERDICTS:
            problems.append("{}: verdict is one of {}".format(where, ", ".join(VERDICTS)))
        if not isinstance(v.get("reason"), str) or not v["reason"].strip():
            problems.append("{}: reason is required".format(where))
        if v.get("verdict") in ("confirmed", "refuted") and (not isinstance(v.get("evidence"), str) or
                                                             not re.search(r"\S+:\d+", v.get("evidence") or "")):
            problems.append("{}: evidence is required as file:line of the code that decides".format(where))
        if v.get("severity") is not None and v.get("severity") not in SEVERITIES:
            problems.append("{}: severity is one of {}".format(where, ", ".join(SEVERITIES)))
        for k in ("reason", "evidence"):
            if isinstance(v.get(k), str) and looks_secret(v[k]):
                problems.append("{}: {} holds what looks like a secret".format(where, k))
        applied.append(v)
    if problems:
        raise CheckError("nothing applied:\n  " + "\n  ".join(problems))
    for v in applied:
        f = by_id[v["id"]]
        f["verification"] = {"verdict": v["verdict"], "by": verifier, "reason": v["reason"].strip(),
                             "evidence": (v.get("evidence") or "").strip()}
        f["status"] = v["verdict"]
        if v.get("severity") and v["severity"] != f["severity"]:
            f["reportedSeverity"] = f["severity"]
            f["severity"] = v["severity"]
    d["verifier"] = verifier_of(d)
    write_json(path, d)
    for v in applied:
        f = by_id[v["id"]]
        print("{} {} {}".format(f["id"], f["status"], f["severity"]))
    if unknown:
        print("ignored verdicts with unknown ids: {}".format(", ".join(unknown)), file=sys.stderr)
    left = [f["id"] for f in d["findings"] if f["status"] == "candidate"]
    if left:
        print("still unchecked: {}".format(", ".join(left)))


def cmd_set(root, args):
    if len(args) != 3:
        raise CheckError("usage: set RUN ID JSON")
    path, d = load_run(root, args[0])
    try:
        upd = json.loads(args[2])
    except ValueError:
        raise CheckError("the last argument must be JSON")
    if not isinstance(upd, dict) or not set(upd) <= {"disposition", "action"} or "disposition" not in upd:
        raise CheckError('JSON is {"disposition": "fixed|deferred|accepted|open", "action": "..."}')
    disp, action = upd["disposition"], upd.get("action", "")
    if disp not in DISPOSITIONS:
        raise CheckError("disposition is one of {}".format(", ".join(DISPOSITIONS)))
    if not isinstance(action, str) or looks_secret(action):
        raise CheckError("action must be text without secrets")
    f = next((x for x in d["findings"] if x["id"] == args[1]), None)
    if f is None:
        raise CheckError("no finding {} in this run".format(args[1]))
    if f["status"] not in ("confirmed", "unclear"):
        raise CheckError("{} is {}: only a confirmed or unclear finding gets a disposition".format(f["id"], f["status"]))
    if disp in ("deferred", "accepted") and not action.strip():
        raise CheckError("{} needs the reason or the planned fix in `action`".format(disp))
    if disp in ("deferred", "accepted") and f["severity"] in ("critical", "high") and not (
            f["status"] == "unclear" and disp == "accepted"):
        raise CheckError("{} is {} and confirmed: it is fixed before the feature closes".format(f["id"], f["severity"]))
    f["disposition"] = disp
    if action.strip():
        f["action"] = action.strip()
    write_json(path, d)
    print("{} {}".format(f["id"], disp))


def cmd_tool(root, args):
    if len(args) < 3 or args[2] not in TOOL_STATUS:
        raise CheckError("usage: tool RUN NAME {} [NOTE]".format("|".join(TOOL_STATUS)))
    path, d = load_run(root, args[0])
    note = " ".join(args[3:]).strip()
    if looks_secret(note):
        raise CheckError("note must not hold a secret")
    d["tools"] = [t for t in d.get("tools", []) if t["name"] != args[1]] + [
        {"name": args[1], "status": args[2], "note": note}]
    write_json(path, d)
    print("{} {}".format(args[1], args[2]))


def record_state(root, d):
    spath = os.path.join(root, STATE_REL)
    try:
        with open(spath, encoding="utf-8") as f:
            state = json.load(f)
    except (OSError, ValueError):
        return "no readable {}; nothing recorded".format(STATE_REL)
    if not isinstance(state, dict) or state.get("version") != 2:
        return "{} is not version 2; run aqua-state.py preflight first".format(STATE_REL)
    sec = state.get("security") if isinstance(state.get("security"), dict) else {}
    sec["last"] = {
        "date": datetime.date.today().isoformat(), "method": d.get("method", METHOD),
        "scope": d["scope"].get("label") or d["scope"]["kind"], "result": "passed",
        "verifier": verifier_of(d) or "none needed",
        "tools": sorted(t["name"] for t in d.get("tools", []) if t.get("status") == "ran"),
    }
    state["security"] = sec
    out = {"version": state["version"]}
    out.update((k, v) for k, v in state.items() if k != "version")
    write_json(spath, out, private=False)
    return "recorded in {} as security.last".format(STATE_REL)


def cmd_gate(root, args):
    flags = [a for a in args if a.startswith("--")]
    rest = [a for a in args if not a.startswith("--")]
    if len(rest) != 1 or set(flags) - {"--record", "--json"}:
        raise CheckError("usage: gate RUN [--record] [--json]")
    path, d = load_run(root, rest[0])
    result, reasons = verdict_of(d)
    s = summary(d)
    note = None
    if "--record" in flags:
        note = record_state(root, d) if result == "PASSED" else "not recorded: the gate did not pass"
    if "--json" in flags:
        print(json.dumps({"run": d["run"], "result": result, "reasons": reasons, "verification": verification_label(d),
                          "summary": s, "tools": d.get("tools", []), "notReviewed": d.get("notReviewed", []),
                          "recorded": note}, indent=2, ensure_ascii=False))
    else:
        sev = ", ".join("{} {}".format(n, k) for k, n in s["severity"].items() if n) or "none"
        print("security gate: {}".format(result))
        print("run {}, scope {} {}, method {}".format(d["run"], d["scope"]["kind"], d["scope"].get("label") or "",
                                                       d.get("method", METHOD)).replace("  ", " "))
        print("verification: {}".format(verification_label(d)))
        print("findings: {} confirmed, {} unclear ({}); {} dropped as refuted; {} unchecked".format(
            s["confirmed"], s["unclear"], sev, s["dropped"], s["unchecked"]))
        for t in d.get("tools", []):
            print("tool {}: {}{}".format(t["name"], t["status"], " ({})".format(t["note"]) if t.get("note") else ""))
        for x in d.get("notReviewed", []):
            print("not reviewed: {}".format(x))
        for f in counted(d):
            print("- {} {} {} {}:{} [{}, {}] {}".format(f["id"], f["severity"], f["category"], f["file"], f["line"],
                                                      f["status"], f.get("disposition", "open"), f["title"]))
        for r in reasons:
            print("! " + r)
        if note:
            print(note)
    return 0 if result == "PASSED" else 2


def cmd_compare(root, args):
    as_json = "--json" in args
    rest = [a for a in args if a != "--json"]
    if not 1 <= len(rest) <= 2:
        raise CheckError("usage: compare RUN [PREVIOUS] [--json]")
    path, d = load_run(root, rest[0])
    if len(rest) == 2:
        _, prev = load_run(root, rest[1])
    else:
        names = list_run_files(root)
        me = os.path.basename(path)
        earlier = [n for n in names[:names.index(me)]] if me in names else []
        if not earlier:
            raise CheckError("there is no earlier run to compare with")
        prev = read_json_file(os.path.join(runs_dir(root), earlier[-1]), "run file")
    now = {f["fingerprint"]: f for f in counted(d)}
    before = {f["fingerprint"]: f for f in counted(prev)}
    out = {
        "previous": prev.get("run"),
        "new": [now[k]["id"] for k in now if k not in before],
        "stillPresent": [{"id": now[k]["id"], "was": before[k]["id"], "wasDisposition": before[k].get("disposition", "open")}
                         for k in now if k in before],
        "notSeenAgain": [before[k]["id"] for k in before if k not in now],
    }
    if as_json:
        print(json.dumps(out, indent=2))
        return
    print("compared with run {}".format(out["previous"]))
    print("new: {}".format(", ".join(out["new"]) or "none"))
    for x in out["stillPresent"]:
        print("still present: {} (was {}, {})".format(x["id"], x["was"], x["wasDisposition"]))
    if not out["stillPresent"]:
        print("still present: none")
    print("not seen again: {}".format(", ".join(out["notSeenAgain"]) or "none"))


def cmd_list(root, args):
    if args:
        raise CheckError("usage: list")
    names = list_run_files(root)
    if not names:
        print("no runs yet")
    for n in reversed(names):
        try:
            d = read_json_file(os.path.join(runs_dir(root), n), "run file")
            result = verdict_of(d)[0]
            print("{}  {}  {} {}".format(d["run"], result, d["scope"]["kind"], d["scope"].get("label") or "").rstrip())
        except (CheckError, KeyError):
            print("{}  unreadable".format(n))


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
        if cmd == "start":
            cmd_start(root, args)
        elif cmd == "add":
            cmd_add(root, args)
        elif cmd == "import-sarif":
            cmd_import_sarif(root, args)
        elif cmd == "verify":
            cmd_verify(root, args)
        elif cmd == "set":
            cmd_set(root, args)
        elif cmd == "tool":
            cmd_tool(root, args)
        elif cmd == "gate":
            return cmd_gate(root, args)
        elif cmd == "compare":
            cmd_compare(root, args)
        elif cmd == "list":
            cmd_list(root, args)
        else:
            raise CheckError("unknown command; run with --help")
    except CheckError as e:
        print("security-check: {}".format(e), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
