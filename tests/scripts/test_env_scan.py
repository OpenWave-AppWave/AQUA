"""Tests for plugins/aqua/skills/aqua-adapt/scripts/env-scan.py.

The script must report what kind of value each key holds and never print the
value itself. Every test that feeds a secret checks that it is absent from
the whole output.
"""

import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest

sys.dont_write_bytecode = True  # keep __pycache__ out of the plugin folder

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SCRIPT = os.path.join(ROOT, "plugins", "aqua", "skills", "aqua-adapt", "scripts", "env-scan.py")

spec = importlib.util.spec_from_file_location("env_scan", SCRIPT)
env_scan = importlib.util.module_from_spec(spec)
spec.loader.exec_module(env_scan)


def run(files, env=None):
    """Write files into a fresh git repository and return the script output."""
    with tempfile.TemporaryDirectory() as d:
        subprocess.run(["git", "init", "-q", d], check=True)
        for name, body in files.items():
            path = os.path.join(d, name)
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w", encoding="utf-8") as f:
                f.write(body)
        clean = {k: v for k, v in os.environ.items() if k in ("PATH", "HOME", "LANG")}
        clean.update(env or {})
        r = subprocess.run([sys.executable, SCRIPT, d], capture_output=True, text=True, env=clean)
        assert r.returncode == 0, r.stderr
        return r.stdout


class Classify(unittest.TestCase):
    def kind(self, key, value):
        return env_scan.classify(key, value)

    def test_remote_url_names_the_host(self):
        self.assertEqual(self.kind("DATABASE_URL", "postgres://app@db.example.com:5432/app"),
                         "REMOTE, host db.example.com")

    def test_password_in_url_is_a_secret(self):
        self.assertIn("with a password", self.kind("DATABASE_URL", "postgres://u:p4ss@db.example.com/app"))

    def test_token_as_user_name_in_https_url_is_a_secret(self):
        self.assertIn("with a password", self.kind("REPO_URL", "https://s3cr3tvalue@git.example.com/x.git"))

    def test_bare_ssh_user_is_not_a_secret(self):
        self.assertNotIn("password", self.kind("REPO_URL", "ssh://git@git.example.com/x.git"))

    def test_signed_url_is_a_secret(self):
        for q in ("sig=abc", "X-Amz-Signature=abc", "key=abc", "token=abc", "client_secret=abc"):
            with self.subTest(q=q):
                self.assertIn("with a password", self.kind("ASSET_URL", "https://cdn.example.com/a?" + q))

    def test_local_values(self):
        for v in ("http://localhost:3000", "postgres://u@127.0.0.1/x", "sqlite:///data.db", "redis://db:6379"):
            with self.subTest(v=v):
                kind = self.kind("URL", v)
                self.assertTrue(kind.startswith("local") or kind == "REMOTE, host db", kind)

    def test_host_key_prints_only_what_reads_as_a_host(self):
        self.assertEqual(self.kind("DB_HOST", "db.internal.example.com"), "REMOTE, host db.internal.example.com")
        self.assertEqual(self.kind("DB_HOST", "10.0.4.12"), "REMOTE, host 10.0.4.12")
        self.assertEqual(self.kind("REDIS_HOST", "redis-cache"), "REMOTE, host redis-cache")
        for secret in ("Hunter2Password99", "a8f3k2m9x7q1z5w4", "x9.y8"):
            with self.subTest(secret=secret):
                kind = self.kind("DB_HOST", secret)
                self.assertNotIn(secret.lower(), kind.lower())
                self.assertTrue(kind.startswith("REMOTE"), kind)

    def test_scheme_url_with_unreadable_host_hides_it(self):
        kind = self.kind("WEIRD_URL", "custom://Pa55word12345678/x")
        self.assertNotIn("pa55word", kind.lower())
        self.assertIn("not readable", kind)

    def test_known_tokens(self):
        tokens = [
            "sk-ant-api03-" + "a" * 40, "sk-proj-" + "b" * 40, "sk-" + "c" * 48,
            "ghp_" + "d" * 36, "ghr_" + "d" * 36, "glptt-" + "e" * 20, "hf_" + "f" * 34,
            "whsec_" + "g" * 32, "SG." + "h" * 22 + "." + "i" * 43, "dop_v1_" + "j" * 64,
            "FlyV1 fm2_" + "k" * 40, "shpat_" + "l" * 32, "xapp-1-" + "m" * 30,
            "ASIA" + "N" * 16, "eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxMjM0NTY3ODkwIn0.sig",
            "DefaultEndpointsProtocol=https;AccountName=x;AccountKey=abc==",
        ]
        for t in tokens:
            with self.subTest(t=t[:12]):
                self.assertEqual(self.kind("ANYTHING", t), "looks like a secret")

    def test_placeholders_are_not_hosts(self):
        self.assertEqual(self.kind("API_URL", "<your-api-url>"), "value set")


class ReadableHost(unittest.TestCase):
    def test_accepts_hosts(self):
        for h in ("localhost", "10.1.2.3", "[::1]", "fe80::1", "api.example.co.uk", "db", "redis-1",
                  "ec2-54-1-2-3.eu-west-1.compute.amazonaws.com"):
            with self.subTest(h=h):
                self.assertTrue(env_scan.readable_host(h))

    def test_rejects_what_may_be_a_secret(self):
        for h in ("Hunter2Password99", "x1y2z3w4", "abcdefghijklmnopqrstuvwxyz0123456789", "a.b1", "x9.y8",
                  "eyJhbGci.eyJzdWIi.c2ln"):
            with self.subTest(h=h):
                self.assertFalse(env_scan.readable_host(h))


class Output(unittest.TestCase):
    def test_no_value_is_printed(self):
        secrets = {
            "PASS_IN_URL": "postgres://admin:CorrectHorse1@db.example.com/prod",
            "TOKEN_AS_USER": "https://Zq8TokenValue77@git.example.com/repo.git",
            "API_KEY": "kL9mN2pQ7rS4tV6w",
            "SERVER": "Plaintext9Secret8",
            "STRIPE": "sk_live_" + "x" * 24,
            "SIGNED_URL": "https://bucket.example.com/f?X-Amz-Signature=deadbeefcafe",
        }
        out = run({".env": "".join("{}={}\n".format(k, v) for k, v in secrets.items())})
        for needle in ("CorrectHorse1", "Zq8TokenValue77", "kL9mN2pQ7rS4tV6w", "Plaintext9Secret8",
                       "x" * 24, "deadbeefcafe", "admin"):
            self.assertNotIn(needle, out)
        for key in secrets:
            self.assertIn(key, out)

    def test_mcp_command_prints_only_the_program(self):
        mcp = {"mcpServers": {
            "local": {"command": "/Users/someone/private/bin/my-server", "args": ["--port", "3000"]},
            "leaky": {"command": "run --token ghp_" + "q" * 36},
            "remote": {"url": "https://mcp.example.com/mcp", "headers": {"Authorization": "Bearer Y0uShallN0tPass"}},
        }}
        out = run({".mcp.json": json.dumps(mcp)})
        self.assertIn("command my-server", out)
        self.assertNotIn("/Users/someone", out)
        self.assertNotIn("q" * 36, out)
        self.assertIn("command not readable", out)
        self.assertNotIn("Y0uShallN0tPass", out)
        self.assertIn("host mcp.example.com", out)

    def test_blank_list_and_tracked_secret(self):
        with tempfile.TemporaryDirectory() as d:
            subprocess.run(["git", "init", "-q", d], check=True)
            with open(os.path.join(d, ".env"), "w") as f:
                f.write("DATABASE_URL=postgres://u:p@db.example.com/x\nPORT=3000\n")
            subprocess.run(["git", "-C", d, "add", ".env"], check=True)
            out = subprocess.run([sys.executable, SCRIPT, d], capture_output=True, text=True,
                                 env={"PATH": os.environ["PATH"]}).stdout
        self.assertIn("blank for checks: DATABASE_URL", out)
        self.assertIn("possible secrets in files git tracks: .env DATABASE_URL", out)

    def test_shell_variable_pointing_at_remote_host(self):
        out = run({".env": "PORT=1\n"}, env={"DATABASE_URL": "postgres://u:Sh3llPass@db.example.com/x"})
        self.assertIn("DATABASE_URL (REMOTE, host db.example.com", out)
        self.assertNotIn("Sh3llPass", out)


if __name__ == "__main__":
    unittest.main()
