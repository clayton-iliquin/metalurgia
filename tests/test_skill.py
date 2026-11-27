"""The agent skill ``skills/metalurgia/SKILL.md`` follows the catalog (records 022, 025).

The skill guides an agent through the Python API, so it may only name catalogued models
and functions, and it must not become a second catalog: the verification level and the
expected accuracy are read at run time with ``catalog.get``, never written next to a
model id. Its recipes are doctests, collected through ``testpaths`` (``skills``).
"""

from __future__ import annotations

import ast
import importlib
import importlib.util
import re
import textwrap
from pathlib import Path

import pytest

import metalurgia
from metalurgia import catalog

SKILL = Path(__file__).resolve().parents[1] / "skills" / "metalurgia" / "SKILL.md"
MCP_TOOLS = (
    "survey_format",
    "analyze_survey",
    "reconcile_survey",
    "fit_cyclone_partition",
    "list_models",
    "get_model",
)
_FAMILIES = sorted({info.family for info in catalog.models()})
_MODEL_ID = re.compile(r"(?<![\w./-])(?:" + "|".join(_FAMILIES) + r")\.[a-z0-9_]+(?:\.[a-z0-9_]+)*")
_LEVEL = re.compile(r"\bN[0-2]\b")
_ACCURACY = re.compile(r"\d\s?%|±")
_TOKEN = re.compile(r"`([A-Za-z_][\w.]*)(?:\([^`]*\))?`")


def _text() -> str:
    return SKILL.read_text(encoding="utf-8").replace("\r\n", "\n")


def _body() -> str:
    """The skill without its front matter (the description is for triggering only)."""
    return re.sub(r"\A---\n.*?\n---\n", "", _text(), flags=re.DOTALL)


def _front_matter(text: str) -> dict[str, str]:
    match = re.match(r"---\n(.*?)\n---\n", text, re.DOTALL)
    assert match, "SKILL.md must start with a front matter block"
    fields = {}
    for line in match.group(1).splitlines():
        key, _, value = line.partition(":")
        fields[key.strip()] = value.strip().strip('"')
    return fields


def _api() -> set[str]:
    return {path for info in catalog.models() for path in info.api}


def _allowed() -> set[str]:
    """Catalogued paths plus the shared interfaces and the catalog itself."""
    allowed = _api() | set(catalog.INFRASTRUCTURE) | set(catalog.STREAM_CONTAINER_METHODS)
    allowed |= {f"metalurgia.catalog.{name}" for name in catalog.__all__}
    allowed.add("metalurgia.__version__")
    return allowed


def _is_module(path: str) -> bool:
    try:
        return importlib.util.find_spec(path) is not None
    except ModuleNotFoundError:
        return False


def _is_allowed(path: str, allowed: set[str]) -> bool:
    """A catalogued (or shared) path, a member of one (a method or attribute), or a module."""
    return (
        path in allowed
        or any(path.startswith(name + ".") for name in allowed)
        or (path.startswith("metalurgia") and _is_module(path))
    )


def _code() -> str:
    """The source of every ``>>>`` example, as one Python module."""
    lines, current = [], []
    for line in _body().splitlines():
        stripped = line.strip()
        if stripped.startswith(">>> ") or stripped == ">>>":
            current.append(stripped[4:])
        elif stripped.startswith("... ") or stripped == "...":
            current.append(stripped[4:])
        elif current:
            lines.append("\n".join(current))
            current = []
    if current:
        lines.append("\n".join(current))
    return textwrap.dedent("\n".join(lines))


def _code_paths() -> list[str]:
    """Full import paths of the metalurgia names the examples import or reach."""
    tree = ast.parse(_code())
    bound: dict[str, str] = {}
    paths = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name.split(".")[0] == "metalurgia":
                    bound[(alias.asname or alias.name).split(".")[0]] = alias.name.split(".")[0]
        elif isinstance(node, ast.ImportFrom) and (node.module or "").startswith("metalurgia"):
            for alias in node.names:
                path = f"{node.module}.{alias.name}"
                bound[alias.asname or alias.name] = path
                paths.append(path)
    for node in ast.walk(tree):
        if isinstance(node, ast.Attribute):
            chain = []
            current: ast.expr = node
            while isinstance(current, ast.Attribute):
                chain.append(current.attr)
                current = current.value
            if isinstance(current, ast.Name) and current.id in bound:
                paths.append(".".join([bound[current.id], *reversed(chain)]))
    return paths


def _public_names() -> dict[str, set[str]]:
    """Short name -> full paths of every public name of the library and of v0.1."""
    names: dict[str, set[str]] = {}
    paths = _allowed() | set(catalog.LEGACY_UNCATALOGUED) | set(catalog.DEPRECATED)
    paths |= {f"metalurgia.{name}" for name in metalurgia.__all__}
    for path in paths:
        names.setdefault(path.rsplit(".", 1)[-1], set()).add(path)
    return names


@pytest.mark.docs
def test_skill_front_matter_and_triggers() -> None:
    fields = _front_matter(_text())
    assert set(fields) == {"name", "description"}
    assert fields["name"] == "metalurgia"
    for trigger in (
        "mass balance",
        "Bond",
        "balance de masa",
        "reconciliar muestreo",
        "carga circulante",
        "curva de partición",
        "índice de trabajo",
    ):
        assert trigger in fields["description"], trigger


@pytest.mark.docs
def test_skill_names_only_catalogued_model_ids() -> None:
    known = {info.model_id for info in catalog.models()}
    found = set(_MODEL_ID.findall(_body()))
    assert {"balance.reconcile.wls", "balance.n_product", "comminution.bond"} <= found
    assert found <= known, sorted(found - known)


@pytest.mark.docs
def test_skill_code_uses_only_catalogued_functions() -> None:
    allowed = _allowed()
    paths = _code_paths()
    assert "metalurgia.balance.reconcile" in paths and "metalurgia.calc.bond_power_kw" in paths
    banned = set(catalog.LEGACY_UNCATALOGUED) | set(catalog.DEPRECATED)
    assert not [p for p in paths if p in banned or any(p.startswith(b + ".") for b in banned)]
    assert [p for p in paths if not _is_allowed(p, allowed)] == []


@pytest.mark.docs
def test_skill_prose_names_only_catalogued_functions() -> None:
    allowed = _allowed()
    short = {path.rsplit(".", 1)[-1] for path in allowed}
    public = _public_names()
    bad = []
    for token in _TOKEN.findall(_body()):
        head, _, _ = token.partition(".")
        if head == "metalurgia":
            if not _is_allowed(token, allowed):
                bad.append(token)
        elif head == "catalog":
            if token != "catalog" and not _is_allowed(f"metalurgia.{token}", allowed):
                bad.append(token)
        elif head in public and head not in short:
            bad.append(token)  # a v0.1 name, legacy or deprecated
    assert bad == []


@pytest.mark.docs
def test_skill_writes_no_level_or_accuracy_next_to_a_model_id() -> None:
    """The skill is not a second catalog: levels and accuracy come from catalog.get."""
    lines = _body().splitlines()
    near = []
    for i, line in enumerate(lines):
        if not _MODEL_ID.search(line):
            continue
        for j in range(max(0, i - 2), min(len(lines), i + 3)):
            if _LEVEL.search(lines[j]) or _ACCURACY.search(lines[j]):
                near.append((i + 1, j + 1, lines[j]))
    assert near == []


@pytest.mark.docs
def test_skill_installs_from_github_only() -> None:
    """Never the PyPI form (`pip install "metalurgia[...]"`): it is not on PyPI yet."""
    body = _body()
    commands = [line for line in body.splitlines() if "pip install" in line]
    assert commands
    for line in commands:
        assert "@ git+https://github.com/clayton-iliquin/metalurgia" in line, line
    assert not re.search(r'pip install "?metalurgia(\[[^\]]*\])?"?(?!\s*@)(?=\s|$)', body)


@pytest.mark.docs
def test_skill_states_the_rules() -> None:
    text = _body().lower()
    for rule in (
        "never improvise",
        "catalog.legacy_uncatalogued",
        "catalog.deprecated",
        "catalog.get(model_id)",
        "none reported",
        "not zero error",
        "weakest link",
        "ask for it; never invent one",
        "napier1996_sizing",
        "never extrapolate silently",
        "metalurgia.__version__",
        "never claim plant validation",
    ):
        assert rule in text, rule


@pytest.mark.docs
def test_skill_mcp_section_names_the_frozen_tools() -> None:
    """The optional MCP server keeps its six tools (record 022), named in the skill."""
    tools = importlib.import_module("metalurgia.mcp.tools")
    section = _body().split("## MCP server (optional)", 1)[1]
    for name in MCP_TOOLS:
        assert f"`{name}`" in section and callable(getattr(tools, name)), name
    assert "claude mcp add --scope user metalurgia" in section
