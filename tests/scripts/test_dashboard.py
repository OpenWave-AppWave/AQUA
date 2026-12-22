"""Tests for plugins/aqua/skills/aqua-dashboard/scripts/dashboard.py: the token
and Host guard, reading a project, agent files, and a run streamed from a stub
`claude`."""

import json
import os
import re
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.error
import urllib.request

sys.dont_write_bytecode = True

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SCRIPT = os.path.join(ROOT, "plugins", "aqua", "skills", "aqua-dashboard", "scripts", "dashboard.py")
SID = "22222222-2222-2222-2222-222222222222"
# Speaks stream-json both ways, like `claude -p --input-format stream-json`: reads
# the prompt, asks one question, waits for the page's answer, then reports both.
STUB = """#!/bin/sh
read -r first
echo '{"type":"system","subtype":"init","session_id":"00000000-0000-0000-0000-000000000001"}'
echo '{"type":"control_request","request_id":"r1","request":{"subtype":"can_use_tool","tool_name":"AskUserQuestion","input":{"questions":[{"question":"Color?","options":[{"label":"Red"}]}]}}}'
read -r reply
printf '%s\\n' "{\\"type\\":\\"result\\",\\"args\\":\\"$*\\",\\"first\\":$first,\\"reply\\":$reply}"
"""


class Dashboard(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.dir = os.path.realpath(cls.tmp.name)
        files = {
            ".aqua/state.json": json.dumps({"version": 2, "stack": {"status": "final", "items": {"language": "Python"}}}),
            "specs/001-login/spec.md": "# Login\n",
            "specs/001-login/tasks.md": "- [ ] T001\n",
            ".claude/agents/reviewer.md": "---\nname: reviewer\n---\n",
            "bin/claude": STUB,
        }
        for rel, text in files.items():
            path = os.path.join(cls.dir, rel)
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w") as f:
                f.write(text)
        os.chmod(os.path.join(cls.dir, "bin/claude"), 0o755)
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
                   CLAUDE_CONFIG_DIR=os.path.join(cls.dir, "home"))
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
        # A chat running elsewhere grows: reading from `next` gives only what is new,
        # and a line still being written waits for its newline.
        with open(os.path.join(self.chats, SID + ".jsonl"), "a") as f:
            f.write(json.dumps({"type": "assistant", "message": {"content": [{"type": "text", "text": "More."}]}}) + "\n{\"type\": \"us")
        more = json.loads(self.call("/api/chat?id=%s&from=%d" % (SID, first["next"]))[1])
        self.assertEqual([e["message"]["content"][0]["text"] for e in more["events"]], ["More."])
        again = json.loads(self.call("/api/chat?id=%s&from=%d" % (SID, more["next"]))[1])
        self.assertEqual(again["events"], [])

    def test_run(self):
        self.assertEqual(self.call("/api/run", {"path": self.dir, "prompt": "x", "mode": "yolo"})[0], 400)
        code, body = self.call("/api/run", {"path": self.dir, "prompt": "--help", "agent": "reviewer"})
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
        reply = result["reply"]["response"]
        self.assertEqual(reply["request_id"], "r1")
        self.assertEqual(reply["response"]["updatedInput"]["answers"], {"Color?": "Red"})
        self.assertIn('"type": "control_answered"', stream)  # so a page opened later sees it answered
        self.assertIn("event: end\ndata: done", stream)
        self.assertEqual(run["session"], "00000000-0000-0000-0000-000000000001")

if __name__ == "__main__":
    unittest.main()
