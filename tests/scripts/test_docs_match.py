"""The docs name what the repository really holds: skills, eval cases, PR
scopes and pages. A new one that the docs do not list fails here."""

import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DOCS = ROOT / "site" / "content" / "docs"
CONTRIBUTING = (DOCS / "contributing.mdx", DOCS / "contributing.pl.mdx")
SKILLS = sorted(p.parent.name for p in (ROOT / "plugins/aqua/skills").glob("*/SKILL.md"))


class DocsMatch(unittest.TestCase):
    def test_eval_cases(self):
        evals = ROOT / "plugins/aqua/evals"
        cases = sorted(p.parent.name for p in evals.glob("*/prompt.md"))
        self.assertTrue(cases)
        for page in CONTRIBUTING:
            table = page.read_text(encoding="utf-8").split("### Eval", 1)[1].split("```", 1)[0]
            self.assertEqual(cases, sorted(re.findall(r"^\| `([\w-]+)` \|", table, re.M)), page.name)

    def test_skills(self):
        for page in CONTRIBUTING:
            tree = page.read_text(encoding="utf-8").split("</Files>", 1)[0]
            self.assertEqual(SKILLS, sorted(set(re.findall(r'<Folder name="(aqua(?:-\w+)?)" />', tree))), page.name)
        for readme in ("README.md", "README.pl.md"):
            text = (ROOT / readme).read_text(encoding="utf-8")
            self.assertEqual([], [s for s in SKILLS if "`{}`".format(s) not in text and s != "aqua"], readme)
        for form in ("bug_report", "feature_request", "question"):
            text = (ROOT / ".github/ISSUE_TEMPLATE" / (form + ".yml")).read_text(encoding="utf-8")
            self.assertEqual([], [s for s in SKILLS if s != "aqua" and "- " + s + "\n" not in text], form)

    def test_scopes(self):
        workflow = (ROOT / ".github/workflows/pr-title.yml").read_text(encoding="utf-8")
        scopes = re.search(r"scopes='([^']+)'", workflow)[1].split("|")
        rules = (ROOT / ".claude/CLAUDE.md").read_text(encoding="utf-8")
        listed = re.search(r"Scope is optional\. Scopes: ([^.]+)\.", rules)[1].split(", ")
        self.assertEqual(sorted(scopes), sorted(listed), "CLAUDE.md")
        for page in CONTRIBUTING:
            row = re.search(r"^\| `feat`.*\| (.+) \|$", page.read_text(encoding="utf-8"), re.M)[1]
            self.assertEqual(sorted(scopes), sorted(re.findall(r"`([\w-]+)`", row)), page.name)

    def test_menus(self):
        for lang in ("", ".pl"):
            for meta in DOCS.rglob("meta{}.json".format(lang)):
                pages = json.loads(meta.read_text(encoding="utf-8")).get("pages")
                if not pages or "..." in pages:
                    continue
                here = {p.name.split(".")[0] for p in meta.parent.glob("*.mdx")}
                self.assertEqual(set(), here - set(pages), "{} is not in {}".format(here - set(pages), meta))

    def test_every_page_has_both_languages(self):
        en = {p.relative_to(DOCS).as_posix()[:-4] for p in DOCS.rglob("*.mdx") if not p.name.endswith(".pl.mdx")}
        pl = {p.relative_to(DOCS).as_posix()[:-7] for p in DOCS.rglob("*.pl.mdx")}
        self.assertEqual(en, pl)

    def test_polish_links_stay_in_polish(self):
        for page in DOCS.rglob("*.pl.mdx"):
            text = page.read_text(encoding="utf-8")
            self.assertEqual([], re.findall(r'(?:\]\(|href=")(/docs[^)"]*)', text), page.relative_to(DOCS).as_posix())


if __name__ == "__main__":
    unittest.main()
