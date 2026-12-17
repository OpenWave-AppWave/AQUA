"""Tests for the join safety report in join-repos.sh check.

gh, gitleaks and uvx are replaced by small fakes on PATH, so the tests need
no network and give the same result with or without those tools installed.
When the real gitleaks is installed, one more test runs it on a history that
holds a token and checks the token is never printed.
"""

import os
import shutil
import stat
import subprocess
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SCRIPT = os.path.join(ROOT, "plugins", "aqua", "skills", "aqua-adapt", "scripts", "join-repos.sh")
GIT = ["git", "-c", "user.email=test@example.com", "-c", "user.name=test", "-c", "commit.gpgsign=false"]
TOKEN = "ghp_" + "Zx7Qw2Er9Ty4Ui1Op6As3Df8Gh5Jk0LmNbVc"


def write_exe(folder, name, body):
    path = os.path.join(folder, name)
    with open(path, "w") as f:
        f.write("#!/bin/sh\n" + body)
    os.chmod(path, os.stat(path).st_mode | stat.S_IEXEC)


class JoinCheck(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.parent = os.path.join(self.tmp, "project")
        self.bin = os.path.join(self.tmp, "bin")
        os.makedirs(self.bin)
        # uvx: git-filter-repo "runs". gh: visibility from FAKE_VIS_<repo>.
        write_exe(self.bin, "uvx", "exit 0\n")
        write_exe(self.bin, "gh", 'repo=$(echo "$3" | tr "/-" "__")\n'
                                  'eval "v=\\${FAKE_VIS_$repo:-}"\n'
                                  '[ -n "$v" ] || exit 1\necho "$v"\n')

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def repo(self, name, remote=None, files=None):
        path = os.path.join(self.parent, name)
        os.makedirs(path)
        subprocess.run(["git", "init", "-q", "-b", "main", path], check=True)
        for f, body in (files or {"README.md": name}).items():
            with open(os.path.join(path, f), "w") as fh:
                fh.write(body)
            subprocess.run(GIT + ["-C", path, "add", f], check=True)
            subprocess.run(GIT + ["-C", path, "commit", "-q", "-m", "add " + f], check=True)
        if remote:
            subprocess.run(["git", "-C", path, "remote", "add", "origin", remote], check=True)
        return path

    def check(self, *parts, env=None, real_gitleaks=False):
        path = [self.bin]
        if real_gitleaks:
            path.append(os.path.dirname(shutil.which("gitleaks")))
        path += ["/usr/bin", "/bin"]
        e = {"PATH": os.pathsep.join(path), "HOME": self.tmp, "TMPDIR": self.tmp}
        e.update(env or {})
        r = subprocess.run(["bash", SCRIPT, "check", self.parent] + list(parts),
                           capture_output=True, text=True, env=e)
        return r.returncode, r.stdout + r.stderr

    def test_all_public_and_clean(self):
        write_exe(self.bin, "gitleaks", "exit 0\n")
        self.repo("web", "https://github.com/acme/web.git")
        self.repo("api", "git@github.com:acme/api.git")
        code, out = self.check("web", "api", env={"FAKE_VIS_acme_web": "PUBLIC", "FAKE_VIS_acme_api": "PUBLIC"})
        self.assertEqual(code, 0, out)
        self.assertIn("ok: every part is public and no history holds a possible secret", out)
        self.assertNotIn("ASK:", out)

    def test_private_or_unknown_part_asks(self):
        write_exe(self.bin, "gitleaks", "exit 0\n")
        self.repo("web", "https://github.com/acme/web.git")
        self.repo("api", "https://gitlab.example.com/acme/api.git")
        self.repo("lib")
        self.repo("ops", "ssh://git@github.com/acme/ops")
        code, out = self.check("web", "api", "lib", "ops",
                               env={"FAKE_VIS_acme_web": "PRIVATE"})
        self.assertIn("visibility: private", out)
        self.assertIn("visibility: unknown (remote is not on GitHub", out)
        self.assertIn("visibility: local only (no remote)", out)
        self.assertIn("visibility: unknown (gh could not read it", out)
        self.assertIn("ASK: not known to be public: web: private; api: unknown", out)
        self.assertIn("lib: local only", out)

    def test_credential_in_remote_url_is_not_printed(self):
        write_exe(self.bin, "gitleaks", "exit 0\n")
        self.repo("web", "https://" + TOKEN + "@github.com/acme/web.git")
        code, out = self.check("web", env={"FAKE_VIS_acme_web": "PUBLIC"})
        self.assertIn("visibility: public", out)
        self.assertNotIn(TOKEN, out)

    def test_history_findings_ask_without_values(self):
        write_exe(self.bin, "gitleaks",
                  'while [ $# -gt 0 ]; do [ "$1" = --report-path ] && out=$2; shift; done\n'
                  'printf "RuleID,Commit,File,SymlinkFile,Secret,Match\\n'
                  'github-pat,abc,config/old.env,,REDACTED,REDACTED\\n" > "$out"\nexit 3\n')
        self.repo("web", "https://github.com/acme/web.git")
        code, out = self.check("web", env={"FAKE_VIS_acme_web": "PUBLIC"})
        self.assertIn("1 finding(s): github-pat in config/old.env", out)
        self.assertIn("ASK: possible secrets in the history of: web", out)

    def test_without_gitleaks_says_not_scanned(self):
        self.repo("web", "https://github.com/acme/web.git")
        code, out = self.check("web", env={"FAKE_VIS_acme_web": "PUBLIC"})
        self.assertIn("history: not scanned (gitleaks not installed)", out)
        self.assertIn("ASK: history not scanned for secrets: web: (gitleaks not installed)", out)

    def test_report_files_are_removed(self):
        write_exe(self.bin, "gitleaks", "exit 0\n")
        self.repo("web", "https://github.com/acme/web.git")
        self.check("web", env={"FAKE_VIS_acme_web": "PUBLIC"})
        self.assertEqual([n for n in os.listdir(self.tmp) if n.startswith("aqua-join-")], [])

    @unittest.skipUnless(shutil.which("gitleaks"), "gitleaks not installed")
    def test_real_gitleaks_finds_a_removed_token_and_ignores_the_repo_allowlist(self):
        path = self.repo("web", "https://github.com/acme/web.git", {"app.env": "GITHUB_TOKEN=" + TOKEN + "\n"})
        subprocess.run(GIT + ["-C", path, "rm", "-q", "app.env"], check=True)
        with open(os.path.join(path, ".gitleaks.toml"), "w") as f:
            f.write('[allowlist]\npaths = ["app.env"]\n')
        subprocess.run(GIT + ["-C", path, "add", ".gitleaks.toml"], check=True)
        subprocess.run(GIT + ["-C", path, "commit", "-q", "-m", "remove"], check=True)
        code, out = self.check("web", env={"FAKE_VIS_acme_web": "PUBLIC"}, real_gitleaks=True)
        self.assertIn("in app.env", out)
        self.assertNotIn(TOKEN, out)
        self.assertNotIn(TOKEN[4:], out)

    def test_build_does_not_scan(self):
        write_exe(self.bin, "gitleaks", "echo SCANNED >&2; exit 0\n")
        write_exe(self.bin, "gh", "echo CALLED >&2; exit 1\n")
        self.repo("web", "https://github.com/acme/web.git")
        e = {"PATH": os.pathsep.join([self.bin, "/usr/bin", "/bin"]), "HOME": self.tmp, "TMPDIR": self.tmp}
        r = subprocess.run(["bash", SCRIPT, "build", self.parent, "web"], capture_output=True, text=True, env=e)
        self.assertNotIn("SCANNED", r.stdout + r.stderr)
        self.assertNotIn("CALLED", r.stdout + r.stderr)


if __name__ == "__main__":
    unittest.main()
