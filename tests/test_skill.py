"""The agent skill ``skills/metalurgia/SKILL.md`` follows the catalog (records 022, 025).

The skill guides an agent through the Python API, so it may only name catalogued models
and functions, and it must not become a second catalog: the verification level and the
expected accuracy are read at run time with ``catalog.get``, never written in the skill
(the level only in the legend that defines N0 to N2). Its recipes are doctests, collected
through ``testpaths`` (``skills``). The checks read the whole file, front matter included.
"""

from __future__ import annotations

import ast
import builtins
import importlib
import re
import textwrap
from functools import cache
from pathlib import Path

import pytest

from metalurgia import catalog
from metalurgia.units import ISSUE_KINDS

SKILL = Path(__file__).resolve().parents[1] / "skills" / "metalurgia" / "SKILL.md"
MCP_TOOLS = (
    "survey_format",
    "analyze_survey",
    "reconcile_survey",
    "fit_cyclone_partition",
    "list_models",
    "get_model",
)
GITHUB_INSTALL = "@ git+https://github.com/clayton-iliquin/metalurgia"
CODE_LANGUAGES = {"pycon", "bash"}
_FAMILIES = sorted({info.family for info in catalog.models()})
_MODEL_ID = re.compile(r"(?<![\w./-])(?:" + "|".join(_FAMILIES) + r")\.[a-z0-9_]+(?:\.[a-z0-9_]+)*")
_DOTTED_LOWER = re.compile(r"^[a-z][a-z0-9_]*(?:\.[a-z0-9_]+)+$")
#: A verification level, as "N2", "N 2", "level 2" or "nivel 2".
_LEVEL = re.compile(r"\bN\s?\d\b|\b(?:level|nivel)\s+(?:N\s?)?\d\b", re.IGNORECASE)
#: An accuracy, as "5 %", "5 percent", "5 por ciento" or "±".
_ACCURACY = re.compile(r"\d\s?%|±|\d\s*(?:percent|per\s?cent|por\s?ciento)\b", re.IGNORECASE)
_TOKEN = re.compile(r"`([A-Za-z_][\w.]*)(\([^`]*\))?`")
_FENCE = re.compile(r"^\s*(`{3,}|~{3,})\s*(\S*)")
_LIST_ITEM = re.compile(r"^\s*(?:\d+\.|[-*])\s")
_INSTALL = re.compile(
    r"\b(?:pip3?|pipx|uv\s+pip|python3?\s+-m\s+pip)\s+install\b|\b(?:uv|poetry)\s+add\b"
    r"|\bconda\s+install\b",
    re.IGNORECASE,
)


def _text() -> str:
    return SKILL.read_text(encoding="utf-8").replace("\r\n", "\n")


def _body() -> str:
    """The skill without its front matter."""
    return re.sub(r"\A---\n.*?\n---\n", "", _text(), flags=re.DOTALL)


def _front_matter(text: str) -> dict[str, str]:
    match = re.match(r"---\n(.*?)\n---\n", text, re.DOTALL)
    assert match, "SKILL.md must start with a front matter block"
    fields = {}
    for line in match.group(1).splitlines():
        key, _, value = line.partition(":")
        fields[key.strip()] = value.strip().strip('"')
    return fields


def _model_ids() -> set[str]:
    return {info.model_id for info in catalog.models()}


def _api() -> set[str]:
    return {path for info in catalog.models() for path in info.api}


def _allowed() -> set[str]:
    """Catalogued paths plus the shared interfaces and the catalog itself."""
    allowed = _api() | set(catalog.INFRASTRUCTURE) | set(catalog.STREAM_CONTAINER_METHODS)
    allowed |= {f"metalurgia.catalog.{name}" for name in catalog.__all__}
    allowed.add("metalurgia.__version__")
    return allowed


def _resolve(path: str) -> object:
    """The object at a dotted path: the longest importable module, then attributes."""
    parts = path.split(".")
    for i in range(len(parts), 0, -1):
        try:
            obj: object = importlib.import_module(".".join(parts[:i]))
        except ImportError:
            continue
        for name in parts[i:]:
            obj = getattr(obj, name)
        return obj
    raise ImportError(path)


@cache
def _defining_modules() -> frozenset[str]:
    """The modules where the catalogued objects are defined (their ``__module__``)."""
    modules = set()
    for path in _allowed():
        module = getattr(_resolve(path), "__module__", None)
        if isinstance(module, str):
            modules.add(module)
    return frozenset(modules)


def _is_allowed(path: str, allowed: set[str]) -> bool:
    """A catalogued (or shared) path, a member of one, a package above one, or the module
    that defines one. A v0.1 module (``metalurgia.hydrocyclone``) is none of these."""
    return (
        path in allowed
        or any(path.startswith(name + ".") for name in allowed)
        or any(name.startswith(path + ".") for name in allowed)
        or path in _defining_modules()
    )


def _code_blocks() -> list[tuple[str, list[str]]]:
    """Every fenced code block of the skill: (language, lines)."""
    blocks: list[tuple[str, list[str]]] = []
    current: list[str] | None = None
    language = ""
    for line in _text().splitlines():
        match = _FENCE.match(line)
        if match and current is None:
            current, language = [], match.group(2)
        elif match and current is not None:
            blocks.append((language, current))
            current = None
        elif current is not None:
            current.append(line)
    assert current is None, "unclosed code block"
    return blocks


def _pycon_text() -> str:
    """Every ``pycon`` block, code and expected output."""
    return "\n".join("\n".join(lines) for language, lines in _code_blocks() if language == "pycon")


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


def _short_names(paths: set[str]) -> dict[str, set[str]]:
    names: dict[str, set[str]] = {}
    for path in paths:
        names.setdefault(path.rsplit(".", 1)[-1], set()).add(path)
    return names


def _banned() -> set[str]:
    return set(catalog.LEGACY_UNCATALOGUED) | set(catalog.DEPRECATED)


def _blocks(lines: list[str]) -> list[int]:
    """Block number of every line: a blank line, a fence or a list item starts a block."""
    numbers, block = [], 0
    for i, line in enumerate(lines):
        if not line.strip() or _FENCE.match(line) or (i and _LIST_ITEM.match(line)):
            block += 1
        numbers.append(block)
    return numbers


def _level_legend(lines: list[str]) -> range:
    """The lines of the legend that defines N0 to N2, the only place a level may appear."""
    start = next(i for i, line in enumerate(lines) if "- Verification level (`maturity`)" in line)
    indent = len(lines[start]) - len(lines[start].lstrip())
    end = start + 1
    while end < len(lines) and len(lines[end]) - len(lines[end].lstrip()) > indent:
        end += 1
    return range(start, end)


@pytest.mark.docs
def test_skill_front_matter_and_triggers() -> None:
    fields = _front_matter(_text())
    assert set(fields) == {"name", "description"}
    assert fields["name"] == "metalurgia"
    assert len(fields["description"]) <= 1024, len(fields["description"])
    for trigger in (
        "mass balance",
        "Bond",
        "balance de masa",
        "reconciliar muestreo",
        "carga circulante",
        "curva de partición",
        "índice de trabajo",
        "flotation kinetics",
        "cinética de flotación",
    ):
        assert trigger in fields["description"], trigger


@pytest.mark.docs
def test_skill_code_blocks_are_pycon_or_bash() -> None:
    """Python goes in ``pycon`` blocks, which run as doctests and are checked below."""
    languages = [language for language, _ in _code_blocks()]
    assert "pycon" in languages
    assert [language for language in languages if language not in CODE_LANGUAGES] == []


@pytest.mark.docs
def test_skill_names_only_catalogued_model_ids() -> None:
    known = _model_ids()
    found = set(_MODEL_ID.findall(_text()))
    assert {"balance.reconcile.wls", "balance.n_product", "comminution.bond"} <= found
    assert found <= known, sorted(found - known)
    literals = {
        node.value
        for node in ast.walk(ast.parse(_code()))
        if isinstance(node, ast.Constant) and isinstance(node.value, str)
    }
    dotted = {s for s in literals if _DOTTED_LOWER.match(s)}
    paths = {s for s in dotted if s.startswith("metalurgia.")}
    assert sorted(dotted - paths - known) == []
    assert sorted(p for p in paths if not _is_allowed(p, _allowed())) == []


@pytest.mark.docs
def test_skill_never_names_legacy_or_deprecated_functions() -> None:
    """Not even in passing: an agent that reads a v0.1 name may call it."""
    banned = _banned()
    short = set(_short_names(banned)) - set(_short_names(_allowed()))
    names = sorted(short | banned, key=len, reverse=True)
    pattern = re.compile(r"\b(?:" + "|".join(re.escape(name) for name in names) + r")\b")
    assert sorted(set(pattern.findall(_text()))) == []


@pytest.mark.docs
def test_skill_code_uses_only_catalogued_functions() -> None:
    allowed = _allowed()
    paths = _code_paths()
    assert "metalurgia.balance.reconcile" in paths and "metalurgia.calc.bond_power_kw" in paths
    banned = _banned()
    assert not [p for p in paths if p in banned or any(p.startswith(b + ".") for b in banned)]
    assert [p for p in paths if not _is_allowed(p, allowed)] == []


@pytest.mark.docs
def test_skill_prose_names_only_catalogued_functions() -> None:
    """A backticked dotted name is a model id or a catalogued path (or a member of one); a
    backticked function-like name (snake_case, CamelCase or a call) is a catalogued name,
    a name the examples use, a validity issue kind or an MCP tool or field."""
    allowed = _allowed()
    shorts = _short_names(allowed)
    known_words = set(shorts) | set(ISSUE_KINDS) | set(MCP_TOOLS) | set(dir(builtins))
    known_words |= set(re.findall(r"[A-Za-z_]\w*", _pycon_text()))
    known_words |= set(importlib.import_module("metalurgia.mcp.tools").get_model("core.pulp"))
    model_ids = _model_ids()
    bad = []
    for token, call in _TOKEN.findall(_text()):
        head, dot, rest = token.partition(".")
        if dot:
            if token in model_ids:
                continue
            if head == "metalurgia":
                ok = _is_allowed(token, allowed)
            elif head == "catalog":
                ok = _is_allowed(f"metalurgia.{token}", allowed)
            else:
                ok = any(_is_allowed(f"{path}.{rest}", allowed) for path in shorts.get(head, ()))
        elif "_" in token or re.search(r"[a-z][A-Z]", token) or call:
            ok = token in known_words
        else:
            ok = True
        if not ok:
            bad.append(token)
    assert bad == []


@pytest.mark.docs
def test_skill_writes_no_level_or_accuracy() -> None:
    """The skill is not a second catalog: levels and accuracy come from catalog.get.

    A level (N0, "level 2") appears only in the legend that defines the levels; an
    accuracy (a number with %, "percent" or ±) never in the block of a model id (a
    paragraph or list item) nor within two non-blank lines of one."""
    lines = _text().splitlines()
    legend = _level_legend(lines)
    assert {"N0", "N1", "N2"} <= set(_LEVEL.findall("\n".join(lines[i] for i in legend)))
    levels = [
        (i + 1, line) for i, line in enumerate(lines) if i not in legend and _LEVEL.search(line)
    ]
    assert levels == []
    blocks = _blocks(lines)
    filled = [i for i, line in enumerate(lines) if line.strip()]
    near = []
    for i, line in enumerate(lines):
        if not _MODEL_ID.search(line):
            continue
        k = filled.index(i)
        window = set(filled[max(0, k - 2) : k + 3])
        window |= {j for j, block in enumerate(blocks) if block == blocks[i]}
        near += [(i + 1, j + 1, lines[j]) for j in sorted(window) if _ACCURACY.search(lines[j])]
    assert near == []


@pytest.mark.docs
def test_skill_installs_from_github_only() -> None:
    """Every install command uses the GitHub form: the library is not on PyPI yet."""
    commands = [line for line in _text().splitlines() if _INSTALL.search(line)]
    assert commands
    for line in commands:
        assert GITHUB_INSTALL in line, line
    assert not re.search(r'install "?metalurgia(\[[^\]]*\])?"?(?!\s*@)(?=\s|$)', _text())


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
