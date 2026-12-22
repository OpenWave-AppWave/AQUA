#!/usr/bin/env python3
"""AQUA's local dashboard: a page on 127.0.0.1 that shows a project's specs,
stack, stages and agents, and runs Claude Code in it.

    dashboard.py [PROJECT] [--port N] [--no-open]

Prints the URL, with a token that every API call must carry. It listens on
127.0.0.1 only and answers only to Host 127.0.0.1 or localhost, so another
site in the browser cannot reach it. Standard library only.
"""

import argparse
import glob
import hmac
import json
import os
import re
import secrets
import subprocess
import sys
import threading
import time
import uuid
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

sys.dont_write_bytecode = True

HERE = os.path.dirname(os.path.abspath(__file__))
TOKEN = secrets.token_urlsafe(24)
MODES = {"plan", "manual", "acceptEdits", "auto", "dontAsk", "bypassPermissions"}
NAME = re.compile(r"^[a-z0-9][a-z0-9-]{0,63}$")
SESSION = re.compile(r"^[0-9a-fA-F-]{36}$")
RUNS = {}  # ponytail: in-memory, runs are gone when the server stops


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


def project(path):
    """Everything the page shows about one project, read fresh each time."""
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
    return {"path": path, "state": state, "specs": specs, "agents": agents,
            "claudeMd": read(os.path.join(path, "CLAUDE.md"))}


def save_agent(path, name, text):
    if not NAME.match(name or ""):
        raise ValueError("agent name: lowercase letters, digits and dashes")
    folder = os.path.join(project_dir(path), ".claude", "agents")
    file = os.path.join(folder, name + ".md")
    if not text:
        if os.path.exists(file):
            os.remove(file)
        return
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
    files = sorted(glob.glob(os.path.join(chats_dir(path), "*.jsonl")), key=os.path.getmtime, reverse=True)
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
            events.append({"type": e["type"], "message": e.get("message") or {}})
    return {"events": events, "next": max(0, start) + len(data)}


def start_run(body):
    path = os.path.realpath(os.path.expanduser(body.get("path") or ""))
    if body.get("create"):
        os.makedirs(path, exist_ok=True)
    path = project_dir(path)
    prompt = (body.get("prompt") or "").strip()
    if not prompt:
        raise ValueError("empty prompt")
    mode = body.get("mode") or "acceptEdits"
    if mode not in MODES:
        raise ValueError("unknown permission mode")
    # stream-json both ways: permission requests and AQUA's questions come out as
    # control requests, and the user's answers from the page go back in on stdin.
    cmd = ["claude", "-p", "--input-format", "stream-json", "--output-format", "stream-json", "--verbose",
           "--include-partial-messages", "--permission-prompt-tool", "stdio", "--permission-mode", mode]
    if body.get("resume"):
        if not SESSION.match(body["resume"]):
            raise ValueError("bad session id")
        cmd += ["--resume", body["resume"]]
    if body.get("agent"):
        if not NAME.match(body["agent"]):
            raise ValueError("bad agent name")
        cmd += ["--agent", body["agent"]]
    # The prompt goes in on stdin, so it can never be read as a flag.
    proc = subprocess.Popen(cmd, cwd=path, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, text=True, bufsize=1)
    run = {"id": uuid.uuid4().hex[:12], "path": path, "prompt": prompt, "mode": mode,
           "agent": body.get("agent") or "", "session": body.get("resume") or "",
           "status": "running", "started": time.time(), "lines": [], "proc": proc,
           "pending": {}, "lock": threading.Lock()}
    RUNS[run["id"]] = run

    def pump():
        write(run, {"type": "user", "message": {"role": "user", "content": prompt}})
        for line in proc.stdout:
            line = line.rstrip("\n")
            run["lines"].append(line)
            try:
                event = json.loads(line)
            except ValueError:
                continue
            if event.get("session_id"):
                run["session"] = event["session_id"]
            request = event.get("request") or {}
            if event.get("type") == "control_request" and request.get("subtype") == "can_use_tool":
                run["pending"][event["request_id"]] = request
            elif event.get("type") == "result":
                with run["lock"]:
                    proc.stdin.close()  # the turn is over: let claude exit
        proc.wait()
        if run["status"] == "running":
            run["status"] = "done" if proc.returncode == 0 else "failed (%d)" % proc.returncode

    threading.Thread(target=pump, daemon=True).start()
    return run


def write(run, message):
    with run["lock"]:
        if not run["proc"].stdin.closed:
            run["proc"].stdin.write(json.dumps(message) + "\n")
            run["proc"].stdin.flush()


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
    else:
        reply = {"behavior": "deny", "message": body.get("message") or "The user denied this in the AQUA dashboard."}
    write(run, {"type": "control_response",
                "response": {"subtype": "success", "request_id": body["request_id"], "response": reply}})
    # Recorded in the run's output, so a page that opens the run later sees it answered.
    run["lines"].append(json.dumps({"type": "control_answered", "request_id": body["request_id"],
                                    "behavior": reply["behavior"], "answers": body.get("answers") or {}}))


def public(run):
    out = {k: v for k, v in run.items() if k not in ("lines", "proc", "pending", "lock")}
    out["waiting"] = len(run["pending"])
    return out


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def guard(self, api=True):
        port = self.server.server_address[1]
        if self.headers.get("Host") not in ("127.0.0.1:%d" % port, "localhost:%d" % port):
            self.send(403, {"error": "host"})
            return False
        if api:
            token = self.headers.get("X-Aqua-Token") or self.query.get("t", [""])[0]
            if not hmac.compare_digest(token, TOKEN):
                self.send(403, {"error": "token"})
                return False
        return True

    def send(self, code, data, kind="application/json"):
        body = data if isinstance(data, bytes) else json.dumps(data).encode()
        self.send_response(code)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        url = urlparse(self.path)
        self.query = parse_qs(url.query)
        if url.path == "/":
            if self.guard(api=False):
                with open(os.path.join(HERE, "dashboard.html"), "rb") as f:
                    self.send(200, f.read(), "text/html; charset=utf-8")
            return
        if not self.guard():
            return
        try:
            if url.path == "/api/project":
                return self.send(200, project(self.query.get("path", [""])[0] or self.server.start))
            if url.path == "/api/dirs":
                return self.send(200, dirs(self.query.get("path", [""])[0]))
            if url.path == "/api/chats":
                return self.send(200, chats(self.query.get("path", [""])[0] or self.server.start))
            if url.path == "/api/chat":
                return self.send(200, chat(self.query.get("path", [""])[0] or self.server.start,
                                           self.query.get("id", [""])[0], int(self.query.get("from", ["0"])[0])))
            if url.path == "/api/runs":
                return self.send(200, [public(r) for r in RUNS.values()])
            if url.path == "/api/stream":
                return self.stream(RUNS.get(self.query.get("id", [""])[0]))
        except (ValueError, OSError) as e:
            return self.send(400, {"error": str(e)})
        self.send(404, {"error": "not found"})

    def do_POST(self):
        url = urlparse(self.path)
        self.query = parse_qs(url.query)
        if not self.guard():
            return
        try:
            body = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")
            if url.path == "/api/run":
                return self.send(200, public(start_run(body)))
            if url.path == "/api/answer":
                answer(body)
                return self.send(200, {"ok": True})
            if url.path == "/api/stop":
                run = RUNS.get(body.get("id"))
                if run and run["status"] == "running":
                    run["status"] = "stopped"
                    run["proc"].terminate()
                return self.send(200, {"ok": True})
            if url.path == "/api/agent":
                save_agent(body.get("path"), body.get("name"), body.get("text"))
                return self.send(200, {"ok": True})
        except (ValueError, OSError) as e:
            return self.send(400, {"error": str(e)})
        self.send(404, {"error": "not found"})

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


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("project", nargs="?", default=os.getcwd())
    ap.add_argument("--port", type=int, default=4317)
    ap.add_argument("--no-open", action="store_true")
    a = ap.parse_args()
    server = ThreadingHTTPServer(("127.0.0.1", a.port), Handler)
    server.daemon_threads = True
    server.start = os.path.realpath(a.project)
    url = "http://127.0.0.1:%d/?t=%s" % (server.server_address[1], TOKEN)
    print("AQUA dashboard: " + url, flush=True)
    if not a.no_open:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        for run in RUNS.values():
            if run["status"] == "running":
                run["proc"].terminate()


if __name__ == "__main__":
    main()
