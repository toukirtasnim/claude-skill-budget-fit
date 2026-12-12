"""End-to-end CLI tests: exit codes, JSON, demo library, apply flow.

Run: python3 -m unittest discover tests -v
"""

import json
import os
import subprocess
import sys
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FIXTURES = os.path.join(REPO, "tests", "fixtures")
SMALL = os.path.join(FIXTURES, "small-library")
DEMO = os.path.join(REPO, "examples", "bloated-library")


def run_cli(*args):
    env = dict(os.environ)
    env["PYTHONPATH"] = REPO + os.pathsep + env.get("PYTHONPATH", "")
    return subprocess.run(
        [sys.executable, "-m", "skill_budget_fit", *args],
        capture_output=True,
        text=True,
        cwd=REPO,
        env=env,
    )


class TestCli(unittest.TestCase):
    def test_small_library_exit_1_because_of_broken_skill(self):
        result = run_cli(SMALL)
        self.assertEqual(result.returncode, 1)  # broken skill fails the run
        self.assertIn("2 skill(s) could not be read", result.stdout)
        self.assertIn("OVER-CAP", result.stdout)  # the 2,000+ char description

    def test_empty_library_exit_0(self):
        result = run_cli(os.path.join(FIXTURES, "empty-library"))
        self.assertEqual(result.returncode, 0)
        self.assertIn("0 skill(s) checked\n", result.stdout)
        self.assertNotIn("Per skill:", result.stdout)

    def test_missing_folder_exit_2(self):
        result = run_cli("/tmp/no-such-skills-folder-xyz")
        self.assertEqual(result.returncode, 2)
        self.assertIn("not found", result.stderr)

    def test_bad_budget_exit_2(self):
        result = run_cli(SMALL, "--budget-chars", "0")
        self.assertEqual(result.returncode, 2)

    def test_target_over_cap_exit_2(self):
        result = run_cli(SMALL, "--target-chars", "2000")
        self.assertEqual(result.returncode, 2)

    def test_apply_without_settings_exit_2(self):
        result = run_cli(SMALL, "--apply")
        self.assertEqual(result.returncode, 2)
        self.assertIn("--apply needs --settings", result.stderr)

    def test_bad_settings_json_exit_2(self):
        result = run_cli(
            SMALL, "--settings", os.path.join(FIXTURES, "settings-bad.json")
        )
        self.assertEqual(result.returncode, 2)
        self.assertIn("not valid JSON", result.stderr)

    def test_json_output_is_valid_and_complete(self):
        result = run_cli(SMALL, "--json")
        self.assertEqual(result.returncode, 1)
        payload = json.loads(result.stdout)
        self.assertEqual(payload["skills_checked"], 8)
        self.assertEqual(payload["budget_chars"], 30_000)
        self.assertEqual(payload["failures"], 2)
        self.assertEqual(payload["over_cap"], 1)
        names = {s["name"] for s in payload["skills"]}
        self.assertEqual(
            names,
            {"badfm", "broken", "folded", "good", "long", "manual", "nodesc", "quoted"},
        )

    def test_demo_library_over_budget_exit_1(self):
        result = run_cli(DEMO)
        self.assertEqual(result.returncode, 1)
        self.assertIn("30 skill(s) checked", result.stdout)
        self.assertIn("34,216 / 30,000 characters", result.stdout)
        self.assertIn("OVER BUDGET by 4,216 characters", result.stdout)
        self.assertIn("24 AT-RISK", result.stdout)
        self.assertIn("4 OVER-CAP", result.stdout)
        self.assertIn("Trim plan", result.stdout)
        # Listing basis: 34,216 - 30,602 = 3,614, the trimmed re-run total.
        self.assertIn("saves 30,602 listing characters", result.stdout)
        self.assertIn("api-helper: 1,536 -> 217 chars in the listing", result.stdout)

    def test_demo_trimmed_copies_fit(self):
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            out = os.path.join(tmp, "trimmed")
            result = run_cli(DEMO, "--write-trimmed", out)
            self.assertEqual(result.returncode, 1)  # original still over budget
            self.assertIn("Trimmed copies written (28)", result.stdout)
            rerun = run_cli(out)
            self.assertEqual(rerun.returncode, 0)
            self.assertIn("28 skill(s) checked: 28 FITS", rerun.stdout)
            self.assertIn("FITS with 26,386 characters to spare", rerun.stdout)
            # The leftover trim plan is the when_to_use text trimming
            # cannot remove: a second pass saves 11 characters in total.
            self.assertIn("saves 11 listing characters", rerun.stdout)
            self.assertIn("api-helper: 217 -> 206 chars in the listing", rerun.stdout)

    def test_apply_flow_on_temp_settings(self):
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            settings = os.path.join(tmp, "settings.json")
            with open(settings, "w") as handle:
                json.dump({"theme": "dark"}, handle)
            result = run_cli(
                DEMO,
                "--keep", "api-helper,review-helper",
                "--settings", settings,
                "--apply",
            )
            self.assertEqual(result.returncode, 1)  # demo itself still over budget
            self.assertIn("Applied 26 skillOverrides", result.stdout)
            with open(settings, encoding="utf-8") as handle:
                data = json.load(handle)
            self.assertEqual(data["theme"], "dark")
            # Kept skills need no entry: absent means "on".
            self.assertIn(data["skillOverrides"].get("api-helper"), ("on", None))
            self.assertIn(data["skillOverrides"].get("review-helper"), ("on", None))
            self.assertEqual(data["skillOverrides"]["a11y-helper"], "name-only")
            self.assertTrue(os.path.isfile(settings + ".bak"))
            # Re-running with the applied settings honours the overrides.
            rerun = run_cli(DEMO, "--settings", settings, "--json")
            payload = json.loads(rerun.stdout)
            self.assertLess(payload["listing_chars"], 30_000)
            self.assertTrue(payload["fits"])
            self.assertEqual(rerun.returncode, 0)

    def test_apply_without_keep_demotes_everything(self):
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            settings = os.path.join(tmp, "settings.json")
            with open(settings, "w") as handle:
                json.dump({"theme": "dark"}, handle)
            result = run_cli(SMALL, "--settings", settings, "--apply")
            self.assertEqual(result.returncode, 1)  # 2 FAIL skills in SMALL
            self.assertIn(
                "Overrides plan (no --keep given, so everything becomes name-only):",
                result.stdout,
            )
            self.assertIn("Applied 4 skillOverrides entries.", result.stdout)

    def test_apply_refuses_missing_settings_file(self):
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            missing = os.path.join(tmp, "no-such-settings.json")
            result = run_cli(DEMO, "--settings", missing, "--apply")
            self.assertEqual(result.returncode, 2)
            self.assertIn("settings file not found", result.stderr)
            self.assertFalse(os.path.isfile(missing))

    def test_failures_do_not_report_fits(self):
        result = run_cli(SMALL)
        self.assertEqual(result.returncode, 1)
        self.assertIn("DOES NOT FIT — 2 skill(s) could not be read.", result.stdout)
        self.assertNotIn("FITS with", result.stdout)

    def test_keep_unknown_skill_warns_but_continues(self):
        result = run_cli(SMALL, "--keep", "no-such-skill", "--json")
        self.assertIn("unknown skill 'no-such-skill'", result.stderr)
        self.assertIn(result.returncode, (0, 1))

    def test_console_script_runs(self):
        script = os.path.join(REPO, "skill-budget-fit")
        # Run via python3, not direct execution: a fresh clone/upload may
        # strip the executable bit, and the documented path needs no chmod.
        env = dict(os.environ)
        env["PYTHONPATH"] = REPO + os.pathsep + env.get("PYTHONPATH", "")
        result = subprocess.run(
            [sys.executable, script, os.path.join(FIXTURES, "empty-library")],
            capture_output=True,
            text=True,
            cwd=REPO,
            env=env,
        )
        self.assertEqual(result.returncode, 0)
        self.assertIn("FITS", result.stdout)

    def test_version_flag(self):
        result = run_cli("--version")
        self.assertEqual(result.returncode, 0)
        self.assertIn("1.0.0", result.stdout)

    def test_help_flag_exits_zero_and_shows_budget(self):
        # Regression test: a literal "%" in a help string used to crash
        # argparse with "TypeError: %o format". Help must print cleanly.
        result = run_cli("--help")
        self.assertEqual(result.returncode, 0)
        # argparse wraps the help text, so match the phrase ignoring wraps.
        flat = " ".join(result.stdout.split())
        self.assertIn("1% of a 1M-token context window", flat)
        self.assertIn("--budget-chars", result.stdout)
        self.assertIn("--write-trimmed", result.stdout)


if __name__ == "__main__":
    unittest.main()
