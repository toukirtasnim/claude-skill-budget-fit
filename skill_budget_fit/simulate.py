"""Simulate the Claude Code skill listing against its character budget.

The rules modelled here come from the Claude Code documentation and from
independent measurements published in November 2026:

- The skill listing budget is 1% of the model's context window. On a
  1M-token window that is about 30,000 characters, which is the default
  budget here (``DEFAULT_BUDGET_CHARS``). Use ``--budget-chars`` for any
  other window.
- One listing entry (``description`` plus ``when_to_use``) is capped at
  1,536 characters. Longer text is cut at the cap no matter how much
  budget is left.
- When the listing overflows, Claude Code drops descriptions starting with
  the skills you invoke least. The names always stay.

This tool runs offline, so it cannot know how often you invoke each skill.
It is honest about that limit: when the library is over budget it marks
every auto-invoked description AT-RISK (dropped if it is among the
least-invoked) instead of pretending to know which ones Claude drops.
Run ``/skill-doctor`` inside Claude Code for real invocation counts.

Token counts are estimates only: characters / 4.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .scan import Skill

DEFAULT_BUDGET_CHARS = 30_000
PER_ENTRY_CAP_CHARS = 1_536
NAME_ONLY_OVERHEAD_CHARS = 10  # "/name" plus the listing's separators, estimate


def estimate_tokens(chars: int) -> int:
    """Rough token estimate: 4 characters per token. Estimate only."""
    return chars // 4


@dataclass
class EntryResult:
    """What one skill costs in the listing, and its verdict."""

    skill: Skill
    state: str  # "on" | "name-only" | "off" | "unreadable"
    entry_chars: int  # characters this skill contributes to the listing
    effective_chars: int  # description + when_to_use before the per-entry cap
    verdict: str  # FITS | AT-RISK | OVER-CAP | MANUAL-ONLY | NO-DESCRIPTION | FAIL
    detail: str = ""


@dataclass
class Simulation:
    entries: list[EntryResult] = field(default_factory=list)
    total_chars: int = 0
    budget_chars: int = DEFAULT_BUDGET_CHARS
    fits: bool = True
    dropped_chars: int = 0  # chars over budget (0 when it fits)
    at_risk: int = 0
    over_cap: int = 0
    failures: int = 0

    @property
    def total_tokens_estimate(self) -> int:
        return estimate_tokens(self.total_chars)


def _state_for(skill: Skill, overrides: dict[str, str]) -> str:
    if skill.disable_model_invocation:
        return "off"
    return overrides.get(skill.name, "on")


def simulate(
    skills: list[Skill],
    budget_chars: int = DEFAULT_BUDGET_CHARS,
    overrides: dict[str, str] | None = None,
) -> Simulation:
    """Simulate the listing for ``skills`` against ``budget_chars``.

    ``overrides`` maps skill name to a skillOverrides state ("on",
    "name-only", "off") as read from a settings file. Unknown states are
    treated as "on".
    """
    overrides = overrides or {}
    sim = Simulation(budget_chars=budget_chars)
    for skill in skills:
        if skill.frontmatter_error:
            sim.entries.append(
                EntryResult(
                    skill=skill,
                    state="unreadable",
                    entry_chars=0,
                    effective_chars=0,
                    verdict="FAIL",
                    detail=skill.frontmatter_error,
                )
            )
            sim.failures += 1
            continue
        state = _state_for(skill, overrides)
        if state not in ("on", "name-only", "off"):
            state = "on"
        effective = skill.description + (
            " " + skill.when_to_use if skill.when_to_use else ""
        )
        if state == "off":
            verdict = "MANUAL-ONLY" if skill.disable_model_invocation else "OFF"
            sim.entries.append(
                EntryResult(
                    skill=skill,
                    state=state,
                    entry_chars=0,
                    effective_chars=len(effective),
                    verdict=verdict,
                    detail="not in the listing, costs nothing",
                )
            )
            continue
        if state == "name-only":
            entry_chars = len(skill.name) + NAME_ONLY_OVERHEAD_CHARS
            sim.entries.append(
                EntryResult(
                    skill=skill,
                    state=state,
                    entry_chars=entry_chars,
                    effective_chars=len(effective),
                    verdict="FITS",
                    detail="name only in the listing",
                )
            )
            sim.total_chars += entry_chars
            continue
        # state == "on": full description, capped at the per-entry cap.
        if not effective.strip():
            sim.entries.append(
                EntryResult(
                    skill=skill,
                    state=state,
                    entry_chars=0,
                    effective_chars=0,
                    verdict="NO-DESCRIPTION",
                    detail="no description, so Claude cannot match it on its own",
                )
            )
            continue
        entry_chars = min(len(effective), PER_ENTRY_CAP_CHARS)
        over_cap = len(effective) > PER_ENTRY_CAP_CHARS
        if over_cap:
            sim.over_cap += 1
        sim.entries.append(
            EntryResult(
                skill=skill,
                state=state,
                entry_chars=entry_chars,
                effective_chars=len(effective),
                verdict="OVER-CAP" if over_cap else "FITS",
                detail=(
                    f"truncated to {PER_ENTRY_CAP_CHARS} characters in the listing"
                    if over_cap
                    else ""
                ),
            )
        )
        sim.total_chars += entry_chars
    sim.fits = sim.total_chars <= budget_chars and sim.failures == 0
    sim.dropped_chars = max(0, sim.total_chars - budget_chars)
    if sim.total_chars > budget_chars:
        # Claude drops descriptions starting with the least-invoked skill.
        # Invocation order is unknown offline, so every "on" description
        # is at risk; count them all instead of guessing which ones go.
        # Entries that are not "on" (name-only, manual-only, off) have no
        # description in the listing, so there is nothing to drop: they
        # keep their verdict and are never counted at risk.
        for entry in sim.entries:
            if entry.state != "on":
                continue
            if entry.verdict == "FITS":
                entry.verdict = "AT-RISK"
                # The shared reason is stated once in the header above;
                # per-skill lines stay short.
                entry.detail = "over budget — dropped if among the least-invoked"
                sim.at_risk += 1
            elif entry.verdict == "OVER-CAP":
                sim.at_risk += 1
                entry.detail += "; also at risk while over budget"
    return sim
