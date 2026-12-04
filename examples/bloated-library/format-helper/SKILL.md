---
name: format-helper
description: Format the changed files with the project's formatter, and check that the diff contains no formatting-only noise. Verify that the formatter config is the one in the repo, not a personal default. Check that long lines are wrapped where the style guide says, and that the wrapping is consistent. Look for inconsistent naming in the changed code, and rename to match the surrounding code. Confirm that imports are ordered the way the project orders them. Verify that the change does not reformat untouched lines: the diff should show only the real change. Report any file the formatter cannot handle, and say why. Check that the formatting is checked in CI, so it never depends on memory. Confirm that the formatter runs on save for the whole team.
---

Format the changed files and keep the diff free of formatting noise.
