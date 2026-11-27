"""The example notebooks run top to bottom and use only catalogued functions (``docs`` layer).

Every notebook of ``examples/`` is executed cell by cell in one namespace, as a kernel
would, with a non-interactive matplotlib backend and the deprecation warnings of the
library turned into errors. Their comparisons with the books are printed, not asserted:
the reference tests of each model assert them. The first cell of a demo installs the
library only on Colab, so here it does nothing and nothing is downloaded. The demos show
their tables with pandas (an optional extra, decision record 001), so they are skipped
without it; they plot only when matplotlib is installed. The other notebooks plot with
matplotlib, which the ``dev`` extra installs.

The notebooks are stored with their outputs, so that GitHub shows the results without
running anything. The stored outputs must hold no error, no warning and no path of the
machine that executed them. A notebook may call only the catalogued functions (records
019 and 023): never a v0.1 function of ``LEGACY_UNCATALOGUED`` or ``DEPRECATED``, not even
by name in its text.
"""

from __future__ import annotations

import ast
import json
import re
import warnings
from pathlib import Path
from typing import Any

import pytest

from tests.test_skill import _allowed, _banned, _is_allowed, _resolve, _short_names

EXAMPLES_DIR = Path(__file__).resolve().parents[1] / "examples"
DEMO_NOTEBOOKS = ["demo_en.ipynb", "demo_es.ipynb"]
NOTEBOOKS = [
    "streams_and_classification.ipynb",
    "mass_balance.ipynb",
    "comminution_workflow.ipynb",
    "published_case_studies.ipynb",
    *DEMO_NOTEBOOKS,
]


def _notebook(name: str) -> dict[str, Any]:
    data: dict[str, Any] = json.loads((EXAMPLES_DIR / name).read_text(encoding="utf-8"))
    return data


def _code_cells(name: str) -> list[dict[str, Any]]:
    return [cell for cell in _notebook(name)["cells"] if cell["cell_type"] == "code"]


@pytest.mark.docs
def test_every_example_notebook_is_listed() -> None:
    assert sorted(NOTEBOOKS) == sorted(path.name for path in EXAMPLES_DIR.glob("*.ipynb"))


@pytest.mark.docs
@pytest.mark.parametrize("name", NOTEBOOKS)
def test_notebook_runs_top_to_bottom(name: str) -> None:
    if name in DEMO_NOTEBOOKS:
        pytest.importorskip("pandas")  # the demos show their tables as DataFrames
        try:  # the demos skip their figure without matplotlib
            import matplotlib
        except ImportError:
            matplotlib = None
    else:
        matplotlib = pytest.importorskip("matplotlib")  # in the dev extra, for the examples
    if matplotlib is not None:
        matplotlib.use("Agg")
    namespace: dict[str, Any] = {"__name__": "__main__"}
    with warnings.catch_warnings():
        # A v0.1 function names its replacement in a DeprecationWarning ("metalurgia.x is
        # deprecated; use ..."): the examples must call the replacement.
        warnings.filterwarnings("error", message="metalurgia", category=DeprecationWarning)
        for index, cell in enumerate(_code_cells(name)):
            source = "".join(cell["source"])
            exec(compile(source, f"{name}[cell {index}]", "exec"), namespace)  # noqa: S102
    if matplotlib is not None:
        import matplotlib.pyplot as plt

        plt.close("all")


# A Windows drive path (C:\ or C:/) or a Unix home or temp folder.
_ABSOLUTE_PATH = re.compile(r"\b[A-Za-z]:[\\/]|/home/|/Users/|/tmp/")
# A warning as Python prints it ("<file>:<line>: UserWarning: ..."). A notebook may name a
# warning class in its own printed text ("warnings: ['ModelRangeWarning']").
_PRINTED_WARNING = re.compile(r"Warning: ")


def _text(value: Any) -> str:
    # A notebook stores a multiline string as a list of lines, or as one string.
    if isinstance(value, str):
        return value
    if isinstance(value, list) and all(isinstance(line, str) for line in value):
        return "".join(value)
    return json.dumps(value)


@pytest.mark.docs
@pytest.mark.parametrize("name", DEMO_NOTEBOOKS)
def test_notebook_is_stored_with_clean_outputs(name: str) -> None:
    notebook = _notebook(name)
    cells = _code_cells(name)
    # Executed once, top to bottom, in a fresh kernel.
    assert [cell["execution_count"] for cell in cells] == list(range(1, len(cells) + 1))
    assert any(cell["outputs"] for cell in cells)
    texts = [json.dumps(notebook["metadata"])]
    for cell in cells:
        assert "execution" not in cell["metadata"]  # no timestamps of the run
        for output in cell["outputs"]:
            assert output["output_type"] != "error"
            assert not (output["output_type"] == "stream" and output["name"] == "stderr")
            texts.append(_text(output.get("text", [])))
            texts.append(_text(output.get("metadata", {})))
            for kind, value in output.get("data", {}).items():
                if not kind.startswith("image/"):  # base64, not text
                    texts.append(_text(value))
    for text in texts:
        assert not _ABSOLUTE_PATH.search(text), _ABSOLUTE_PATH.search(text)
        assert not _PRINTED_WARNING.search(text), text


@pytest.mark.docs
def test_demo_notebooks_share_their_code() -> None:
    # The Spanish demo translates the text of the English one; the code is the same.
    english, spanish = (_code_cells(name) for name in DEMO_NOTEBOOKS)
    assert [cell["source"] for cell in spanish] == [cell["source"] for cell in english]


def _is_one_of(obj: object, paths: set[str]) -> bool:
    """Whether ``obj`` is the object at one of ``paths``."""
    return any(obj is _resolve(path) for path in paths)


def _metalurgia_paths(source: str) -> list[str]:
    """Full dotted paths of the metalurgia names a source imports or reaches."""
    tree = ast.parse(source)
    bound: dict[str, str] = {}
    paths = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name.split(".")[0] == "metalurgia":
                    name = alias.asname or alias.name.split(".")[0]
                    bound[name] = alias.name if alias.asname else "metalurgia"
                    paths.append(alias.name)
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


@pytest.mark.docs
@pytest.mark.parametrize("name", NOTEBOOKS)
def test_notebook_uses_only_catalogued_functions(name: str) -> None:
    source = "\n".join("".join(cell["source"]) for cell in _code_cells(name))
    paths = _metalurgia_paths(source)
    assert paths, "the notebook uses metalurgia"
    allowed = _allowed()
    # The same object under any path (metalurgia.flotation.bank_recovery is
    # metalurgia.bank_recovery): a v0.1 function is never called.
    assert [p for p in paths if _is_one_of(_resolve(p), _banned())] == []
    # Every name reached is catalogued, a shared interface, a member of one, or the same
    # object as one (metalurgia.errors.ModelRangeWarning is metalurgia.ModelRangeWarning).
    unknown = [p for p in paths if not _is_allowed(p, allowed)]
    assert [p for p in unknown if not _is_one_of(_resolve(p), allowed)] == []


@pytest.mark.docs
@pytest.mark.parametrize("name", NOTEBOOKS)
def test_notebook_never_names_legacy_or_deprecated_functions(name: str) -> None:
    """Not even in its text: a reader who sees a v0.1 name may call it."""
    banned = _banned()
    short = set(_short_names(banned)) - set(_short_names(_allowed()))
    names = sorted(short | banned, key=len, reverse=True)
    pattern = re.compile(r"\b(?:" + "|".join(re.escape(n) for n in names) + r")\b")
    text = "\n".join("".join(cell["source"]) for cell in _notebook(name)["cells"])
    assert sorted(set(pattern.findall(text))) == []


@pytest.mark.docs
def test_catalogued_names_check_catches_a_v01_function() -> None:
    # The checks above would fail on a notebook that calls a v0.1 function, under its
    # public name or the module that defines it.
    source = (
        "from metalurgia import bank_recovery\n"
        "import metalurgia.flotation as legacy\n"
        "legacy.fit_garcia_zuniga\n"
    )
    paths = _metalurgia_paths(source)
    assert [p for p in paths if _is_one_of(_resolve(p), _banned())] == [
        "metalurgia.bank_recovery",
        "metalurgia.flotation.fit_garcia_zuniga",
    ]
