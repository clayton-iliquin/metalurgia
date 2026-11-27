"""Generate ``docs/api-reference.md`` from the docstrings and the model catalog.

The reference is built only from the code: the public names of each module (its
``__all__``), their signatures and docstrings, and :mod:`metalurgia.catalog` (model id,
verification level and number of expected-accuracy statements of the entry that covers
each name). Standard library only (``inspect``, ``importlib``); the output is
deterministic, and a ``docs`` test fails when the committed file differs from it.

Usage::

    python tools/gen_api_reference.py          # rewrite docs/api-reference.md
    python tools/gen_api_reference.py --check  # exit 1 if the file is out of date

Docstrings follow the Google style (``Args:``, ``Returns:``, ``Raises:``,
``Attributes:``). Their ``Examples:`` sections are left out: they are run as doctests
of the modules, and the guides in ``docs/en`` and ``docs/es`` hold the tutorials.
"""

from __future__ import annotations

import argparse
import importlib
import inspect
import pkgutil
import re
import sys
import textwrap
from pathlib import Path
from types import MappingProxyType, ModuleType
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "docs" / "api-reference.md"
COMMAND = "python tools/gen_api_reference.py"

#: The v2 modules, in the order of the reference, with a short title each.
V2_SECTIONS: tuple[tuple[str, str], ...] = (
    ("metalurgia.core", "Streams and their basic operations"),
    ("metalurgia.units", "Equipment unit interface"),
    ("metalurgia.units.classification", "Classification units and partition curves"),
    ("metalurgia.balance", "Mass balance of plant surveys"),
    ("metalurgia.calc", "Scalar calculation models"),
    ("metalurgia.conversions", "Unit conversions"),
    ("metalurgia.catalog", "Model catalog"),
    ("metalurgia.errors", "Warnings and exceptions"),
    ("metalurgia.mcp.tools", "MCP tools as plain functions"),
)
#: The v0.1 modules whose functions are exported at the top level (``metalurgia``),
#: in the order of the reference. Classes defined in them are documented with them.
LEGACY_MODULES: tuple[tuple[str, str], ...] = (
    ("metalurgia.recovery", "Metal recovery"),
    ("metalurgia.hydrocyclone", "Hydrocyclone balance"),
    ("metalurgia.concentration", "Concentration balance"),
    ("metalurgia.grinding", "Grinding circuit balances"),
    ("metalurgia.comminution", "Bond energy and mill power"),
    ("metalurgia.flotation", "Flotation kinetics"),
    ("metalurgia.granulometry", "Granulometric curve"),
    ("metalurgia._types", "Result types of the v0.1 balances"),
)

_SECTION = re.compile(
    r"^(Args|Arguments|Parameters|Attributes|Returns|Yields|Raises|Warns|Examples?|"
    r"Notes?|References|See Also|Usage)::?\s*$"
)
_NAME = r"\*{0,2}[A-Za-z_][\w.]*"
#: ``name: text``, ``name (type): text`` or ``a, b, c: text`` (one row for several names).
_ITEM = re.compile(rf"^({_NAME}(?:\s*,\s*{_NAME})*)(?:\s*\([^)]*\))?:\s*(.*)$")
#: The sections rendered as ``name: description`` items.
_ITEM_SECTIONS = ("Args", "Attributes", "Raises", "Warns")
_ROLE = re.compile(r":[a-z]+:`~?([^`]+)`")
_LITERAL = re.compile(r"``([^`]+)``")


# ------------------------------------------------------------------------------ text
def _md(text: str) -> str:
    """Docstring text to Markdown: Sphinx roles and double backticks to code spans."""

    def role(match: re.Match[str]) -> str:
        target = match.group(1)
        if match.group(0).startswith(":") and "`~" in match.group(0):
            target = target.rsplit(".", 1)[-1]
        return f"`{target}`"

    return _LITERAL.sub(r"`\1`", _ROLE.sub(role, text))


def _cell(text: str) -> str:
    return _md(text).replace("|", "\\|").strip()


def _paragraphs(lines: list[str]) -> str:
    """Join wrapped lines into paragraphs; keep indented blocks and bullets as lines."""
    return _md("\n".join(line.rstrip() for line in lines).strip("\n"))


def _parse_doc(obj: Any) -> dict[str, Any]:
    """Split a Google-style docstring into summary, items and text sections.

    A section holds its indented lines only: the first unindented non-blank line ends
    it, and the text from there to the next header is kept as ``After <section>`` and
    rendered as a paragraph after that section.
    """
    doc = inspect.getdoc(obj) or ""
    sections: dict[str, list[str]] = {"summary": []}
    current = "summary"
    for line in doc.splitlines():
        header = _SECTION.match(line)
        if header:
            name = header.group(1)
            current = {
                "Arguments": "Args",
                "Parameters": "Args",
                "Example": "Examples",
                "Note": "Notes",
                "Yields": "Returns",
            }.get(name, name)
            sections.setdefault(current, [])
            continue
        if (
            current != "summary"
            and not current.startswith("After ")
            and line.strip()
            and not line.startswith((" ", "\t"))
        ):
            current = f"After {current}"
        sections.setdefault(current, []).append(line)
    parsed: dict[str, Any] = {"summary": _paragraphs(sections["summary"])}
    for key in _ITEM_SECTIONS:
        if key in sections:
            parsed[key] = _items(sections[key], where=_where(obj, key))
    for key in ("Returns", "Notes", "References", "See Also", "Usage"):
        if key in sections:
            parsed[key] = _paragraphs(_dedent(sections[key]))
    for key, lines in sections.items():
        if key.startswith("After "):
            parsed[key] = _paragraphs(lines)
    return parsed


def _where(obj: Any, section: str) -> str:
    name = getattr(obj, "__qualname__", None) or getattr(obj, "__name__", repr(obj))
    return f"{getattr(obj, '__module__', '')}.{name}: {section}"


def _dedent(lines: list[str]) -> list[str]:
    return textwrap.dedent("\n".join(lines)).splitlines()


def _items(lines: list[str], *, where: str = "section") -> list[tuple[str, str]]:
    """``name: description`` items of an Args/Attributes/Raises section.

    A line at the indentation of the first item starts an item and must match
    ``name: text`` (``a, b: text`` documents several names in one row); a deeper line
    continues the item above. ``_parse_doc`` already moved unindented text out of the
    section. Raises ``ValueError`` when a line at the item indentation is not an item,
    when a line is less indented than the first item, and when the section has no item
    (for example, items written at column 0), so a section never renders as an empty,
    truncated or misattributed table.
    """
    items: list[tuple[str, str]] = []
    indent: int | None = None
    for line in lines:
        if not line.strip():
            continue
        depth = len(line) - len(line.lstrip())
        if indent is None:
            indent = depth
        if depth < indent:
            raise ValueError(f"{where}: {line.strip()!r} is less indented than the first item")
        if depth == indent:
            match = _ITEM.match(line.strip())
            if not match:
                raise ValueError(f"{where}: {line.strip()!r} is not a `name: text` item")
            items.append((match.group(1), match.group(2).strip()))
        else:
            name, text = items[-1]
            items[-1] = (name, f"{text} {line.strip()}".strip())
    if not items:
        raise ValueError(f"{where}: no indented `name: text` item")
    return items


def _names(item: str) -> list[str]:
    """The names of an item, ``"a, b"`` -> ``["a", "b"]``."""
    return [name.strip() for name in item.split(",")]


def _code_names(item: str) -> str:
    """``"a, b"`` -> ``"`a`, `b`"``."""
    return ", ".join(f"`{name}`" for name in _names(item))


def _check_args(obj: Any, parsed: dict[str, Any]) -> None:
    """Fail when a parameter of the signature is missing from the Args table."""
    if "Args" not in parsed:
        return
    try:
        params = inspect.signature(obj).parameters
    except (TypeError, ValueError):  # pragma: no cover
        return
    documented = {name.lstrip("*") for item, _ in parsed["Args"] for name in _names(item)}
    missing = [p for p in params if p not in ("self", "cls") and p not in documented]
    if missing:
        raise ValueError(f"{_where(obj, 'Args')}: missing {', '.join(missing)}")


def _first_sentence(obj: Any) -> str:
    summary = _parse_doc(obj)["summary"]
    first = summary.split("\n\n", 1)[0].replace("\n", " ").strip()
    return first


# ------------------------------------------------------------------------- signatures
def _annotation(value: Any) -> str:
    """The annotation as written. Modules use ``from __future__ import annotations``, so
    annotations are strings; ``None`` and a plain class are accepted, and anything else
    (``Optional``, ``Union``, generics) raises, because its text depends on the Python
    version."""
    if value is inspect.Parameter.empty:
        return ""
    if isinstance(value, str):
        return value
    if value is None:  # the ``-> None`` that dataclasses give ``__init__``
        return "None"
    if isinstance(value, type) and not getattr(value, "__args__", None):
        return inspect.formatannotation(value)
    raise ValueError(
        f"annotation {value!r} is neither a string nor a plain class; "
        "add `from __future__ import annotations` to its module"
    )


def _default(value: Any) -> str:
    text = repr(value)
    if re.search(r" at 0x[0-9a-fA-F]+", text):
        raise ValueError(f"default {text} is not deterministic")
    return text


def _signature(name: str, obj: Any, *, skip_self: bool = False, wrap: bool = True) -> str:
    """``name(params) -> returns``; wrapped one parameter per line when long."""
    try:
        signature = inspect.signature(obj)
    except (TypeError, ValueError):
        return f"{name}(...)"
    parts: list[str] = []
    kinds = inspect.Parameter
    star_done = False
    params = list(signature.parameters.values())
    if skip_self and params and params[0].name in ("self", "cls"):
        params = params[1:]
    for i, param in enumerate(params):
        if param.kind is kinds.KEYWORD_ONLY and not star_done:
            parts.append("*")
            star_done = True
        if param.kind is kinds.VAR_POSITIONAL:
            star_done = True
            text = f"*{param.name}"
        elif param.kind is kinds.VAR_KEYWORD:
            text = f"**{param.name}"
        else:
            text = param.name
        annotation = _annotation(param.annotation)
        if annotation:
            text += f": {annotation}"
        if param.default is not inspect.Parameter.empty:
            text += f" = {_default(param.default)}" if annotation else f"={_default(param.default)}"
        parts.append(text)
        if param.kind is kinds.POSITIONAL_ONLY and (
            i + 1 == len(params) or params[i + 1].kind is not kinds.POSITIONAL_ONLY
        ):
            parts.append("/")
    returns = _annotation(signature.return_annotation)
    tail = f" -> {returns}" if returns and not inspect.isclass(obj) else ""
    one_line = f"{name}({', '.join(parts)}){tail}"
    if len(one_line) <= 88 or not wrap:
        return one_line
    body = "".join(f"    {part},\n" for part in parts)
    return f"{name}(\n{body}){tail}"


# ---------------------------------------------------------------------------- catalog
class _Catalog:
    """Who owns each public object: a catalog entry, the infrastructure or legacy."""

    def __init__(self) -> None:
        from metalurgia import catalog

        self.catalog = catalog
        self.owner: dict[int, Any] = {}
        self.tag: dict[int, str] = {}
        for info in catalog.models():
            for path in info.api:
                self.owner[id(_resolve(path))] = info
        for path in catalog.INFRASTRUCTURE:
            self.tag[id(_resolve(path))] = "shared interface (not a model)"
        for path in catalog.LEGACY_UNCATALOGUED:
            self.tag[id(_resolve(path))] = "v0.1, not yet in the catalog"
        for path, replacement in catalog.DEPRECATED.items():
            self.tag[id(_resolve(path))] = f"v0.1, deprecated; use `{replacement}`"
        for path in catalog.STREAM_CONTAINER_METHODS:
            self.tag[id(_resolve(path))] = "stream container"

    def note(self, obj: Any) -> str:
        info = self.owner.get(id(obj))
        if info is not None:
            return f"Model: {_model_ref(info)}"
        tag = self.tag.get(id(obj))
        return f"Catalog: {tag}" if tag else ""

    def short(self, obj: Any) -> str:
        info = self.owner.get(id(obj))
        if info is not None:
            return f"`{info.model_id}` ({info.maturity})"
        return ""


def _accuracy(info: Any) -> str:
    n = len(info.expected_accuracy)
    return "none reported" if n == 0 else f"{n} statement{'s' if n > 1 else ''}"


def _model_ref(info: Any) -> str:
    return (
        f"[`{info.model_id}`](models/{info.model_id}.md), verification level "
        f"{info.maturity}, expected accuracy: {_accuracy(info)}"
    )


def _resolve(path: str) -> Any:
    """The object named by an import path (a method as ``pkg.Class.method``)."""
    parts = path.split(".")
    for cut in range(len(parts) - 1, 0, -1):
        try:
            obj: Any = importlib.import_module(".".join(parts[:cut]))
        except ImportError:
            continue
        for name in parts[cut:]:
            obj = inspect.getattr_static(obj, name) if inspect.isclass(obj) else getattr(obj, name)
            if isinstance(obj, (classmethod, staticmethod)):
                obj = obj.__func__
        return obj
    raise ImportError(path)


# ---------------------------------------------------------------------------- entries
def _members(cls: type) -> tuple[list[tuple[str, Any]], list[tuple[str, Any]]]:
    """Public methods and properties defined in the class itself, in source order."""
    methods: list[tuple[str, Any]] = []
    properties: list[tuple[str, Any]] = []
    for name, value in vars(cls).items():
        if name.startswith("_"):
            continue
        if isinstance(value, property):
            properties.append((name, value))
            continue
        func = value.__func__ if isinstance(value, (classmethod, staticmethod)) else value
        if inspect.isfunction(func):
            methods.append((name, value))
    return methods, properties


def _render_doc(parsed: dict[str, Any], lines: list[str], *, args_title: str) -> None:
    def after(key: str) -> None:
        if parsed.get(f"After {key}"):
            lines.extend([parsed[f"After {key}"], ""])

    if parsed["summary"]:
        lines += [parsed["summary"], ""]
    for key, title in (("Args", args_title), ("Attributes", "Attribute")):
        if parsed.get(key):
            lines += [f"| {title} | Description |", "|---|---|"]
            lines += [f"| {_code_names(name)} | {_cell(text)} |" for name, text in parsed[key]]
            lines.append("")
        after(key)
    if parsed.get("Returns"):
        lines += [f"**Returns:** {parsed['Returns']}", ""]
    after("Returns")
    for key, title in (("Raises", "Raises"), ("Warns", "Warns")):
        if parsed.get(key):
            lines.append(f"**{title}:**")
            lines += [f"- {_code_names(name)}: {_md(text)}" for name, text in parsed[key]]
            lines.append("")
        after(key)
    for key in ("Notes", "References", "See Also", "Usage"):
        if parsed.get(key):
            lines += [f"**{key}:**", "", parsed[key], ""]
        after(key)
    after("Examples")


def _public_path(obj: Any, module: ModuleType) -> str:
    """Where to import ``obj`` from: its defining module, or ``module`` (the section that
    exports it) when the defining module has a private segment (``calc._result``)."""
    owner = obj.__module__
    if any(part.startswith("_") for part in owner.split(".")):
        owner = module.__name__
    return f"{owner}.{obj.__qualname__}"


def _entry(name: str, obj: Any, module: ModuleType, cat: _Catalog, lines: list[str]) -> None:
    kind = "class" if inspect.isclass(obj) else "function"
    lines += [f"### `{name}`", "", f"*{kind}* `{_public_path(obj, module)}`", ""]
    note = cat.note(obj)
    if note:
        lines += [note, ""]
    lines += ["```python", _signature(name, obj), "```", ""]
    parsed = _parse_doc(obj)
    _check_args(obj, parsed)
    _render_doc(parsed, lines, args_title="Argument")
    if not inspect.isclass(obj):
        return
    methods, properties = _members(obj)
    if properties:
        lines += ["**Properties:**", ""]
        for prop_name, prop in properties:
            summary = _first_sentence(prop.fget) if prop.fget else ""
            lines.append(f"- `{prop_name}`: {summary}".rstrip(": "))
        lines.append("")
    if methods:
        lines += ["**Methods:**", ""]
        for method_name, method in methods:
            func = method.__func__ if isinstance(method, (classmethod, staticmethod)) else method
            prefix = (
                "classmethod "
                if isinstance(method, classmethod)
                else "staticmethod "
                if isinstance(method, staticmethod)
                else ""
            )
            skip_self = not isinstance(method, staticmethod)
            signature = _signature(method_name, func, skip_self=skip_self, wrap=False)
            owner = cat.short(func)
            owner = f" Model: {owner}." if owner else ""
            summary = _first_sentence(func)
            lines.append(f"- {prefix}`{signature}`")
            if summary or owner:
                lines[-1] += f": {summary}{owner}".rstrip()
        lines.append("")


def _constant_doc(module: ModuleType, name: str) -> str:
    """The ``#:`` comment above ``name = ...`` in the module or its package."""
    path = Path(module.__file__ or "")
    files = sorted(path.parent.rglob("*.py")) if path.name == "__init__.py" else [path]
    pattern = re.compile(rf"((?:^#:.*\n)+)^{re.escape(name)}\b[^=\n]*=", re.MULTILINE)
    for file in files:
        match = pattern.search(file.read_text(encoding="utf-8").replace("\r\n", "\n"))
        if match:
            text = " ".join(line[2:].strip() for line in match.group(1).splitlines())
            return _cell(text)
    return ""


def _constant(module: ModuleType, name: str, value: Any) -> str:
    # A read-only MappingProxyType reads as a "mapping", not "mappingproxy": its short form
    # is the repr of a plain dict, its long form "mapping of N".
    text = repr(dict(value)) if isinstance(value, MappingProxyType) else repr(value)
    if len(text) > 70 or "\n" in text:
        if isinstance(value, (tuple, list, frozenset, set, dict, MappingProxyType)):
            kinds = sorted({type(v).__name__ for v in value})
            label = "mapping" if isinstance(value, MappingProxyType) else type(value).__name__
            shown = _cell(f"{label} of {len(value)} ({', '.join(kinds)})")
        else:
            shown = _cell(type(value).__name__)
    else:
        shown = f"`{text.replace('|', '¦')}`"
    return f"| `{name}` | {shown} | {_constant_doc(module, name)} |"


def _module_section(
    module: ModuleType,
    title: str,
    items: list[tuple[str, Any]],
    cat: _Catalog,
    done: set[int],
    lines: list[str],
    *,
    intro: bool = True,
) -> None:
    lines += [f"## `{module.__name__}`: {title}", ""]
    if intro:
        summary = _parse_doc(module)["summary"]
        if summary:
            lines += [summary, ""]
    classes, functions, constants = [], [], []
    for name, obj in items:
        if inspect.isclass(obj) or inspect.isfunction(obj):
            if id(obj) in done:
                continue
            done.add(id(obj))
            (classes if inspect.isclass(obj) else functions).append((name, obj))
        else:
            constants.append((name, obj))
    for name, obj in classes + functions:
        _entry(name, obj, module, cat, lines)
    if constants:
        lines += ["### Constants", "", "| Name | Value | Description |", "|---|---|---|"]
        lines += [_constant(module, name, value) for name, value in constants]
        lines.append("")


def _source_order(objects: list[tuple[str, Any]]) -> list[tuple[str, Any]]:
    def line(item: tuple[str, Any]) -> tuple[str, int]:
        obj = item[1]
        try:
            return (inspect.getsourcefile(obj) or "", inspect.getsourcelines(obj)[1])
        except (OSError, TypeError):  # pragma: no cover
            return ("", 0)

    return sorted(objects, key=line)


def _legacy_items(module_name: str, top: ModuleType) -> list[tuple[str, Any]]:
    """Top-level names defined in ``module_name`` (or its submodules), plus the public
    classes defined there, in source order. Every submodule is imported first, so the
    result does not depend on what was imported before."""
    found: list[tuple[str, Any]] = []
    for name in top.__all__:
        obj = getattr(top, name)
        mod = getattr(obj, "__module__", "")
        if mod == module_name or mod.startswith(module_name + "."):
            found.append((name, obj))
    seen = {id(obj) for _, obj in found}
    package = importlib.import_module(module_name)
    if hasattr(package, "__path__"):
        for sub in pkgutil.walk_packages(package.__path__, prefix=module_name + "."):
            importlib.import_module(sub.name)
    for mod_name in sorted(sys.modules):
        if mod_name != module_name and not mod_name.startswith(module_name + "."):
            continue
        for name, obj in vars(sys.modules[mod_name]).items():
            if (
                inspect.isclass(obj)
                and not name.startswith("_")
                and obj.__module__ == mod_name
                and id(obj) not in seen
            ):
                found.append((name, obj))
                seen.add(id(obj))
    return _source_order(found)


# ------------------------------------------------------------------------------- main
def generate() -> str:
    """The Markdown text of the reference (always the same for the same code)."""
    import metalurgia

    for name, _ in V2_SECTIONS + LEGACY_MODULES:
        importlib.import_module(name)
    cat = _Catalog()
    lines = [
        "# API reference",
        "",
        "<!-- Generated by `" + COMMAND + "` from the docstrings and the model",
        "     catalog. Do not edit by hand: change the docstring and regenerate. -->",
        "",
        "Every public function and class of `metalurgia`, generated from its docstring.",
        "Each name covered by a model of the catalog shows the model id, its verification",
        "level (N0 to N2, ROADMAP section 5) and the number of expected-accuracy statements",
        "(errors against measured data reported by the sources; decision record 020). The",
        "guides ([English](en/getting-started.md), [Spanish](es/getting-started.md)) give",
        "worked examples; the model cards in [`models/`](models/) give the equations, the",
        "verification and the sources.",
        "",
        "## Contents",
        "",
    ]
    toc_at = len(lines)
    lines += ["## Model catalog", ""]
    lines += [
        "| Model | Name | Family | Verification level | Expected accuracy |",
        "|---|---|---|---|---|",
    ]
    for info in sorted(cat.catalog.models(), key=lambda i: i.model_id):
        lines.append(
            f"| [`{info.model_id}`](models/{info.model_id}.md) | {_cell(info.name)} | "
            f"{info.family} | {info.maturity} | {_accuracy(info)} |"
        )
    lines.append("")
    done: set[int] = set()
    headings: list[str] = ["Model catalog"]
    for module_name, title in V2_SECTIONS:
        module = importlib.import_module(module_name)
        start = len(lines)
        items = [(name, getattr(module, name)) for name in module.__all__]
        _module_section(module, title, items, cat, done, lines)
        headings.append(lines[start][3:])
    lines += [
        "## v0.1 functions",
        "",
        "The v0.1 scalar functions exported at the top level (`from metalurgia import ...`).",
        "They keep working until they are promoted to the v2 subpackages, family by family",
        "(ROADMAP); the catalog lists them as not yet catalogued.",
        "",
    ]
    headings.append("v0.1 functions")
    for module_name, title in LEGACY_MODULES:
        module = importlib.import_module(module_name)
        start = len(lines)
        _module_section(module, title, _legacy_items(module_name, metalurgia), cat, done, lines)
        lines[start] = "#" + lines[start]
        for i in range(start + 1, len(lines)):
            if lines[i].startswith("### "):
                lines[i] = "#" + lines[i]
    toc = [f"- [{h}](#{_anchor(h)})" for h in headings]
    lines[toc_at:toc_at] = toc + [""]
    text = "\n".join(lines).rstrip("\n") + "\n"
    text = re.sub(r"\n{3,}", "\n\n", text)
    if ">>>" in text:
        raise ValueError("a doctest prompt leaked into the reference; check the docstrings")
    return text


def _anchor(heading: str) -> str:
    text = heading.lower().replace("`", "")
    text = re.sub(r"[^\w\- ]", "", text)
    return text.replace(" ", "-")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true", help="only check the file")
    args = parser.parse_args(argv)
    text = generate()
    current = OUTPUT.read_text(encoding="utf-8").replace("\r\n", "\n") if OUTPUT.exists() else ""
    if args.check:
        if current != text:
            print(f"{OUTPUT.relative_to(ROOT)} is out of date; run: {COMMAND}")
            return 1
        return 0
    with OUTPUT.open("w", encoding="utf-8", newline="\n") as handle:
        handle.write(text)
    print(f"wrote {OUTPUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
