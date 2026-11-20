"""The Claude Code skill ``skills/metalurgia/SKILL.md`` matches the MCP tools (record 022)."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from metalurgia.mcp import tools

SKILL = Path(__file__).resolve().parents[2] / "skills" / "metalurgia" / "SKILL.md"
TOOLS = (
    "survey_format",
    "analyze_survey",
    "reconcile_survey",
    "fit_cyclone_partition",
    "list_models",
    "get_model",
)


def _front_matter(text: str) -> dict[str, str]:
    match = re.match(r"---\n(.*?)\n---\n", text, re.DOTALL)
    assert match, "SKILL.md must start with a front matter block"
    fields = {}
    for line in match.group(1).splitlines():
        key, _, value = line.partition(":")
        fields[key.strip()] = value.strip().strip('"')
    return fields


@pytest.mark.docs
def test_skill_front_matter_and_triggers() -> None:
    text = SKILL.read_text(encoding="utf-8").replace("\r\n", "\n")
    fields = _front_matter(text)
    assert set(fields) == {"name", "description"}
    assert fields["name"] == "metalurgia"
    for trigger in ("balance de masa", "reconciliar muestreo", "ciclón", "curva de partición"):
        assert trigger in fields["description"]


@pytest.mark.docs
def test_skill_names_every_tool_and_the_rules() -> None:
    text = SKILL.read_text(encoding="utf-8")
    for name in TOOLS:
        assert f"`{name}`" in text and callable(getattr(tools, name))
    for rule in (
        "never improvise",
        "no published error, not zero error",
        "ask for it",
        "absolute paths",
        "poorly_determined",
        "unobservable",
        "Never claim plant validation",
        "claude mcp add --scope user metalurgia",
        "~/.claude/skills/metalurgia/",
    ):
        assert rule.lower() in text.lower(), rule
