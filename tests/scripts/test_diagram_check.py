"""Tests for plugins/aqua/skills/aqua/scripts/diagram-check.py."""

import importlib.util
import os
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

sys.dont_write_bytecode = True

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SCRIPT = os.path.join(ROOT, "plugins", "aqua", "skills", "aqua", "scripts", "diagram-check.py")
spec = importlib.util.spec_from_file_location("diagram_check", SCRIPT)
dc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(dc)

GOOD = ["flowchart TD\n  a[Hi] --> b{Still free?}\n  b -- yes --> c[(Database)]\n  c --> d[[Queue]] --> e([Done])",
        "flowchart LR\n  a[\"POST /x (new)\"] -->|\"yes (24h)\"| b\n  subgraph s [\"Our part\"]\n    b --> c\n  end",
        "flowchart LR\n  a:::new --> b\n  classDef new stroke-width:3px",
        "sequenceDiagram\n  A->>B: hello"]
BAD = [("flowchart TD\n  a --> b\n  b[Client (web)] --> c", 3), ("flowchart TD\n  a[GET /x/{id}] --> b", 2),
       ("flowchart TD\n  a -->|x (y)| b", 2), ("flowchart TD\n  a[say \"hi\"] --> b", 2),
       ("flowchart TD\n  a --> end", 2), ("flowchart TD\n  a[/api/x] --> b", 2)]


def md(*blocks):
    return "# Title\n\n" + "\n\n".join("```mermaid\n{}\n```".format(b) for b in blocks) + "\n"


class DiagramCheck(unittest.TestCase):
    def rules_agree(self):
        self.assertEqual(dc.check({"x.md": md(*GOOD)})[0], [])
        for text, line in BAD:
            found, _ = dc.check({"x.md": md(GOOD[0], text)})
            self.assertEqual(len(found), 1, text)
            self.assertEqual(found[0][:2], ("x.md", 7 + GOOD[0].count("\n") + line), text)
            self.assertTrue(found[0][2])

    def test_simple_rules(self):
        with mock.patch.dict(os.environ, {"AQUA_MERMAID": "off"}):
            self.rules_agree()
            self.assertIn("partial check", dc.check({"x.md": md(GOOD[0])})[1])

    def test_the_fallback_passes_types_it_does_not_know(self):
        with mock.patch.dict(os.environ, {"AQUA_MERMAID": "off"}):
            for head in ("journey\n  title J", "gantt\n  title G", "mindmap\n  root", "pie\n  \"a\": 1", "timeline\n  2026 : x"):
                found, note = dc.check({"x.md": md(head)})
                self.assertEqual(found, [], head)
                self.assertIn("partial check", note)

    def test_mermaid_itself(self):
        patch = mock.patch.dict(os.environ, {"AQUA_MERMAID": ""})
        patch.start()
        self.addCleanup(patch.stop)
        if not dc.shutil.which("node") or not dc.fetch():  # the developer's run of the tests is the yes
            self.skipTest("no Node, or the library could not be downloaded")
        self.rules_agree()
        self.assertIsNone(dc.check({"x.md": md(GOOD[0])})[1])

    def test_blocks(self):
        with mock.patch.dict(os.environ, {"AQUA_MERMAID": "off"}):
            self.assertEqual(dc.check({"x.md": "no diagram\n```js\na[(\n```\n"}), ([], None))
            self.assertIn("never closed", dc.check({"x.md": "```mermaid\nflowchart TD\n"})[0][0][2])
            self.assertIn("empty", dc.check({"x.md": md("")})[0][0][2])

    def test_a_check_never_downloads(self):
        with tempfile.TemporaryDirectory() as tmp, \
                mock.patch.dict(os.environ, {"XDG_CACHE_HOME": tmp, "AQUA_MERMAID": ""}), \
                mock.patch.object(dc.shutil, "which", return_value="/bin/x"), \
                mock.patch.object(dc.subprocess, "run", side_effect=AssertionError("network")), \
                mock.patch("urllib.request.urlopen", side_effect=AssertionError("network")):
            self.assertIsNone(dc.cached())
            found, note = dc.check({"x.md": md(GOOD[0])})
            self.assertEqual(found, [])
            self.assertIn("diagram-check.py fetch", note)
            self.assertEqual(os.listdir(tmp), [])

    def test_fetch_keeps_only_the_pinned_file(self):
        with tempfile.TemporaryDirectory() as tmp, \
                mock.patch.dict(os.environ, {"XDG_CACHE_HOME": tmp}), \
                mock.patch.object(dc.shutil, "which", return_value="/bin/x"), \
                mock.patch.object(dc.subprocess, "run", return_value=mock.Mock(stdout=b"library")):
            self.assertIsNone(dc.fetch())
            self.assertIsNone(dc.cached())
            with mock.patch.object(dc, "genuine", lambda data: data == b"library"):
                self.assertEqual(dc.fetch(), dc.cache_path())
                self.assertEqual(dc.cached(), dc.cache_path())

    def test_a_library_with_another_hash_is_never_run(self):
        with tempfile.TemporaryDirectory() as tmp:
            os.makedirs(os.path.join(tmp, "aqua"))
            with open(os.path.join(tmp, "aqua", "mermaid-{}.min.js".format(dc.VERSION)), "w") as f:
                f.write("throw 1")
            answer = mock.Mock(stdout=b"something else")
            with mock.patch.dict(os.environ, {"XDG_CACHE_HOME": tmp, "AQUA_MERMAID": ""}), \
                    mock.patch.object(dc.shutil, "which", return_value="/bin/x"), \
                    mock.patch.object(dc.subprocess, "run", return_value=answer):
                self.assertIsNone(dc.cached())
                self.assertEqual(dc.download(), (None, "the downloaded library does not match its hash"))

    def test_command_line(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "x.md")
            for text, code in ((md(GOOD[0]), 0), (md(BAD[0][0]), 1)):
                with open(path, "w") as f:
                    f.write(text)
                r = subprocess.run([sys.executable, SCRIPT, path], capture_output=True, text=True,
                                   env=dict(os.environ, AQUA_MERMAID="off"))
                self.assertEqual(r.returncode, code)
        self.assertIn("x.md:6: ", r.stdout)


if __name__ == "__main__":
    unittest.main()
