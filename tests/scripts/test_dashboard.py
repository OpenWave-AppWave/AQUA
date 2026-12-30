"""Tests for plugins/aqua/skills/aqua-dashboard/scripts/dashboard.py: the sign-in
and Host guard, reading a project, agent files, and a run streamed from a stub
`claude`."""

import base64
import importlib.util
import io
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.parse
import urllib.request

sys.dont_write_bytecode = True
os.environ["AQUA_MERMAID"] = "off"  # no download; test_diagram_check.py covers Mermaid itself
os.environ.pop("CLAUDECODE", None)  # these tests stand for the user, not for an agent

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SCRIPT = os.path.join(ROOT, "plugins", "aqua", "skills", "aqua-dashboard", "scripts", "dashboard.py")
SID = "22222222-2222-2222-2222-222222222222"
# Speaks stream-json both ways, like `claude -p --input-format stream-json`: reads
# the prompt, asks one question, waits for the page's answer, then reports both.
STUB = """#!/bin/sh
read -r first
echo '{"type":"system","subtype":"init","session_id":"00000000-0000-0000-0000-000000000001"}'
echo '{"type":"control_request","request_id":"r1","request":{"subtype":"can_use_tool","tool_name":"AskUserQuestion","permission_suggestions":[{"type":"addRules"}],"input":{"questions":[{"question":"Color?","options":[{"label":"Red"}]}]}}}'
read -r reply
printf '%s\\n' "{\\"type\\":\\"result\\",\\"args\\":\\"$*\\",\\"first\\":$first,\\"reply\\":$reply}"
"""


FLOW = """---
status: {}
{}---
# Client books a visit

## Process

```mermaid
flowchart TD
  pick["Pick a time"] --> save["Save"]
```

## Screens

None.

## Data

None.

## Rules

- R1 [{}] One booking per hour.

## Code

- Save: `src/booking.js#book`
"""


def sign_in(proc):
    """What the browser does with a server started with --no-open: (the
    address, the sign-in file, the headers of a signed-in page)."""
    base = proc.stdout.readline().split(": ", 1)[1].strip().rstrip("/")
    file = proc.stdout.readline().rsplit(": ", 1)[1].strip()
    with open(file, encoding="utf-8") as f:
        url = re.search(r'url=([^"]+)', f.read()).group(1)
    with urllib.request.urlopen(url, timeout=10) as r:
        cookie = r.headers["Set-Cookie"].split(";")[0]
        key = re.search(r'aquaKey="([^"]+)"', r.read().decode()).group(1)
    return base, file, url, {"Cookie": cookie, "X-Aqua-Key": key}


def product_script(name):
    return os.path.join(ROOT, "plugins", "aqua", "skills", "aqua", "scripts", name)


class Dashboard(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.cache = tempfile.TemporaryDirectory()
        cls.dir = os.path.realpath(cls.tmp.name)
        files = {
            ".aqua/state.json": json.dumps({"version": 2, "stack": {"status": "final", "items": {"language": "Python"}}}),
            "specs/001-login/spec.md": "# Login\n",
            "specs/001-login/tasks.md": "- [ ] T001\n",
            ".claude/agents/reviewer.md": "---\nname: reviewer\n---\n",
            "bin/claude": STUB,
            "src/booking.js": "function book() {}\n",
            "docs/architecture/system.md": "# System\n\n```mermaid\nflowchart LR\n  a --> b\n```\n",
            "docs/architecture/flows/booking.md": FLOW.format("live", "code:\n  - src/booking.js\n", "confirmed"),
        }
        for rel, text in files.items():
            path = os.path.join(cls.dir, rel)
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w") as f:
                f.write(text)
        os.chmod(os.path.join(cls.dir, "bin/claude"), 0o755)
        for args in (["init", "-q", "-b", "main"], ["add", "-A"], ["-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "x"]):
            subprocess.run(["git", "-C", cls.dir] + args, check=True)
        chats = cls.chats = os.path.join(cls.dir, "home", "projects", re.sub(r"[^A-Za-z0-9]", "-", cls.dir))
        os.makedirs(chats)
        with open(os.path.join(cls.dir, "home", ".claude.json"), "w") as f:
            json.dump({"projects": {cls.dir: {"hasTrustDialogAccepted": True}}}, f)
        with open(os.path.join(chats, SID + ".jsonl"), "w") as f:
            f.write("\n".join(json.dumps(e) for e in [
                {"type": "user", "message": {"role": "user", "content": "add login"}},
                {"type": "user", "isMeta": True, "message": {"role": "user", "content": "skill text"}},
                {"type": "assistant", "message": {"content": [{"type": "text", "text": "Done."}]}},
                {"type": "ai-title", "aiTitle": "Login feature", "sessionId": SID},
            ]) + "\nnot json\n")
        env = dict(os.environ, PATH=os.path.join(cls.dir, "bin") + os.pathsep + os.environ["PATH"],
                   CLAUDE_CODE_SESSION_ID="1", SHELL="/bin/sh", CLAUDE_CONFIG_DIR=os.path.join(cls.dir, "home"), XDG_CACHE_HOME=cls.cache.name)
        cls.proc = subprocess.Popen([sys.executable, "-B", SCRIPT, cls.dir, "--port", "0", "--no-open"],
                                    stdout=subprocess.PIPE, text=True, env=env,
                                    # As after `aqua . &`: a shell starts background programs with Ctrl+C ignored.
                                    preexec_fn=lambda: signal.signal(signal.SIGINT, signal.SIG_IGN))
        cls.env = env
        cls.base, cls.file, cls.login, cls.signed = sign_in(cls.proc)

    @classmethod
    def tearDownClass(cls):
        cls.proc.terminate()
        cls.proc.wait()
        cls.proc.stdout.close()
        cls.tmp.cleanup()
        cls.cache.cleanup()

    def call(self, path, body=None, token=True, host=None):
        req = urllib.request.Request(self.base + path, data=json.dumps(body).encode() if body is not None else None)
        for name, value in self.signed.items() if token else ():
            req.add_header(name, value)
        if host:
            req.add_header("Host", host)
        try:
            with urllib.request.urlopen(req, timeout=10) as r:
                return r.status, r.read().decode()
        except urllib.error.HTTPError as e:
            with e:
                return e.code, e.read().decode()

    def test_guard(self):
        self.assertEqual(self.call("/api/project", token=False)[0], 403)
        self.assertEqual(self.call("/api/project", host="evil.example:80")[0], 403)
        self.assertEqual(self.call("/", token=False)[0], 200)

    def test_project(self):
        code, body = self.call("/api/project")
        data = json.loads(body)
        self.assertEqual(code, 200)
        self.assertEqual(data["state"]["stack"]["items"]["language"], "Python")
        self.assertEqual(data["specs"][0]["id"], "001-login")
        self.assertEqual(sorted(data["specs"][0]["files"]), ["spec.md", "tasks.md"])
        self.assertEqual(data["agents"][0]["name"], "reviewer")

    def test_a_page_that_is_up_to_date_gets_no_files(self):
        first = json.loads(self.call("/api/project")[1])
        again = "/api/project?seen=" + first["stamp"]
        self.assertEqual(json.loads(self.call(again)[1]), {"same": True})
        tasks = os.path.join(self.dir, "specs", "001-login", "tasks.md")
        with open(tasks) as f:
            text = f.read()
        def restore():
            with open(tasks, "w") as f:
                f.write(text)
        self.addCleanup(restore)
        with open(tasks, "a") as f:
            f.write("\n- [x] T099 new\n")
        now = json.loads(self.call(again)[1])
        self.assertIn("T099", now["specs"][0]["files"]["tasks.md"])
        self.assertNotEqual(now["stamp"], first["stamp"])

    def test_dirs(self):
        listed = json.loads(self.call("/api/dirs?path=" + self.dir)[1])
        self.assertEqual(listed["path"], self.dir)
        self.assertEqual(listed["parent"], os.path.dirname(self.dir))
        names = {d["name"]: d["aqua"] for d in listed["dirs"]}
        self.assertNotIn(".aqua", names)  # hidden folders are left out
        self.assertEqual(names["specs"], False)
        inside = json.loads(self.call("/api/dirs?path=" + os.path.dirname(self.dir))[1])
        self.assertTrue([d for d in inside["dirs"] if d["name"] == os.path.basename(self.dir)][0]["aqua"])
        self.assertEqual(self.call("/api/dirs?path=/no/such/folder")[0], 400)

    def test_agents(self):
        self.assertEqual(self.call("/api/agent", {"path": self.dir, "name": "../x", "text": "x"})[0], 400)
        self.assertEqual(self.call("/api/agent", {"path": self.dir, "name": "tester", "text": "hi"})[0], 200)
        self.assertTrue(os.path.exists(os.path.join(self.dir, ".claude/agents/tester.md")))
        self.assertEqual(self.call("/api/agent", {"path": self.dir, "name": "tester", "text": "  "})[0], 400)  # no delete
        self.assertEqual(self.call("/api/agent", {"path": self.dir, "name": "tester", "delete": True})[0], 200)
        self.assertFalse(os.path.exists(os.path.join(self.dir, ".claude/agents/tester.md")))

    def test_chats(self):
        listed = json.loads(self.call("/api/chats")[1])
        self.assertEqual([(c["id"], c["title"]) for c in listed], [(SID, "Login feature")])
        first = json.loads(self.call("/api/chat?id=" + SID)[1])
        self.assertEqual([e["type"] for e in first["events"]], ["user", "assistant"])  # meta and titles left out
        self.assertEqual(self.call("/api/chat?id=../../x")[0], 400)
        with open(os.path.join(self.chats, "agent-1.jsonl"), "w") as f:  # a subagent's own file is no chat
            f.write("{}\n")
        self.assertEqual(len(json.loads(self.call("/api/chats")[1])), 1)
        # A chat running elsewhere grows: reading from `next` gives only what is new,
        # and a line still being written waits for its newline.
        with open(os.path.join(self.chats, SID + ".jsonl"), "a") as f:
            f.write(json.dumps({"type": "assistant", "message": {"content": [{"type": "text", "text": "More."}]}}) + "\n{\"type\": \"us")
        more = json.loads(self.call("/api/chat?id=%s&from=%d" % (SID, first["next"]))[1])
        self.assertEqual([e["message"]["content"][0]["text"] for e in more["events"]], ["More."])
        again = json.loads(self.call("/api/chat?id=%s&from=%d" % (SID, more["next"]))[1])
        self.assertEqual(again["events"], [])

    def test_run(self):
        for bad in ({"mode": "yolo"}, {"mode": "auto"}, {"mode": "dontAsk"}, {"mode": "bypassPermissions"},
                    {"model": "--help"}, {"model": "a b"}, {"effort": "huge"}):
            self.assertEqual(self.call("/api/run", dict({"path": self.dir, "prompt": "x"}, **bad))[0], 400, bad)
        code, body = self.call("/api/run", {"path": self.dir, "prompt": "--help", "agent": "reviewer", "model": "opus",
                                           "effort": "high"})
        self.assertEqual(code, 200)
        rid = json.loads(body)["id"]
        for _ in range(50):  # until the question is waiting for the user
            run = [r for r in json.loads(self.call("/api/runs")[1]) if r["id"] == rid][0]
            if run["waiting"]:
                break
            time.sleep(0.1)
        self.assertEqual(run["waiting"], 1)
        self.assertEqual(self.call("/api/answer", {"id": rid, "request_id": "nope", "behavior": "allow"})[0], 400)
        self.assertEqual(self.call("/api/answer", {"id": rid, "request_id": "r1", "behavior": "allow",
                                                   "answers": {"Color?": "Red"}})[0], 200)
        _, stream = self.call("/api/stream?id=" + rid)
        result = json.loads(re.findall(r"^data: (\{.*\})$", stream, re.M)[-1])
        self.assertEqual(result["first"]["message"]["content"], "--help")  # on stdin, never a flag
        self.assertIn("--agent reviewer", result["args"])
        self.assertIn("--model opus --effort high", result["args"])
        reply = result["reply"]["response"]
        self.assertEqual(reply["request_id"], "r1")
        self.assertEqual(reply["response"]["updatedInput"]["answers"], {"Color?": "Red"})
        self.assertIn('"type": "control_answered"', stream)  # so a page opened later sees it answered
        self.assertIn("event: end\ndata: done", stream)
        self.assertEqual(run["session"], "00000000-0000-0000-0000-000000000001")

    def test_terminal(self):
        self.assertEqual(self.call("/api/term/open", {"path": self.dir}, token=False)[0], 403)
        self.assertEqual(self.call("/api/term/open", {"path": self.dir + "/nope"})[0], 400)
        tid = json.loads(self.call("/api/term/open", {"path": self.dir, "cols": 90, "rows": 20})[1])["id"]
        listed = "/api/term/list?path=" + urllib.parse.quote(self.dir)
        self.assertEqual([t["id"] for t in json.loads(self.call(listed)[1])], [tid])
        self.assertEqual(json.loads(self.call("/api/term/list?path=/")[1]), [])  # each project has its own
        got = []

        def follow():
            url = self.base + "/api/term/stream?from=0&id=" + tid
            with urllib.request.urlopen(urllib.request.Request(url, headers={"Cookie": self.signed["Cookie"]}), timeout=20) as r:
                for line in r:
                    got.append(line.decode())

        def shown():
            data = re.findall(r"^id: \d+\ndata: (.*)$", "".join(got), re.M)
            return b"".join(base64.b64decode(x) for x in data).decode(errors="replace").replace("\r", "")

        def output(line):  # a line the program printed, not the echo of what was typed; a prompt may stand before it
            return r"(?m)^(.*[$#%] )?" + line + "$"
        reader = threading.Thread(target=follow, daemon=True)
        reader.start()

        def type_in(text):
            self.assertEqual(self.call("/api/term/input", {"id": tid, "text": text})[0], 200)
        self.assertEqual(self.call("/api/term/resize", {"id": tid, "cols": 77, "rows": 33})[0], 200)
        type_in("echo at=$(pwd -P) żółć nested=[$CLAUDE_CODE_SESSION_ID]; stty size; test -t 0 && echo real\n")
        type_in("echo asleep; sleep 60\n")
        until = time.time() + 15
        while not re.search(output("asleep"), shown()) and time.time() < until:  # a busy machine starts a shell slowly
            time.sleep(0.05)
        time.sleep(0.5)
        type_in("\x03")  # Ctrl+C reaches the program, not the dashboard
        type_in("echo went on\nexit\n")
        reader.join(15)
        self.assertFalse(reader.is_alive())
        text = shown()
        for part in ("at=" + os.path.realpath(self.dir) + " żółć nested=[]", "33 77"):
            self.assertIn(part, text)
        for line in ("real", "went on"):
            self.assertRegex(text, output(line))
        self.assertIn("event: ready", "".join(got))
        self.assertTrue("".join(got).endswith("event: end\ndata: 1\n\n"))
        self.assertEqual(json.loads(self.call(listed)[1]), [])
        self.assertEqual(self.call("/api/term/input", {"id": tid, "text": "x"})[0], 400)

    def test_attached_files(self):
        def attach(name, data=b"\x89PNG\x00", token=True):
            url = self.base + "/api/attach?path=" + urllib.parse.quote(self.dir) + "&name=" + urllib.parse.quote(name)
            req = urllib.request.Request(url, data=data, headers=self.signed if token else {})
            try:
                with urllib.request.urlopen(req, timeout=10) as r:
                    return r.status, json.loads(r.read())
            except urllib.error.HTTPError as e:
                return e.code, json.loads(e.read())
        self.assertEqual(attach("a.png", token=False)[0], 403)
        first, again = attach("notatki żółte.png")[1], attach("notatki żółte.png", b"other")[1]
        with open(first["path"], "rb") as f:
            self.assertEqual(f.read(), b"\x89PNG\x00")
        self.assertNotEqual(first["path"], again["path"])
        self.assertFalse(first["path"].startswith(self.dir))  # never in a commit
        sly = attach("../../x\n- /etc/passwd")[1]
        self.assertEqual(sly["name"], "passwd")
        self.assertEqual(attach("..")[1]["name"], "file")
        for bad in ("/etc/passwd", first["path"] + "/../../../../x", first["path"] + "x", 5):
            self.assertEqual(self.call("/api/run", {"path": self.dir, "prompt": "x", "files": [bad]})[0], 400, bad)
        code, body = self.call("/api/run", {"path": self.dir, "prompt": "", "files": [first["path"]]})
        self.assertEqual(code, 200)
        run = json.loads(body)
        self.assertIn("Attached files, read them first:\n- " + first["path"], run["prompt"])
        time.sleep(0.5)
        self.assertEqual(self.call("/api/answer", {"id": run["id"], "request_id": "r1", "behavior": "deny"})[0], 200)
        result = json.loads(re.findall(r"^data: (\{.*\})$", self.call("/api/stream?id=" + run["id"])[1], re.M)[-1])
        self.assertIn("--add-dir " + os.path.dirname(os.path.dirname(first["path"])), result["args"])

    def test_map(self):
        def booking(data):
            return [d for d in json.loads(data)["docs"] if d["name"] == "booking"][0]

        flow = booking(self.call("/api/map")[1])
        self.assertEqual((flow["status"], flow["before"], flow["approval"], flow["problems"], flow["behind"]),
                         ("live", None, "none", [], []))
        self.assertEqual(self.call("/api/map", token=False)[0], 403)
        # A design that changes: what it was, the approval, and the end of it with the next edit.
        text = FLOW.format("changing", "feature: hours\ncode:\n  - src/booking.js\n", "planned").replace("One booking", "Two bookings")
        body = {"path": self.dir, "name": "booking", "hash": flow["hash"], "text": text}
        self.assertEqual(self.call("/api/map/save", body, token=False)[0], 403)
        code, data = self.call("/api/map/save", body)
        self.assertEqual(code, 200, data)
        new = booking(data)
        self.assertIn("One booking", new["before"])
        code, data = self.call("/api/map/save", body)  # from the version that is gone
        self.assertEqual(code, 400)
        self.assertIn("changed since", data)
        ask = {"path": self.dir, "name": "booking", "hash": flow["hash"]}
        self.assertEqual(self.call("/api/map/approve", ask)[0], 400)
        code, data = self.call("/api/map/approve", dict(ask, hash=new["hash"]))
        self.assertEqual((code, booking(data)["approval"]), (200, "approved"))
        broken = text.replace("[\"Save\"]", "[Save (now)]")
        code, data = self.call("/api/map/save", dict(ask, hash=new["hash"], text=broken))
        self.assertEqual(booking(data)["approval"], "changed")
        code, data = self.call("/api/map/approve", dict(ask, hash=booking(data)["hash"]))
        self.assertEqual(code, 400)
        self.assertIn("cannot be drawn", data)
        # Built and changed again later: the old approval no longer says anything.
        built = FLOW.format("live", "code:\n  - src/booking.js\n", "confirmed").replace("One booking", "Three bookings")
        code, data = self.call("/api/map/save", dict(ask, hash=booking(self.call("/api/map")[1])["hash"], text=built))
        self.assertEqual(booking(data)["approval"], "none")
        for name in ("nope", "../../src/booking", None):
            self.assertEqual(self.call("/api/map/save", dict(body, name=name))[0], 400)

    def test_work(self):
        """In a project of its own: the shared one has runs that write to it."""
        with tempfile.TemporaryDirectory() as tmp:
            root = os.path.realpath(tmp)

            def put(rel, text):
                os.makedirs(os.path.dirname(os.path.join(root, rel)), exist_ok=True)
                with open(os.path.join(root, rel), "w") as f:
                    f.write(text)

            def git(*args):
                return subprocess.run(["git", "-C", root, "-c", "user.name=t", "-c", "user.email=t@t"] + list(args),
                                      check=True, capture_output=True, text=True).stdout.strip()

            def work():
                return json.loads(self.call("/api/work?path=" + root)[1])

            self.assertEqual(work()["files"], [])  # no git, no state, no map
            flow = "docs/architecture/flows/{}.md"
            put(flow.format("booking"), FLOW.format("changing", "feature: pay\ncode:\n  - src/booking.js\n", "confirmed"))
            put(flow.format("cancel"), FLOW.format("live", "code:\n  - src/cancel.js\n", "confirmed"))
            put("docs/architecture/system.md", "# System\n\n```mermaid\nflowchart LR\n  a --> b\n```\n")
            put("src/booking.js", "function book() {}\n")
            put("src/cancel.js", "function book() {}\n")
            git("init", "-q", "-b", "main")
            git("add", "-A")
            git("commit", "-qm", "x")
            item = {"id": "pay", "title": "Pay", "size": "large", "branch": "main", "base": git("rev-parse", "HEAD"),
                    "spec": "specs/001-pay", "steps": {"research": True}}
            put(".aqua/state.json", json.dumps({"version": 2, "features": {"queue": [item]}}))
            put("src/booking.js", "function book() {}\nfunction pay() {}\n")
            git("commit", "-qam", "wip")  # committed work of the feature counts too
            put("src/cancel.js", "")
            put("src/new.js", "a\nb\n")
            shown = work()
            self.assertEqual((shown["item"]["id"], shown["item"]["steps"], shown["scope"]), ("pay", {"research": True}, ["booking"]))
            files = {f["path"]: (f["status"], f["added"], f["removed"], f["flows"], f["outside"], f["unmapped"])
                     for f in shown["files"]}
            self.assertEqual(files["src/booking.js"], ("M", 1, 0, ["booking"], False, False))
            self.assertEqual(files["src/cancel.js"], ("M", 0, 1, ["cancel"], True, False))
            self.assertEqual(files["src/new.js"], ("A", 2, 0, [], False, True))

            def diff(name):
                return self.call("/api/diff?path={}&file={}".format(root, name))
            self.assertIn("+function pay", diff("src/booking.js")[1])
            self.assertIn("+a\\n+b", diff("src/new.js")[1])
            for name in ("README.md", "../x", "/etc/hosts", ""):
                self.assertEqual(diff(name)[0], 400, name)

            # The design of the feature waits, and only its current version can be approved.
            put("specs/001-pay/architecture.md", "# A\n\n```mermaid\nflowchart LR\n  a --> b\n```\n")
            subprocess.run([sys.executable, product_script("architecture.py"), "--root", root, "open", "pay", "specs/001-pay"],
                           check=True, capture_output=True)
            waits = work()["waiting"]
            self.assertEqual([(w["kind"], w["name"]) for w in waits], [("architecture", "specs/001-pay")])
            self.assertEqual(self.call("/api/architecture/approve", {"path": root, "hash": "x"})[0], 400)
            code, data = self.call("/api/architecture/approve", {"path": root, "hash": waits[0]["hash"]})
            self.assertEqual((code, json.loads(data)["waiting"]), (200, []))

    def test_install(self):
        with tempfile.TemporaryDirectory() as home:
            home = os.path.realpath(home)
            folder = os.path.join(home, ".local", "bin")
            link = os.path.join(folder, "aqua")

            def install(path=folder):
                return subprocess.run([sys.executable, SCRIPT, "--install"], capture_output=True, text=True,
                                      env=dict(os.environ, HOME=home, PATH=path + ":/usr/bin:/bin"))

            def uninstall():
                return subprocess.run([sys.executable, SCRIPT, "--uninstall"], capture_output=True, text=True,
                                      env=dict(os.environ, HOME=home, PATH=folder + ":/usr/bin:/bin"))
            first = install("/nowhere")
            self.assertEqual(first.returncode, 0, first.stderr)
            self.assertIn("export PATH", first.stdout)
            self.assertIn("--uninstall (or delete " + link, first.stdout)
            self.assertEqual(os.path.realpath(link), os.path.realpath(SCRIPT))
            again = install()
            self.assertEqual(again.returncode, 0, again.stderr)
            self.assertNotIn("export PATH", again.stdout)
            # Started through the link it still finds its page and the map's scripts.
            proc = subprocess.Popen([sys.executable, "-B", link, home, "--port", "0", "--no-open"], stdout=subprocess.PIPE,
                                    text=True, env=dict(os.environ, XDG_CACHE_HOME=self.cache.name))
            url = proc.stdout.readline().split(": ", 1)[1].strip()
            with urllib.request.urlopen(url, timeout=10) as r:
                self.assertIn(b"AQUA", r.read())
            proc.terminate()
            proc.wait()
            proc.stdout.close()
            self.assertIn("Removed", uninstall().stdout)
            self.assertFalse(os.path.lexists(link))
            with open(link, "w") as f:
                f.write("#!/bin/sh\n")
            os.chmod(link, 0o755)
            self.assertEqual(install().returncode, 1)  # someone else's aqua stays
            self.assertIn("Nothing was changed", uninstall().stdout)
            self.assertTrue(os.path.exists(link))
            self.assertFalse(os.path.islink(link))

    def test_install_from_an_installed_plugin_follows_updates(self):
        with tempfile.TemporaryDirectory() as home:
            home = os.path.realpath(home)
            versions = os.path.join(home, ".claude", "plugins", "cache", "aqua", "aqua")
            inside = os.path.join("skills", "aqua-dashboard", "scripts", "dashboard.py")
            env = dict(os.environ, HOME=home, PATH=os.path.join(home, ".local", "bin") + ":/usr/bin:/bin")
            env.pop("CLAUDE_CONFIG_DIR", None)
            shutil.copytree(os.path.join(ROOT, "plugins", "aqua"), os.path.join(versions, "0.9.0"),
                            ignore=shutil.ignore_patterns("evals"))
            for _ in range(2):  # a second install replaces the first
                r = subprocess.run([sys.executable, os.path.join(versions, "0.9.0", inside), "--install"],
                                   capture_output=True, text=True, env=env)
                self.assertEqual(r.returncode, 0, r.stderr)

            def start():
                return subprocess.run([sys.executable, os.path.join(home, ".local", "bin", "aqua"), "--help"],
                                      capture_output=True, text=True, env=env)
            self.assertIn("--install", start().stdout)
            newer = os.path.join(versions, "0.10.0", inside)
            os.makedirs(os.path.dirname(newer))
            with open(newer, "w") as f:
                f.write("print('the new version')\n")
            self.assertIn("the new version", start().stdout)
            open(os.path.join(versions, "0.10.0", ".orphaned_at"), "w").close()  # updated away or uninstalled
            self.assertIn("--install", start().stdout)
            shutil.rmtree(versions)
            self.assertIn("not installed any more", start().stderr)

    def test_a_taken_port_is_no_problem(self):
        procs = [subprocess.Popen([sys.executable, "-B", SCRIPT, self.dir, "--no-open"], stdout=subprocess.PIPE, text=True,
                                  env=self.env)
                 for _ in range(2)]
        urls = [p.stdout.readline() for p in procs]
        for p in procs:
            p.terminate()
            p.wait()
            p.stdout.close()
        self.assertEqual(len({re.search(r":(\d+)/", u).group(1) for u in urls}), 2, urls)

    def test_suggestions(self):
        def put(rel, text):
            os.makedirs(os.path.dirname(os.path.join(self.dir, rel)), exist_ok=True)
            with open(os.path.join(self.dir, rel), "w") as f:
                f.write(text)

        put(".claude/skills/release/SKILL.md", "---\nname: release\ndescription: >\n  Ship it\n  safely.\nargument-hint: \"[version]\"\n---\nx\n")
        put(".claude/skills/hidden/SKILL.md", "---\nuser-invocable: false\n---\n")
        put(".claude/commands/db/reset.md", "Reset the database\n")
        put("home/skills/mine/SKILL.md", "---\ndescription: Mine\n---\n")
        for name in ("tool", "off"):
            put("home/plugins/cache/{}/skills/go/SKILL.md".format(name), "---\ndescription: Go\n---\n")
        put("home/plugins/installed_plugins.json", json.dumps({"version": 2, "plugins": {
            n + "@m": [{"scope": "user", "installPath": os.path.join(self.dir, "home/plugins/cache", n)}] for n in ("tool", "off")}}))
        put("home/settings.json", json.dumps({"enabledPlugins": {"tool@m": True, "off@m": False}}))
        found = {c["name"]: c for c in json.loads(self.call("/api/commands")[1])}
        self.assertEqual((found["release"]["description"], found["release"]["hint"]), ("Ship it safely.", "[version]"))
        for name in ("aqua next", "db:reset", "mine", "tool:go", "aqua:aqua-map"):
            self.assertIn(name, found)
        for name in ("hidden", "off:go", "aqua:aqua"):
            self.assertNotIn(name, found)
        names = json.loads(self.call("/api/files")[1])
        self.assertIn("src/booking.js", names)
        self.assertFalse([n for n in names if n.startswith(".git/")])
        self.assertEqual(self.call("/api/commands", token=False)[0], 403)

    def test_page_files(self):
        page = self.call("/", token=False)[1]
        for name in re.findall(r'(?:src|href)="(/[a-z]+\.(?:js|css))"', page):
            if name != "/mermaid.js":
                self.assertEqual(self.call(name, token=False)[0], 200, name)
        self.assertEqual(self.call("/dashboard.py", token=False)[0], 403)
        self.assertEqual(self.call("/nope.js", token=False)[0], 403)
        self.assertEqual(self.call("/app.css", token=False, host="evil.example:80")[0], 403)

    def test_page_checks_the_diagram_library(self):
        page = self.call("/", token=False)[1]
        self.assertRegex(page, r'src="/mermaid.js" integrity="sha384-[^"]+"')

    def test_a_run_waits_for_its_agents(self):
        """The first result comes while an agent is at work: closing stdin there would stop it."""
        stub = '''#!/usr/bin/env python3
import json, os, select, sys
def say(**e): print(json.dumps(e), flush=True)
sys.stdin.readline()
say(type="system", subtype="task_started", task_id="a", task_type="local_agent", tool_use_id="t1", is_backgrounded=True)
say(type="system", subtype="task_started", task_id="b", task_type="local_bash")
say(type="result", result="still running")
closed = bool(select.select([sys.stdin], [], [], 1)[0])
say(type="system", subtype="task_notification", task_id="a", tool_use_id="t1", status="completed")
say(type="result", result="stopped" if closed else "agent done", text=os.environ.get("CLAUDE_CODE_FORWARD_SUBAGENT_TEXT"))
sys.stdin.read()  # until the page lets go
'''
        path = os.path.join(self.dir, "bin/claude")
        with open(path, "w") as f:
            f.write(stub)
        try:
            rid = json.loads(self.call("/api/run", {"path": self.dir, "prompt": "x"})[1])["id"]
            stream = self.call("/api/stream?id=" + rid)[1]
        finally:
            with open(path, "w") as f:
                f.write(STUB)
        self.assertIn('"result": "agent done", "text": "1"', stream)
        self.assertIn("event: end\ndata: done", stream)

    def test_what_agents_of_a_chat_did(self):
        folder = os.path.join(self.chats, SID, "subagents")
        os.makedirs(folder, exist_ok=True)
        with open(os.path.join(folder, "agent-7.jsonl"), "w") as f:
            for e in ({"type": "user", "message": {"content": "Draw booking"}},
                      {"type": "assistant", "message": {"content": [{"type": "text", "text": "Reading"}]}}):
                f.write(json.dumps(e) + "\n")
        found = json.loads(self.call("/api/subagents?id=" + SID)[1])
        self.assertEqual([(a["prompt"], len(a["events"])) for a in found], [("Draw booking", 1)])
        self.assertEqual(self.call("/api/subagents?id=../x")[0], 400)

    def test_links(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = os.path.realpath(tmp)
            subprocess.run(["git", "init", "-q", "-b", "feat/x", root], check=True)
            subprocess.run(["git", "-C", root, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "--allow-empty",
                            "-m", "x"], check=True)

            def links():
                return json.loads(self.call("/api/links?path=" + root)[1])
            self.assertEqual(links(), {"github": {"state": "no remote"}, "figma": {"on": False},
                                       "tracker": {"type": "none", "project": "", "key": ""}})
            subprocess.run(["git", "-C", root, "remote", "add", "origin", "git@github.com:acme/shop.git"], check=True)
            os.makedirs(os.path.join(root, ".aqua"))
            with open(os.path.join(root, ".aqua/state.json"), "w") as f:
                json.dump({"version": 2, "tracker": {"type": "jira", "project": "SHOP", "map": {"x": "SHOP-4"}}, "design": {"source": "figma"},
                           "features": {"queue": [{"id": "x", "branch": "feat/x", "size": "large"}]}}, f)
            pr = {"number": 7, "title": "X", "url": "https://github.com/acme/shop/pull/7", "state": "OPEN", "isDraft": False,
                  "reviewDecision": "CHANGES_REQUESTED", "statusCheckRollup": [{"status": "COMPLETED", "conclusion": "SUCCESS"},
                                                                                {"state": "FAILURE"}]}
            gh = os.path.join(self.dir, "bin/gh")
            with open(gh, "w") as f:
                f.write("#!/bin/sh\ncat <<'E'\n" + json.dumps(pr) + "\nE\n")
            os.chmod(gh, 0o755)
            found = links()
            self.assertEqual(found["github"]["url"], "https://github.com/acme/shop")
            self.assertEqual({k: found["github"]["pr"][k] for k in ("number", "state", "review", "checks")},
                             {"number": 7, "state": "open", "review": "changes requested", "checks": "fail"})
            self.assertEqual((found["tracker"]["key"], found["figma"]), ("SHOP-4", {"on": True}))

    def test_always_allow_sends_claudes_own_rule(self):
        def reply(**more):
            rid = json.loads(self.call("/api/run", {"path": self.dir, "prompt": "x"})[1])["id"]
            for _ in range(50):
                if [r for r in json.loads(self.call("/api/runs")[1]) if r["id"] == rid][0]["waiting"]:
                    break
                time.sleep(0.1)
            self.call("/api/answer", dict({"id": rid, "request_id": "r1", "behavior": "allow"}, **more))
            stream = self.call("/api/stream?id=" + rid)[1]
            return json.loads(re.findall(r'^data: (\{"type":"result".*\})$', stream, re.M)[-1])["reply"]["response"]["response"]
        self.assertNotIn("updatedPermissions", reply())
        self.assertEqual(reply(always=True, permission_suggestions=["mine"])["updatedPermissions"], [{"type": "addRules"}])

    def test_runs_use_this_copy_of_the_plugin(self):
        rid = json.loads(self.call("/api/run", {"path": self.dir, "prompt": "x"})[1])["id"]
        for _ in range(50):
            if [r for r in json.loads(self.call("/api/runs")[1]) if r["id"] == rid][0]["waiting"]:
                break
            time.sleep(0.1)
        self.call("/api/answer", {"id": rid, "request_id": "r1", "behavior": "deny"})
        self.assertIn("--plugin-dir " + os.path.join(ROOT, "plugins", "aqua"), self.call("/api/stream?id=" + rid)[1])

    def test_the_sign_in_works_once_and_prints_no_secret(self):
        self.assertFalse(os.path.exists(self.file))  # gone as soon as it is used
        self.assertEqual(urllib.parse.urlparse(self.base).query, "")
        with self.assertRaises(urllib.error.HTTPError) as e:
            urllib.request.urlopen(self.login, timeout=10)
        self.assertEqual(e.exception.code, 403)

        def status(path, headers, data=None):
            try:
                with urllib.request.urlopen(urllib.request.Request(self.base + path, data=data, headers=headers), timeout=10) as r:
                    return r.status
            except urllib.error.HTTPError as err:
                return err.code
        only_cookie = {"Cookie": self.signed["Cookie"]}
        self.assertEqual(status("/api/runs", only_cookie), 403)  # the cookie alone reaches every local port
        self.assertEqual(status("/api/runs", {"X-Aqua-Key": self.signed["X-Aqua-Key"]}), 403)
        self.assertEqual(status("/api/stream?id=x", only_cookie), 404)  # EventSource sends no header
        self.assertEqual(status("/api/stop", dict(self.signed, Origin="http://127.0.0.1:1"), b"{}"), 403)
        self.assertEqual(status("/api/runs", self.signed), 200)

    def test_an_agent_cannot_take_the_sign_in(self):
        r = subprocess.run([sys.executable, "-B", SCRIPT, self.dir, "--no-open"], capture_output=True, text=True,
                           env=dict(self.env, CLAUDECODE="1"), timeout=10)
        self.assertEqual(r.returncode, 1)
        self.assertNotIn("sign-in file", r.stdout)
        self.assertIn("own terminal", r.stderr)

    def test_a_project_the_page_creates_can_run_at_once(self):
        with tempfile.TemporaryDirectory() as tmp:
            new = os.path.join(os.path.realpath(tmp), "fresh")
            code, body = self.call("/api/run", {"path": new, "prompt": "x", "create": True})
            self.assertEqual(code, 200, body)
            self.call("/api/stop", {"id": json.loads(body)["id"]})
            used = os.path.join(os.path.realpath(tmp), "used")
            os.makedirs(os.path.join(used, ".claude"))
            code, body = self.call("/api/run", {"path": used, "prompt": "x", "create": True})
            self.assertEqual(code, 400)
            self.assertIn("does not trust", body)

    def test_a_run_needs_a_trusted_folder(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, body = self.call("/api/run", {"path": tmp, "prompt": "x"})
            self.assertEqual(code, 400)
            self.assertIn("does not trust", body)
            # A .git file that names a trusted repository buys nothing.
            with open(os.path.join(tmp, ".git"), "w") as f:
                f.write("gitdir: " + os.path.join(self.dir, ".git"))
            self.assertIn("does not trust", self.call("/api/run", {"path": tmp, "prompt": "x"})[1])
        with tempfile.TemporaryDirectory() as tmp:  # a real worktree of it does
            tree = os.path.join(os.path.realpath(tmp), "wt")
            subprocess.run(["git", "-C", self.dir, "worktree", "add", "-q", "--detach", tree], check=True)
            self.addCleanup(subprocess.run, ["git", "-C", self.dir, "worktree", "prune"])
            code, body = self.call("/api/run", {"path": tree, "prompt": "x"})
            self.assertEqual(code, 200, body)
            self.call("/api/stop", {"id": json.loads(body)["id"]})

    def test_one_turn_at_a_time(self):
        first = json.loads(self.call("/api/run", {"path": self.dir, "prompt": "x", "resume": SID})[1])
        self.addCleanup(self.call, "/api/stop", {"id": first["id"]})
        for more in ({"resume": SID}, {"after": first["id"]}):  # also before the page knows the session
            code, body = self.call("/api/run", dict({"path": self.dir, "prompt": "y"}, **more))
            self.assertEqual(code, 400, body)
            self.assertIn("still working", body)

    def test_agent_files(self):
        folder = os.path.join(self.dir, ".claude", "agents")
        with tempfile.TemporaryDirectory() as tmp:
            victim = os.path.join(tmp, "victim")
            with open(victim, "w") as f:
                f.write("keep")
            os.symlink(victim, os.path.join(folder, "linked.md"))
            body = {"path": self.dir, "name": "linked", "text": "over"}
            self.assertEqual(self.call("/api/agent", body)[0], 400)
            self.assertEqual(self.call("/api/agent", {"path": self.dir, "name": "linked", "delete": True})[0], 200)
            with open(victim) as f:
                self.assertEqual(f.read(), "keep")
            project = os.path.join(tmp, "p")
            os.makedirs(os.path.join(project, ".claude"))
            os.symlink(tmp, os.path.join(project, ".claude", "agents"))
            self.assertEqual(self.call("/api/agent", {"path": project, "name": "x", "text": "x"})[0], 400)
        # A file made elsewhere keeps its name; a new one needs a plain name.
        with open(os.path.join(folder, "My_Agent.md"), "w") as f:
            f.write("old")
        self.assertEqual(self.call("/api/agent", {"path": self.dir, "name": "My_Agent", "text": "new"})[0], 200)
        self.assertEqual(self.call("/api/agent", {"path": self.dir, "name": "My_Agent", "delete": True})[0], 200)
        self.assertFalse(os.path.exists(os.path.join(folder, "My_Agent.md")))
        self.assertEqual(self.call("/api/agent", {"path": self.dir, "name": "New_One", "text": "x"})[0], 400)

    def test_a_state_of_the_wrong_shape(self):
        with tempfile.TemporaryDirectory() as tmp:
            os.makedirs(os.path.join(tmp, ".aqua"))
            subprocess.run(["git", "init", "-q", tmp], check=True)
            for state in ({"git": "main", "tracker": "jira", "design": [1], "features": []}, [1], "x",
                          {"features": {"queue": [1]}, "tracker": {"map": "x"}}):
                with open(os.path.join(tmp, ".aqua", "state.json"), "w") as f:
                    json.dump(state, f)
                for name in ("project", "work", "links", "map"):
                    code, body = self.call("/api/{}?path={}".format(name, urllib.parse.quote(tmp)))
                    self.assertIn(code, (200, 400, 500), body)  # an answer, never a dropped connection
                    if name in ("work", "links") and isinstance(state, dict):
                        self.assertEqual(code, 200, (state, body))

    def test_many_untracked_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            subprocess.run(["git", "init", "-q", "-b", "main", tmp], check=True)
            subprocess.run(["git", "-C", tmp, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q",
                            "--allow-empty", "-m", "x"], check=True)
            for n in range(520):
                open(os.path.join(tmp, "f%03d" % n), "w").close()
            shown = json.loads(self.call("/api/work?path=" + urllib.parse.quote(tmp))[1])
            self.assertEqual((len(shown["files"]), shown["untracked"], shown["hidden"]), (500, 520, 20))

    def run_with(self, stub, body):
        """A run with another stub `claude`, streamed to its end."""
        path = os.path.join(self.dir, "bin/claude")
        with open(path, "w") as f:
            f.write(stub)
        try:
            code, data = self.call("/api/run", dict({"path": self.dir, "prompt": "x"}, **body))
            self.assertEqual(code, 200, data)
            rid = json.loads(data)["id"]
            stream = self.call("/api/stream?id=" + rid)[1]
        finally:
            with open(path, "w") as f:
                f.write(STUB)
        return [r for r in json.loads(self.call("/api/runs")[1]) if r["id"] == rid][0], stream

    def test_a_claude_that_reads_nothing_ends_its_run(self):
        stub = "#!/bin/sh\nexec 0<&-\nsleep 0.2\nexit 3\n"
        run, stream = self.run_with(stub, {"prompt": "x" * 1_000_000})
        self.assertEqual(run["status"], "failed (3)")
        self.assertIn("event: end", stream)

    def test_nothing_waits_after_the_end(self):
        ask = '{"type":"control_request","request_id":"%s","request":{"subtype":"can_use_tool","tool_name":"Bash","input":{}}}'
        stub = "#!/bin/sh\nread -r x\necho '%s'\necho '%s'\necho '{\"type\":\"control_cancel_request\",\"request_id\":\"a\"}'\necho 7\n" % (
            ask % "a", ask % "b")
        run, _ = self.run_with(stub, {})
        self.assertEqual((run["status"], run["waiting"]), ("done", 0))

    def test_a_signal_stops_what_the_runs_started(self):
        with tempfile.TemporaryDirectory() as tmp:
            pid_file = os.path.join(tmp, "pid")
            claude = os.path.join(tmp, "claude")
            with open(claude, "w") as f:
                f.write("#!/bin/sh\nsleep 60 &\necho $! > '%s'\nwait\n" % pid_file)
            os.chmod(claude, 0o755)
            for number in (signal.SIGTERM, signal.SIGHUP):
                proc = subprocess.Popen([sys.executable, "-B", SCRIPT, self.dir, "--port", "0", "--no-open"],
                                        stdout=subprocess.PIPE, text=True,
                                        env=dict(self.env, PATH=tmp + os.pathsep + self.env["PATH"]))
                base, file, _, signed = sign_in(proc)
                req = urllib.request.Request(base + "/api/run", data=json.dumps({"path": self.dir, "prompt": "x"}).encode(),
                                             headers=signed)
                urllib.request.urlopen(req, timeout=10).read()
                for _ in range(100):
                    if os.path.exists(pid_file) and os.path.getsize(pid_file):
                        break
                    time.sleep(0.05)
                with open(pid_file) as f:
                    child = int(f.read())
                os.remove(pid_file)
                proc.send_signal(number)
                proc.wait(10)
                proc.stdout.close()
                for _ in range(100):
                    try:
                        os.kill(child, 0)
                    except ProcessLookupError:
                        break
                    time.sleep(0.05)
                else:
                    os.kill(child, signal.SIGKILL)
                    self.fail("what claude started outlived the dashboard")

if __name__ == "__main__":
    unittest.main()
