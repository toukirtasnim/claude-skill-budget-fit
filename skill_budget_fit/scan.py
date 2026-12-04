"""Scan a skills folder and parse each skill's SKILL.md frontmatter.

Only the Python standard library is used. A skill is a folder whose name is
the skill name; the folder should contain a SKILL.md file whose first block
is YAML frontmatter (``---`` ... ``---``) with at least a ``name`` and a
``description``. The frontmatter parser here is deliberately small: it
handles the fields this tool needs (``name``, ``description``,
``when_to_use``, ``disable-model-invocation``) as single-line values,
single/double-quoted values, and folded/literal block scalars. It is not a
general YAML parser, and it never executes anything from a skill file.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field


@dataclass
class Skill:
    """One installed skill, as found on disk."""

    name: str
    folder: str
    path: str | None = None  # path to SKILL.md, None when the file is missing
    description: str = ""
    when_to_use: str = ""
    disable_model_invocation: bool = False
    has_frontmatter: bool = False
    frontmatter_error: str = ""
    raw_frontmatter: str = ""  # the frontmatter block as found, for rewriting
    body: str = ""  # everything after the frontmatter block


def _unquote(value: str) -> str:
    value = value.strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in ("'", '"'):
        inner = value[1:-1]
        if value[0] == '"':
            inner = inner.replace('\\"', '"').replace("\\\\", "\\")
        return inner
    return value


def parse_frontmatter(text: str) -> tuple[dict[str, str], str, str]:
    """Parse the frontmatter of a SKILL.md file.

    Returns ``(fields, raw_frontmatter, body)``. ``fields`` maps lower-cased
    keys to their string values. Raises ``ValueError`` with a plain message
    when the file has no frontmatter block at all.
    """
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        raise ValueError("missing frontmatter block (file must start with ---)")
    closing = None
    for i in range(1, len(lines)):
        if lines[i].strip() == "---":
            closing = i
            break
    if closing is None:
        raise ValueError("frontmatter block never closes (missing second ---)")
    raw = "\n".join(lines[: closing + 1])
    body = "\n".join(lines[closing + 1 :])
    fields: dict[str, str] = {}
    i = 1
    while i < closing:
        line = lines[i]
        if not line.strip() or line.strip().startswith("#"):
            i += 1
            continue
        if ":" not in line:
            i += 1
            continue
        key, _, value = line.partition(":")
        key = key.strip().lower()
        value = value.strip()
        if value in (">", "|", ">-", "|-", ">+", "|+"):
            # Block scalar: consume the following indented lines.
            folded = value.startswith(">")
            parts: list[str] = []
            i += 1
            while i < closing and (lines[i].startswith(" ") or lines[i].startswith("\t")):
                parts.append(lines[i].strip())
                i += 1
            joined = " ".join(parts) if folded else "\n".join(parts)
            fields[key] = joined
            continue
        fields[key] = _unquote(value)
        i += 1
    return fields, raw, body


def _parse_bool(value: str) -> bool:
    return value.strip().lower() in ("true", "yes", "on", "1")


def scan_skills(folder: str) -> list[Skill]:
    """Read every skill folder directly under ``folder``.

    Folders are sorted by name so output is stable. Hidden folders (starting
    with ``.``) are skipped. A folder without SKILL.md is still returned, so
    the report can flag it instead of silently ignoring it.
    """
    skills: list[Skill] = []
    for entry in sorted(os.listdir(folder)):
        if entry.startswith("."):
            continue
        path = os.path.join(folder, entry)
        if not os.path.isdir(path):
            continue
        skill_path = os.path.join(path, "SKILL.md")
        if not os.path.isfile(skill_path):
            skills.append(
                Skill(name=entry, folder=path, frontmatter_error="missing SKILL.md")
            )
            continue
        with open(skill_path, encoding="utf-8", errors="replace") as handle:
            text = handle.read()
        try:
            fields, raw, body = parse_frontmatter(text)
        except ValueError as exc:
            skills.append(
                Skill(
                    name=entry,
                    folder=path,
                    path=skill_path,
                    frontmatter_error=str(exc),
                )
            )
            continue
        name = fields.get("name", "") or entry
        skills.append(
            Skill(
                name=name,
                folder=path,
                path=skill_path,
                description=fields.get("description", ""),
                when_to_use=fields.get("when_to_use", ""),
                disable_model_invocation=_parse_bool(
                    fields.get("disable-model-invocation", "false")
                ),
                has_frontmatter=True,
                raw_frontmatter=raw,
                body=body,
            )
        )
    return skills
