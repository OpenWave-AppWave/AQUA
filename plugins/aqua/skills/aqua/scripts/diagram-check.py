#!/usr/bin/env python3
"""Checks that the mermaid diagrams in Markdown files can be drawn.

Usage: python3 diagram-check.py FILE...
       python3 diagram-check.py fetch

Prints one line per broken diagram: file, line, what is wrong. Exit 1 when
there is one. map.py and architecture.py run the same check.

It parses each diagram with the Mermaid library itself, at the pinned version
the diagram pages use, in Node. A check never downloads anything: `fetch` gets
the library once from jsDelivr to ~/.cache/aqua (or $XDG_CACHE_HOME/aqua),
and AQUA runs it only after the user's yes. The hash is checked before every
use. No diagram leaves the machine. Without Node or the library a check falls
back to a few rules of its own for flowcharts, and says it was partial.
AQUA_MERMAID=off asks for the fallback.

Python 3 standard library only.
"""

import json
import os
import re
import shutil
import subprocess
import sys

# commit-guard.py loads this file on edits: what only a check or a download
# needs is imported where it is used.

HERE = os.path.dirname(os.path.abspath(__file__))
# Pinned: bump the release and its hash together.
VERSION = "13.0.0"
URL = "https://cdn.jsdelivr.net/npm/mermaid@{}/dist/mermaid.min.js".format(VERSION)
INTEGRITY = "sha384-TxQHtmX41zT7+Usuq2Lc2q3Scx8O5jnvSSzQp9Gc4i6ikEsihcZ8gi3eLehP3b5F"
FALLBACK = ("partial check: only simple rules for flowcharts ran, not Mermaid itself ({}); open the page to be sure "
            "the diagrams draw")


def diagrams(text):
    """[(line number of the first line, diagram)] in a Markdown text."""
    out, start, body = [], None, []
    for n, line in enumerate(text.replace("\r\n", "\n").split("\n"), 1):
        if start is None and re.match(r"\s*```+\s*mermaid\s*$", line):
            start, body = n + 1, []
        elif start is not None and re.match(r"\s*```+\s*$", line):
            out.append((start, "\n".join(body)))
            start = None
        elif start is not None:
            body.append(line)
    if start is not None:
        out.append((start, None))  # the fence is never closed
    return out


def genuine(data):
    import base64
    import hashlib
    return "sha384-" + base64.b64encode(hashlib.sha384(data).digest()).decode() == INTEGRITY


def cache_path():
    return os.path.join(os.environ.get("XDG_CACHE_HOME") or os.path.expanduser("~/.cache"), "aqua",
                        "mermaid-{}.min.js".format(VERSION))


def cached():
    """The path of the verified library, when this machine has it, else None.
    Never touches the network."""
    try:
        with open(cache_path(), "rb") as f:
            data = f.read()
    except OSError:
        return None
    return cache_path() if genuine(data) else None


def download():
    """(path of the verified library, None) or (None, why there is none)."""
    if cached():
        return cache_path(), None
    import tempfile
    import urllib.request
    data = b""
    if shutil.which("curl"):
        try:
            data = subprocess.run(["curl", "-fsSL", "--proto", "=https", "--max-time", "40", URL], capture_output=True,
                                  timeout=60).stdout
        except (OSError, subprocess.TimeoutExpired):
            pass
    if not data:
        try:
            with urllib.request.urlopen(URL, timeout=40) as r:
                data = r.read()
        except (OSError, ValueError):
            return None, "the library could not be downloaded"
    if not genuine(data):
        return None, "the downloaded library does not match its hash"
    path = cache_path()
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=os.path.dirname(path))
        with os.fdopen(fd, "wb") as f:
            f.write(data)
        os.replace(tmp, path)
    except OSError:
        return None, "the library could not be saved"
    return path, None


def fetch():
    """Download the pinned library, check its hash and return its path, or
    None. Only after the user's yes."""
    return download()[0]


def library():
    """(path for a check, None) or (None, why Mermaid cannot run)."""
    if os.environ.get("AQUA_MERMAID") == "off":
        return None, "switched off"
    if not shutil.which("node"):
        return None, "Node is not installed"
    path = cached()
    if not path:
        return None, "the library is not downloaded; with the user's yes, `diagram-check.py fetch` gets it"
    return path, None


SHAPES = (("(", ")"), ("[", "]"), ("/", "/"), ("\\", "\\"), ("/", "\\"), ("\\", "/"))


def simple_rules(text):
    """The common mistakes in a flowchart, or None. Other diagram types are
    not looked at."""
    lines = text.split("\n")
    head = next((x.strip() for x in lines if x.strip() and not x.strip().startswith("%%")), "")
    if not re.match(r"(flowchart|graph)\b", head):
        return None
    for n, line in enumerate(lines, 1):
        if re.match(r"\s*(%%|classDef|class|style|linkStyle|click|subgraph|flowchart|graph)\b|\s*%%", line):
            continue
        bare = re.sub(r'"[^"]*"', "\0", line)  # a quoted text is one mark
        if '"' in bare:
            return "line {}: a quote inside a label; quote the whole label and write inner ones as #quot;".format(n)
        labels = re.findall(r"\w\[(.*?)\](?=\s*(?:$|-|=|<|&|;|:::|~|\.))", bare) + re.findall(r"\|([^|]*)\|", bare)
        for label in labels:
            if len(label) > 1 and (label[0], label[-1]) in SHAPES:
                label = label[1:-1]
            if "\0" in label and label.strip() != "\0":
                return "line {}: a quote inside a label; quote the whole label and write inner ones as #quot;".format(n)
            if re.search(r"[()\[\]{}]", label) or label.startswith("/"):
                return "line {}: put the label in quotes: \"{}\"".format(n, label)
        if re.search(r"(^|[>&\-|]\s*)end\s*(\[|\(|\{|-|=|$)", bare) and bare.strip() != "end":
            return "line {}: `end` is a keyword; name the node something else".format(n)
    return None


def check(files):
    """files: {name: Markdown text}. Returns ([(name, line, message)], note);
    the note says why Mermaid itself did not check them, or is None."""
    found, todo = [], []
    for name, text in files.items():
        for line, body in diagrams(text):
            if body is None:
                found.append((name, line - 1, "the ```mermaid block is never closed"))
            elif not body.strip():
                found.append((name, line, "the diagram is empty"))
            else:
                todo.append((name, line, body))
    if not todo:
        return found, None
    path, why = library()
    results = None
    if path:
        try:
            r = subprocess.run(["node", os.path.join(HERE, "diagram-check.cjs"), path], capture_output=True, text=True,
                               encoding="utf-8", timeout=60, input=json.dumps([b for _, _, b in todo]))
            results = json.loads(r.stdout)
        except (OSError, ValueError, subprocess.TimeoutExpired):
            why = "Mermaid did not run in this Node"
    if not isinstance(results, list) or len(results) != len(todo):
        results, why = [simple_rules(b) for _, _, b in todo], why or "Mermaid did not run in this Node"
    else:
        why = None
    for (name, start, _), message in zip(todo, results):
        if message:
            m = re.search(r"\bline (\d+)", message)
            text = re.sub(r"^(Error )?(at )?line \d+(, column \d+)?: ", "", message.split("\n")[0]).strip()
            found.append((name, start + (int(m.group(1)) - 1 if m else 0), text))
    return found, FALLBACK.format(why) if why else None


def main(argv):
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__.strip())
        return 0
    if argv == ["fetch"]:
        path, why = download()
        print(path or "diagram-check: " + why, file=sys.stdout if path else sys.stderr)
        return 0 if path else 1
    files = {}
    for path in argv:
        try:
            with open(path, encoding="utf-8", errors="replace") as f:
                files[path] = f.read()
        except OSError as e:
            print("diagram-check: {}".format(e), file=sys.stderr)
            return 1
    found, note = check(files)
    for name, line, text in found:
        print("PROBLEM {}:{}: {}".format(name, line, text))
    if note:
        print("note: " + note)
    print("{} problem(s)".format(len(found)) if found else "ok")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
