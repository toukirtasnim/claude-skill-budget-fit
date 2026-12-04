---
name: lint-helper
description: Run the linter on this change, fix every error, and justify every warning that stays. Check that the lint rules match what the team agreed, and flag rules that nobody follows. Look for the disabled rule with a comment from two years ago, and either fix the code or remove the exception. Verify that the linter runs in CI on every pull request, not just on one developer's machine. Confirm that the formatting is enforced by the tool, not by review comments. Check that the new code introduces no new lint warnings, even in files that already have some. Report the warnings that remain, grouped by rule, with the file and line for each one. Check that the lint config is shared, so every machine enforces the same rules. Confirm that new rules are introduced with a reason, not silently.
---

Run the linter on this change and fix every error.
