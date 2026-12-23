#!/usr/bin/env python3
"""AQUA's product map: docs/architecture/system.md, one file per flow in
docs/architecture/flows/, and any other page beside them. references/map.md defines the format.

Usage: python3 map.py [--root DIR] <command> [args]

For the agent:
  list              One line per file: name, status, feature, title.
  check [NAME...]   Check the format, that every diagram can be drawn, and that
                    every file and symbol the map points to exists. Exit 1 on
                    a problem.
  find PATH...      The flows whose code covers these files.
  impact BASE       What the change since commit BASE means for the map.
  settle ID [--same NAME=REASON]... [--unmapped REASON]
                    Before the feature or change ID closes: check that the
                    map kept up with its code, and record that in the queue
                    item. --same: the code of this flow changed and the flow
                    did not. --unmapped: why new files belong to no flow.
  behind            Flows whose code changed in commits that did not go
                    through settle.
  unbuilt           Planned and changing flows that no item in the queue builds.
  open ID NAME...   Ask for the user's approval of these files before the
                    code of the large feature ID in the queue. NAME is a flow
                    or "system".
  view [NAME...] [--base REV]
                    Write a page with the diagrams to git's folder and print
                    its path. With --base, before and after side by side. Names
                    every diagram that cannot be drawn, and then exits 1.

For the user only (in Claude Code, start the command with !; the plugin's
hook blocks the agent from approving):
  approve NAME...   Approve the design as it is now.
  drop NAME...      Go on without approval. Also for a design whose file is
                    gone.

An approval covers the design: everything but the front matter and the Code
section, which change as the design gets built, and a rule going from
[planned] to [confirmed]. It lives in the local store.

Python 3 standard library only. Exit code 0 on success, 1 on a problem.
"""

import datetime
import functools
import hashlib
import importlib.util
import os
import re
import subprocess
import sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
FOLDER = "docs/architecture"
SYSTEM = FOLDER + "/system.md"
KEY = "mapApprovals"
STATUSES = ("planned", "changing", "live")
SECTIONS = ("Process", "Screens", "Data", "Rules")
TAGS = ("confirmed", "from code", "unsure", "planned")
RULE = re.compile(r"^- (R\d+) \[([^\]]+)\] \S")
REF = re.compile(r"`([^`\s#]+\.\w+)(?:#([^`]+))?`")
TEST = re.compile(r"(^|/)(tests?|__tests__|spec|e2e|fixtures?|migrations?)/|[._-](test|spec)\.\w+$|(^|/)test_[^/]*$|"
                  r"\.config\.\w+$|\.d\.ts$")


def load(name, file):
    spec = importlib.util.spec_from_file_location(name, os.path.join(HERE, file))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


aqua = load("aqua_state", "aqua-state.py")
structure = load("structure_check", "structure-check.py")
structure.glob_regex = functools.lru_cache(None)(structure.glob_regex)  # one pattern meets every file
diagram = load("diagram_check", "diagram-check.py")
Problem = aqua.StateError


def read(path):
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            return f.read().replace("\r\n", "\n")
    except OSError:
        return None


def git_lines(root, *args):
    """Paths from a git command run with -z, or None when it fails."""
    r = subprocess.run(["git", "-C", root] + list(args), capture_output=True, text=True, errors="replace")
    return [x for x in r.stdout.split("\0") if x] if r.returncode == 0 else None


# ---- reading the map ---------------------------------------------------

class Doc:
    """One file of the map: its front matter, sections and design."""

    def __init__(self, name, rel, text):
        self.name, self.rel, self.text = name, rel, text
        self.meta, body = {}, text
        m = re.match(r"---\n(.*?)\n---\n", text, re.S)
        if m:
            body, key = text[m.end():], None
            for line in m.group(1).split("\n"):
                item = re.match(r"\s*- +(.+)", line)
                pair = re.match(r"(\w+): *(.*)", line)
                if item and key:
                    self.meta.setdefault(key, []).append(item.group(1).strip().strip("\"'"))
                elif pair:
                    key = pair.group(1)
                    if pair.group(2):
                        self.meta[key], key = pair.group(2).strip().strip("\"'"), None
        self.sections, title, fenced, design = {}, "", False, []
        for line in body.split("\n"):
            if line.startswith("```"):
                fenced = not fenced
            if line.startswith("## ") and not fenced:
                title = line[3:].strip()
            self.sections.setdefault(title, []).append(line)
            if title != "Code":
                design.append(line.rstrip())
        self.design = "\n".join(design).strip() + "\n"
        head = re.search(r"^# (.+)$", body, re.M)
        self.title = head.group(1) if head else name

    @property
    def kind(self):
        """system, flow, or page: any other Markdown file of the folder, such
        as a data model or the alternatives of a design."""
        return "system" if self.rel == SYSTEM else "flow" if self.rel.startswith(FOLDER + "/flows/") else "page"

    @property
    def status(self):
        return str(self.meta.get("status") or "")

    @property
    def features(self):
        value = self.meta.get("feature") or []
        return value if isinstance(value, list) else [x.strip() for x in value.split(",") if x.strip()]

    @property
    def code(self):
        value = self.meta.get("code") or []
        return value if isinstance(value, list) else [value]

    def section(self, name):
        return "\n".join(self.sections.get(name) or [])

    def covers(self, path):
        return any(structure.matches(p, path) for p in self.code)

    def digest(self):
        """Building a rule turns [planned] into [confirmed]; that is no change of
        the design."""
        text = re.sub(r"^(- R\d+) \[(?:planned|confirmed)\]", r"\1", self.design, flags=re.M)
        return hashlib.sha256(text.encode("utf-8")).hexdigest()


def exists(root):
    return os.path.isfile(os.path.join(root, SYSTEM))


def docs(root):
    """{name: Doc}: the system, the flows, then every other page."""
    out = {}
    text = read(os.path.join(root, SYSTEM))
    if text is not None:
        out["system"] = Doc("system", SYSTEM, text)
    folder = os.path.join(root, FOLDER, "flows")
    for file in sorted(os.listdir(folder)) if os.path.isdir(folder) else []:
        if file.endswith(".md"):
            rel = "{}/flows/{}".format(FOLDER, file)
            out[file[:-3]] = Doc(file[:-3], rel, read(os.path.join(root, rel)) or "")
    top = os.path.join(root, FOLDER)
    for where, folders, files in os.walk(top):
        folders[:] = sorted(f for f in folders if not f.startswith(".") and os.path.join(where, f) != folder)
        for file in sorted(files):
            rel = os.path.relpath(os.path.join(where, file), root).replace(os.sep, "/")
            if file.endswith(".md") and rel != SYSTEM:
                name = rel[len(FOLDER) + 1:-3].replace("/", "-")
                name = name if name not in out else "page-" + name
                out[name] = Doc(name, rel, read(os.path.join(root, rel)) or "")
    return out


def pick(found, names):
    unknown = [n for n in names if n not in found]
    if unknown:
        raise Problem("no such flow: {}".format(", ".join(unknown)))
    return [found[n] for n in names] if names else list(found.values())


# ---- check -------------------------------------------------------------

def ref_problems(root, doc):
    out, base = [], os.path.realpath(root)
    for path, symbol in REF.findall(doc.section("Code")):
        full = os.path.realpath(os.path.join(root, path))
        text = read(full) if full.startswith(base + os.sep) else None
        if text is None:
            out.append("Code points to {}, which does not exist".format(path))
        elif symbol and not re.search(r"(?<!\w){}(?!\w)".format(re.escape(symbol)), text):
            out.append("Code points to {}#{}, and the file has no {}".format(path, symbol, symbol))
    return out


def problems(root, doc, files):
    """What is wrong with one file of the map, one sentence each."""
    out = []
    if doc.kind == "page":
        if doc.status or "Process" in doc.sections:
            out.append("this looks like a flow: move it to {}/flows/, or AQUA will not keep it in step with the "
                       "code".format(FOLDER))
        return out + ref_problems(root, doc)
    if "```mermaid" not in doc.text:
        out.append("no mermaid diagram")
    built = doc.name == "system" or doc.status in ("live", "changing")
    if doc.name != "system":
        if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", doc.name):
            out.append("the file name must be kebab-case")
        if doc.status not in STATUSES:
            out.append("status must be one of {}".format(", ".join(STATUSES)))
        out += ["no section \"## {}\"".format(s) for s in SECTIONS if s not in doc.sections]
        if doc.status == "live" and doc.features:
            out.append("live, but still names the feature {}".format(", ".join(doc.features)))
        if doc.status == "changing" and not doc.features:
            out.append("changing, but names no feature")
        if built and not doc.code:
            out.append("{} needs its files under code:".format(doc.status))
        if built and "Code" not in doc.sections:
            out.append("no section \"## Code\"")
        seen = set()
        for line in doc.sections.get("Rules") or []:
            if not re.match(r"- ", line):
                continue
            m = RULE.match(line)
            if not m or m.group(2) not in TAGS:
                out.append("a rule must read \"- R1 [{}] text\": {}".format(" | ".join(TAGS), line[:60]))
                continue
            if m.group(1) in seen:
                out.append("{} is used twice".format(m.group(1)))
            seen.add(m.group(1))
            if m.group(2) == "from code" and not re.search(r"\b{}\b".format(m.group(1)), doc.section("Code")):
                out.append("{} is [from code], but Code does not say where".format(m.group(1)))
            if m.group(2) == "planned" and doc.status == "live":
                out.append("live, but {} is still [planned]".format(m.group(1)))
    if built:
        out += ["code: {} matches no file".format(p) for p in doc.code
                if not any(structure.matches(p, f) for f in files)]
        out += ref_problems(root, doc)
    return out


def dashboard_note():
    if os.environ.get("AQUA_DASHBOARD"):
        print("note: the user has the map open in the AQUA dashboard, on the Map tab. Do not open a page; they approve "
              "there with the Approve button.")


def broken_diagrams(chosen, quiet=False):
    """Diagrams Mermaid cannot draw, printed unless quiet. Not part of
    problems(): the commit guard runs that, and it must stay quick and never
    download anything."""
    found, note = diagram.check({d.rel: d.text for d in chosen})
    out = ["{}:{}: the diagram cannot be drawn: {}".format(*x) for x in found]
    if not quiet:
        for text in out + ([note] if note else []):
            print(("PROBLEM " if text in out else "note: ") + text)
    return out


def tracked(root):
    names = git_lines(root, "ls-files", "-z", "--cached", "--others", "--exclude-standard") or []
    return [n for n in names if os.path.exists(os.path.join(root, n))]


def cmd_check(root, names):
    found, files, bad = docs(root), tracked(root), 0
    if "system" not in found:
        raise Problem("no {}".format(SYSTEM))
    chosen = pick(found, names)
    for doc in chosen:
        for text in problems(root, doc, files):
            print("PROBLEM {}: {}".format(doc.rel, text))
            bad += 1
    bad += len(broken_diagrams(chosen))
    print("ok" if not bad else "{} problem(s)".format(bad))
    return 1 if bad else 0


# ---- the map against a change ------------------------------------------

def changed(root, base):
    """({path: status letter} since base, the working tree included). A rename
    counts as a deleted and an added file."""
    raw = git_lines(root, "diff", "--name-status", "--no-renames", "-z", base, "--")
    if raw is None:
        raise Problem("no such commit: {}".format(base))
    out = dict(zip(raw[1::2], (s[0] for s in raw[::2])))
    for path in git_lines(root, "ls-files", "-z", "--others", "--exclude-standard") or []:
        out.setdefault(path, "A")
    return out


def is_product_code(path):
    return (os.path.splitext(path)[1].lower() in structure.SOURCE_EXT and not TEST.search(path)
            and not path.startswith((".aqua/", ".claude/", ".specify/", "docs/", "specs/")))


def impact(root, base):
    """(flows whose code changed and that did not change themselves, the ones
    that did, new files no part of the map covers)."""
    diff, found = changed(root, base), docs(root)
    code = [p for p in diff if is_product_code(p)]
    stale, updated = {}, []
    for doc in found.values():
        if doc.rel in diff:
            updated.append(doc.name)
        elif doc.name != "system":
            hit = [p for p in code if doc.covers(p)]
            if hit:
                stale[doc.name] = hit
    unmapped = [p for p in code if diff[p] == "A" and not any(d.covers(p) for d in found.values())]
    return stale, updated, unmapped


def cmd_impact(root, base):
    stale, updated, unmapped = impact(root, base)
    for name, hit in stale.items():
        print("TOUCHED {}: {}".format(name, ", ".join(hit[:5]) + (" and {} more".format(len(hit) - 5) if len(hit) > 5 else "")))
    for name in updated:
        print("UPDATED {}".format(name))
    for path in unmapped:
        print("NEW {}: no flow covers it".format(path))
    if not (stale or updated or unmapped):
        print("nothing on the map changed")


def unsettled(root, record, item_id):
    """What still keeps the map from being settled for a change. record is
    {"base", "same", "unmapped"}. commit-guard.py asks this at the commit
    that closes the change."""
    stale, updated, unmapped = impact(root, str(record.get("base")))
    same = record.get("same") if isinstance(record.get("same"), dict) else {}
    found, files = docs(root), tracked(root)
    out = ["the code of the flow {} changed ({}) and the flow did not: update it, or settle with "
           "--same {}=\"<why it is the same>\"".format(n, ", ".join(hit[:3]), n)
           for n, hit in stale.items() if not str(same.get(n) or "").strip()]
    if unmapped and not str(record.get("unmapped") or "").strip():
        out.append("new files belong to no flow ({}): add them to the code: of a flow or of the system, or settle "
                   "with --unmapped \"<why>\"".format(", ".join(unmapped[:5])))
    for doc in found.values():
        if item_id in doc.features:
            out.append("{} still names the feature {}: take it out of feature:, and set the status to live when none "
                       "is left".format(doc.rel, item_id))
        if doc.name in updated or doc.name in stale or doc.name == "system":
            out += ["{}: {}".format(doc.rel, p) for p in problems(root, doc, files)]
    return out


def queue_item(root, item_id):
    path, state = aqua.load_state(root)
    queue = ((state or {}).get("features") or {}).get("queue")
    for item in queue if isinstance(queue, list) else []:
        if isinstance(item, dict) and str(item.get("id")) == item_id:
            return path, state, item
    raise Problem("no item with id {} in features.queue".format(item_id))


def cmd_settle(root, args):
    item_id, same, unmapped, rest = args[0], {}, "", args[1:]
    while rest:
        if len(rest) < 2 or rest[0] not in ("--same", "--unmapped"):
            raise Problem("usage: settle ID [--same NAME=REASON]... [--unmapped REASON]")
        if rest[0] == "--same":
            name, _, reason = rest[1].partition("=")
            if name not in docs(root) or not reason.strip():
                raise Problem("--same takes NAME=REASON, with the name of a flow")
            same[name] = reason.strip()
        else:
            unmapped = rest[1].strip()
        rest = rest[2:]
    path, state, item = queue_item(root, item_id)
    if not item.get("base"):
        raise Problem("the queue item {} has no base".format(item_id))
    record = {"base": item["base"]}
    if same:
        record["same"] = same
    if unmapped:
        record["unmapped"] = unmapped
    left = unsettled(root, record, item_id)
    items = aqua.load_local(root)[1].get(KEY)
    for doc in docs(root).values():
        entry = items.get(doc.name) if isinstance(items, dict) else None
        if isinstance(entry, dict) and item_id in (entry.get("features") or []) \
                and approval(root, items, doc) == "changed":
            left.append("the design of {} is not the one the user approved. If the code came out differently, the user "
                        "decides: change the code back to the design, or approve the new design with `! python3 {} "
                        "approve {}`".format(doc.name, os.path.join(HERE, "map.py"), doc.name))
    if not left:
        updated = impact(root, item["base"])[1]
        left = broken_diagrams([d for d in docs(root).values() if d.name in updated], quiet=True)
    if left:
        for text in left:
            print("OPEN {}".format(text))
        return 1
    record["flows"] = [n for n in impact(root, item["base"])[1]]
    item["map"] = record
    aqua.write_json(path, aqua.ordered(state), private=False)
    print("settled: {}{}. Keep the item's `map` in its history entry.".format(
        "updated " + ", ".join(record["flows"]) if record["flows"] else "the map needs no change",
        "; the same: " + ", ".join(same) if same else ""))
    return 0


def behind(root):
    """{flow: [commit subjects]} for live flows whose code changed in commits
    after the last time the flow was updated or settled as the same."""
    out = {}
    for doc in docs(root).values():
        if doc.name == "system" or doc.status == "planned" or not doc.code:
            continue
        def log(*args):
            r = subprocess.run(["git", "-C", root, "log"] + list(args), capture_output=True, text=True, errors="replace")
            return r.stdout.split("\n") if r.returncode == 0 else []
        synced = [c for c in log("--format=%H", "-50", "--", doc.rel) +
                  log("--format=%H", "-50", "-S\"{}\":".format(doc.name), "--", ".aqua/state.json") if c]
        if not synced:
            continue  # not committed yet
        paths = [":(glob)" + p for p in doc.code]
        late = [s for s in log("--format=%h %s", "-20", "--no-merges", "HEAD", "--not", *synced, "--", *paths) if s]
        if late:
            out[doc.name] = late
    return out


def unbuilt(root):
    """Names of the flows on their way that no feature in the queue names:
    designs that would never be built."""
    queue = ((aqua.load_state(root)[1] or {}).get("features") or {}).get("queue")
    queued = {str(i.get("id")) for i in queue if isinstance(i, dict)} if isinstance(queue, list) else set()
    return [d.name for d in docs(root).values()
            if d.kind == "flow" and d.status in ("planned", "changing") and not queued & set(d.features)]


# ---- approval ----------------------------------------------------------

def approval(root, items, doc):
    """none, open, approved or changed."""
    entry = items.get(doc.name) if isinstance(items, dict) else None
    if not isinstance(entry, dict):
        return "none"
    if not entry.get("approved"):
        return "open"
    return "approved" if entry["approved"] == doc.digest() else "changed"


def waiting(root, local, item_id):
    """[(name, status)] of the designs that hold back the code of item_id.
    commit-guard.py asks this."""
    items = local.get(KEY)
    if not isinstance(items, dict) or local.get("technical") is False:
        return []
    found, out = docs(root), []
    for name, entry in items.items():
        if isinstance(entry, dict) and item_id in (entry.get("features") or []):
            status = approval(root, items, found[name]) if name in found else "open"
            if status in ("open", "changed"):
                out.append((name, status))
    return out


def cmd_open(root, item_id, names):
    if str(queue_item(root, item_id)[2].get("size")).lower() != "large":
        raise Problem("{} is not a large feature; a design of a small change does not wait for approval".format(item_id))
    chosen = pick(docs(root), names)
    path, local = aqua.load_local(root)
    if local.get("technical") is False:
        raise Problem("the user of this clone is not technical; settle the technical parts yourself and show them "
                      "the process and the screens")
    items = local.setdefault(KEY, {})
    for doc in chosen:
        entry = items.setdefault(doc.name, {})
        if item_id not in entry.setdefault("features", []):
            entry["features"].append(item_id)
        print("{}: {}".format(doc.name, approval(root, items, doc)))
    aqua.save_local(root, path, local)
    dashboard_note()


def cmd_decide(root, word, names):
    found = docs(root)
    path, local = aqua.load_local(root)
    items = local.setdefault(KEY, {})
    if word == "drop":  # a renamed or deleted design can still be dropped
        pick(dict(found, **items), names)
        for name in names:
            items.pop(name, None)
            print("dropped: {}".format(name))
        aqua.save_local(root, path, local)
        return
    chosen, files = pick(found, names), tracked(root)
    notes = set()
    for doc in chosen:
        broken, note = diagram.check({doc.rel: doc.text})
        bad = problems(root, doc, files) + ["{}:{}: the diagram cannot be drawn: {}".format(*x) for x in broken]
        if bad:
            raise Problem("{} is not ready to approve: {}".format(doc.rel, "; ".join(bad[:5])))
        if note:
            notes.add(note)
        items.setdefault(doc.name, {}).update(approved=doc.digest(), date=datetime.date.today().isoformat())
        print("approved: {}. A later change to the design needs a new approval.".format(doc.name))
    for note in sorted(notes):
        print("note: " + note)
    left = [n for n in unbuilt(root) if n in names]
    if left:
        print("next: no feature in the queue builds {} yet. Propose how to split them into features, and queue them "
              "after the user's yes (aqua-map, Design, step 6).".format(", ".join(left)))
    aqua.save_local(root, path, local)


# ---- view --------------------------------------------------------------

def cmd_view(root, args):
    base = None
    if "--base" in args:
        at = args.index("--base")
        if at + 1 >= len(args):
            raise Problem("--base needs a commit")
        base, args = args[at + 1], args[:at] + args[at + 2:]
    chosen = pick(docs(root), args)
    if not chosen:
        raise Problem("no {}".format(SYSTEM))
    arch, lpath = load("aqua_architecture", "architecture.py"), aqua.local_path(root)
    parts = []
    for doc in chosen:
        now = "\n".join(line for name, lines in doc.sections.items() for line in lines)
        now = re.sub(r"^# .+$", "", now, count=1, flags=re.M)
        now = "\n".join("#" + x if x.startswith("## ") else x for x in now.split("\n"))
        label = doc.title + (" ({})".format(doc.status) if doc.status else "")
        old = aqua.git(root, "show", "{}:{}".format(base, doc.rel)) if base else None
        if old is not None:
            before = Doc(doc.name, doc.rel, old + "\n")
            if before.design == doc.design:
                continue
            was = re.sub(r"^# .+$", "", before.design, count=1, flags=re.M)
            was = "\n".join("#" + x if x.startswith("## ") else x for x in was.split("\n"))
            parts.append("## Before: {}\n{}".format(before.title, was))
            label = "After: " + label
        parts.append("## {}\n{}".format(label, now))
    if not parts:
        print("no design changed since {}".format(base))
        return 0
    name = re.sub(r"[^A-Za-z0-9_-]", "-", "-".join(args) or "map")
    out = os.path.join(arch.page_folder(lpath), name[:80] + ".html")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, "w", encoding="utf-8") as f:
        f.write(arch.page("Product map", "changes since " + base if base else "as it is now", None,
                          "\n\n".join(parts)))
    print(out)
    dashboard_note()
    return 1 if broken_diagrams(chosen) else 0


def main(argv):
    root = None
    if len(argv) >= 2 and argv[0] == "--root":
        root, argv = argv[1], argv[2:]
    if not argv or argv[0] in ("-h", "--help", "help"):
        print(__doc__.strip())
        return 0
    root = aqua.find_root(root or os.getcwd())
    cmd, args = argv[0], argv[1:]
    try:
        if cmd == "check":
            return cmd_check(root, args)
        if cmd == "settle" and args:
            return cmd_settle(root, args)
        if cmd == "list" and not args:
            for doc in docs(root).values():
                print("{} [{}] {}{}".format(doc.name, doc.status or "-", doc.title,
                                            " (feature: {})".format(", ".join(doc.features)) if doc.features else ""))
        elif cmd == "find" and args:
            for doc in docs(root).values():
                if any(doc.covers(os.path.normpath(a).replace(os.sep, "/")) for a in args):
                    print(doc.rel)
        elif cmd == "impact" and len(args) == 1:
            cmd_impact(root, args[0])
        elif cmd == "behind" and not args:
            for name, late in behind(root).items():
                print("BEHIND {}: {}".format(name, "; ".join(late[:5])))
        elif cmd == "unbuilt" and not args:
            for name in unbuilt(root):
                print("UNBUILT {}".format(name))
        elif cmd == "open" and len(args) > 1:
            cmd_open(root, args[0], args[1:])
        elif cmd in ("approve", "drop") and args:
            cmd_decide(root, cmd, args)
        elif cmd == "view":
            return cmd_view(root, args)
        else:
            raise Problem("unknown command; run with --help")
    except Problem as e:
        print("map: {}".format(e), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
