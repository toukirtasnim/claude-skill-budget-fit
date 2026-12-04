"""Tests for frontmatter parsing and skills-folder scanning.

Run: python3 -m unittest discover tests -v
"""

import os
import tempfile
import unittest

from skill_budget_fit.scan import parse_frontmatter, scan_skills

FIXTURES = os.path.join(os.path.dirname(__file__), "fixtures")
SMALL = os.path.join(FIXTURES, "small-library")


class TestParseFrontmatter(unittest.TestCase):
    def test_plain_frontmatter(self):
        fields, raw, body = parse_frontmatter(
            "---\nname: good\ndescription: Do the thing.\n---\n\nBody here.\n"
        )
        self.assertEqual(fields["name"], "good")
        self.assertEqual(fields["description"], "Do the thing.")
        self.assertEqual(body.strip(), "Body here.")
        self.assertTrue(raw.startswith("---"))

    def test_quoted_description(self):
        fields, _, _ = parse_frontmatter(
            '---\nname: q\ndescription: "Check the API, then write it."\n---\n'
        )
        self.assertEqual(fields["description"], "Check the API, then write it.")

    def test_single_quoted_description(self):
        fields, _, _ = parse_frontmatter(
            "---\nname: q\ndescription: 'Single quoted value.'\n---\n"
        )
        self.assertEqual(fields["description"], "Single quoted value.")

    def test_folded_block_scalar(self):
        fields, _, _ = parse_frontmatter(
            "---\nname: f\ndescription: >\n  First line\n  second line.\n---\n"
        )
        self.assertEqual(fields["description"], "First line second line.")

    def test_literal_block_scalar(self):
        fields, _, _ = parse_frontmatter(
            "---\nname: f\ndescription: |\n  Line one.\n  Line two.\n---\n"
        )
        self.assertEqual(fields["description"], "Line one.\nLine two.")

    def test_missing_frontmatter_raises(self):
        with self.assertRaisesRegex(ValueError, "missing frontmatter"):
            parse_frontmatter("No frontmatter here.\n")

    def test_unclosed_frontmatter_raises(self):
        with self.assertRaisesRegex(ValueError, "never closes"):
            parse_frontmatter("---\nname: x\ndescription: y\n")


class TestScanSkills(unittest.TestCase):
    def test_finds_all_skills_sorted(self):
        skills = scan_skills(SMALL)
        names = [s.name for s in skills]
        self.assertEqual(names, sorted(names))
        self.assertEqual(
            names,
            ["badfm", "broken", "folded", "good", "long", "manual", "nodesc", "quoted"],
        )

    def test_good_skill_fields(self):
        skill = {s.name: s for s in scan_skills(SMALL)}["good"]
        self.assertEqual(
            skill.description, "Review pull requests for bugs and missing tests."
        )
        self.assertTrue(skill.has_frontmatter)
        self.assertFalse(skill.disable_model_invocation)
        self.assertTrue(skill.path.endswith("good/SKILL.md"))

    def test_manual_skill_flag(self):
        skill = {s.name: s for s in scan_skills(SMALL)}["manual"]
        self.assertTrue(skill.disable_model_invocation)

    def test_missing_skill_file_flagged_not_skipped(self):
        skill = {s.name: s for s in scan_skills(SMALL)}["broken"]
        self.assertIsNone(skill.path)
        self.assertIn("missing SKILL.md", skill.frontmatter_error)

    def test_bad_frontmatter_flagged(self):
        skill = {s.name: s for s in scan_skills(SMALL)}["badfm"]
        self.assertIn("missing frontmatter", skill.frontmatter_error)

    def test_when_to_use_and_folded(self):
        by_name = {s.name: s for s in scan_skills(SMALL)}
        self.assertEqual(
            by_name["quoted"].when_to_use, "When the user asks for an API review."
        )
        self.assertEqual(
            by_name["folded"].description,
            "Folded description across two lines for the test.",
        )

    def test_empty_folder_returns_no_skills(self):
        self.assertEqual(
            scan_skills(os.path.join(FIXTURES, "empty-library")), []
        )

    def test_skips_hidden_folders(self):
        with tempfile.TemporaryDirectory() as tmp:
            hidden = os.path.join(tmp, ".hidden")
            os.mkdir(hidden)
            with open(os.path.join(hidden, "SKILL.md"), "w") as handle:
                handle.write("---\nname: hidden\ndescription: x\n---\n")
            visible = os.path.join(tmp, "real")
            os.mkdir(visible)
            with open(os.path.join(visible, "SKILL.md"), "w") as handle:
                handle.write("---\nname: real\ndescription: y\n---\n")
            self.assertEqual([s.name for s in scan_skills(tmp)], ["real"])


if __name__ == "__main__":
    unittest.main()
