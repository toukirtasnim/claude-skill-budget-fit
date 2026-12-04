"""Tests for the listing-budget simulation.

Run: python3 -m unittest discover tests -v
"""

import os
import unittest

from skill_budget_fit.scan import Skill, scan_skills
from skill_budget_fit.simulate import (
    DEFAULT_BUDGET_CHARS,
    PER_ENTRY_CAP_CHARS,
    estimate_tokens,
    simulate,
)

FIXTURES = os.path.join(os.path.dirname(__file__), "fixtures")
SMALL = os.path.join(FIXTURES, "small-library")


class TestSimulation(unittest.TestCase):
    def test_default_budget_is_30000(self):
        self.assertEqual(DEFAULT_BUDGET_CHARS, 30_000)

    def test_per_entry_cap_is_1536(self):
        self.assertEqual(PER_ENTRY_CAP_CHARS, 1_536)

    def test_estimate_tokens_is_chars_over_four(self):
        self.assertEqual(estimate_tokens(100), 25)
        self.assertEqual(estimate_tokens(7_693 * 4), 7_693)

    def test_small_library_under_budget_but_has_one_failure(self):
        sim = simulate(scan_skills(SMALL))
        self.assertLess(sim.total_chars, sim.budget_chars)
        self.assertEqual(sim.failures, 2)  # broken + badfm
        # A failure still makes the run not-fit overall.
        self.assertFalse(sim.fits)

    def test_over_cap_skill_truncated_at_1536(self):
        sim = simulate(scan_skills(SMALL))
        entry = {e.skill.name: e for e in sim.entries}["long"]
        self.assertGreater(entry.effective_chars, PER_ENTRY_CAP_CHARS)
        self.assertEqual(entry.entry_chars, PER_ENTRY_CAP_CHARS)
        self.assertEqual(entry.verdict, "OVER-CAP")

    def test_manual_only_skill_costs_zero(self):
        sim = simulate(scan_skills(SMALL))
        entry = {e.skill.name: e for e in sim.entries}["manual"]
        self.assertEqual(entry.entry_chars, 0)
        self.assertEqual(entry.verdict, "MANUAL-ONLY")

    def test_no_description_skill_costs_zero_and_flagged(self):
        sim = simulate(scan_skills(SMALL))
        entry = {e.skill.name: e for e in sim.entries}["nodesc"]
        self.assertEqual(entry.entry_chars, 0)
        self.assertEqual(entry.verdict, "NO-DESCRIPTION")

    def test_missing_file_is_fail(self):
        sim = simulate(scan_skills(SMALL))
        entry = {e.skill.name: e for e in sim.entries}["broken"]
        self.assertEqual(entry.verdict, "FAIL")
        self.assertIn("missing SKILL.md", entry.detail)

    def test_missing_file_state_is_unreadable_not_off(self):
        # A skill that cannot be read is not "off" — it is unreadable.
        # Showing [off] would mislead a user into thinking it is switched off.
        sim = simulate(scan_skills(SMALL))
        entry = {e.skill.name: e for e in sim.entries}["broken"]
        self.assertEqual(entry.state, "unreadable")

    def test_over_budget_marks_everything_at_risk(self):
        skills = [
            Skill(name="a", folder="/tmp/a", description="x" * 600),
            Skill(name="b", folder="/tmp/b", description="y" * 600),
        ]
        sim = simulate(skills, budget_chars=1_000)
        self.assertFalse(sim.fits)
        self.assertEqual(sim.total_chars, 1_200)
        self.assertEqual(sim.dropped_chars, 200)
        self.assertEqual(sim.at_risk, 2)
        self.assertEqual({e.verdict for e in sim.entries}, {"AT-RISK"})

    def test_name_only_skill_is_not_at_risk_when_over_budget(self):
        # A name-only entry has no description in the listing, so there is
        # nothing for Claude to drop: it stays FITS and is never counted.
        skills = [
            Skill(name="a", folder="/tmp/a", description="x" * 600),
            Skill(name="b", folder="/tmp/b", description="y" * 1_200),
        ]
        sim = simulate(skills, budget_chars=1_000, overrides={"a": "name-only"})
        entries = {e.skill.name: e for e in sim.entries}
        self.assertEqual(entries["a"].verdict, "FITS")
        self.assertEqual(entries["b"].verdict, "AT-RISK")
        self.assertEqual(sim.at_risk, 1)

    def test_under_budget_keeps_fits_verdicts(self):
        skills = [Skill(name="a", folder="/tmp/a", description="short desc")]
        sim = simulate(skills, budget_chars=1_000)
        self.assertTrue(sim.fits)
        self.assertEqual(sim.entries[0].verdict, "FITS")

    def test_name_only_override_costs_name_plus_overhead(self):
        skills = [Skill(name="abcdef", folder="/tmp/a", description="d" * 500)]
        sim = simulate(skills, budget_chars=1_000, overrides={"abcdef": "name-only"})
        self.assertEqual(sim.entries[0].entry_chars, len("abcdef") + 10)
        self.assertEqual(sim.entries[0].verdict, "FITS")

    def test_off_override_costs_zero(self):
        skills = [Skill(name="abcdef", folder="/tmp/a", description="d" * 500)]
        sim = simulate(skills, budget_chars=1_000, overrides={"abcdef": "off"})
        self.assertEqual(sim.entries[0].entry_chars, 0)
        self.assertEqual(sim.entries[0].verdict, "OFF")

    def test_unknown_override_state_treated_as_on(self):
        skills = [Skill(name="abcdef", folder="/tmp/a", description="d" * 100)]
        sim = simulate(skills, budget_chars=1_000, overrides={"abcdef": "banana"})
        self.assertEqual(sim.entries[0].entry_chars, 100)

    def test_when_to_use_counts_toward_entry(self):
        skill = Skill(
            name="q", folder="/tmp/q", description="d" * 100, when_to_use="w" * 100
        )
        sim = simulate([skill], budget_chars=1_000)
        # description (100) + one space + when_to_use (100) = 201
        self.assertEqual(sim.entries[0].entry_chars, 201)
        self.assertEqual(sim.entries[0].effective_chars, 201)

    def test_empty_library_fits(self):
        self.assertTrue(simulate([]).fits)
        self.assertEqual(simulate([]).total_chars, 0)


if __name__ == "__main__":
    unittest.main()
