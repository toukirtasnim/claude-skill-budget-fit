# Too many Claude Code skills? Fit them all in the listing budget

**Check whether your Claude Code skills fit the skill listing budget — and generate the fix: trimmed descriptions plus a `skillOverrides` plan (a list of per-skill settings) you can apply. Offline, no install, Python 3.9+ and the standard library only.**

Every skill you install puts its name and description in front of Claude on every turn, whether you use it or not. The listing has a fixed budget — 1% of the context window — and when it overflows, Claude Code drops descriptions starting with the skills you invoke least. Those skills stop triggering on their own, silently.

This tool shows you exactly which descriptions are at risk, then generates the two fixes that actually work: shorter descriptions, and `name-only` overrides. A `name-only` skill stays installed and callable by name — only its description leaves the listing — so use it for the skills you call by name anyway.

No install. No API key. No network. Python 3.9+ and the standard library only.

## Quickstart — value in 5 minutes

```bash
git clone https://github.com/toukirtasnim/claude-skill-budget-fit.git
cd claude-skill-budget-fit
chmod +x skill-budget-fit
python3 --version  # needs 3.9 or newer
```

If the executable bit is lost in your checkout, the module path `python3 -m skill_budget_fit ...` works the same — every command in this README uses it.

Try the demo first — no real skills needed. It always works, even if you have no Claude skills installed yet:

```bash
python3 -m skill_budget_fit examples/bloated-library
```

That checks 30 demo skills against the 30,000-character budget. Then run it on your own skills:

```bash
python3 -m skill_budget_fit ~/.claude/skills
```

## What you get

- **A status for every skill — FITS, AT-RISK, OVER-CAP, MANUAL-ONLY, NO-DESCRIPTION, or FAIL** — with the exact reason for each one
- **Listing simulation**: total description characters vs the budget, with an estimated token count (characters / 4, estimate only)
- **Per-entry cap check**: any description over the 1,536-character cap is truncated in the listing no matter how much budget is left
- **Trim plan**: a shorter description for every skill that needs one — first sentence, trigger words first, cut at a word boundary, with `…` marking a mid-sentence cut — and `--write-trimmed` writes reviewable copies of the `SKILL.md` files (your originals are never touched)
- **Overrides plan**: `--keep` the skills you want fully listed (a kept skill that was `off` or `name-only` is set back to `on`); everything else becomes `name-only`; `--apply --settings` merges it into your settings file, keeps your other settings, and writes a `.bak` backup first
- **Existing overrides honoured**: skills already `off` or `name-only` in your settings file are read and counted correctly
- **JSON output** with `--json` for scripts and CI
- **Exit codes**: 0 = fits, 1 = over budget or a skill could not be read, 2 = usage error

## Example output (real output)

Run this:

```bash
python3 -m skill_budget_fit examples/bloated-library
```

You get this (exit code 1, because the library is over budget):

```text
Claude Skill Budget Fit
Skills folder: examples/bloated-library

30 skill(s) checked: 24 AT-RISK, 1 MANUAL-ONLY, 1 NO-DESCRIPTION, 4 OVER-CAP
Listing: 34,216 / 30,000 characters (~8,554 tokens, estimate: chars / 4)
OVER BUDGET by 4,216 characters (~1,054 tokens). 28 description(s) are at risk of being dropped silently, starting with the ones you invoke least, so those skills may never trigger on their own.
4 description(s) are over the 1,536-character per-entry cap and are truncated in the listing no matter what.

Per skill:
  [AT-RISK] a11y-helper — 1,245 chars in listing (description 1,245 chars) — over budget — dropped if among the least-invoked
  [OVER-CAP] api-helper — 1,536 chars in listing (description 2,031 chars) — truncated to 1536 characters in the listing; also at risk while over budget
  ...
  [MANUAL-ONLY] manual-helper [off] — 0 chars in listing (description 128 chars) — not in the listing, costs nothing
  [NO-DESCRIPTION] nodesc-helper — 0 chars in listing — no description, so Claude cannot match it on its own
  ...

Trim plan (target 130 characters per description, saves 30,602 listing characters):
  - a11y-helper: 1,245 -> 118 chars in the listing
      "Audit this page for keyboard navigation, screen reader labels, colour contrast, and focus order, then list each issue…"
  - api-helper: 1,536 -> 217 chars in the listing
      "Review every API endpoint in this change for missing auth checks, inconsistent error responses, and undocumented query parameters…"
  ...
```

Then apply the fix. Copy the demo settings file first — `--apply` writes into it, and the shipped copy should stay clean for the next run:

```bash
cp examples/demo-settings.json /tmp/demo-settings.json
python3 -m skill_budget_fit examples/bloated-library \
  --keep api-helper,review-helper \
  --settings /tmp/demo-settings.json \
  --apply --write-trimmed /tmp/trimmed
```

```text
Claude Skill Budget Fit
Skills folder: examples/bloated-library

30 skill(s) checked: 24 AT-RISK, 1 FITS, 1 MANUAL-ONLY, 1 NO-DESCRIPTION, 3 OVER-CAP
Listing: 32,700 / 30,000 characters (~8,175 tokens, estimate: chars / 4)
OVER BUDGET by 2,700 characters (~675 tokens). 27 description(s) are at risk of being dropped silently, starting with the ones you invoke least, so those skills may never trigger on their own.
3 description(s) are over the 1,536-character per-entry cap and are truncated in the listing no matter what.
...

Overrides plan (keep fully listed: api-helper, review-helper):
  - a11y-helper: name-only
  - api-helper: on
  - backup-helper: name-only
  ...
  Projected listing after overrides: 3,646 / 30,000 characters — FITS

Trimmed copies written (28):
  - /tmp/trimmed/a11y-helper/SKILL.md
  - /tmp/trimmed/api-helper/SKILL.md
  ...
  Review them, then copy the ones you want over your real SKILL.md files.

Applied 27 skillOverrides entries.
Backup of your previous settings: /tmp/demo-settings.json.bak
```

The summary shows 32,700 rather than the plain demo's 34,216 because the demo settings file starts with `api-helper` as `name-only`, saving 1,516 characters. The plain demo run without `--settings` is the true over-budget picture. `api-helper` shows as `on` in the plan because the demo settings file already had it set to `name-only`, so the plan restores a kept skill; `review-helper` needs no entry, because absent means `on`. `manual-helper` costs nothing and `nodesc-helper` has no description, so neither needs an entry. The run still reports OVER BUDGET with exit code 1 because that summary describes the library before the overrides take effect — the `Projected listing after overrides` line is the after picture; that is the one to trust.

Check the trimmed copies — they fit on their own:

```bash
python3 -m skill_budget_fit /tmp/trimmed
```

```text
28 skill(s) checked: 28 FITS
Listing: 3,614 / 30,000 characters (~903 tokens, estimate: chars / 4)
FITS with 26,386 characters to spare.
```

That `FITS` is the verdict — you are done, even though the full output still shows a trim plan for three skills (`api-helper`, `deploy-helper`, `security-helper`). Those three have a `when_to_use` line, which the listing counts on top of the description and which trimming leaves in place — `api-helper`, for example, is a 130-character description plus 86 characters of `when_to_use`, so it still lists at 217 characters. Ignore that leftover plan once the total says `FITS`: a second trim pass saves 11 characters in total, and two of the three entries save nothing at all — trimming again will not clear it.

To apply the same overrides to your real settings, point `--settings` at your own file (the tool never guesses it):

```bash
python3 -m skill_budget_fit ~/.claude/skills \
  --keep review-helper,deploy-helper \
  --settings ~/.claude/settings.local.json --apply
```

`--keep` does not fix truncation: a kept skill that is OVER-CAP still has its description cut at 1,536 characters in the listing. Add `--write-trimmed <directory>` to the command above and copy the trimmed descriptions over your `SKILL.md` files as well.

## How the budget works

The rules come from the Claude Code documentation and independent measurements published in November 2026:

- **The listing budget is 1% of the context window.** On a 1M-token window that is about 30,000 characters, which is this tool's default. A smaller window means a smaller budget — use `--budget-chars` for your window (for example, about 6,000 for a 200k-token window).
- **One entry is capped at 1,536 characters.** A skill's `description` plus its `when_to_use` text is cut at 1,536 characters in the listing, regardless of how much budget is left.
- **When the listing overflows, descriptions are dropped starting with the skills you invoke least.** The names always stay, so a dropped skill can still be called by name — it just stops matching requests on its own.
- **Why 130 characters?** An independent lab (10 November 2026) cut 160 skill descriptions to 130 characters and all 160 fit the listing on Claude Code 2.1.319. (On 2.1.322 one was left out, because a built-in skill's description had grown by 89 characters — the result is version-sensitive.) Short descriptions with the trigger words first are what makes a large library fit.
- **Skills with `disable-model-invocation: true` cost nothing.** They are not in the listing at all. Skills set to `name-only` in `skillOverrides` cost only their name, plus a few characters of listing formatting (the tool estimates 10).

One honest limit: this tool runs offline, so it cannot know how often you invoke each skill. When your library is over budget it marks every auto-invoked description AT-RISK instead of pretending to know which ones Claude drops first. For real invocation counts, run `/skill-doctor` inside Claude Code (v2.1.252 or later), then pass the skills you actually use with `--keep`.

## How this differs from the other tools

- [`claude-skill-doctor`](https://github.com/toukirtasnim/claude-skill-doctor) (same author) diagnoses individual skills — vague descriptions, duplicates, broken frontmatter. This tool works on the whole library: the budget, the drop simulation, and the fix.
- [`skill-budget-meter`](https://github.com/gianlucavega-art/skill-budget-meter) (1 star) measures the listing and simulates it, read-only. This tool also writes the fix: trimmed copies and a `skillOverrides` plan.
- [`claude-skill-lint`](https://github.com/waseemnasir2k26/claude-skill-lint) (0 stars) lints `SKILL.md` packs and simulates the budget. It does not generate trimmed descriptions or overrides.
- [`groundskeeper`](https://github.com/zvoque/groundskeeper) (7 stars) tracks skill usage and helps prune unused skills. It needs usage history; this tool works offline from the skills folder alone, and never deletes a skill.

## What it does NOT do

- It never deletes a skill, and never sets a skill to `off`. Turning a skill off is your decision — this tool only ever suggests `name-only`.
- It never edits your real `SKILL.md` files. `--write-trimmed` writes copies in another folder for you to review.
- It never changes a settings file unless you pass both `--apply` and `--settings`, and then it writes a `.bak` backup first. `--apply` refuses a settings file that does not exist, so a typo in the path cannot create a stray file.
- It does not know your invocation counts — see "How the budget works" above.
- It does not cover plugin skills or Codex, whose listing rules differ. It reads skill folders: `~/.claude/skills` or any project `.claude/skills` folder.
- It does not rewrite skill bodies or invent shorter descriptions. A trim keeps the start of your description and cuts at a word boundary; review the copies before copying any back.

## Options

```text
usage: skill-budget-fit [-h] [--budget-chars BUDGET_CHARS]
                        [--target-chars TARGET_CHARS] [--keep KEEP]
                        [--settings SETTINGS] [--write-trimmed DIR] [--apply]
                        [--json] [--version]
                        [folder]

Check whether your Claude Code skills fit the skill listing budget, and
generate the fix: trimmed descriptions and a skillOverrides plan.

positional arguments:
  folder                skills folder to check (default: ~/.claude/skills)

options:
  -h, --help            show this help message and exit
  --budget-chars BUDGET_CHARS
                        listing budget in characters (default: 30000, about 1%
                        of a 1M-token context window)
  --target-chars TARGET_CHARS
                        trim descriptions to at most this many characters
                        (default: 130)
  --keep KEEP           comma-separated skills to keep fully listed;
                        everything else is planned as name-only (only used
                        with --apply or --json output)
  --settings SETTINGS   Claude Code settings file to read skillOverrides from
                        (and to write with --apply)
  --write-trimmed DIR   write reviewable copies of SKILL.md with trimmed
                        descriptions under DIR (originals are never touched)
  --apply               write the overrides plan into --settings (requires
                        --settings)
  --json                print JSON output
  --version             show program's version number and exit
```

## FAQ

**I only have a few skills. Do I need this?**
Probably not. The budget only bites once descriptions add up — roughly 20+ skills with long descriptions, or one skill with a very long description. Run it once; if it says FITS, you are done.

**Why did my skill stop triggering when I did not change it?**
Most likely the listing went over budget after you installed more skills. Claude Code drops descriptions starting with the least-invoked skills, so a skill you rarely use loses its description first — and then triggers even less. Trimming descriptions or demoting rarely-used skills to `name-only` gives the budget back.

**Should I just raise `skillListingBudgetFraction` instead?**
You can, but it spends more of every session's context on the listing. Shortening descriptions and demoting skills you call by name is free, and it works on any version. Raise the budget only after you know the listing fits without it.

**Does `name-only` delete the skill?**
No. The skill stays installed and still runs when you type `/name`. Only its description leaves the listing, so Claude stops matching it on its own.

**I applied the overrides. How do I undo them?**
Copy the `.bak` backup the tool wrote next to your settings file back over it, or delete the `skillOverrides` entries it added. The tool never touches anything else in your settings file.

**What if I run `--apply` without `--keep`?**
Every skill becomes `name-only` — that is the plan when nothing is kept. Add `--keep` for the skills you still want fully listed.

**Does `--settings` have to exist already?**
Yes. `--apply` refuses a settings file that does not exist, so a typo in the path cannot create a stray file. Point it at your real settings file.

**What about `/skill-doctor`? Is this a replacement?**
No — they answer different questions. `/skill-doctor` (Claude Code v2.1.252+) tells you which skills you actually invoke and what each one costs. This tool tells you whether the whole library fits the budget and generates the fix. Use `/skill-doctor` to choose your `--keep` list, then use this tool to apply it.

**Does it work on a project `.claude/skills` folder?**
Yes. Pass the folder path: `python3 -m skill_budget_fit ./my-project/.claude/skills`.

**Can I use it in CI?**
Yes. `--json` prints a machine-readable report, and the exit code is 1 when the library is over budget, so a CI job can fail the build on it.

## Tests

```bash
python3 -m unittest discover tests -v
```

83 tests, standard library only — no test dependencies to install. Tests cover the frontmatter parser, the budget simulation, the trim and overrides plans, the settings-file merge (including its refusal to touch invalid JSON or a missing file), the `--help` regression, path-traversal protection on trimmed output, safe YAML quoting of trimmed descriptions, and the CLI end to end, including a real git-clone-style run of the demo library.

## License

MIT — see [LICENSE](LICENSE).
