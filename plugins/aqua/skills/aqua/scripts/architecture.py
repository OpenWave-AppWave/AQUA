#!/usr/bin/env python3
"""AQUA's architecture review: an optional step of a large feature in which
the user picks between designs, corrects them and approves one before the
plan is written. references/architecture.md describes the step.

Usage: python3 architecture.py [--root DIR] <command> [args]

For the agent:
  open ID SPEC_DIR  Start the review for the large feature ID in the queue.
                    SPEC_DIR is its Spec Kit folder, which holds
                    alternatives.md and architecture.md. From here on the
                    plugin's guard holds back the feature's code until the
                    user approves. Refused when local.technical is false.
  view ID           Write a page with the diagrams to git's folder and print
                    its path. Options stand side by side. Read-only. Names every
                    diagram that cannot be drawn, and then exits 1.
  status ID         Print one of: none, open, approved, changed. "changed"
                    means architecture.md is not the version approved.

For the user only (in Claude Code, start the command with !; the plugin's
hook blocks the agent from approving):
  approve ID        Approve architecture.md as it is now.
  drop ID           Go on without an architecture review for this feature.

The approval is the sha256 of architecture.md, kept in the local store, so
any later change to the file ends it. This guards against drift, as the
commit guard does; it is no defence against someone set on getting around it.

Python 3 standard library only. Exit code 0 on success, 1 on an error, with
the reason on stderr.
"""

import datetime
import hashlib
import html
import importlib.util
import os
import re
import sys
import tempfile

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
KEY = "architecture"
STEP = "architectureApproved"
DESIGN, OPTIONS = "architecture.md", "alternatives.md"
DIAGRAM = re.compile(r"^```mermaid[ \t]*\n(.*?)^```[ \t]*$", re.M | re.S)


def load(name, file):
    spec = importlib.util.spec_from_file_location(name, os.path.join(HERE, file))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


mermaid = load("diagram_check", "diagram-check.py")


def read_text(path):
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            return f.read()
    except OSError:
        return None


def digest(path):
    """sha256 of the text. Line endings do not count: git may change them on
    checkout."""
    text = read_text(path)
    return None if text is None else hashlib.sha256(text.replace("\r\n", "\n").encode("utf-8")).hexdigest()


def status_of(root, local, item_id):
    """none, open, approved or changed. commit-guard.py asks this too."""
    items = local.get(KEY)
    entry = items.get(item_id) if isinstance(items, dict) else None
    if not isinstance(entry, dict) or local.get("technical") is False:
        return "none"
    if not entry.get("approved"):
        return "open"
    return "approved" if digest(os.path.join(root, str(entry.get("spec")), DESIGN)) == entry["approved"] else "changed"


# ---- the page ----------------------------------------------------------

def inline(text):
    text = html.escape(text)
    text = re.sub(r"`([^`]+)`", r"<code>\1</code>", text)
    return re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", text)


def cells(line):
    return [c.strip() for c in line.strip().strip("|").split("|")]


def blocks(md):
    """The few Markdown forms the two files use: headings, paragraphs, flat
    lists, tables and code. Everything is escaped."""
    out, lines, i = [], md.splitlines(), 0
    while i < len(lines):
        line = lines[i]
        if line.startswith("```"):
            lang, body = line[3:].strip(), []
            i += 1
            while i < len(lines) and not lines[i].startswith("```"):
                body.append(lines[i])
                i += 1
            out.append('<pre class="{}">{}</pre>'.format("mermaid" if lang == "mermaid" else "code",
                                                         html.escape("\n".join(body))))
            i += 1
        elif re.match(r"#{1,6} ", line):
            level = min(len(line) - len(line.lstrip("#")), 4)
            out.append("<h{0}>{1}</h{0}>".format(level, inline(line.lstrip("#").strip())))
            i += 1
        elif re.match(r"\s*([-*]|\d+\.) ", line):
            tag = "ol" if re.match(r"\s*\d", line) else "ul"
            items = []
            while i < len(lines) and lines[i].strip() and not lines[i].startswith(("#", "```")):
                m = re.match(r"\s*(?:[-*]|\d+\.) (.*)", lines[i])
                if m:
                    items.append(m.group(1))
                else:
                    items[-1] += " " + lines[i].strip()
                i += 1
            out.append("<{0}>{1}</{0}>".format(tag, "".join("<li>{}</li>".format(inline(x)) for x in items)))
        elif line.lstrip().startswith("|"):
            rows = []
            while i < len(lines) and lines[i].lstrip().startswith("|"):
                rows.append(cells(lines[i]))
                i += 1
            head = len(rows) > 1 and all(re.fullmatch(r":?-+:?", c) for c in rows[1])
            body = rows[2:] if head else rows
            out.append("<table>{}{}</table>".format(
                "<tr>{}</tr>".format("".join("<th>{}</th>".format(inline(c)) for c in rows[0])) if head else "",
                "".join("<tr>{}</tr>".format("".join("<td>{}</td>".format(inline(c)) for c in r)) for r in body)))
        elif line.strip():
            para = []
            while i < len(lines) and lines[i].strip() and not re.match(r"#{1,6} |```|\s*([-*]|\d+\.) |\s*\|", lines[i]):
                para.append(lines[i].strip())
                i += 1
            if not para:  # nothing above took the line: take it as text, so the loop always moves on
                para, i = [line.strip()], i + 1
            out.append("<p>{}</p>".format(inline(" ".join(para))))
        else:
            i += 1
    return "".join(out)


def sections(md):
    """(text before the first "## ", [each "## " section]), code left alone."""
    parts, fenced = [[]], False
    for line in md.splitlines():
        if line.startswith("```"):
            fenced = not fenced
        if line.startswith("## ") and not fenced:
            parts.append([])
        parts[-1].append(line)
    joined = ["\n".join(p) for p in parts]
    return joined[0], joined[1:]


CSS = """:root{color-scheme:light}
*{box-sizing:border-box}
body{margin:0;padding:32px;font:16px/1.55 system-ui,sans-serif;color:#1c2430;background:#f4f6f8}
main{max-width:1800px;margin:0 auto}
section{margin-bottom:40px}
.options{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(440px,100%),1fr));gap:20px;align-items:start}
article,.design{background:#fff;border:1px solid #d5dbe3;border-radius:8px;padding:20px 24px;min-width:0}
h1{font-size:26px}h2{font-size:20px}h3{font-size:16px}h1,h2,h3,h4{line-height:1.25;margin:0 0 12px}
h3,h4{margin-top:20px}
pre{overflow:auto;background:#f4f6f8;border-radius:6px;padding:12px;font-size:13px}
pre.mermaid[data-processed]{background:none;padding:0;text-align:center}
table{border-collapse:collapse;width:100%;font-size:14px}
th,td{border:1px solid #d5dbe3;padding:6px 10px;text-align:left;vertical-align:top}
.status{color:#4d5968}
.broken{color:#a4161a;font-weight:600}"""


# Draws each diagram on its own, so a broken one shows its error and its text
# and the others still appear.
DRAW = """(async()=>{if(!window.mermaid)return;
mermaid.initialize({startOnLoad:false,securityLevel:'strict',suppressErrorRendering:true});
for(const el of document.querySelectorAll('pre.mermaid')){const text=el.textContent;
try{await mermaid.run({nodes:[el]})}catch(e){const p=document.createElement('p');p.className='broken';
p.textContent='This diagram cannot be drawn: '+String(e&&e.message||e).split('\\n')[0];
const c=document.createElement('pre');c.className='code';c.textContent=text;el.replaceWith(p,c)}}})()"""


def page(title, state, design, options):
    """A page of its own. Without a network the diagrams stay readable as
    text."""
    parts = []
    if design is not None:
        parts.append('<section><div class="design">{}</div></section>'.format(blocks(design)))
    if options is not None:
        intro, rest = sections(options)
        parts.append('<section>{}<div class="options">{}</div></section>'.format(
            blocks(intro), "".join("<article>{}</article>".format(blocks(s)) for s in rest)))
    return ('<!DOCTYPE html>\n<html><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width,initial-scale=1">'
            "<title>{0}</title><style>{1}</style></head><body><main>"
            '<p class="status">{0}: {2}</p>{3}</main>'
            '<script src="{4}" integrity="{5}" crossorigin="anonymous"></script>'
            "<script>{6}</script>"
            "</body></html>\n").format(html.escape(title), CSS, state, "".join(parts), mermaid.URL, mermaid.INTEGRITY, DRAW)


# ---- commands ----------------------------------------------------------

def queue_item(aqua, root, item_id):
    path, state = aqua.load_state(root)
    queue = ((state or {}).get("features") or {}).get("queue")
    for item in queue if isinstance(queue, list) else []:
        if isinstance(item, dict) and str(item.get("id")) == item_id:
            return path, state, item
    raise aqua.StateError("no item with id {} in features.queue".format(item_id))


def cmd_open(aqua, root, item_id, spec):
    _, _, item = queue_item(aqua, root, item_id)
    if str(item.get("size")).lower() != "large":
        raise aqua.StateError("{} is not a large feature; a small change has no architecture review".format(item_id))
    lpath, local = aqua.load_local(root)
    if local.get("technical") is False:
        raise aqua.StateError("the user of this clone is not technical; decide the architecture yourself and "
                              "say it in one plain line")
    full = os.path.realpath(os.path.join(root, spec))
    rel = os.path.relpath(full, os.path.realpath(root)).replace(os.sep, "/")
    if not rel.startswith("specs/") or not os.path.isdir(full):
        raise aqua.StateError("SPEC_DIR must be an existing folder under specs/")
    items = local.setdefault(KEY, {})
    old = items.get(item_id)
    if isinstance(old, dict) and old.get("spec") == rel:
        print("architecture: {} {}".format(item_id, status_of(root, local, item_id)))
        return
    items[item_id] = {"spec": rel}
    aqua.save_local(root, lpath, local)
    print("architecture: {} open; code waits for the user's approval of {}/{}".format(item_id, rel, DESIGN))


def entry_of(aqua, local, item_id):
    entry = (local.get(KEY) or {}).get(item_id)
    if not isinstance(entry, dict):
        raise aqua.StateError("no architecture review is open for {}".format(item_id))
    return entry


def report(files):
    """Print every diagram that cannot be drawn. Returns the exit code."""
    found, note = mermaid.check(files)
    for name, line, text in found:
        print("PROBLEM {}:{}: {}".format(name, line, text))
    if note:
        print("note: " + note)
    return 1 if found else 0


def page_folder(local_path):
    """Next to the local store in git's folder. Before `git init` that is the
    project itself, where a page would end up committed: use the temp folder."""
    folder = os.path.dirname(local_path)
    if os.path.basename(folder) == ".aqua":
        folder = tempfile.mkdtemp(prefix="aqua-")
    return os.path.join(folder, "architecture")


def cmd_view(aqua, root, item_id):
    lpath, local = aqua.load_local(root)
    folder = os.path.join(root, entry_of(aqua, local, item_id)["spec"])
    design, options = read_text(os.path.join(folder, DESIGN)), read_text(os.path.join(folder, OPTIONS))
    if design is None and options is None:
        raise aqua.StateError("neither {} nor {} exists yet".format(DESIGN, OPTIONS))
    out = os.path.join(page_folder(lpath),
                       re.sub(r"[^A-Za-z0-9_-]", "-", item_id) + ".html")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, "w", encoding="utf-8") as f:
        f.write(page(item_id, status_of(root, local, item_id), design, options))
    print(out)
    return report({n: t for n, t in ((DESIGN, design), (OPTIONS, options)) if t is not None})


def cmd_approve(aqua, root, item_id):
    path, state, item = queue_item(aqua, root, item_id)
    lpath, local = aqua.load_local(root)
    entry = entry_of(aqua, local, item_id)
    rel = entry["spec"] + "/" + DESIGN
    file = os.path.join(root, rel)
    text = read_text(file)
    if text is None:
        raise aqua.StateError("{} does not exist yet; pick an option first".format(rel))
    if not DIAGRAM.search(text.replace("\r\n", "\n")):
        raise aqua.StateError("{} has no mermaid diagram; there is nothing to approve yet".format(rel))
    broken, note = mermaid.check({rel: text})
    if broken:
        raise aqua.StateError("{} has a diagram that cannot be drawn, line {}: {}".format(rel, *broken[0][1:]))
    entry.update(approved=digest(file), date=datetime.date.today().isoformat())
    aqua.save_local(root, lpath, local)
    if not isinstance(item.get("steps"), dict):
        item["steps"] = {}
    item["steps"][STEP] = True
    aqua.write_json(path, aqua.ordered(state), private=False)
    print("approved: {} ({}). A later change to it needs a new approval.".format(rel, entry["approved"][:12]))
    if note:
        print("note: " + note)


def cmd_drop(aqua, root, item_id):
    path, state, item = queue_item(aqua, root, item_id)
    lpath, local = aqua.load_local(root)
    entry_of(aqua, local, item_id)
    del local[KEY][item_id]
    aqua.save_local(root, lpath, local)
    if not isinstance(item.get("steps"), dict):
        item["steps"] = {}
    item["steps"][STEP] = {"skipped": "the user dropped the architecture review"}
    aqua.write_json(path, aqua.ordered(state), private=False)
    print("dropped: {} goes on without an architecture review".format(item_id))


def main(argv):
    root = None
    if len(argv) >= 2 and argv[0] == "--root":
        root, argv = argv[1], argv[2:]
    if not argv or argv[0] in ("-h", "--help", "help"):
        print(__doc__.strip())
        return 0
    aqua = load("aqua_state", "aqua-state.py")
    root = aqua.find_root(root or os.getcwd())
    cmd, args = argv[0], argv[1:]
    try:
        if cmd == "open" and len(args) == 2:
            cmd_open(aqua, root, *args)
        elif cmd == "view" and len(args) == 1:
            return cmd_view(aqua, root, args[0])
        elif cmd == "status" and len(args) == 1:
            print(status_of(root, aqua.load_local(root)[1], args[0]))
        elif cmd == "approve" and len(args) == 1:
            cmd_approve(aqua, root, args[0])
        elif cmd == "drop" and len(args) == 1:
            cmd_drop(aqua, root, args[0])
        else:
            raise aqua.StateError("usage: open ID SPEC_DIR | view ID | status ID | approve ID | drop ID")
    except aqua.StateError as e:
        print("architecture: {}".format(e), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
