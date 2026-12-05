"""Repository lint: keeps the skills publishable (no private-environment leftovers, no dead links)."""
import glob
import os
import re
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKILLS = sorted(d for d in glob.glob(os.path.join(ROOT, "skills", "*")) if os.path.isdir(d))
MD_FILES = [os.path.join(ROOT, "README.md"), os.path.join(ROOT, "CHANGELOG.md")] + \
    glob.glob(os.path.join(ROOT, "skills", "**", "*.md"), recursive=True)
FORBIDDEN = ["muse.", "/opt/muse", "custom-skills", "concept-driven-ux", "tracked item", "クラウドブラウザ", "他のチャット"]


def read(p):
    with open(p, encoding="utf-8") as f:
        return f.read()


class RepoLint(unittest.TestCase):
    def test_four_skills(self):
        self.assertEqual([os.path.basename(s) for s in SKILLS],
                         ["store-listing-assets-skill", "store-rejection-check-skill",
                          "store-review-readiness-skill", "store-submission-workflow-skill"])

    def test_frontmatter(self):
        for s in SKILLS:
            text = read(os.path.join(s, "SKILL.md"))
            m = re.match(r"^---\nname: (\S+)\ndescription: (.+)\n---\n", text)
            self.assertIsNotNone(m, s)
            self.assertEqual(m.group(1), os.path.basename(s))
            self.assertLessEqual(len(m.group(2)), 1024, s)
            self.assertGreater(len(m.group(2)), 80, s)

    def test_relative_links_exist(self):
        for p in MD_FILES:
            for target in re.findall(r"\]\((?!https?://|#)([^)\s]+)\)", read(p)):
                path = os.path.normpath(os.path.join(os.path.dirname(p), target.split("#")[0]))
                self.assertTrue(os.path.exists(path), f"{os.path.relpath(p, ROOT)} -> {target}")

    def test_no_private_environment_leftovers(self):
        for p in MD_FILES:
            if os.path.basename(p) == "CHANGELOG.md":
                continue
            text = read(p)
            for word in FORBIDDEN:
                self.assertNotIn(word, text, f"{os.path.relpath(p, ROOT)} contains {word!r}")

    def test_agents_yaml_complete(self):
        for s in SKILLS:
            text = read(os.path.join(s, "agents", "openai.yaml"))
            self.assertIn(f"${os.path.basename(s)}", text)
            m = re.search(r'short_description: "(.+)"', text)
            self.assertIsNotNone(m, s)
            self.assertTrue(m.group(1)[-1] not in "1技", s)  # guards the previously truncated strings
            self.assertLessEqual(len(m.group(1)), 80, s)

    def test_script_paths_are_relative(self):
        for s in SKILLS:
            self.assertNotIn("~/workspace", read(os.path.join(s, "SKILL.md")))


if __name__ == "__main__":
    unittest.main()
