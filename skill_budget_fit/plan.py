"""Build the fix: trimmed descriptions and a skillOverrides plan.

Two fixes, both reviewable before anything changes:

1. Trim plan -- shorten each description to a target length (default 130
   characters). The trim keeps the first sentence, because the trigger words
   belong at the front: anything past the per-entry cap is cut anyway, and
   an independent lab (10 Nov 2026) found 160 skills fit the listing when
   descriptions were cut to 130 characters. The trim never invents words:
   it keeps the start of the description and cuts at a word boundary.

2. Overrides plan -- keep the skills you name with ``--keep`` fully listed
   and demote everything else to "name-only", which lists the name without
   the description. This tool never sets a skill to "off" on its own: turning
   a skill off is a decision only you should make. Existing overrides read
   from a settings file are honoured: a skill already "off" stays "off",
   unless you pass it with ``--keep``, which restores it to "on".
"""

from __future__ import annotations

import copy
import json
import os
import re

from .scan import Skill, parse_frontmatter
from .simulate import NAME_ONLY_OVERHEAD_CHARS, PER_ENTRY_CAP_CHARS, simulate


def first_sentence(text: str) -> str:
    """The first sentence of ``text`` (up to the first ". " or trailing ".")."""
    text = " ".join(text.split())
    match = re.search(r"\.\s", text)
    if match:
        return text[: match.start() + 1]
    return text


# Words a trim must not dangle on: cutting after one of these leaves a
# phrase that needs the words that follow ("resolve conflicts, and never").
_DANGLING_WORDS = frozenset(
    (
        "a", "an", "the", "and", "or", "nor", "but", "so", "yet",
        "to", "of", "for", "with", "then", "that", "is", "are", "was",
        "were", "be", "been", "being", "has", "have", "had", "do", "does",
        "did", "will", "would", "can", "could", "should", "may", "might",
        "must", "shall", "in", "on", "by", "at", "as", "it", "its",
        "this", "that", "these", "those", "who", "whom", "whose", "which",
        "what", "how", "when", "while", "after", "before", "until", "if",
        "per", "via", "into", "from", "over", "under", "about", "across",
        "between", "through", "within", "against", "among", "upon", "onto",
        "out", "up", "down", "off", "again", "further", "once", "here",
        "there", "now", "never", "any", "every", "each", "more", "only",
        "also", "still", "just", "even", "very", "much", "many", "some",
        "all", "no", "not",
    )
)


def _strip_dangling(cut: str) -> str:
    """Drop trailing words that need what follows ("...and never")."""
    cut = cut.rstrip(",;:. ")
    while " " in cut and cut.rsplit(" ", 1)[-1].lower() in _DANGLING_WORDS:
        cut = cut.rsplit(" ", 1)[0]
    return cut.rstrip(",;:. ")


def trim_description(description: str, target_chars: int) -> str:
    """Shorten ``description`` to at most ``target_chars`` characters.

    Keeps the first sentence, then cuts at the last space within the limit
    so no word is split, and never leaves the trim dangling on a word that
    needs what follows. A cut inside a sentence is marked with a trailing
    ellipsis, when it fits inside the limit; a complete first sentence is
    returned as-is, with no ellipsis. Returns the description unchanged
    when it already fits. Returns "" for an empty description.
    """
    text = " ".join(description.split())
    if not text or len(text) <= target_chars:
        return text
    sentence = first_sentence(text)
    if len(sentence) > target_chars:
        cut = sentence[:target_chars]
        space = cut.rfind(" ")
        if space > 0:
            cut = cut[:space]
        cut = _strip_dangling(cut)
        # Mark a mid-sentence cut with an ellipsis when it fits — but
        # never double one: a description that was already trimmed ends
        # in "…" and re-trimming it must not produce "……".
        if " " in cut and not cut.endswith("…") and len(cut) + 1 <= target_chars:
            cut += "…"
        return cut
    if len(sentence) == len(text):
        return sentence
    # First sentence fits but the whole description does not: the first
    # sentence alone is the trimmed description.
    return sentence


def build_trim_plan(skills: list[Skill], target_chars: int) -> list[dict]:
    """One trim entry per auto-invoked skill whose description is too long.

    ``before_chars`` / ``after_chars`` / ``saved_chars`` are LISTING
    characters, not raw text: the listing caps each entry at 1,536 and
    counts ``when_to_use`` on top of the description, and trimming only
    replaces the description — so a skill with ``when_to_use`` still costs
    that text after trimming. The header total is therefore the listing
    reduction if the trimmed descriptions replace the originals (with the
    skill listed): the demo proves it, 34,216 - 30,602 = 3,614, which is
    the trimmed library's real listing. A raw-text total would overstate
    the saving, because characters already truncated away by the cap were
    never in the listing.
    """
    plan = []
    for skill in skills:
        if skill.frontmatter_error or skill.disable_model_invocation:
            continue
        effective = skill.description + (
            " " + skill.when_to_use if skill.when_to_use else ""
        )
        if not effective.strip():
            continue
        trimmed = trim_description(effective, target_chars)
        if trimmed != effective:
            when_to_use_chars = 1 + len(skill.when_to_use) if skill.when_to_use else 0
            before = min(len(effective), PER_ENTRY_CAP_CHARS)
            after = min(len(trimmed) + when_to_use_chars, PER_ENTRY_CAP_CHARS)
            plan.append(
                {
                    "name": skill.name,
                    "before_chars": before,
                    "after_chars": after,
                    "saved_chars": before - after,
                    "trimmed": trimmed,
                }
            )
    return plan


def _yaml_scalar(value: str) -> str:
    """Render ``value`` as a YAML scalar for a ``description:`` line.

    Bare when it is safe; double-quoted otherwise. A bare scalar cannot
    contain ": " (it breaks parsing) or " #" (the rest silently becomes a
    comment), cannot start with an indicator character, and cannot be a
    word YAML would read as a boolean or null. Quoting uses
    ``json.dumps`` with ``ensure_ascii=False``: JSON string escaping is
    valid YAML double-quoted escaping, and the tool's own parser unescapes
    ``\\"`` and ``\\\\`` — so a trimmed copy parses back, in real YAML and
    in this tool, to exactly the trimmed text.
    """
    indicators = set("!&*?|>%@`\"'#,[]{}-?:")
    word_values = {"y", "yes", "n", "no", "true", "false", "on", "off", "null", "~"}
    needs_quote = (
        not value
        or value != value.strip()
        or ": " in value
        or " #" in value
        or value[0] in indicators
        or value.endswith(":")
        or '"' in value
        or "\\" in value
        or value.lower() in word_values
    )
    if not needs_quote:
        return value
    return json.dumps(value, ensure_ascii=False)


def _replace_description(frontmatter_text: str, trimmed: str) -> str:
    """Replace the description value inside a SKILL.md file's frontmatter.

    Handles a single-line value and a folded/literal block scalar. The rest
    of the file is left byte-for-byte identical. The replacement is quoted
    whenever the trimmed text needs it (see ``_yaml_scalar``): writing it
    bare would corrupt descriptions containing ": " or " #".
    """
    lines = frontmatter_text.splitlines()
    out: list[str] = []
    i = 0
    replaced = False
    while i < len(lines):
        line = lines[i]
        stripped = line.strip()
        if not replaced and stripped.lower().startswith("description:"):
            _, _, value = line.partition(":")
            value = value.strip()
            if value in (">", "|", ">-", "|-", ">+", "|+"):
                # Skip the indented block lines, then write one line.
                i += 1
                while i < len(lines) and (
                    lines[i].startswith(" ") or lines[i].startswith("\t")
                ):
                    i += 1
                out.append(f"description: {_yaml_scalar(trimmed)}")
                replaced = True
                continue
            out.append(f"description: {_yaml_scalar(trimmed)}")
            replaced = True
            i += 1
            continue
        out.append(line)
        i += 1
    if not replaced:
        # No description line at all: insert one after the opening ---.
        out.insert(1, f"description: {_yaml_scalar(trimmed)}")
    return "\n".join(out) + "\n"


def write_trimmed(skills: list[Skill], target_chars: int, out_dir: str) -> list[str]:
    """Write reviewable copies of SKILL.md with trimmed descriptions.

    Only skills that need trimming are written, under
    ``<out_dir>/<skill-folder-name>/SKILL.md``. The output directory is
    named after the skill's folder on disk, never after the frontmatter
    ``name``: a frontmatter name is untrusted input (a shared skills folder
    can contain a crafted ``name: ../../escape``), and using it as a path
    component would write outside ``out_dir``. As defence in depth the
    resolved destination is checked to stay inside ``out_dir`` before
    writing. Originals are never touched.
    Returns the list of files written.
    """
    written: list[str] = []
    resolved_out = os.path.realpath(out_dir)
    for skill in skills:
        if skill.frontmatter_error or skill.disable_model_invocation or not skill.path:
            continue
        effective = skill.description + (
            " " + skill.when_to_use if skill.when_to_use else ""
        )
        if not effective.strip():
            continue
        trimmed = trim_description(effective, target_chars)
        if trimmed == effective:
            continue
        with open(skill.path, encoding="utf-8") as handle:
            text = handle.read()
        try:
            fields, raw, body = parse_frontmatter(text)
        except ValueError:
            continue
        new_text = _replace_description(raw, trimmed) + body
        dest_dir = os.path.join(out_dir, os.path.basename(skill.folder))
        dest = os.path.join(dest_dir, "SKILL.md")
        if os.path.commonpath([resolved_out, os.path.realpath(dest)]) != resolved_out:
            continue
        os.makedirs(dest_dir, exist_ok=True)
        with open(dest, "w", encoding="utf-8") as handle:
            handle.write(new_text)
        written.append(dest)
    return written


def build_overrides_plan(
    skills: list[Skill],
    keep: list[str],
    existing: dict[str, str] | None = None,
) -> dict[str, str]:
    """skillOverrides that demote every auto skill except ``keep``.

    Returns only the entries that change something. Skills already "off"
    stay untouched, skills in ``keep`` that are currently demoted are set
    back to "on", and everything else auto-invoked becomes "name-only".
    Nothing is ever set to "off" here.
    """
    existing = existing or {}
    keep_set = set(keep)
    plan: dict[str, str] = {}
    for skill in skills:
        if skill.frontmatter_error or skill.disable_model_invocation:
            continue
        effective = skill.description + (
            " " + skill.when_to_use if skill.when_to_use else ""
        )
        if not effective.strip():
            # No description to demote: name-only changes nothing.
            continue
        current = existing.get(skill.name, "on")
        if skill.name in keep_set:
            if current in ("name-only", "off"):
                plan[skill.name] = "on"
        else:
            if current == "on":
                plan[skill.name] = "name-only"
    return plan


def projected_total_after_overrides(
    skills: list[Skill],
    overrides: dict[str, str],
    budget_chars: int,
    target_chars: int | None = None,
) -> int:
    """Listing size after applying ``overrides`` (and optional trims)."""
    if target_chars is not None:
        trimmed_skills = []
        for skill in skills:
            clone = copy.copy(skill)
            effective = skill.description + (
                " " + skill.when_to_use if skill.when_to_use else ""
            )
            if effective.strip() and not skill.disable_model_invocation:
                clone.description = trim_description(effective, target_chars)
                clone.when_to_use = ""
            trimmed_skills.append(clone)
        skills = trimmed_skills
    sim = simulate(skills, budget_chars=budget_chars, overrides=overrides)
    return sim.total_chars


def read_overrides(settings_path: str | None) -> dict[str, str]:
    """Read skillOverrides from a Claude Code settings file.

    Returns {} when no path is given or the file does not exist. Raises
    ValueError when the file is not valid JSON, is not an object, or its
    skillOverrides value is not an object.
    """
    if not settings_path or not os.path.isfile(settings_path):
        return {}
    with open(settings_path, encoding="utf-8") as handle:
        try:
            data = json.load(handle)
        except json.JSONDecodeError as exc:
            raise ValueError(f"{settings_path} is not valid JSON: {exc}") from exc
    if not isinstance(data, dict):
        raise ValueError(f"{settings_path} must contain a JSON object")
    overrides = data.get("skillOverrides", {})
    if not isinstance(overrides, dict):
        raise ValueError(f"{settings_path}: skillOverrides must be an object")
    return {str(k): str(v) for k, v in overrides.items()}


def apply_overrides(settings_path: str, plan: dict[str, str]) -> tuple[int, str | None]:
    """Merge ``plan`` into the settings file at ``settings_path``.

    Other settings keys are preserved. A backup of the previous file is
    written to ``settings_path + ".bak"`` (only when the file already
    existed). An empty plan changes nothing: no rewrite, no backup.
    Returns ``(entries_written, backup_path_or_None)``.
    """
    if not plan:
        return 0, None
    backup: str | None = None
    data: dict = {}
    if os.path.isfile(settings_path):
        with open(settings_path, encoding="utf-8") as handle:
            try:
                data = json.load(handle)
            except json.JSONDecodeError as exc:
                raise ValueError(
                    f"{settings_path} is not valid JSON, refusing to change it: {exc}"
                ) from exc
        if not isinstance(data, dict):
            raise ValueError(f"{settings_path} must contain a JSON object")
        overrides = data.get("skillOverrides", {})
        if not isinstance(overrides, dict):
            raise ValueError(f"{settings_path}: skillOverrides must be an object")
        backup = settings_path + ".bak"
        with open(settings_path, "rb") as src, open(backup, "wb") as dst:
            dst.write(src.read())
    overrides = data.get("skillOverrides", {})
    if not isinstance(overrides, dict):
        raise ValueError(f"{settings_path}: skillOverrides must be an object")
    overrides.update(plan)
    data["skillOverrides"] = overrides
    with open(settings_path, "w", encoding="utf-8") as handle:
        json.dump(data, handle, indent=2)
        handle.write("\n")
    return len(plan), backup
