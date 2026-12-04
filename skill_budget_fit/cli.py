"""Command line interface for claude-skill-budget-fit.

Exit codes: 0 = the listing fits and every skill could be read; 1 = the
listing is over budget, or a skill could not be read; 2 = usage error
(missing folder, invalid settings file, bad flag value). Nothing is ever
changed unless you ask: ``--write-trimmed`` writes copies elsewhere and
``--apply`` only writes the settings file you name with ``--settings``.
"""

from __future__ import annotations

import argparse
import os
import sys

from . import __version__
from .plan import (
    apply_overrides,
    build_overrides_plan,
    build_trim_plan,
    projected_total_after_overrides,
    read_overrides,
    write_trimmed,
)
from .report import render_json, render_text
from .scan import scan_skills
from .simulate import DEFAULT_BUDGET_CHARS, PER_ENTRY_CAP_CHARS, simulate


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="skill-budget-fit",
        description=(
            "Check whether your Claude Code skills fit the skill listing "
            "budget, and generate the fix: trimmed descriptions and a "
            "skillOverrides plan."
        ),
    )
    parser.add_argument(
        "folder",
        nargs="?",
        default=os.path.expanduser("~/.claude/skills"),
        help="skills folder to check (default: ~/.claude/skills)",
    )
    parser.add_argument(
        "--budget-chars",
        type=int,
        default=DEFAULT_BUDGET_CHARS,
        help=f"listing budget in characters (default: {DEFAULT_BUDGET_CHARS}, "
        "about 1%% of a 1M-token context window)",
    )
    parser.add_argument(
        "--target-chars",
        type=int,
        default=130,
        help="trim descriptions to at most this many characters "
        "(default: 130)",
    )
    parser.add_argument(
        "--keep",
        default="",
        help="comma-separated skills to keep fully listed; everything else "
        "is planned as name-only (only used with --apply or --json output)",
    )
    parser.add_argument(
        "--settings",
        default=None,
        help="Claude Code settings file to read skillOverrides from "
        "(and to write with --apply)",
    )
    parser.add_argument(
        "--write-trimmed",
        default=None,
        metavar="DIR",
        help="write reviewable copies of SKILL.md with trimmed descriptions "
        "under DIR (originals are never touched)",
    )
    parser.add_argument(
        "--apply",
        action="store_true",
        help="write the overrides plan into --settings (requires --settings)",
    )
    parser.add_argument("--json", action="store_true", help="print JSON output")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    folder = os.path.expanduser(args.folder)
    if args.budget_chars <= 0:
        print("error: --budget-chars must be a positive number", file=sys.stderr)
        return 2
    if args.target_chars <= 0:
        print("error: --target-chars must be a positive number", file=sys.stderr)
        return 2
    if args.target_chars > PER_ENTRY_CAP_CHARS:
        print(
            f"error: --target-chars must be {PER_ENTRY_CAP_CHARS} or less "
            "(the per-entry cap)",
            file=sys.stderr,
        )
        return 2
    if not os.path.isdir(folder):
        print(f"error: skills folder not found: {folder}", file=sys.stderr)
        return 2
    if args.apply and not args.settings:
        print("error: --apply needs --settings PATH", file=sys.stderr)
        return 2
    settings_path = os.path.expanduser(args.settings) if args.settings else None
    if args.apply and not os.path.isfile(settings_path):
        print(f"error: settings file not found: {args.settings}", file=sys.stderr)
        return 2
    try:
        existing = read_overrides(settings_path)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    keep = [name.strip() for name in args.keep.split(",") if name.strip()]
    skills = scan_skills(folder)
    known = {skill.name for skill in skills}
    for name in keep:
        if name not in known:
            print(
                f"warning: --keep names unknown skill '{name}', ignoring it",
                file=sys.stderr,
            )

    sim = simulate(skills, budget_chars=args.budget_chars, overrides=existing)
    trim_plan = build_trim_plan(skills, args.target_chars)

    overrides_plan: dict[str, str] | None = None
    projected: int | None = None
    if keep or args.apply:
        overrides_plan = build_overrides_plan(skills, keep, existing)
        merged = dict(existing)
        merged.update(overrides_plan)
        projected = projected_total_after_overrides(
            skills, merged, args.budget_chars
        )

    written: list[str] = []
    if args.write_trimmed:
        written = write_trimmed(skills, args.target_chars, args.write_trimmed)

    applied: tuple[int, str | None] | None = None
    if args.apply:
        assert settings_path is not None
        try:
            applied = apply_overrides(settings_path, overrides_plan or {})
        except ValueError as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 2

    if args.json:
        print(
            render_json(
                sim,
                folder,
                args.target_chars,
                trim_plan,
                overrides_plan,
                projected,
                written,
                applied,
            )
        )
    else:
        print(
            render_text(
                sim,
                folder,
                args.target_chars,
                trim_plan,
                overrides_plan,
                projected,
                written,
                applied,
                keep,
            )
        )
    return 0 if sim.fits else 1


if __name__ == "__main__":
    raise SystemExit(main())
