"""Text and JSON reports for a skill-budget-fit run."""

from __future__ import annotations

import json

from .simulate import Simulation, estimate_tokens


def render_text(
    sim: Simulation,
    folder: str,
    target_chars: int,
    trim_plan: list[dict],
    overrides_plan: dict[str, str] | None,
    projected_chars: int | None,
    written_trimmed: list[str],
    applied: tuple[int, str | None] | None,
    keep: list[str],
) -> str:
    lines: list[str] = []
    lines.append("Claude Skill Budget Fit")
    lines.append(f"Skills folder: {folder}")
    lines.append("")
    n = len(sim.entries)
    verdict_counts: dict[str, int] = {}
    for entry in sim.entries:
        verdict_counts[entry.verdict] = verdict_counts.get(entry.verdict, 0) + 1
    if verdict_counts:
        summary = ", ".join(
            f"{count} {verdict}" for verdict, count in sorted(verdict_counts.items())
        )
        lines.append(f"{n} skill(s) checked: {summary}")
    else:
        lines.append(f"{n} skill(s) checked")
    lines.append(
        f"Listing: {sim.total_chars:,} / {sim.budget_chars:,} characters "
        f"(~{estimate_tokens(sim.total_chars):,} tokens, estimate: chars / 4)"
    )
    if sim.total_chars > sim.budget_chars:
        lines.append(
            f"OVER BUDGET by {sim.dropped_chars:,} characters "
            f"(~{estimate_tokens(sim.dropped_chars):,} tokens). "
            f"{sim.at_risk} description(s) are at risk of being dropped "
            "silently, starting with the ones you invoke least, so those "
            "skills may never trigger on their own."
        )
    elif sim.failures:
        # The total fits, but the verdict is not FITS: some skills could
        # not be read at all, so the listing is incomplete.
        lines.append(
            f"DOES NOT FIT — {sim.failures} skill(s) could not be read."
        )
    else:
        lines.append(
            f"FITS with {sim.budget_chars - sim.total_chars:,} characters to spare."
        )
    if sim.over_cap:
        lines.append(
            f"{sim.over_cap} description(s) are over the 1,536-character "
            "per-entry cap and are truncated in the listing no matter what."
        )
    if sim.failures:
        lines.append(f"{sim.failures} skill(s) could not be read (see below).")
    lines.append("")
    if sim.entries:
        lines.append("Per skill:")
        for entry in sim.entries:
            skill = entry.skill
            state_note = f" [{entry.state}]" if entry.state != "on" else ""
            lines.append(
                f"  [{entry.verdict}] {skill.name}{state_note} — "
                f"{entry.entry_chars:,} chars in listing"
                + (f" (description {entry.effective_chars:,} chars)" if entry.effective_chars else "")
                + (f" — {entry.detail}" if entry.detail else "")
            )
    if trim_plan:
        saved = sum(item["saved_chars"] for item in trim_plan)
        lines.append("")
        lines.append(
            f"Trim plan (target {target_chars} characters per description, "
            f"saves {saved:,} listing characters):"
        )
        for item in trim_plan:
            lines.append(
                f"  - {item['name']}: {item['before_chars']:,} -> "
                f"{item['after_chars']:,} chars in the listing"
            )
            lines.append(f"      \"{item['trimmed']}\"")
    if overrides_plan is not None:
        lines.append("")
        if keep:
            lines.append(f"Overrides plan (keep fully listed: {', '.join(keep)}):")
        else:
            lines.append("Overrides plan (no --keep given, so everything becomes name-only):")
        if overrides_plan:
            for name, state in sorted(overrides_plan.items()):
                lines.append(f"  - {name}: {state}")
        else:
            lines.append("  (no changes needed)")
        if projected_chars is not None:
            lines.append(
                f"  Projected listing after overrides: {projected_chars:,} / "
                f"{sim.budget_chars:,} characters"
                + (
                    " — FITS"
                    if projected_chars <= sim.budget_chars
                    else " — still OVER BUDGET, trim descriptions too"
                )
            )
    if written_trimmed:
        lines.append("")
        lines.append(f"Trimmed copies written ({len(written_trimmed)}):")
        for path in written_trimmed:
            lines.append(f"  - {path}")
        lines.append("  Review them, then copy the ones you want over your real SKILL.md files.")
    if applied is not None:
        count, backup = applied
        lines.append("")
        lines.append(f"Applied {count} skillOverrides entr{'y' if count == 1 else 'ies'}.")
        if backup:
            lines.append(f"Backup of your previous settings: {backup}")
    return "\n".join(lines) + "\n"


def render_json(
    sim: Simulation,
    folder: str,
    target_chars: int,
    trim_plan: list[dict],
    overrides_plan: dict[str, str] | None,
    projected_chars: int | None,
    written_trimmed: list[str],
    applied: tuple[int, str | None] | None,
) -> str:
    payload = {
        "folder": folder,
        "skills_checked": len(sim.entries),
        "listing_chars": sim.total_chars,
        "listing_tokens_estimate": sim.total_tokens_estimate,
        "budget_chars": sim.budget_chars,
        "fits": sim.fits,
        "over_budget_chars": sim.dropped_chars,
        "at_risk": sim.at_risk,
        "over_cap": sim.over_cap,
        "failures": sim.failures,
        "skills": [
            {
                "name": entry.skill.name,
                "state": entry.state,
                "verdict": entry.verdict,
                "entry_chars": entry.entry_chars,
                "description_chars": entry.effective_chars,
                "detail": entry.detail,
            }
            for entry in sim.entries
        ],
        "target_chars": target_chars,
        "trim_plan": trim_plan,
        "overrides_plan": overrides_plan,
        "projected_chars_after_overrides": projected_chars,
        "trimmed_files_written": written_trimmed,
        "applied_overrides": (
            {"entries": applied[0], "backup": applied[1]} if applied else None
        ),
    }
    return json.dumps(payload, indent=2) + "\n"
