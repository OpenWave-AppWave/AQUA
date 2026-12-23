"""Tests for plugins/aqua/skills/aqua/scripts/map.py and the parts of
commit-guard.py and preflight that use the product map."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
import unittest.mock

sys.dont_write_bytecode = True
os.environ["AQUA_MERMAID"] = "off"  # no download; test_diagram_check.py covers Mermaid itself

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SCRIPTS = os.path.join(ROOT, "plugins", "aqua", "skills", "aqua", "scripts")
MAP, GUARD, STATE = (os.path.join(SCRIPTS, n) for n in ("map.py", "commit-guard.py", "aqua-state.py"))
SYSTEM = "---\ncode:\n  - src/shared/**\n---\n# System\n\n```mermaid\nflowchart LR\n  a --> b\n```\n"
FLOW = """---
status: {status}
{meta}---
# Client books a visit

## Process

```mermaid
flowchart TD
  pick --> save
```

## Screens

None.

## Data

| Step | Writes |
|---|---|
| save | booking |

## Rules

- R1 [{tag}] One booking per hour.

## Code

{code}
"""
LIVE = FLOW.format(status="live", meta="code:\n  - src/booking/**\n", tag="from code",
                   code="- save, R1: `src/booking/create.js#createBooking`")
FLOW_REL = "docs/architecture/flows/booking.md"


class Map(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = os.path.realpath(self.tmp.name)
        self.git("init", "-q", "-b", "main")
        self.git("config", "user.email", "t@example.com")
        self.git("config", "user.name", "t")
        self.write("src/booking/create.js", "function createBooking() {}\n")
        self.write("src/shared/base.js", "x\n")
        self.write("docs/architecture/system.md", SYSTEM)
        self.write(FLOW_REL, LIVE)
        self.state()
        self.commit("init")

    def git(self, *args):
        return subprocess.run(["git", "-C", self.dir] + list(args), check=True, capture_output=True, text=True).stdout

    def commit(self, message):
        self.git("add", "-A")
        self.git("commit", "-q", "-m", message)

    def write(self, rel, text):
        path = os.path.join(self.dir, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)

    def state(self, queue=(), history=()):
        self.write(".aqua/state.json", json.dumps({"version": 2, "features": {
            "queue": list(queue), "history": list(history)}}, indent=2))

    def item(self, **more):
        return dict({"id": "sms", "title": "SMS", "size": "large", "branch": "main",
                     "base": self.git("rev-parse", "HEAD").strip(), "steps": {"planShown": True}}, **more)

    def run_map(self, *args):
        r = subprocess.run([sys.executable, MAP, "--root", self.dir] + list(args), capture_output=True, text=True)
        return r.returncode, (r.stdout + r.stderr).strip()

    def guard(self, tool, tool_input):
        r = subprocess.run([sys.executable, GUARD], capture_output=True, text=True,
                           input=json.dumps({"tool_name": tool, "tool_input": tool_input, "cwd": self.dir}))
        return r.returncode, r.stderr

    def bash(self, command):
        return self.guard("Bash", {"command": command})

    def close(self):
        """Move the queue item to the history, as the feature loop does."""
        with open(os.path.join(self.dir, ".aqua/state.json"), encoding="utf-8") as f:
            item = json.load(f)["features"]["queue"][0]
        self.state(history=[{k: item[k] for k in ("id", "title", "map") if k in item}])
        self.git("add", "-A")
        return self.bash("git commit -m 'feat: sms'")

    # check

    def test_a_good_map_passes(self):
        code, out = self.run_map("check")
        self.assertEqual((code, out.split("\n")[-1]), (0, "ok"))
        self.assertIn("booking [live] Client books a visit", self.run_map("list")[1])
        self.assertEqual(self.run_map("find", "src/booking/x/y.js")[1], FLOW_REL)

    def test_check_finds_what_no_longer_holds(self):
        for old, new, says in (("#createBooking", "#create", "has no create"), ("create.js#", "gone.js#", "does not exist"),
                               ("src/booking/**", "src/other/**", "matches no file"), ("## Data", "## Date", "## Data"),
                               ("[from code]", "[guess]", "a rule must read"), ("save, R1:", "save:", "R1 is [from code]"),
                               ("status: live", "status: done", "status must be"),
                               ("status: live", "status: live\nfeature: x", "still names"),
                               ("status: live", "status: changing", "names no feature"),
                               ("```mermaid", "```text", "no mermaid"),
                               ("`src/booking/create.js#createBooking`", "`../../etc/hosts.txt`", "does not exist")):
            self.write(FLOW_REL, LIVE.replace(old, new))
            code, out = self.run_map("check", "booking")
            self.assertEqual(code, 1, new)
            self.assertIn(says, out)

    def test_a_planned_flow_needs_no_code(self):
        self.write("docs/architecture/flows/remind.md", FLOW.format(status="planned", meta="", tag="planned", code=""))
        self.assertEqual(self.run_map("check")[0], 0)

    def test_pages_beside_the_system(self):
        self.write("docs/architecture/data-model.md", "# Data model\n\n```mermaid\nerDiagram\n  A ||--o{ B : has\n```\n")
        self.write("docs/architecture/notes/hosting.md", "# Hosting\n")
        self.write("docs/architecture/booking.md", "# Other\n")  # the name of a flow
        self.assertEqual(self.run_map("check")[0], 0)
        names = [x.split(" ")[0] for x in self.run_map("list")[1].split("\n")]
        self.assertEqual(names, ["system", "booking", "page-booking", "data-model", "notes-hosting"])
        self.write("docs/architecture/data-model.md", "# D\n\n```mermaid\nflowchart LR\n  a[x (y)] --> b\n```\n")
        self.assertIn("cannot be drawn", self.run_map("check")[1])
        self.write("docs/architecture/data-model.md", LIVE)
        self.assertIn("move it to docs/architecture/flows/", self.run_map("check")[1])

    # settle

    def test_a_change_the_map_does_not_know_needs_nothing(self):
        self.state([self.item()])
        self.write("README.md", "x\n")
        self.write("src/booking.test.js", "x\n")
        self.write("tests/booking.js", "x\n")
        self.assertEqual(self.run_map("settle", "sms")[0], 0)
        self.assertEqual(self.close()[0], 0)

    def test_a_touched_flow_needs_an_update_or_a_reason(self):
        self.state([self.item()])
        self.write("src/booking/create.js", "function createBooking() { return 1 }\n")
        self.commit("wip")
        self.assertIn("TOUCHED booking", self.run_map("impact", self.git("rev-parse", "HEAD~1").strip())[1])
        code, out = self.run_map("settle", "sms")
        self.assertEqual(code, 1)
        self.assertIn("flow booking changed", out)
        self.assertEqual(self.run_map("settle", "sms", "--same", "nope=x")[0], 1)
        self.assertEqual(self.run_map("settle", "sms", "--same", "booking=")[0], 1)
        self.assertEqual(self.run_map("settle", "sms", "--same", "booking=only a return value")[0], 0)
        self.assertEqual(self.close()[0], 0)

    def test_new_files_need_a_place(self):
        self.state([self.item()])
        self.write("src/sms/send.js", "x\n")
        code, out = self.run_map("settle", "sms")
        self.assertEqual(code, 1)
        self.assertIn("src/sms/send.js", out)
        self.assertEqual(self.run_map("settle", "sms", "--unmapped", "plumbing")[0], 0)
        self.write("docs/architecture/system.md", SYSTEM.replace("  - src/shared/**\n", "  - src/shared/**\n  - src/sms/**\n"))
        self.assertEqual(self.run_map("settle", "sms")[0], 0)

    def test_the_closing_commit_waits_for_the_map(self):
        self.state([self.item()])
        self.write("src/booking/create.js", "function createBooking() { return 1 }\n")
        code, err = self.close()
        self.assertEqual(code, 2)
        self.assertIn("settle sms", err)

    def test_code_written_after_settling_is_caught(self):
        self.state([self.item()])
        self.write("README.md", "x\n")
        self.assertEqual(self.run_map("settle", "sms")[0], 0)
        self.write("src/booking/create.js", "function createBooking() { return 1 }\n")
        self.assertEqual(self.close()[0], 2)

    def test_a_project_without_a_map_is_left_alone(self):
        self.git("rm", "-rq", "docs")
        self.commit("no map")
        self.state([self.item()])
        self.write("src/booking/create.js", "x\n")
        self.assertEqual(self.close()[0], 0)

    def test_older_history_is_left_alone(self):
        self.state(history=[{"id": "old", "title": "Old"}])
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "old")
        self.write("README.md", "x\n")
        self.git("add", "-A")
        self.assertEqual(self.bash("git commit -m 'docs: x'")[0], 0)

    # approval

    def planned(self, status="planned", meta="feature: sms\n", tag="planned", code="", process="pick --> save"):
        self.write("docs/architecture/flows/remind.md",
                   FLOW.format(status=status, meta=meta, tag=tag, code=code).replace("pick --> save", process))

    def edit(self, rel):
        return self.guard("Write", {"file_path": os.path.join(self.dir, rel)})[0]

    def test_from_design_to_closed_feature(self):
        self.planned()
        self.state([self.item()])
        self.commit("design")
        self.state([self.item()])
        self.assertEqual(self.run_map("open", "sms", "remind")[0], 0)
        self.assertEqual(self.edit("src/remind/send.js"), 2)
        self.assertEqual(self.edit("docs/architecture/flows/remind.md"), 0)
        self.assertEqual(self.run_map("approve", "remind")[0], 0)
        self.assertEqual(self.edit("src/remind/send.js"), 0)
        self.write("src/remind/send.js", "function send() {}\n")
        code, out = self.run_map("settle", "sms", "--unmapped", "x")
        self.assertEqual(code, 1)
        self.assertIn("still names the feature sms", out)
        built = dict(status="live", meta="code:\n  - src/remind/**\n", tag="confirmed", code="- save: `src/remind/send.js#send`")
        self.planned(process="pick --> queue --> save", **built)
        code, out = self.run_map("settle", "sms")
        self.assertEqual(code, 1)
        self.assertIn("not the one the user approved", out)
        self.planned(**built)
        self.assertEqual(self.run_map("settle", "sms")[0], 0)
        self.assertEqual(self.close()[0], 0)

    def test_a_changed_design_holds_the_code_again(self):
        self.planned()
        self.state([self.item()])
        self.run_map("open", "sms", "remind")
        self.run_map("approve", "remind")
        self.planned(process="pick --> queue --> save")
        self.assertEqual(self.edit("src/x.js"), 2)
        self.run_map("open", "sms", "remind")
        self.assertEqual(self.edit("src/x.js"), 2)
        self.assertEqual(self.run_map("drop", "remind")[0], 0)
        self.assertEqual(self.edit("src/x.js"), 0)

    def test_no_approval_from_a_user_who_is_not_technical(self):
        self.planned()
        self.state([self.item()])
        self.run_map("open", "sms", "remind")
        subprocess.run([sys.executable, STATE, "--root", self.dir, "local", "set", "technical", "false"], check=True,
                       capture_output=True)
        self.assertEqual(self.edit("src/x.js"), 0)
        self.assertEqual(self.run_map("open", "sms", "remind")[0], 1)

    def test_the_agent_cannot_approve(self):
        for command in ("curl -X POST http://127.0.0.1:4317/api/map/approve?t=x -d '{}'",
                        "curl -d x http://localhost:4317/api/architecture/approve",
                        "curl -d x http://localhost:4317/api/term/input?t=x",
                        "python3 - <<'E'\nopen_url('http://127.0.0.1:4317/api/map/approve')\nE", "python3 {} approve remind".format(MAP), "{} --root /p drop remind".format(MAP),
                        "{} local set mapApprovals.remind.approved '\"x\"'".format(STATE)):
            self.assertEqual(self.bash(command)[0], 2, command)
        for command in ("{} view remind".format(MAP), "python3 roadmap.py approve x", "git commit -m 'fix: api/map/approve'", "grep -r api/map/approve src", "{} check".format(MAP)):
            self.assertEqual(self.bash(command)[0], 0, command)

    def test_a_renamed_design_can_be_dropped(self):
        self.planned()
        self.state([self.item()])
        self.run_map("open", "sms", "remind")
        os.rename(os.path.join(self.dir, "docs/architecture/flows/remind.md"),
                  os.path.join(self.dir, "docs/architecture/flows/remind-client.md"))
        code, err = self.guard("Write", {"file_path": os.path.join(self.dir, "src/x.js")})
        self.assertEqual(code, 2)
        self.assertIn("drop remind", err)
        self.assertEqual(self.run_map("approve", "remind")[0], 1)
        self.assertEqual(self.run_map("drop", "nothing")[0], 1)
        self.assertEqual(self.run_map("drop", "remind")[0], 0)
        self.assertEqual(self.edit("src/x.js"), 0)

    def test_a_small_change_does_not_wait_for_approval(self):
        self.planned()
        self.state([self.item(size="small")])
        code, out = self.run_map("open", "sms", "remind")
        self.assertEqual(code, 1)
        self.assertIn("not a large feature", out)

    def test_an_approval_without_mermaid_says_it_was_partial(self):
        self.planned()
        self.assertIn("partial check", self.run_map("approve", "remind")[1])

    def test_a_merge_does_not_reopen_what_closed_elsewhere(self):
        self.git("checkout", "-q", "-b", "other")
        self.state(history=[{"id": "t9", "title": "no map"}, {"id": "t10", "map": {"base": "HEAD~1"}}])
        self.commit("closed on another branch")
        self.git("checkout", "-q", "main")
        self.write("src/booking/create.js", "function createBooking() { return 1 }\n")
        self.commit("work here")
        self.git("merge", "-q", "--no-commit", "--no-ff", "other")
        self.assertEqual(self.bash("git commit -m 'chore: merge'")[0], 0)
        self.state(history=[{"id": "t9"}, {"id": "t10"}, {"id": "mine"}])
        self.git("add", "-A")
        code, err = self.bash("git commit -m 'chore: merge'")
        self.assertEqual(code, 2)
        self.assertIn("mine closes", err)
        self.assertNotIn("t9", err)

    def test_a_bad_map_record_does_not_hide_the_plan_gate(self):
        self.state([self.item(steps={})], history=[{"id": "x", "map": {"base": "deadbeef"}},
                                                   {"id": "y", "title": "no record"}])
        self.write("src/booking/create.js", "function createBooking() { return 1 }\n")
        self.git("add", "-A")
        code, err = self.bash("git commit -m 'feat: x'")
        self.assertEqual(code, 2)
        self.assertIn("planShown", err)
        self.assertIn("y closes", err)

    def test_a_design_that_nothing_builds_is_named(self):
        def preflight():
            return subprocess.run([sys.executable, STATE, "--root", self.dir, "preflight"], capture_output=True, text=True).stdout
        self.assertNotIn("ALERT queue", preflight())
        self.planned(meta="")
        self.assertEqual(self.run_map("unbuilt"), (0, "UNBUILT remind"))
        self.assertIn("no feature in the queue builds remind", self.run_map("approve", "remind")[1])
        self.assertRegex(preflight(), "ALERT queue: .*remind")
        self.planned()  # names a feature that is not in the queue
        self.assertIn("ALERT queue", preflight())
        self.state([self.item()])
        self.assertEqual(self.run_map("unbuilt"), (0, ""))
        self.assertNotIn("next:", self.run_map("approve", "remind")[1])
        self.assertNotIn("ALERT queue", preflight())

    def test_a_broken_design_cannot_be_approved(self):
        self.planned(tag="guess")
        self.assertIn("not ready", self.run_map("approve", "remind")[1])

    def test_a_diagram_that_cannot_be_drawn_stops_everything(self):
        self.planned(process="pick[Client (web)] --> save")
        self.state([self.item()])
        code, out = self.run_map("check")
        self.assertEqual(code, 1)
        self.assertIn("remind.md:11: the diagram cannot be drawn", out)
        self.assertIn("cannot be drawn", self.run_map("approve", "remind")[1])
        code, out = self.run_map("view", "remind")
        self.assertEqual(code, 1)
        self.assertTrue(os.path.exists(out.split("\n")[0]))
        self.planned(status="live", meta="code:\n  - src/booking/**\n", tag="confirmed", code="",
                     process="pick[Client (web)] --> save")
        self.assertIn("cannot be drawn", self.run_map("settle", "sms")[1])

    def test_the_dashboard_shows_the_map_itself(self):
        with unittest.mock.patch.dict(os.environ, {"AQUA_DASHBOARD": "1"}):
            self.assertIn("Do not open a page", self.run_map("view")[1])
        self.assertNotIn("Do not open a page", self.run_map("view")[1])

    # behind and view

    def test_behind_names_flows_changed_outside_aqua(self):
        self.assertEqual(self.run_map("behind"), (0, ""))
        self.write("src/booking/create.js", "function createBooking() { return 1 }\n")
        self.commit("hotfix by hand")
        self.assertIn("hotfix by hand", self.run_map("behind")[1])
        out = subprocess.run([sys.executable, STATE, "--root", self.dir, "preflight"], capture_output=True, text=True).stdout
        self.assertIn("ALERT map", out)
        self.assertIn("booking", out)
        self.write(FLOW_REL, LIVE + "\nChecked.\n")
        self.commit("map")
        self.assertEqual(self.run_map("behind"), (0, ""))

    def test_a_change_settled_as_the_same_is_not_behind(self):
        self.state([self.item()])
        self.write("src/booking/create.js", "function createBooking() { return 1 }\n")
        self.run_map("settle", "sms", "--same", "booking=no change")
        self.assertEqual(self.close()[0], 0)
        self.commit("feat: sms")
        self.assertEqual(self.run_map("behind"), (0, ""))

    def test_view_shows_before_and_after(self):
        self.write(FLOW_REL, LIVE.replace("pick --> save", "pick --> pay --> save"))
        code, path = self.run_map("view", "--base", "HEAD")
        self.assertEqual(code, 0)
        path = path.split("\n")[0]
        with open(path, encoding="utf-8") as f:
            text = f.read()
        self.assertEqual(text.count("<article>"), 2)
        self.assertIn("Before: Client books a visit", text)
        self.assertIn("pick --&gt; pay", text)
        code, path = self.run_map("view")
        with open(path.split("\n")[0], encoding="utf-8") as f:
            self.assertEqual(f.read().count("<article>"), 2)


if __name__ == "__main__":
    unittest.main()
