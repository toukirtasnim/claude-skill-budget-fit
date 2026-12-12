#!/bin/sh
# One-command demo: over-budget library, generated fix, trimmed copies fit.
set -u
cd "$(dirname "$0")/.." || exit 2
tmp="$(mktemp -d)"
echo "== Bloated demo library (expect OVER BUDGET, exit 1) =="
python3 -m skill_budget_fit examples/bloated-library
echo "exit code: $?"
echo
echo "== Apply the fix to a copy of the demo settings =="
cp examples/demo-settings.json "$tmp/demo-settings.json"
python3 -m skill_budget_fit examples/bloated-library \
  --keep api-helper,review-helper \
  --settings "$tmp/demo-settings.json" \
  --apply --write-trimmed "$tmp/trimmed"
echo "exit code: $?"
echo
echo "== Trimmed copies on their own (expect FITS, exit 0) =="
python3 -m skill_budget_fit "$tmp/trimmed"
echo "exit code: $?"
rm -rf "$tmp"
