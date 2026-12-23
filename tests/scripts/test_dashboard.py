"""Tests for plugins/aqua/skills/aqua-dashboard/scripts/dashboard.py: the token
and Host guard, reading a project, agent files, and a run streamed from a stub
`claude`."""

import base64
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request

sys.dont_write_bytecode = True
os.environ["AQUA_MERMAID"] = "off"  # no download; test_diagram_check.py covers Mermaid itself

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
        with open(os.path.join(chats, SID + ".jsonl"), "w") as f:
            f.write("\n".join(json.dumps(e) for e in [
                {"type": "user", "message": {"role": "user", "content": "add login"}},
                {"type": "user", "isMeta": True, "message": {"role": "user", "content": "skill text"}},
                {"type": "assistant", "message": {"content": [{"type": "text", "text": "Done."}]}},
                {"type": "ai-title", "aiTitle": "Login feature", "sessionId": SID},
            ]) + "\nnot json\n")
        env = dict(os.environ, PATH=os.path.join(cls.dir, "bin") + os.pathsep + os.environ["PATH"],
                   CLAUDECODE="1", SHELL="/bin/sh", CLAUDE_CONFIG_DIR=os.path.join(cls.dir, "home"), XDG_CACHE_HOME=cls.cache.name)
        cls.proc = subprocess.Popen([sys.executable, "-B", SCRIPT, cls.dir, "--port", "0", "--no-open"],
                                    stdout=subprocess.PIPE, text=True, env=env)
        url = cls.proc.stdout.readline().split(": ", 1)[1].strip()
        cls.base, cls.token = re.match(r"(http://[^/]+)/\?t=(.+)", url).groups()

    @classmethod
    def tearDownClass(cls):
        cls.proc.terminate()
        cls.proc.wait()
        cls.proc.stdout.close()
        cls.tmp.cleanup()
        cls.cache.cleanup()

    def call(self, path, body=None, token=True, host=None):
        req = urllib.request.Request(self.base + path, data=json.dumps(body).encode() if body is not None else None)
        if token:
            req.add_header("X-Aqua-Token", self.token)
        if host:
            req.add_header("Host", host)
        try:
            with urllib.request.urlopen(req, timeout=10) as r:
                return r.status, r.read().decode()
        except urllib.error.HTTPError as e:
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
        self.addCleanup(lambda: open(tasks, "w").write(text))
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
        self.call("/api/agent", {"path": self.dir, "name": "tester", "text": ""})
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
        for bad in ({"mode": "yolo"}, {"model": "--help"}, {"model": "a b"}, {"effort": "huge"}):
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
            with urllib.request.urlopen(urllib.request.Request(url, headers={"X-Aqua-Token": self.token}), timeout=20) as r:
                got.append(r.read().decode())
        reader = threading.Thread(target=follow)
        reader.start()

        def type_in(text):
            self.assertEqual(self.call("/api/term/input", {"id": tid, "text": text})[0], 200)
        self.assertEqual(self.call("/api/term/resize", {"id": tid, "cols": 77, "rows": 33})[0], 200)
        type_in("echo at=$(pwd -P) żółć nested=[$CLAUDECODE]; stty size; test -t 0 && echo real\n")
        type_in("sleep 60\n")
        time.sleep(1)
        type_in("\x03")  # Ctrl+C reaches the program, not the dashboard
        type_in("echo went on\nexit\n")
        reader.join(15)
        self.assertFalse(reader.is_alive())
        text = b"".join(base64.b64decode(x) for x in re.findall(r"^id: \d+\ndata: (.*)$", got[0], re.M)).decode()
        for part in ("at=" + os.path.realpath(self.dir) + " żółć nested=[]", "33 77", "\nreal", "\nwent on"):
            self.assertIn(part, text.replace("\r", ""))
        self.assertIn("event: ready", got[0])
        self.assertTrue(got[0].endswith("event: end\ndata: 1\n\n"))
        self.assertEqual(json.loads(self.call(listed)[1]), [])
        self.assertEqual(self.call("/api/term/input", {"id": tid, "text": "x"})[0], 400)

    def test_attached_files(self):
        def attach(name, data=b"\x89PNG\x00", token=True):
            url = self.base + "/api/attach?path=" + urllib.parse.quote(self.dir) + "&name=" + urllib.parse.quote(name)
            req = urllib.request.Request(url, data=data, headers={"X-Aqua-Token": self.token if token else "no"})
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
            first = install("/nowhere")
            self.assertEqual(first.returncode, 0, first.stderr)
            self.assertIn("export PATH", first.stdout)
            self.assertEqual(os.path.realpath(link), os.path.realpath(SCRIPT))
            again = install()
            self.assertEqual(again.returncode, 0, again.stderr)
            self.assertNotIn("export PATH", again.stdout)
            # Started through the link it still finds its page and the map's scripts.
            proc = subprocess.Popen([sys.executable, "-B", link, home, "--port", "0", "--no-open"], stdout=subprocess.PIPE,
                                    text=True)
            url = proc.stdout.readline().split(": ", 1)[1].strip()
            with urllib.request.urlopen(url, timeout=10) as r:
                self.assertIn(b"AQUA", r.read())
            proc.terminate()
            proc.wait()
            proc.stdout.close()
            os.unlink(link)
            with open(link, "w") as f:
                f.write("#!/bin/sh\n")
            os.chmod(link, 0o755)
            self.assertEqual(install().returncode, 1)  # someone else's aqua stays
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
            shutil.rmtree(versions)
            self.assertIn("not installed any more", start().stderr)

    def test_a_taken_port_is_no_problem(self):
        procs = [subprocess.Popen([sys.executable, "-B", SCRIPT, self.dir, "--no-open"], stdout=subprocess.PIPE, text=True)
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


if __name__ == "__main__":
    unittest.main()
