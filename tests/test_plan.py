"""Tests for the trim plan, overrides plan, and applying overrides.

Run: python3 -m unittest discover tests -v
"""

import json
import os
import tempfile
import unittest

from skill_budget_fit.plan import (
    apply_overrides,
    build_overrides_plan,
    build_trim_plan,
    projected_total_after_overrides,
    read_overrides,
    trim_description,
    write_trimmed,
)
from skill_budget_fit.scan import Skill, scan_skills

FIXTURES = os.path.join(os.path.dirname(__file__), "fixtures")
SMALL = os.path.join(FIXTURES, "small-library")


def _skills():
    return [
        Skill(name="a", folder="/tmp/a", description="desc a"),
        Skill(name="b", folder="/tmp/b", description="desc b"),
        Skill(name="c", folder="/tmp/c", description="desc c"),
        Skill(
            name="m",
            folder="/tmp/m",
            description="desc m",
            disable_model_invocation=True,
        ),
        Skill(name="n", folder="/tmp/n", description=""),
    ]


class TestTrimDescription(unittest.TestCase):
    def test_short_description_unchanged(self):
        self.assertEqual(trim_description("Short and clear.", 130), "Short and clear.")

    def test_empty_description_stays_empty(self):
        self.assertEqual(trim_description("", 130), "")
        self.assertEqual(trim_description("   ", 130), "")

    def test_keeps_first_sentence(self):
        text = (
            "Do the first thing well. Then do a second thing, and a third, "
            "and a fourth, and a fifth, and a sixth, and a seventh thing, "
            "and an eighth thing, and a ninth thing too."
        )
        self.assertEqual(trim_description(text, 130), "Do the first thing well.")

    def test_cuts_long_first_sentence_at_word_boundary(self):
        text = (
            "Review every API endpoint in this repo for missing auth checks, "
            "inconsistent error responses, and undocumented query parameters "
            "before release."
        )
        trimmed = trim_description(text, 130)
        self.assertLessEqual(len(trimmed), 130)
        self.assertTrue(trimmed.startswith("Review every API endpoint"))
        self.assertFalse(text.startswith(trimmed + "x"))  # no split word

    def test_does_not_dangle_on_the(self):
        text = (
            "Audit this page for keyboard navigation, screen reader labels, "
            "colour contrast, and focus order, then list each issue with the "
            "screenshots."
        )
        trimmed = trim_description(text, 130)
        self.assertFalse(trimmed.endswith(" the"))
        self.assertFalse(trimmed.endswith(" with"))

    def test_never_invents_words(self):
        text = "Fix the bug. " * 40
        trimmed = trim_description(text, 130)
        self.assertTrue(text.startswith(trimmed))

    def test_target_of_one_word(self):
        self.assertEqual(trim_description("Hello world this is long", 5), "Hello")

    def test_cut_mid_sentence_gets_ellipsis(self):
        text = (
            "Review every API endpoint in this repo for missing auth checks, "
            "inconsistent error responses, and undocumented query parameters "
            "before release."
        )
        trimmed = trim_description(text, 130)
        self.assertLessEqual(len(trimmed), 130)
        self.assertTrue(trimmed.endswith("…"))

    def test_complete_first_sentence_has_no_ellipsis(self):
        text = (
            "Do the first thing well. Then do a second thing, and a third, "
            "and a fourth, and a fifth, and a sixth, and a seventh thing, "
            "and an eighth thing, and a ninth thing too."
        )
        self.assertEqual(trim_description(text, 130), "Do the first thing well.")

    def test_retrimming_never_doubles_the_ellipsis(self):
        already_trimmed = (
            "Review every API endpoint in this repo for missing auth checks, "
            "inconsistent error responses, and undocumented query parameters… "
            "When the user asks for an API review."
        )
        trimmed = trim_description(already_trimmed, 130)
        self.assertNotIn("……", trimmed)
        self.assertTrue(trimmed.endswith("…"))


class TestTrimPlan(unittest.TestCase):
    def test_only_lists_skills_over_target(self):
        plan = build_trim_plan(scan_skills(SMALL), 130)
        names = [item["name"] for item in plan]
        self.assertIn("long", names)
        self.assertNotIn("good", names)  # 49 chars, already fits
        self.assertNotIn("manual", names)  # manual-only: not in the listing
        self.assertNotIn("nodesc", names)

    def test_reports_chars_saved(self):
        plan = build_trim_plan(scan_skills(SMALL), 130)
        item = {p["name"]: p for p in plan}["long"]
        # Listing basis: the "long" description is over the 1,536 cap, so
        # the listing only ever held 1,536 of it.
        self.assertEqual(item["before_chars"], 1_536)
        self.assertLessEqual(item["after_chars"], 130)
        self.assertEqual(
            item["saved_chars"], item["before_chars"] - item["after_chars"]
        )

    def test_over_cap_with_when_to_use_saves_listing_chars(self):
        # 2,500 raw characters, but the listing caps the entry at 1,536
        # and the 80-char when_to_use survives trimming, so the listing
        # saving is 1,536 - 99 = 1,437, not the 2,482 raw characters.
        skill = Skill(
            name="synth",
            folder="synth",
            description="Do the thing well. " + "x" * 2400,
            when_to_use="W" * 80,
        )
        [item] = build_trim_plan([skill], 130)
        self.assertEqual(item["trimmed"], "Do the thing well.")
        self.assertEqual(item["before_chars"], 1_536)
        self.assertEqual(item["after_chars"], 99)
        self.assertEqual(item["saved_chars"], 1_437)


class TestWriteTrimmed(unittest.TestCase):
    def test_writes_copies_and_leaves_originals(self):
        with tempfile.TemporaryDirectory() as tmp:
            skills = scan_skills(SMALL)
            out = os.path.join(tmp, "trimmed")
            written = write_trimmed(skills, 130, out)
            self.assertEqual(len(written), 1)  # only "long" needs trimming
            self.assertTrue(written[0].endswith(os.path.join("long", "SKILL.md")))
            with open(written[0], encoding="utf-8") as handle:
                text = handle.read()
            self.assertIn("description: Fix the failing test suite", text)
            self.assertIn("Body.", text)  # body preserved
            # Original untouched.
            with open(os.path.join(SMALL, "long", "SKILL.md"), encoding="utf-8") as handle:
                self.assertGreater(len(handle.read()), 2_000)

    def test_handles_folded_description(self):
        skill = Skill(
            name="folded",
            folder="/tmp/folded",
            path=os.path.join(SMALL, "folded", "SKILL.md"),
            description="Folded description across two lines for the test. "
            + "More words here to push it over the target length for trimming.",
        )
        with tempfile.TemporaryDirectory() as tmp:
            written = write_trimmed([skill], 40, tmp)
            self.assertEqual(len(written), 1)
            with open(written[0], encoding="utf-8") as handle:
                text = handle.read()
            self.assertIn("description: Folded description across two", text)
            # Block scalar replaced by one line.
            self.assertNotIn(">", text.split("---")[1])

    def test_quotes_trimmed_description_with_colon_and_hash(self):
        # Regression test: a trimmed description containing ": " or " #"
        # must be written quoted. Bare, ": " breaks YAML parsing and
        # " #" silently turns the rest into a comment.
        with tempfile.TemporaryDirectory() as tmp:
            skills_dir = os.path.join(tmp, "skills")
            api_dir = os.path.join(skills_dir, "api-helper")
            os.makedirs(api_dir)
            description = (
                "Review the API: check every endpoint for missing auth, "
                "inconsistent errors, undocumented params, slow queries, and "
                "stale docs, then write a short summary for the team. "
                "Fix #1 priority items first."
            )
            with open(os.path.join(api_dir, "SKILL.md"), "w") as handle:
                handle.write(
                    '---\nname: api-helper\ndescription: "'
                    + description
                    + '"\n---\n\nBody.\n'
                )
            skills = scan_skills(skills_dir)
            [item] = build_trim_plan(skills, 130)
            self.assertIn(": ", item["trimmed"])
            out = os.path.join(tmp, "trimmed")
            written = write_trimmed(skills, 130, out)
            self.assertEqual(len(written), 1)
            with open(written[0], encoding="utf-8") as handle:
                text = handle.read()
            line = [l for l in text.splitlines() if l.startswith("description:")][0]
            value = line.split(":", 1)[1].strip()
            # Valid YAML double-quoted scalar: parses back exactly.
            self.assertEqual(json.loads(value), item["trimmed"])
            # And the tool's own re-scan agrees.
            rescanned = scan_skills(out)
            self.assertEqual(rescanned[0].description, item["trimmed"])

    def test_quotes_trimmed_description_with_quote_and_backslash(self):
        # A description containing " and \ must also round-trip exactly.
        with tempfile.TemporaryDirectory() as tmp:
            skills_dir = os.path.join(tmp, "skills")
            build_dir = os.path.join(skills_dir, "build-helper")
            os.makedirs(build_dir)
            description = (
                'Fix the "build": make it green, then check the C:\\docs '
                "folder, and report back to the team with a summary of what "
                "changed and why it matters for the release."
            )
            with open(os.path.join(build_dir, "SKILL.md"), "w") as handle:
                handle.write(
                    "---\nname: build-helper\ndescription: '"
                    + description
                    + "'\n---\n\nBody.\n"
                )
            skills = scan_skills(skills_dir)
            [item] = build_trim_plan(skills, 130)
            out = os.path.join(tmp, "trimmed")
            written = write_trimmed(skills, 130, out)
            self.assertEqual(len(written), 1)
            with open(written[0], encoding="utf-8") as handle:
                text = handle.read()
            line = [l for l in text.splitlines() if l.startswith("description:")][0]
            value = line.split(":", 1)[1].strip()
            self.assertEqual(json.loads(value), item["trimmed"])
            rescanned = scan_skills(out)
            self.assertEqual(rescanned[0].description, item["trimmed"])

    def test_ignores_evil_frontmatter_names(self):
        # Regression test (path traversal): a frontmatter name must never
        # decide where a file is written. The output directory is named
        # after the skill's folder on disk, and nothing may escape out_dir.
        with tempfile.TemporaryDirectory() as tmp:
            evil_dir = os.path.join(tmp, "skills")
            for folder, evil_name in (
                ("evil", "../../escape"),
                ("abs", "/tmp/abs-escape-xyz"),
            ):
                skill_dir = os.path.join(evil_dir, folder)
                os.makedirs(skill_dir)
                with open(os.path.join(skill_dir, "SKILL.md"), "w") as handle:
                    handle.write(
                        "---\nname: "
                        + evil_name
                        + "\ndescription: "
                        + "A very long description that needs trimming. " * 10
                        + "\n---\n\nBody.\n"
                    )
            skills = scan_skills(evil_dir)
            out = os.path.join(tmp, "trimmed")
            written = write_trimmed(skills, 130, out)
            self.assertEqual(len(written), 2)
            for path in written:
                self.assertTrue(
                    path.startswith(out + os.sep),
                    f"{path} escaped the output directory",
                )
            self.assertTrue(os.path.isfile(os.path.join(out, "evil", "SKILL.md")))
            self.assertTrue(os.path.isfile(os.path.join(out, "abs", "SKILL.md")))
            self.assertFalse(os.path.exists(os.path.join(tmp, "escape")))
            self.assertFalse(os.path.exists("/tmp/abs-escape-xyz"))


class TestOverridesPlan(unittest.TestCase):
    def test_demotes_everything_except_keep(self):
        plan = build_overrides_plan(_skills(), ["a"])
        self.assertEqual(plan, {"b": "name-only", "c": "name-only"})

    def test_restores_kept_skill_that_was_demoted(self):
        plan = build_overrides_plan(_skills(), ["a"], {"a": "name-only"})
        self.assertEqual(plan, {"a": "on", "b": "name-only", "c": "name-only"})

    def test_never_sets_off(self):
        plan = build_overrides_plan(_skills(), [], {"b": "off"})
        self.assertEqual(plan, {"a": "name-only", "c": "name-only"})
        self.assertNotIn("b", plan)  # already off: left alone, never re-set

    def test_skips_manual_and_nodesc(self):
        plan = build_overrides_plan(_skills(), [])
        self.assertNotIn("m", plan)
        self.assertNotIn("n", plan)

    def test_empty_when_nothing_changes(self):
        plan = build_overrides_plan(_skills(), ["a", "b", "c"], {})
        self.assertEqual(plan, {})

    def test_projected_total_after_overrides(self):
        total = projected_total_after_overrides(
            _skills(), {"b": "name-only", "c": "name-only"}, 30_000
        )
        # a full (6) + b name-only (1+10) + c name-only (1+10) = 28
        self.assertEqual(total, 28)


class TestReadApplyOverrides(unittest.TestCase):
    def test_read_returns_empty_without_file(self):
        self.assertEqual(read_overrides(None), {})
        self.assertEqual(read_overrides("/tmp/does-not-exist-settings.json"), {})

    def test_read_fixture(self):
        self.assertEqual(
            read_overrides(os.path.join(FIXTURES, "settings.json")),
            {"good": "name-only"},
        )

    def test_read_rejects_bad_json(self):
        with self.assertRaisesRegex(ValueError, "not valid JSON"):
            read_overrides(os.path.join(FIXTURES, "settings-bad.json"))

    def test_read_rejects_non_object(self):
        with self.assertRaisesRegex(ValueError, "must contain a JSON object"):
            read_overrides(os.path.join(FIXTURES, "settings-not-object.json"))

    def test_apply_merges_and_preserves_other_keys(self):
        with tempfile.TemporaryDirectory() as tmp:
            settings = os.path.join(tmp, "settings.json")
            with open(settings, "w") as handle:
                json.dump({"theme": "dark", "skillOverrides": {"a": "off"}}, handle)
            count, backup = apply_overrides(settings, {"b": "name-only"})
            self.assertEqual(count, 1)
            self.assertIsNotNone(backup)
            self.assertTrue(os.path.isfile(backup))
            with open(settings, encoding="utf-8") as handle:
                data = json.load(handle)
            self.assertEqual(data["theme"], "dark")
            self.assertEqual(
                data["skillOverrides"], {"a": "off", "b": "name-only"}
            )
            with open(backup, encoding="utf-8") as handle:
                self.assertEqual(
                    json.load(handle)["skillOverrides"], {"a": "off"}
                )

    def test_apply_creates_file_when_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            settings = os.path.join(tmp, "new-settings.json")
            count, backup = apply_overrides(settings, {"b": "name-only"})
            self.assertEqual(count, 1)
            self.assertIsNone(backup)
            with open(settings, encoding="utf-8") as handle:
                self.assertEqual(
                    json.load(handle)["skillOverrides"], {"b": "name-only"}
                )

    def test_apply_refuses_bad_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            settings = os.path.join(tmp, "settings.json")
            with open(settings, "w") as handle:
                handle.write("{not json")
            with self.assertRaisesRegex(ValueError, "not valid JSON"):
                apply_overrides(settings, {"b": "name-only"})
            with open(settings, encoding="utf-8") as handle:
                self.assertEqual(handle.read(), "{not json")  # untouched

    def test_apply_empty_plan_changes_nothing(self):
        with tempfile.TemporaryDirectory() as tmp:
            settings = os.path.join(tmp, "settings.json")
            original = json.dumps({"theme": "dark", "skillOverrides": {"a": "off"}})
            with open(settings, "w") as handle:
                handle.write(original)
            count, backup = apply_overrides(settings, {})
            self.assertEqual((count, backup), (0, None))
            with open(settings, encoding="utf-8") as handle:
                self.assertEqual(handle.read(), original)  # untouched
            self.assertFalse(os.path.exists(settings + ".bak"))

    def test_apply_refuses_non_object_overrides_without_backup(self):
        with tempfile.TemporaryDirectory() as tmp:
            settings = os.path.join(tmp, "settings.json")
            with open(settings, "w") as handle:
                handle.write(json.dumps({"skillOverrides": ["not", "an", "object"]}))
            with self.assertRaisesRegex(ValueError, "must be an object"):
                apply_overrides(settings, {"b": "name-only"})
            self.assertFalse(os.path.exists(settings + ".bak"))  # no stray backup


if __name__ == "__main__":
    unittest.main()
